"""The two-surface table is run by the suite, because a guard nothing runs is a note.

docs/TWO-SURFACES.md is the table of every question the Python and JavaScript surfaces both answer. The
guard reads it and refuses a row that names a file, a symbol or a guard that is not there. This runs the
guard rather than re-testing its parsing: a copy of the comparison in a test would be a second
implementation of the thing being compared, which is the fault the table exists to catch.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_two_surfaces.py")
RENDER = os.path.join(ROOT, "scripts", "render_two_surfaces.py")


class TwoSurfacesTest(unittest.TestCase):
    def test_the_table_points_at_places_that_exist(self):
        done = subprocess.run([sys.executable, GUARD], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, (done.stdout + done.stderr).strip()[-800:])
        self.assertIn("two surfaces:", done.stdout)

    def test_the_committed_table_is_the_one_the_guards_declare(self):
        """The document is rendered from the guards' own ANSWERS, so it cannot be maintained by hand."""
        done = subprocess.run([sys.executable, RENDER, "--check"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, (done.stdout + done.stderr).strip()[-800:])

    def test_a_table_that_is_not_there_cannot_be_decided(self):
        missing = os.path.join(ROOT, "tests", "no-such-tree")
        done = subprocess.run([sys.executable, GUARD, "--root", missing], capture_output=True, text=True)
        self.assertEqual(done.returncode, 3, "a missing table is a question this cannot answer")


if __name__ == "__main__":
    unittest.main()
