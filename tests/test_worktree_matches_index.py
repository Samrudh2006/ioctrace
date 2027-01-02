"""The committed-bytes guard names the two faults apart, because the next step differs.

On 2 January 1.1.491 shipped a build.json of 2671 zero bytes while the worktree held the real record of
the same length: git's stat cache called it unchanged, `git add -A` kept the empty blob, every local check
passed against the file on disk, and eight CI legs went red on one JSONDecodeError. A file that never got
written and an edit that never got staged are both "the blob is not the bytes", and they are not the same
fault - one needs the bytes regenerated, the other needs them staged - so the guard says which it found.

These cases build a throwaway repository rather than breaking this one: the guard's subject is the index,
and the index of the tree under test is the thing that has to stay correct for the rest of the suite.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_worktree_matches_index  # noqa: E402
import quiet_git  # noqa: E402
from temp_root import mkcase  # noqa: E402


def git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                          env=quiet_git.env())
    if done.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), done.stderr.strip()))
    return done.stdout


class CommittedBytesTest(unittest.TestCase):
    def repository(self) -> str:
        """A one-commit repository holding a text file and a JSON record."""
        root = mkcase(prefix="committed-bytes-")
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.name", "Case")
        git(root, "config", "user.email", "case@example.com")
        with open(os.path.join(root, "page.txt"), "w", encoding="utf-8") as fh:
            fh.write("a page a reader opens\n")
        with open(os.path.join(root, "build.json"), "w", encoding="utf-8") as fh:
            fh.write('{"version": "1.1.492"}\n')
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "a tree to judge")
        return root

    def test_a_clean_tree_passes_and_counts_what_it_looked_at(self):
        root = self.repository()
        self.assertEqual(check_worktree_matches_index.check(root), 0)

    def test_a_file_of_zero_bytes_is_a_write_that_never_landed(self):
        """The fault this guard exists for: the right length, the right name, no bytes."""
        root = self.repository()
        path = os.path.join(root, "build.json")
        size = os.path.getsize(path)
        with open(path, "wb") as fh:
            fh.write(b"\0" * size)
        self.assertEqual(check_worktree_matches_index.check(root), 1)
        self.assertIn("holds %d zero bytes" % size, self.reason(root))
        self.assertIn("a write that never landed", self.reason(root))
        self.assertNotIn("an edit that never got committed", self.reason(root))

    def test_an_empty_tracked_file_is_not_a_lost_write(self):
        """`.nojekyll` is empty on purpose, and an empty blob hashes like a blob of zero zeros."""
        root = self.repository()
        open(os.path.join(root, ".nojekyll"), "wb").close()
        git(root, "add", "--", ".nojekyll")
        git(root, "commit", "-q", "-m", "an empty file on purpose")
        self.assertEqual(check_worktree_matches_index.check(root), 0)

    def test_an_edit_that_was_never_staged_is_named_as_an_edit(self):
        root = self.repository()
        with open(os.path.join(root, "page.txt"), "a", encoding="utf-8") as fh:
            fh.write("a line that was never staged\n")
        self.assertEqual(check_worktree_matches_index.check(root), 1)
        self.assertIn("an edit that never got committed", self.reason(root))
        self.assertNotIn("zero bytes", self.reason(root))

    def test_a_zero_byte_blob_behind_a_clean_looking_worktree_is_named(self):
        """The 1.1.491 shape exactly: the index holds zeros, the file on disk is correct.

        This is the state a stale stat cache leaves behind, and `git status` calls it clean, so the
        guard reads the index rather than the status.
        """
        root = self.repository()
        path = os.path.join(root, "build.json")
        with open(path, "rb") as fh:
            good = fh.read()
        with open(path, "wb") as fh:
            fh.write(b"\0" * len(good))
        git(root, "add", "--", "build.json")
        with open(path, "wb") as fh:
            fh.write(good)
        self.assertEqual(check_worktree_matches_index.check(root), 1)
        self.assertIn("the committed blob is %d zero bytes" % len(good), self.reason(root))

    def test_a_deletion_that_was_never_staged_is_named(self):
        root = self.repository()
        os.remove(os.path.join(root, "page.txt"))
        self.assertEqual(check_worktree_matches_index.check(root), 1)
        self.assertIn("a deletion that was never staged", self.reason(root))

    def test_a_directory_that_is_not_a_working_tree_cannot_be_decided(self):
        root = mkcase(prefix="committed-bytes-plain-")
        self.assertEqual(check_worktree_matches_index.check(root), 3)

    def reason(self, root: str) -> str:
        """What the guard said, captured from its own run rather than from its return value."""
        done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_worktree_matches_index.py"),
                               "--root", root], capture_output=True, text=True)
        return done.stdout + done.stderr


if __name__ == "__main__":
    unittest.main()
