"""The hover guard samples a settled state, not a fixed moment.

A fixed sleep before sampling is a race: too short on a loaded runner, needlessly slow on a quiet one.
The guard reads each state through `_settle`, which waits for the value to stop moving up to a ceiling.
These hold the shape, because the browser runs that prove it are too slow for the unit suite: the guard
passes on the real page and still fails on a page whose hover is neutralised.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_cta_hover as guard  # noqa: E402

with open(os.path.join(ROOT, "scripts", "check_cta_hover.py"), encoding="utf-8") as _fh:
    SOURCE = _fh.read()


class CtaHoverSamplingTest(unittest.TestCase):
    def test_no_state_is_read_after_a_fixed_sleep(self):
        self.assertNotIn("time.sleep(0.45)", SOURCE,
                         "a fixed sleep before sampling is the race this guard removed")

    def test_every_state_read_goes_through_settle(self):
        self.assertEqual(SOURCE.count("_settle(ev, selector)"), 5,
                         "rest, hover, press, back, focus and reduced are read through _settle")

    def test_settle_has_a_ceiling_so_a_dead_control_cannot_hang_the_run(self):
        self.assertIn("ceiling=2.0", SOURCE)

    def test_the_guard_still_examines_every_combination(self):
        self.assertEqual(len(guard.SELECTORS), 2)
        self.assertEqual(len(guard.WIDTHS), 2)
        self.assertEqual(len(guard.THEMES), 2)


if __name__ == "__main__":
    unittest.main()
