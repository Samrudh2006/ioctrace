"""A same-size edit in the same second is invisible to git, and this guard must still see it.

`tests/browser/console_drive.html` carries the console's asset token, `?v=` plus eight hex digits, and
the stamping step rewrites it on every release. Eight hex digits is the same length every time and the
rewrite lands in the same second, so the file changed in place at constant size, git's stat cache kept
the old blob, `git status` called it clean, and `git add` did not stage the new content. It carried the
1.1.243 token through four releases, and a commit built from `git diff --name-only HEAD` left it behind.

This holds the comparison that catches it: the working bytes against the index blob, hashed rather than
taken from git's status.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_staged  # noqa: E402


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)


class StatCacheTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="stat-cache-")
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "user.name", "t")
        self.path = os.path.join(self.repo, "page.html")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write('<iframe src="../../console.html?v=f639a86b"></iframe>\n')
        git(self.repo, "add", "page.html")
        git(self.repo, "commit", "-qm", "one")
        self.repo_before = check_staged.REPO
        check_staged.REPO = self.repo

    def tearDown(self):
        check_staged.REPO = self.repo_before

    def test_a_same_size_edit_git_may_call_clean_is_reported_by_content(self):
        # The edit is made the way the stamping step makes it - same length, through atomic_io - and
        # whether git notices depends on its stat cache. What must not depend on that is this guard:
        # it hashes the file. On the real fixture git called the file clean and `git add` kept the old
        # blob, so a guard built on `git status` would have missed it exactly as `git add` did.
        import atomic_io
        atomic_io.write_text(self.path, '<iframe src="../../console.html?v=96477d2f"></iframe>\n')
        self.assertEqual(check_staged.differing_from_index(), ["page.html"])

    def test_a_file_that_really_matches_the_index_is_not_reported(self):
        self.assertEqual(check_staged.differing_from_index(), [])

    def test_a_deleted_file_is_not_reported_as_a_content_difference(self):
        os.remove(self.path)
        self.assertEqual(check_staged.differing_from_index(), [])


if __name__ == "__main__":
    unittest.main()
