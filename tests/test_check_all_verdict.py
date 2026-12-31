"""The aggregate inherits the codes it aggregates; it must not flatten 3 into 1.

chainfish measured the consequence on 31 Dec: its check_live correctly exited 3 for "the deploy is
behind this checkout", check_all counted that as a failure, and the full local gate was red for about a
minute after every push. A gate that is red for a known, honest reason on every push teaches people to
ignore red, and that is how a real failure gets waved through.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_all  # noqa: E402


class AggregateVerdictTests(unittest.TestCase):
    def test_everything_decided_and_agreed_is_0(self):
        self.assertEqual(check_all.verdict(0, 0), 0)

    def test_an_undecided_check_alone_is_3(self):
        self.assertEqual(check_all.verdict(0, 2), 3)

    def test_a_failure_outranks_an_undecided_check(self):
        self.assertEqual(check_all.verdict(1, 3), 1)

    def test_the_codes_are_never_swapped(self):
        # 2 belongs to argparse and to nothing else, so the aggregate must never produce it here.
        for failures in (0, 1, 5):
            for undecided in (0, 1, 9):
                self.assertIn(check_all.verdict(failures, undecided), (0, 1, 3))
