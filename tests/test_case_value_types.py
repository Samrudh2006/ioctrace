"""The corpus type sweep fails when a case holds Python source, and passes on data.

scripts/check_case_value_types.py is the sweep that turned a planned 295-file migration into a
print-statement fix. A sweep that cannot fail is the thing it was written to prevent, so it is run
here against a tree built for the purpose: one case holding a dict as source text must fail it, and
the same tree with the value as a real object must pass.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
GUARD = os.path.join(ROOT, "scripts", "check_case_value_types.py")


def tree(value) -> str:
    root = mkcase(prefix="case-types-")
    os.makedirs(os.path.join(root, "cases"))
    payload = {"schema": "ioctrace.case/1",
               "evidence": {"schema": "ioctrace.evidence/1", "fields": [
                   {"key": "lists.openphish", "value": value, "source": "s",
                    "source_url": "https://example.com/", "fetched_at": "2026-12-30T00:00:00Z"}]}}
    with open(os.path.join(root, "cases", "one.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return root


class CaseValueTypesTest(unittest.TestCase):
    def run_guard(self, root):
        return subprocess.run([sys.executable, GUARD, "--root", root],
                              capture_output=True, text=True)

    def test_a_value_held_as_python_source_fails(self):
        done = self.run_guard(tree("{'listed': True, 'matched': 'x'}"))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Python source text", done.stderr,
                      "the sweep passed a case whose value is Python source, so it would not have "
                      "caught the fault it exists for")

    def test_a_value_held_as_data_passes(self):
        done = self.run_guard(tree({"listed": True, "matched": "x"}))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("every value is data", done.stdout)

    def test_a_tree_with_no_case_file_fails_rather_than_passing_on_nothing(self):
        empty = mkcase(prefix="case-types-empty-")
        done = self.run_guard(empty)
        # 3, not 1: nothing was examined, so the guard could not decide. The fleet's table is
        # 0 verified, 1 the thing is wrong, 2 a usage error, 3 could not decide, and a caller
        # retries on 3 only - an empty tree is not a fault in the case files.
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("a pass would mean nothing", done.stderr)


if __name__ == "__main__":
    unittest.main()
