"""A shallow clone that cannot see the sidecar's commit has not found a fault.

On 31 Dec this guard exited 1 with "the sidecar names commit e01a6cd, which this clone does not carry,
and this clone is shallow ... this run cannot tell which" - an honest sentence and the wrong code. The
fleet's table: 0 verified, 1 the thing is wrong, 2 a usage error, 3 could not decide.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_screenshots  # noqa: E402


class ScreenshotVerdictTests(unittest.TestCase):
    def test_no_problems_is_0(self):
        self.assertEqual(check_screenshots.verdict([]), 0)

    def test_a_cannot_decide_alone_is_3(self):
        self.assertEqual(check_screenshots.verdict(["CANNOT DECIDE: the clone is shallow"]), 3)

    def test_a_real_fault_outranks_a_cannot_decide(self):
        self.assertEqual(check_screenshots.verdict(["CANNOT DECIDE: shallow", "the sidecar names no commit"]), 1)

    def test_a_fault_alone_is_1(self):
        self.assertEqual(check_screenshots.verdict(["the sidecar names no commit"]), 1)


if __name__ == "__main__":
    unittest.main()
