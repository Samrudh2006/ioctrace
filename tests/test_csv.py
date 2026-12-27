"""The CSV export is JavaScript, so its cases run in node under the same unittest
command CI uses. Skips rather than fails on a machine with no node: the tool needs
no node, only this check does.
"""

import os
import shutil
import subprocess
import unittest


class CsvTests(unittest.TestCase):
    def test_a_formula_shaped_cell_is_neutralised_and_counted(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here, so the JavaScript export cannot be run")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "csv_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
