"""The field-parity guard is run by the suite, because a guard nothing runs is a note.

The three rows docs/TWO-SURFACES.md marked `none yet` - the age in words, the condition phrase, the listed
check - are compared directly by scripts/check_field_parity.py now. This runs the guard rather than
re-testing its comparison: a copy of the comparison in a test would be a second implementation of the thing
being compared, which is the fault the guard exists to catch.

On a box with no node the guard cannot decide - exit 3 - and this skips with the sentence that says so,
naming the job that does run it. A skip here is not a pass: the guard says which instrument was missing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_field_parity.py")


class FieldParityTest(unittest.TestCase):
    def test_the_two_scorers_agree_on_every_field_the_page_shows(self):
        if shutil.which("node") is None:
            self.skipTest("node is not here, so the page's scorer could not be run; the cli legs of the "
                          "cross-platform workflow have it and run this guard there")
        done = subprocess.run([sys.executable, GUARD], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, (done.stdout + done.stderr).strip()[-800:])
        self.assertIn("FIELD PARITY:", done.stdout)


if __name__ == "__main__":
    unittest.main()
