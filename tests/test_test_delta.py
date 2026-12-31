"""A test that disappears is red unless a note says why, and a file is never overwritten.

Both halves come from one fault on 31 December: `cat > tests/test_redirect_policy.py` wrote
over a file that already existed, thirteen tests of the fetch boundary went with it, and
every guard passed because the tree was self-consistent. The count was the only witness.

These plant the fault in a temporary tree: a recorded count with fewer tests now, with and
without the note that explains it, and the writer refusing a path that is already there.
"""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_test_delta  # noqa: E402
import new_test  # noqa: E402


def tree(tmp, files):
    for name, body in files.items():
        path = os.path.join(tmp, "tests", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
    os.makedirs(os.path.join(tmp, "results"), exist_ok=True)
    return tmp


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def run_guard(tmp, recorded, notes):
    counts = os.path.join(tmp, "results", "test_counts.json")
    removals = os.path.join(tmp, "results", "test_removals.json")
    write_json(counts, recorded)
    write_json(removals, notes)
    with unittest.mock.patch.object(check_test_delta, "ROOT", tmp), \
            unittest.mock.patch.object(check_test_delta, "COUNTS", counts), \
            unittest.mock.patch.object(check_test_delta, "REMOVALS", removals), \
            unittest.mock.patch.object(sys, "argv", ["check_test_delta.py"]):
        return check_test_delta.main([])


TWO = "class T(unittest.TestCase):\n    def test_a(self):\n        pass\n    def test_b(self):\n        pass\n"
ONE = "class T(unittest.TestCase):\n    def test_a(self):\n        pass\n"


class RemovalTests(unittest.TestCase):
    def test_a_test_that_disappears_without_a_note_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": ONE})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 2}, "total": 2}, {"removals": []})
        self.assertEqual(rc, 1)

    def test_the_same_removal_with_a_reason_is_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": ONE})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 2}, "total": 2},
                           {"removals": [{"file": "tests/test_x.py", "removed": 1, "why": "merged into test_a"}]})
        self.assertEqual(rc, 0)

    def test_a_note_that_explains_too_few_is_still_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": ONE})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 3}, "total": 3},
                           {"removals": [{"file": "tests/test_x.py", "removed": 1, "why": "one of two"}]})
        self.assertEqual(rc, 1)

    def test_a_note_for_a_removal_that_did_not_happen_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": TWO})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 2}, "total": 2},
                           {"removals": [{"file": "tests/test_x.py", "removed": 1, "why": "stale"}]})
        self.assertEqual(rc, 1)

    def test_added_tests_are_not_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": TWO})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 1}, "total": 1}, {"removals": []})
        self.assertEqual(rc, 0)

    def test_a_recorded_file_that_is_gone_entirely_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_y.py": ONE})
            rc = run_guard(tmp, {"counts": {"tests/test_x.py": 4}, "total": 4}, {"removals": []})
        self.assertEqual(rc, 1)

    def test_no_recorded_counts_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_x.py": ONE})
            rc = run_guard(tmp, {}, {"removals": []})
        self.assertEqual(rc, 1)


class WriterTests(unittest.TestCase):
    def test_a_file_that_exists_is_refused_and_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree(tmp, {"test_keep.py": ONE})
            with unittest.mock.patch.object(new_test, "ROOT", tmp), \
                    unittest.mock.patch.object(sys, "argv", ["new_test.py"]):
                rc = new_test.main(["tests/test_keep.py", "--about", "probe"])
            with open(os.path.join(tmp, "tests", "test_keep.py"), encoding="utf-8") as handle:
                self.assertIn("def test_a", handle.read())
        self.assertEqual(rc, 1)

    def test_a_new_path_is_written_with_a_failing_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with unittest.mock.patch.object(new_test, "ROOT", tmp), \
                    unittest.mock.patch.object(sys, "argv", ["new_test.py"]):
                rc = new_test.main(["tests/test_fresh.py", "--about", "a new file"])
            with open(os.path.join(tmp, "tests", "test_fresh.py"), encoding="utf-8") as handle:
                body = handle.read()
        self.assertEqual(rc, 0)
        self.assertIn("def test_something", body)
        self.assertIn("a new file", body)


if __name__ == "__main__":
    unittest.main()
