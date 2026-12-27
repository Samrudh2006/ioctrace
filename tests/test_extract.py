"""The extractor that reads a visitor's file is JavaScript, so its cases run in
node. This runs them under the same unittest command CI uses, and skips rather
than fails on a machine with no node: the tool itself needs no node, only this
check does.
"""

import os
import shutil
import subprocess
import sys
import unittest


class ExtractorTests(unittest.TestCase):
    def test_the_extractor_reads_indicators_and_refuses_noise(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here, so the JavaScript extractor cannot be run")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "extract_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
