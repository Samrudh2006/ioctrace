"""A source that refuses three times in a row is skipped for six hours, and the case says why.

What it would catch that nothing else does: the breaker is the one control that decides not to ask a
source at all, and a wrong decision there is silent - a skipped source leaves no field, and a field
that is missing looks exactly like a source that had nothing to say. So the rules are tested against a
clock the test owns: three refusals cool a source down, the cooldown ends, one probe is allowed, and a
timeout is never a refusal.
"""

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import breaker  # noqa: E402

START = datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc)
CT = "Cert Spotter (SSLMate) CT API"


def state():
    return {"sources": {}}


def unreliable(**over):
    """Cert Spotter as the 31 December capture saw it: one answer in ten asks."""
    entry = {"answered": 1, "asked": 9, "refusals": 2}
    entry.update(over)
    return {"sources": {CT: entry}}


class DecideTests(unittest.TestCase):
    def test_a_source_with_no_history_is_asked(self):
        self.assertIsNone(breaker.decide(state(), CT, START))

    def test_a_third_refusal_at_a_low_rate_starts_a_cooldown(self):
        s = unreliable()
        breaker.record(s, CT, refused=True, now=START)
        reason = breaker.decide(s, CT, START + timedelta(seconds=1))
        self.assertIsNotNone(reason)
        self.assertIn("refused 3 times in a row", reason)
        self.assertIn("skipped until 2026-12-31T18:00:00Z", reason)
        self.assertIn("answered 1 of 10 asks", reason)

    def test_two_refusals_are_not_enough(self):
        s = unreliable(refusals=1)
        breaker.record(s, CT, refused=True, now=START)
        self.assertIsNone(breaker.decide(s, CT, START))

    def test_a_source_that_answers_two_times_in_three_is_never_cooled(self):
        # RDAP answered 6 of 9 in the 31 December run and a refusal-count rule silenced it for six
        # hours, removing its evidence from 66 of 75 indicators. The rate rule is the fix.
        s = {"sources": {"rdap": {"answered": 6, "asked": 9, "refusals": 2}}}
        breaker.record(s, "rdap", refused=True, now=START)
        self.assertIsNone(breaker.decide(s, "rdap", START), "two in three is a source that works")

    def test_a_source_is_not_judged_on_too_few_asks(self):
        s = {"sources": {CT: {"answered": 0, "asked": 2, "refusals": 2}}}
        breaker.record(s, CT, refused=True, now=START)
        self.assertIsNone(breaker.decide(s, CT, START), "three asks is not a rate")

    def test_an_answer_resets_the_run(self):
        s = unreliable()
        breaker.record(s, CT, refused=False, now=START)
        self.assertEqual(s["sources"][CT]["refusals"], 0)
        self.assertEqual(s["sources"][CT]["answered"], 2)
        self.assertIsNone(breaker.decide(s, CT, START))

    def test_the_cooldown_ends_and_one_probe_is_allowed(self):
        s = unreliable()
        breaker.record(s, CT, refused=True, now=START)
        later = START + breaker.COOLDOWN + timedelta(seconds=1)
        self.assertIsNone(breaker.decide(s, CT, later), "the cooldown has expired, so probe once")
        breaker.record(s, CT, refused=True, now=later)
        self.assertIsNotNone(breaker.decide(s, CT, later + timedelta(minutes=1)),
                             "a refused probe has to cool the source down again")

    def test_the_skip_field_carries_the_rate(self):
        s = unreliable()
        breaker.record(s, CT, refused=True, now=START)
        field = breaker.skipped_field(s["sources"][CT])
        self.assertEqual((field["answered"], field["asked"], field["refusals_in_a_row"]), (1, 10, 3))
        self.assertTrue(field["skipped_until"].endswith("Z"))


class SwitchTests(unittest.TestCase):
    def test_the_breaker_is_off_until_the_coverage_accounting_catches_up(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("IOCTRACE_BREAKER", None)
            self.assertFalse(breaker.enabled(), "off by default: a skipped source is not yet counted")
        with mock.patch.dict(os.environ, {"IOCTRACE_BREAKER": "on"}):
            self.assertTrue(breaker.enabled())


class RefusalTests(unittest.TestCase):
    def test_a_rate_limit_is_a_refusal(self):
        self.assertTrue(breaker.is_refusal([{"error": "rate limited by the free API (HTTP 429)"}]))
        self.assertTrue(breaker.is_refusal([{"error": "service unavailable (HTTP 503)"}]))

    def test_a_timeout_is_not_a_refusal(self):
        # A slow source is a fault to be seen, not a reason to stop asking: skipping it would hide
        # the timeout that the case exists to record.
        self.assertFalse(breaker.is_refusal([{"error": "timed out after 20s"}]))
        self.assertFalse(breaker.is_refusal([]))

    def test_a_state_file_that_cannot_be_read_is_an_empty_one(self):
        self.assertEqual(breaker.load("/nonexistent/breaker.json"), {"sources": {}})


if __name__ == "__main__":
    unittest.main()
