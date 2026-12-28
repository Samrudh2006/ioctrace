"""The page and the command line collect the same fields from the same answers.

Two copies of the same logic drift, and this repository watched it happen twice in
one night: the DNS negative answer, and four wrong-shape readings. Each time the
fix had to be made twice, and only because someone remembered the other copy.
`bench/parity_collectors.py` runs both over one scenario of canned answers and
compares what they recorded; this is that comparison in the suite.
"""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CollectorParityTests(unittest.TestCase):
    def test_the_page_and_the_command_line_record_the_same_fields(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed here, so the page's collectors cannot be run")
        result = subprocess.run(["python3", os.path.join("bench", "parity_collectors.py")],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("parity:", result.stdout)


if __name__ == "__main__":
    unittest.main()
