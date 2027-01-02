"""The test count is not re-measured when the tests cannot have changed.

scripts/check_test_count.py runs the whole suite to read one number. On 2 January that step took 66
seconds of a 68-second regeneration chain: 97% of every landing spent re-measuring a number that moves
only when the tests do. It now records the count beside the hash of the tree it was collected from, and
skips the run when the hash still matches.

What these tests hold is the part that makes the skip safe: the hash has to cover the whole tests tree
rather than a list of known files (a new file is exactly what a list misses), the config files that
change discovery, and the interpreter's major.minor, because a test defined inside a version check
collects on one leg of the matrix and not another. And a record whose hash does not match must read as
absent rather than as a count, or the guard would trust a number about a different tree.
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_test_count  # noqa: E402
from temp_root import mkcase  # noqa: E402


class SourceHashTests(unittest.TestCase):
    def setUp(self):
        self.tree = mkcase()
        self.tests = os.path.join(self.tree, "tests")
        os.makedirs(os.path.join(self.tests, "sub"))
        for name, body in (("tests/test_one.py", "def test_a():\n    pass\n"),
                           ("tests/sub/test_two.py", "def test_b():\n    pass\n")):
            with open(os.path.join(self.tree, name), "w", encoding="utf-8") as handle:
                handle.write(body)
        with open(os.path.join(self.tree, "pyproject.toml"), "w", encoding="utf-8") as handle:
            handle.write("[project]\nname = 'x'\n")
        self.saved = check_test_count.ROOT
        check_test_count.ROOT = self.tree
        check_test_count.COUNTS = os.path.join(self.tree, "results", "test_counts.json")

    def tearDown(self):
        check_test_count.ROOT = self.saved
        check_test_count.COUNTS = os.path.join(self.saved, "results", "test_counts.json")

    def _write(self, name, body):
        path = os.path.join(self.tree, name)
        os.makedirs(os.path.dirname(path) or self.tree, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def test_a_new_test_file_changes_the_hash(self):
        before = check_test_count.source_hash()
        self._write("tests/test_three.py", "def test_c():\n    pass\n")
        self.assertNotEqual(before, check_test_count.source_hash(),
                            "a file added to tests/ did not move the hash, so the suite would be "
                            "skipped and the new test never counted")

    def test_an_edited_test_changes_the_hash(self):
        before = check_test_count.source_hash()
        self._write("tests/sub/test_two.py", "def test_b():\n    pass\n\ndef test_c():\n    pass\n")
        self.assertNotEqual(before, check_test_count.source_hash(),
                            "a test added inside an existing file did not move the hash")

    def test_a_deleted_test_changes_the_hash(self):
        before = check_test_count.source_hash()
        os.remove(os.path.join(self.tree, "tests/sub/test_two.py"))
        self.assertNotEqual(before, check_test_count.source_hash(),
                            "a deleted test file did not move the hash")

    def test_a_discovery_config_change_moves_the_hash(self):
        before = check_test_count.source_hash()
        self._write("pyproject.toml", "[project]\nname = 'y'\n")
        self.assertNotEqual(before, check_test_count.source_hash(),
                            "pyproject.toml changed and the hash did not: a discovery setting is "
                            "one of the inputs this is supposed to cover")

    def test_the_interpreter_is_part_of_the_key(self):
        # Recorded on one leg of the matrix, read on another: a test defined inside a version check
        # collects on one and not the other, so the number must not be carried across.
        before = check_test_count.source_hash()
        saved = sys.version_info
        try:
            sys.version_info = (saved[0], saved[1] + 1, saved[2], "final", 0)
            self.assertNotEqual(before, check_test_count.source_hash(),
                                "the hash did not change with the interpreter's version")
        finally:
            sys.version_info = saved

    def test_a_regenerated_browser_fixture_does_not_move_the_hash(self):
        # tests/browser/*.html is rewritten by scripts/stamp_assets.py on every landing. It is a
        # fixture the guards load, not a module discovery collects, so it cannot change the count -
        # and hashing it made the record miss on every landing, which is the fault this change exists
        # to remove.
        before = check_test_count.source_hash()
        self._write("tests/browser/console_drive.html", "<html>stamped again</html>\n")
        self.assertEqual(before, check_test_count.source_hash(),
                         "a regenerated fixture under tests/browser moved the hash, so the suite "
                         "would run on every landing")

    def test_a_record_from_a_different_tree_reads_as_absent(self):
        os.makedirs(os.path.join(self.tree, "results"), exist_ok=True)
        with open(check_test_count.COUNTS, "w", encoding="utf-8") as handle:
            json.dump({"counts": {}, "total": 7,
                       "collected": {"count": 7, "source_hash": "not-the-hash"}}, handle)
        self.assertIsNone(check_test_count.recorded_count(),
                          "a record whose hash does not match the tree was trusted as a count")

    def test_a_matching_record_is_the_count_and_is_written_once(self):
        check_test_count.record(11)
        self.assertEqual(check_test_count.recorded_count(), 11)
        with open(check_test_count.COUNTS, encoding="utf-8") as handle:
            first = handle.read()
        check_test_count.record(11)
        with open(check_test_count.COUNTS, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), first,
                             "recording the same count twice rewrote the file, which would make "
                             "every landing dirty for no change")


if __name__ == "__main__":
    unittest.main()
