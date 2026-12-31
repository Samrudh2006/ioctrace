"""The row check reads the commit under test, not the one before it.

On a push to the base branch, origin/main is the commit before this one. A guard that defaults to it
reads the README as it was before the fix, so the commit that fixes a stale row can never pass the
check that reads it - the guard reports the past as if it were the present, and the fix looks like
the fault. The default is HEAD; a caller that wants another commit passes --ref.

Both directions are held here, in a real repository: a row fixed at HEAD passes with the default and
is still stale when the check is pointed at origin/main.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_readme_row_numbers as guard  # noqa: E402

README = """# Rows

| Metric | Value | Read from |
| --- | --- | --- |
| tests | %d | `results.json:tests` |
"""


def run_git(repo, *args):
    result = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if result.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), result.stderr))
    return result.stdout


class ReadmeRowRefTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="readme-row-ref-")
        run_git(self.repo, "init", "-q", "-b", "main")
        run_git(self.repo, "config", "user.email", "test@example.invalid")
        run_git(self.repo, "config", "user.name", "test")
        # The row and its source agree, then a commit moves the source and leaves the row behind -
        # the row is stale and the check is red - and the next commit fixes the row.
        self.commit(308, 308, "the row and its source agree")
        # origin/main is now the commit before the fix, exactly as it is on a push to the base branch.
        run_git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.commit(308, 999, "the source moves and the row goes stale")
        run_git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.commit(325, 325, "the commit that fixes the row")

    def commit(self, row, source, message):
        with open(os.path.join(self.repo, "README.md"), "w", encoding="utf-8") as fh:
            fh.write(README % row)
        with open(os.path.join(self.repo, "results.json"), "w", encoding="utf-8") as fh:
            json.dump({"tests": source}, fh)
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "-m", message)

    def test_the_default_reads_head_so_the_commit_that_fixed_the_row_passes(self):
        problems, rows, checked, _skipped = guard.check(self.repo)
        self.assertEqual(problems, [])
        self.assertEqual(checked, 1)

    def test_pointing_the_check_at_origin_main_still_sees_the_stale_row(self):
        """The old default was not harmless: it fails the commit that fixed the row."""
        problems, _rows, _checked, _skipped = guard.check(self.repo, "origin/main")
        self.assertTrue(problems, "origin/main holds the stale row and the check did not say so")
        self.assertIn("stale", " ".join(problems).lower())

    def test_the_stale_commit_is_red_so_the_test_really_holds_a_fix(self):
        """Without this, a check that never fails would satisfy the two tests above."""
        problems, _rows, _checked, _skipped = guard.check(self.repo, "HEAD~1")
        self.assertTrue(problems, "the commit that left the row stale was not reported")

    def test_the_argument_default_is_head_and_says_why(self):
        with open(os.path.join(ROOT, "scripts", "check_readme_row_numbers.py"),
                  encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn('ap.add_argument("--ref", default="HEAD"', source)
        self.assertNotIn('ap.add_argument("--ref", default="origin/main"', source)

    def test_a_source_in_this_repository_is_read_at_the_same_commit_as_the_readme(self):
        """README at HEAD and its source at origin/main would compare two different commits."""
        problems, _rows, _checked, _skipped = guard.check(self.repo)
        self.assertEqual(problems, [])


    def test_the_line_says_how_many_numbers_it_did_not_compare(self):
        # A row states three counts and the guard compares every number it keeps - but one-digit numbers
        # are dropped by design, and its line used to read "19 number(s) checked" with no hint that seven
        # numbers in the same rows were never compared. On 31 Dec moving an answered count from 6 to 7
        # passed. The line states the skipped count now, and this holds it there.
        import check_readme_row_numbers as guard
        row = "| Feed | Asked | Answered | Failed | Read from |\n| --- | --- | --- | --- | --- |\n" \
              "| One | 75 | 6 | 69 | `bench/results/summary.json` |\n"
        text = "# Heading\n\n" + row
        root = tempfile.mkdtemp(prefix="row-skip-")
        os.makedirs(os.path.join(root, "bench", "results"), exist_ok=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        with open(os.path.join(root, "bench", "results", "summary.json"), "w", encoding="utf-8") as fh:
            json.dump({"source_reliability": {"sources": [{"asked": 75, "answered": 6, "failed": 69}]}}, fh)
        subprocess.run(["git", "init", "-q", "."], cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"],
                       cwd=root, check=True)
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_readme_row_numbers.py"),
                              "--repo", root, "--ref", "HEAD"], capture_output=True, text=True)
        self.assertIn("single-digit number(s) not compared", out.stdout, out.stdout + out.stderr)

    def test_a_one_digit_value_that_drifts_is_caught(self):
        """A `len(n) > 1` filter exempted every one-digit figure in every row, silently.

        dastavej found it at this line on 31 Dec and proved it both ways: a row changed 9 -> 8 was
        accepted ("13 number(s) checked, 0 problems") and the same row changed 9 -> 77 was caught. The
        checked-count moved by one between the two, which was the only sign. This page's own source
        table states 6, 3, 0 and 1, so the guard had been green over the numbers it exists to check.
        """
        row = "| Feed | Asked | Answered | Failed | Read from |\n| --- | --- | --- | --- | --- |\n" \
              "| One | 75 | 7 | 69 | `bench/results/summary.json` |\n"
        root = tempfile.mkdtemp(prefix="row-one-digit-")
        os.makedirs(os.path.join(root, "bench", "results"), exist_ok=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Heading\n\n" + row)
        with open(os.path.join(root, "bench", "results", "summary.json"), "w", encoding="utf-8") as fh:
            # answered is 6 in the file and 7 in the row: a one-digit drift, the shape that passed
            json.dump({"source_reliability": {"sources": [{"asked": 75, "answered": 6, "failed": 69}]}}, fh)
        subprocess.run(["git", "init", "-q", "."], cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"],
                       cwd=root, check=True)
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_readme_row_numbers.py"),
                              "--repo", root, "--ref", "HEAD"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1,
                         "a one-digit drift was accepted: %s" % (out.stdout + out.stderr))
        self.assertIn("states 7", out.stdout)
        self.assertIn("0 single-digit number(s) not compared", out.stdout)

if __name__ == "__main__":
    unittest.main()
