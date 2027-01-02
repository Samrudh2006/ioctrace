"""The count the guard publishes is a number discovery knows, and the runner must agree with it.

check_test_count used to learn the number by running the suite: over 100 seconds on this box to print a
figure the loader answers without executing a test. It counts with the loader now, on a cache miss as well
as a hit, and `--ran` is what proves the two numbers are the same - on the nightly, where the suite that
keeps changing is the subject, and here, where the subject is a two-test suite built to agree.

The second case is the limit, written as a test so it is not only a sentence: a file discovery does not
collect changes neither number, so a suite that lost a file looks the same as one that never had it. That
is why the guard says "collects" and not "ran".
"""

from __future__ import annotations

import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_test_count  # noqa: E402
from temp_root import mkcase  # noqa: E402


def write(root: str, name: str, body: str) -> str:
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)
    return path


class CountedWithoutRunningTest(unittest.TestCase):
    def tree(self, names=("test_alpha.py",)) -> str:
        root = mkcase(prefix="counted-")
        os.makedirs(os.path.join(root, "tests"), exist_ok=True)
        for name in names:
            write(root, os.path.join("tests", name),
                  "import unittest\n\n\nclass T(unittest.TestCase):\n"
                  "    def test_one(self):\n        pass\n\n"
                  "    def test_two(self):\n        pass\n")
        return root

    def test_the_loader_and_the_runner_agree_on_a_small_suite(self):
        root = self.tree()
        with unittest.mock.patch.object(check_test_count, "ROOT", root):
            loaded = check_test_count.counted_by_loading()
            ran = check_test_count.counted_by_running()
        self.assertEqual(loaded, 2)
        self.assertEqual(ran, 2, "the runner and the loader disagree on a suite built to agree")

    def test_a_file_discovery_does_not_collect_changes_neither_number(self):
        """The honest limit: both numbers are a property of discovery, so both go quiet together."""
        root = self.tree()
        with unittest.mock.patch.object(check_test_count, "ROOT", root):
            before = check_test_count.counted_by_loading()
        write(root, os.path.join("tests", "helper.py"),
              "def helper():\n    return 'not a test module'\n")
        with unittest.mock.patch.object(check_test_count, "ROOT", root):
            after = check_test_count.counted_by_loading()
        self.assertEqual(before, after)

    def test_verify_ran_reports_the_two_numbers_and_passes_when_they_match(self):
        root = self.tree()
        with unittest.mock.patch.object(check_test_count, "ROOT", root), \
             unittest.mock.patch.object(check_test_count, "counted_by_running", lambda: 2):
            self.assertEqual(check_test_count.verify_ran(), 0)

    def test_verify_ran_fails_when_the_runner_saw_a_different_suite(self):
        root = self.tree()
        with unittest.mock.patch.object(check_test_count, "ROOT", root), \
             unittest.mock.patch.object(check_test_count, "counted_by_running", lambda: 3):
            self.assertEqual(check_test_count.verify_ran(), 1)

if __name__ == "__main__":
    unittest.main()
