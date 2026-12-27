"""Remembering a list is JavaScript, so its cases run in node under the same
unittest command CI uses. Skips rather than fails on a machine with no node.
"""

import os
import shutil
import subprocess
import unittest


class RememberTests(unittest.TestCase):
    def test_a_list_is_stored_capped_restored_and_deleted_truthfully(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here, so the storage code cannot be run")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "remember_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
