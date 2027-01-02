"""A finished bench plan leaves nothing to resume.

Found on 2026-12-29 by running the bench again an hour after the previous capture: the
run finished in two seconds, made no request at all, and wrote a summary stamped with a
fresh time - because `progress.json` from the completed plan was still on disk, so all 75
indicators counted as done. The README would have quoted that as a new measurement, with
"0.9 h since the previous capture" beside it as evidence it was fresh.

The removal is checked here on a directory this test owns, and the call site is read from
the source: a helper nobody calls is the same bug with more code.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "bench"))

import measure  # noqa: E402


class ClearProgressTests(unittest.TestCase):
    def setUp(self):
        self.dir = mkcase()

    def write(self, name):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as fh:
            fh.write("{}")

    def test_a_completed_plan_removes_the_progress_and_the_partial_pair(self):
        for name in ("progress.json", "summary.partial.json", "rows.partial.csv"):
            self.write(name)
        removed = measure.clear_progress(self.dir)
        self.assertEqual(sorted(removed), ["progress.json", "rows.partial.csv", "summary.partial.json"])
        self.assertEqual(os.listdir(self.dir), [])

    def test_the_committed_capture_is_never_removed(self):
        self.write("summary.json")
        self.write("progress.json")
        measure.clear_progress(self.dir)
        self.assertEqual(os.listdir(self.dir), ["summary.json"])

    def test_an_empty_directory_is_not_an_error(self):
        self.assertEqual(measure.clear_progress(self.dir), [])

    def test_the_completion_branch_calls_it(self):
        with open(os.path.join(ROOT, "bench", "measure.py"), encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn("    if complete:\n        clear_progress(RESULTS)", source,
                      "the completion branch does not clear progress.json")


if __name__ == "__main__":
    unittest.main()
