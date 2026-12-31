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
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_pushed  # noqa: E402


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

    def test_head_not_on_the_remote_fails_and_names_both_shas(self):
        older = "0" * 40
        code, text = self.run_guard((older, None))
        self.assertEqual(code, 1, text)
        self.assertIn(older[:12], text)
        self.assertIn("is not", text)
        self.assertIn("a commit that exists only on this disk is work nobody else has", text)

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
