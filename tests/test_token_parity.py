"""The token-parity guard runs, and the suite is where a lane meets it first.

scripts/check_token_parity.py compares what the page and the command line make of the same token. It is a
guard like any other, so the census in tests/test_guard_census.py requires the suite to run it rather than
leave it to CI's exhaustive job - and on 2 January it did not, which the four cli legs and exhaustive all
said at once, in one line: "these guards are run by neither the suite nor a named route:
check_token_parity.py".

The test runs the guard itself rather than re-testing its subject: a copy of the comparison here would be a
second implementation of the thing being compared, which is the fault the guard exists to catch.
"""

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_token_parity.py")


class TokenParityGuardTests(unittest.TestCase):
    def test_the_guard_passes_on_this_tree(self):
        if not shutil.which("node"):
            # A guard whose instrument is missing is cannot-decide, not a pass: the fleet rule. The
            # skip says which instrument and where the guard does run, so a reader is not left with a
            # green that measured nothing.
            self.skipTest("node is not on PATH here, so the page's reader could not run; the exhaustive "
                          "CI job runs check_token_parity.py with node available")
        done = subprocess.run([sys.executable, GUARD], cwd=ROOT, capture_output=True, text=True,
                              timeout=180)
        self.assertEqual(done.returncode, 0, (done.stdout or "") + (done.stderr or ""))
        self.assertIn("TOKEN PARITY:", done.stdout)


if __name__ == "__main__":
    unittest.main()
