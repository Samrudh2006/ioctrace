"""A branch that cannot decide must not exit 0, whatever word it prints.

vajra found the shape on 31 Dec: a guard that hunted this fault by matching the literal "unverified:"
walked past a branch that printed "skip repo: bad ref" and returned 0. The word was the author's choice,
not the shape. Two of this repository's own branches had it or were one number away from it:
`check_readme_row_numbers.py` caught a SystemExit and returned 0 with "skip", and `check_pushed.py`
returned 2 for "cannot decide" - a usage-error code, so a caller testing for a usage error would have
read a missing remote as a bad flag.

The settled table: 0 verified, 1 the thing is wrong, 2 a usage error, 3 could not decide.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_pushed  # noqa: E402


class SourceRuleTests(unittest.TestCase):
    """The source rule, because the runtime probe can only hide a tool it knows how to hide.

    Guards that look for a page, a workflow folder, a case file or a git checkout have no such probe,
    and their refusal status is only visible in the source.
    """

    def guard(self, work, name, status, in_main=True):
        body = ('import sys\n\n\ndef main():\n    print("cannot decide - nothing was measured", '
                'file=sys.stderr)\n    return %d\n' % status)
        if not in_main:
            body = ('import sys\n\n\ndef helper():\n    print("cannot decide - nothing was measured", '
                    'file=sys.stderr)\n    return %d\n\n\ndef main():\n    return helper()\n' % status)
        with open(os.path.join(work, name), "w", encoding="utf-8") as fh:
            fh.write(body)

    def test_a_main_that_says_it_did_not_decide_and_returns_2_is_reported(self):
        import check_cannot_decide
        with tempfile.TemporaryDirectory() as work:
            self.guard(work, "check_two.py", 2)
            self.guard(work, "check_three.py", 3)
            with mock.patch.object(check_cannot_decide, "SCRIPTS", work):
                paired, problems = check_cannot_decide.source_problems()
        self.assertEqual(paired, 2, "the rule paired %d print(s), not 2" % paired)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("check_two.py", problems[0])
        self.assertIn("2 is a usage error", problems[0])

    def test_a_guard_on_another_drive_is_named_by_its_absolute_path(self):
        """Windows: a temp directory on C: has no relative path from a repository on D:.

        os.path.relpath raises ValueError there, and on 1 January that turned two of these tests into
        errors in the Windows job while Linux passed - the same class as the build-stamp timezone: a
        green measured on one platform only. This pins the fallback rather than hoping for it.
        """
        import check_cannot_decide
        with tempfile.TemporaryDirectory() as work:
            self.guard(work, "check_two.py", 2)
            with mock.patch.object(check_cannot_decide, "SCRIPTS", work):
                with mock.patch.object(check_cannot_decide.os.path, "relpath",
                                       side_effect=ValueError("path is on mount 'C:', start on mount 'D:'")):
                    paired, problems = check_cannot_decide.source_problems()
        self.assertEqual(paired, 1, "the rule paired %d print(s), not 1" % paired)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("check_two.py", problems[0])

    def test_a_helper_that_returns_a_value_is_not_a_status(self):
        import check_cannot_decide
        with tempfile.TemporaryDirectory() as work:
            self.guard(work, "check_helper.py", 2, in_main=False)
            with mock.patch.object(check_cannot_decide, "SCRIPTS", work):
                paired, problems = check_cannot_decide.source_problems()
        self.assertEqual(paired, 0, "a helper's return was read as an exit status")
        self.assertEqual(problems, [])


class PushedCannotDecideTests(unittest.TestCase):
    def test_no_head_is_could_not_decide(self):
        with mock.patch.object(check_pushed, "local_head", lambda: ""):
            self.assertEqual(check_pushed.main([]), 3)

    def test_a_remote_that_does_not_answer_is_could_not_decide(self):
        with mock.patch.object(check_pushed, "local_head", lambda: "a" * 40):
            with mock.patch.object(check_pushed, "remote_head", lambda *a: ("", "the remote did not answer")):
                self.assertEqual(check_pushed.main([]), 3)


class RowNumbersCannotDecideTests(unittest.TestCase):
    def test_a_ref_that_does_not_exist_is_could_not_decide(self):
        repo = tempfile.mkdtemp(prefix="row-badref-")
        subprocess.run(["git", "init", "-q", "."], cwd=repo, check=True)
        with open(os.path.join(repo, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Heading\n")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"],
                       cwd=repo, check=True)
        done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_readme_row_numbers.py"),
                               "--repo", repo, "--ref", "nosuchref"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("not a pass", done.stdout)


if __name__ == "__main__":
    unittest.main()
