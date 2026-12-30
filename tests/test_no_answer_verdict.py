"""A verdict of "no result" is not a score of zero, on any surface.

The page has said so since it grew the no-answer note: it prints an em dash and "no answer". The
terminal and the Markdown report went on opening with "0/100 band: NO SIGNAL" over a sentence that says
the opposite - a clean-looking headline on a hash nobody was asked about. Found on 30 December by
enriching a hash and reading the report it wrote.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import render  # noqa: E402


class FakeEvidence:
    """Just enough of an Evidence for the two renderers: no fields, one note, no errors."""

    fields: dict = {}
    errors: list = []
    not_checked: list = ["paid reputation services: they need a key"]
    indicator = "44d88612fea8a8f36de82e1278abb02f"
    kind = "md5"
    collected_at = "2026-12-30T00:00:00Z"
    source_url = ""
    sources_used = staticmethod(lambda: [])
    rows = staticmethod(lambda: [])


def verdict(no_answer: bool, score: int = 0, band: str = "no_signal") -> dict:
    return {"score": score, "band": band, "no_answer": no_answer,
            "band_meaning": "no keyless source covers file hashes, so nothing was asked",
            "signals": [], "not_checked": [],
            "basis": {"fields": 0 if no_answer else 4, "fields_with_provenance": 0 if no_answer else 4,
                      "sources_answered": 0 if no_answer else 3, "sources_failed": 0,
                      "signals_fired": 0, "kind": "md5" if no_answer else "ipv4"}}


class NoAnswerVerdictTest(unittest.TestCase):
    def test_the_terminal_states_no_result_instead_of_a_score(self):
        text = render.terminal(FakeEvidence(), verdict(True))
        self.assertIn("VERDICT  no result", text)
        self.assertNotIn("0/100", text)

    def test_the_report_states_no_result_instead_of_a_score(self):
        text = render.markdown(FakeEvidence(), verdict(True))
        self.assertIn("**Verdict:** no result", text)
        self.assertNotIn("0/100", text)

    def test_a_real_verdict_still_states_its_score_and_band(self):
        text = render.terminal(FakeEvidence(), verdict(False, score=82, band="critical"))
        self.assertIn("82/100", text)
        self.assertIn("CRITICAL", text)

    def test_the_report_still_states_a_real_score(self):
        text = render.markdown(FakeEvidence(), verdict(False, score=82, band="critical"))
        self.assertIn("82/100", text)
        self.assertIn("critical", text)


if __name__ == "__main__":
    unittest.main()
