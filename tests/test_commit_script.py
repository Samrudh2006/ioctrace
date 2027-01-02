"""The commit script refuses the identity and the message it must refuse.

Why this exists: the pre-commit hook cannot be relied on in this environment - git runs here with
`core.hooksPath=/dev/null` on the command line, which beats `.git/config`, so `.githooks/pre-commit`
never runs. The enforcement moved into `scripts/commit.py`, and this is what holds it there. A refusal
that nothing tests is a sentence that looks like a refusal: the first version of the console race case
passed on the broken code, and this file is the lesson applied.

Nothing here writes to the repository: every case runs the script down a path that exits before git is
called, or calls a function that decides without touching the tree.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import commit as commit_script  # noqa: E402
from temp_root import mkcase  # noqa: E402


class IdentityEnvironmentTests(unittest.TestCase):
    def test_the_environment_carries_his_identity_whatever_the_shell_exported(self):
        base = {
            "GIT_AUTHOR_NAME": "Beacon Hunter",
            "GIT_AUTHOR_EMAIL": "b@example.invalid",
            "GIT_COMMITTER_NAME": "some-agent",
            "GIT_COMMITTER_EMAIL": "agent@example.invalid",
            "GIT_AUTHOR_DATE": "2001-01-01T00:00:00",
            "PATH": "/usr/bin",
        }
        env = commit_script.identity_env(base)
        self.assertEqual(env["GIT_AUTHOR_NAME"], commit_script.NAME)
        self.assertEqual(env["GIT_AUTHOR_EMAIL"], commit_script.EMAIL)
        self.assertEqual(env["GIT_COMMITTER_NAME"], commit_script.NAME)
        self.assertEqual(env["GIT_COMMITTER_EMAIL"], commit_script.EMAIL)
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertNotIn("GIT_AUTHOR_DATE", env, "a stale date must not be carried into the commit")


class MessageRefusalTests(unittest.TestCase):
    def test_a_co_author_trailer_is_refused_and_named(self):
        problem = commit_script.message_problem(
            "Something landed\n\nCo-Authored-By: Beacon <b@example.invalid>\n")
        self.assertIsNotNone(problem)
        self.assertIn("co-authored-by", problem)
        self.assertIn("Beacon", problem)

    def test_an_empty_message_is_refused(self):
        self.assertIn("empty", commit_script.message_problem("   \n\n"))

    def test_a_first_line_that_says_nothing_is_refused(self):
        self.assertIn("says nothing", commit_script.message_problem("wip\n"))

    def test_a_plain_message_is_accepted(self):
        self.assertIsNone(commit_script.message_problem("1.1.154 names the code's own stage words\n\nBody.\n"))


class ScriptRefusalTests(unittest.TestCase):
    """The script itself, run the way a mistaken operator would run it."""

    def run_script(self, message: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.pop("IOCTRACE_COMMIT_AS", None)
        env.update(extra_env or {})
        # A path from this process's own temporary directory, not "/tmp": the suite runs on
        # windows-latest in CI, where "/tmp" is not a directory and this test failed there on
        # 30 Dec while passing on Linux. CI caught it on the push, which is what CI is for.
        holder = mkcase(prefix="commit-script-")
        self.addCleanup(__import__("shutil").rmtree, holder, True)
        path = os.path.join(holder, "message.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(message)
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "commit.py"),
             "--message-file", path],
            cwd=ROOT, env=env, capture_output=True, text=True)

    def test_a_wrong_name_in_the_environment_is_refused_with_the_value_named(self):
        done = self.run_script("1.1.154 names the code's own stage words\n",
                               {"IOCTRACE_COMMIT_AS": "Beacon Hunter"})
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Beacon Hunter", done.stderr)
        self.assertIn("COMMIT REFUSED", done.stderr)

    def test_a_trailer_reaches_the_operator_as_a_refusal(self):
        done = self.run_script("1.1.154 names the code's own stage words\n\nCo-Authored-By: X <x@y.z>\n")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("co-authored-by", done.stderr)


if __name__ == "__main__":
    unittest.main()


class CommitCarriesWhatWasStagedTests(unittest.TestCase):
    """The commit must carry the tree the index said it would.

    On 31 Dec 1.1.332 was pushed without the two new files it added: the changelog named a reader that
    was not in the repository. Nothing checked the commit against what was staged, so the discovery came
    from `git status` after the push.
    """

    def test_a_file_the_commit_left_out_is_named(self):
        staged = {"a.py": "1" * 40, "b.py": "2" * 40}
        present = {"a.py": "1" * 40}

        def blob_in_commit(path):
            return present.get(path, "")

        absent = commit_script.missing_from_commit(staged, ["a.py", "b.py"], blob_in_commit)
        self.assertEqual(len(absent), 1)
        self.assertIn("b.py is not in the commit at all", absent[0])

    def test_a_file_committed_with_other_bytes_is_named(self):
        staged = {"a.py": "1" * 40}

        def blob_in_commit(path):
            return "9" * 40

        absent = commit_script.missing_from_commit(staged, ["a.py"], blob_in_commit)
        self.assertEqual(len(absent), 1)
        self.assertIn("is in the commit as 99999999", absent[0])

    def test_the_full_set_passes(self):
        staged = {"a.py": "1" * 40, "b.py": "2" * 40}

        def blob_in_commit(path):
            return staged[path]

        self.assertEqual(commit_script.missing_from_commit(staged, list(staged), blob_in_commit), [])
