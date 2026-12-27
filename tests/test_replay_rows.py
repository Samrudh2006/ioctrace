"""Replay comparison is JavaScript, so its cases run in node under the same unittest
command CI uses. Skips rather than fails on a machine with no node: the tool needs
no node, only this check does.
"""

import os
import shutil
import subprocess
import unittest


class ReplayRowTests(unittest.TestCase):
    def test_a_row_with_no_evidence_is_named_rather_than_dropped(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here, so the JavaScript replay cannot be run")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "replay_rows_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
