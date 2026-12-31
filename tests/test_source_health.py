"""The source-health sentence names its denominator, and says why the two counts differ.

The record holds 115 error events and 100 failed source requests for the same capture. A reader who meets
one without the other - or both without the explanation - is right to dismiss both, and a hub page that
prints "115" alone reads as a rate. So the sentence carries the events, the indicators, the requests they
were made out of, and the reason the two counts are not the same number.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bench"))

import source_health  # noqa: E402

SUMMARY = {
    "source_availability": {"indicators_total": 75, "indicators_with_an_error": 70,
                            "source_errors": 115},
    "source_reliability": {"sources": [
        {"source": "a", "asked": 75, "answered": 6, "failed": 69},
        {"source": "b", "asked": 75, "answered": 73, "failed": 2},
        {"source": "c", "asked": 52, "answered": 37, "failed": 15}]},
}


class SourceHealthTest(unittest.TestCase):
    def test_the_sentence_names_the_events_the_indicators_and_the_requests(self):
        text = source_health.sentence(SUMMARY)
        self.assertIn("115 collector error events across 75 indicators", text)
        self.assertIn("70 hit at least one", text)
        self.assertIn("86 of 202 source requests failed (42.6%)", text)

    def test_the_difference_is_explained_rather_than_left_to_the_reader(self):
        note = source_health.difference_note(SUMMARY)
        self.assertIn("115 events against 86 failed requests", note)
        self.assertIn("retry attempt", note)
        self.assertIn("one failure per source per indicator", note)

    def test_no_difference_means_no_note(self):
        same = {"source_availability": {"source_errors": 3, "indicators_total": 2,
                                        "indicators_with_an_error": 1},
                "source_reliability": {"sources": [{"asked": 10, "failed": 3}]}}
        self.assertEqual(source_health.difference_note(same), "")

    def test_the_real_capture_states_its_own_numbers(self):
        # The figures are read out of the capture and required to appear in the sentence, rather
        # than pinned: this test named 115 events and 100 of 479 requests, which was true of the
        # 29 December capture and stopped being true at the next one.
        import json
        with open(os.path.join(ROOT, "bench", "results", "summary.json"), encoding="utf-8") as fh:
            real = json.load(fh)
        text = source_health.sentence(real)
        availability = real["source_availability"]
        self.assertIn("%d collector error events across %d indicators"
                      % (availability["source_errors"], availability["indicators_total"]), text)
        asked = sum(s.get("asked", 0) for s in real["source_reliability"]["sources"])
        failed = sum(s.get("failed", 0) for s in real["source_reliability"]["sources"])
        self.assertIn("%d of %d source requests failed" % (failed, asked), text)


if __name__ == "__main__":
    unittest.main()
