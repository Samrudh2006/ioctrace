"""A commit that exists only on this disk is work nobody else has.

The lane-wide fault this covers: a landing that commits and only then discovers it cannot push. The
local refs cannot answer the question here - pushes go to an explicit URL, so `origin/main` is dozens of
commits stale - so the guard asks the remote with `git ls-remote`.

These tests exercise the decision, not the plumbing: `remote_head` is patched, so no repository is
pushed anywhere and nothing here writes to the remote. The plumbing itself - the `ls-remote` call, its
parsing, and the cannot-decide branch when the host does not resolve - was proved by running the guard
against the real remote, a branch that does not exist, and a host that does not exist, and each of the
three printed its own line and exit code.

What the guard does NOT prove is write access: `ls-remote` is a read. A dry-run push is the smallest
thing that authenticates for write, and it belongs before a commit rather than after one.
"""

import io
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_pushed  # noqa: E402
from temp_root import mkcase  # noqa: E402


class PushedTests(unittest.TestCase):
    def run_guard(self, remote_answer):
        out = io.StringIO()
        with mock.patch.object(check_pushed, "remote_head", return_value=remote_answer):
            with redirect_stdout(out):
                code = check_pushed.main(["--remote", "https://example.invalid/repo.git"])
        return code, out.getvalue()

    def test_head_on_the_remote_passes(self):
        head = check_pushed.local_head()
        code, text = self.run_guard((head, None))
        self.assertEqual(code, 0, text)
        self.assertIn("is the tip of", text)
        self.assertIn("every commit in this checkout is on the remote", text)

    def test_a_remote_sha_this_clone_cannot_see_is_cannot_decide(self):
        # This test used to assert 1 here, and that was the fault 14eae59 hit in CI: a sha the
        # clone does not hold - because the clone is shallow, or because the remote named a
        # commit it never fetched - cannot answer "is HEAD published". The verdict case, a commit
        # that really is only on this disk, is built from real repositories in
        # tests/test_check_pushed_shallow.py.
        unseen = "0" * 40
        code, text = self.run_guard((unseen, None))
        self.assertEqual(code, 3, text)
        self.assertIn(unseen[:12], text)
        self.assertIn("cannot decide", text)
        self.assertIn("not in this clone", text)

    def test_a_remote_that_does_not_answer_cannot_be_read_as_a_pass(self):
        code, text = self.run_guard(("", "could not ask the remote for refs/heads/main"))
        self.assertEqual(code, 3, text)
        self.assertIn("cannot decide", text)
        self.assertIn("this is not a pass", text)

    def test_a_branch_the_remote_does_not_have_cannot_be_read_as_a_pass(self):
        code, text = self.run_guard(("", "the remote has no refs/heads/main"))
        self.assertEqual(code, 3, text)
        self.assertIn("has no refs/heads/main", text)


if __name__ == "__main__":
    unittest.main()


class RemoteMovedPastTests(unittest.TestCase):
    """A remote that has moved PAST this checkout is not a fault.

    On 31 Dec the guards job for d7183b3 read a remote already at e6d5943 and printed "a commit that
    exists only on this disk is work nobody else has" - the opposite of the truth: d7183b3 was on the
    remote, and the remote was one commit newer. A gate that goes red for that teaches people to ignore
    red.
    """

    def test_head_is_an_ancestor_of_the_remote_tip(self):
        import check_pushed as guard
        repo = mkcase(prefix="pushed-ancestor-")
        def git(*args):
            return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
        git("init", "-q")
        git("config", "user.email", "t@example.invalid")
        git("config", "user.name", "t")
        path = os.path.join(repo, "a.txt")
        for text in ("one", "two"):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            git("add", "-A")
            git("commit", "-qm", text)
        first = git("rev-parse", "HEAD~1").stdout.strip()
        tip = git("rev-parse", "HEAD").stdout.strip()
        with mock.patch.object(guard, "ROOT", repo), \
             mock.patch.object(guard, "local_head", lambda: first), \
             mock.patch.object(guard, "remote_head", lambda *a: (tip, "")):
            self.assertEqual(guard.main([]), 0,
                             "a checkout behind a moved-on remote was called unpushed")
