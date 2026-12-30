"""The control-count ratchet decides one question, and both directions are proved here.

The drop direction cannot be proved by editing a page: a mutation that does not move the measured
count is either a mutation that never reached the page or a count that is not counting the controls,
and the browser is not the place to tell those two apart. So the decision is a pure function, and
these hold both directions: a page that still holds what is recorded passes, a page that lost one
control fails with both numbers and the difference named.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_controls_hittable as guard  # noqa: E402


class ControlsRatchetTest(unittest.TestCase):
    def test_a_page_holding_what_is_recorded_is_not_a_problem(self):
        self.assertIsNone(guard.drop_problem("console.html", 390, 25, 25))

    def test_a_page_holding_more_than_is_recorded_is_not_a_problem(self):
        self.assertIsNone(guard.drop_problem("console.html", 390, 26, 25))

    def test_a_drop_names_the_page_the_width_both_numbers_and_the_difference(self):
        message = guard.drop_problem("console.html", 1440, 24, 25)
        self.assertIsNotNone(message)
        self.assertIn("console.html", message)
        self.assertIn("1440px", message)
        self.assertIn("24 control(s) could be examined", message)
        self.assertIn("25 is recorded", message)
        self.assertIn("lost 1 control(s)", message)

    def test_a_drop_of_one_and_a_drop_of_eleven_read_differently(self):
        self.assertIn("lost 1 control(s)", guard.drop_problem("index.html", 390, 18, 19))
        self.assertIn("lost 11 control(s)", guard.drop_problem("console.html", 390, 14, 25))

    def test_the_remedy_names_the_place_the_number_lives(self):
        self.assertIn("raise the recorded number in PAGES",
                      guard.drop_problem("console.html", 390, 20, 25))

    def test_the_ratchet_is_the_one_decision_decide_uses(self):
        """A second copy of the comparison inside decide() could disagree with this one."""
        with open(os.path.join(ROOT, "scripts", "check_controls_hittable.py"),
                  encoding="utf-8") as fh:
            source = fh.read()
        body = source.split("def decide() -> int:")[1]
        self.assertIn("drop_problem(", body, "decide() no longer asks drop_problem")
        self.assertNotIn('data["checked"] < floor', body,
                         "decide() compares the count itself again, so the two can disagree")

    def test_every_recorded_count_is_a_positive_number(self):
        for page_name, _replay, floors in guard.PAGES:
            for label in ("phone", "desktop"):
                self.assertIsInstance(floors[label], int)
                self.assertGreater(floors[label], 0, page_name)


if __name__ == "__main__":
    unittest.main()
