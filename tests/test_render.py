"""The terminal is a view of the case file, and says when it shortened a value.

`bounds.json` records the cut as a display bound: the value is shortened with a visible
ellipsis and the case file keeps the whole one. The ellipsis alone leaves a reader who did
not pass `--save` with nowhere to look, so the output names the count and the way to the
full value.
"""

import sys
import unittest
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import render  # noqa: E402
from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.score import evaluate  # noqa: E402


def evidence_with(value, error=None):
    ev = Evidence(indicator="example.com", kind="domain", host="example.com")
    ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve")
    ev.add("dns.txt", value, "Google Public DNS (DoH)", "https://dns.google/resolve")
    if error:
        ev.fail("Cert Spotter (SSLMate) CT API", "https://api.certspotter.com/v1/issuances", Exception(error))
    return ev, evaluate(ev)


class RenderCutNoticeTests(unittest.TestCase):
    def test_a_short_value_is_not_announced(self):
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.terminal(ev, verdict)
        self.assertNotIn("shortened", output)

    def test_a_cut_value_says_how_many_and_where_the_whole_one_is(self):
        ev, verdict = evidence_with("x" * 200)
        output = render.terminal(ev, verdict)
        self.assertIn("1 of 2 value(s) are shortened to 72 characters", output)
        self.assertIn("--save PATH", output)
        self.assertIn("\u2026", output)

    def test_a_cut_error_is_announced_too(self):
        ev, verdict = evidence_with("v=spf1 -all", error="y" * 200)
        output = render.terminal(ev, verdict)
        self.assertIn("1 of 1 error message(s) are shortened to 60 characters", output)
        self.assertIn("the case file keeps the whole message", output)

    def test_markdown_names_the_values_it_shortened(self):
        """The other renderer cuts at 120, and has to say so the same way."""
        ev, verdict = evidence_with("x" * 300)
        output = render.markdown(ev, verdict)
        self.assertIn("1 of 2 value(s) above are shortened to 120 characters", output)
        self.assertIn("--save PATH", output)

    def test_markdown_leaves_a_short_value_alone(self):
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.markdown(ev, verdict)
        self.assertNotIn("are shortened to", output)

    def test_an_input_note_sits_under_the_indicator(self):
        """The command line names a normalisation the way the page does: under the
        indicator, before the verdict, so the reader sees it before the score."""
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.terminal(ev, verdict, notes=["the input was www.example.com; queried as example.com"])
        lines = output.splitlines()
        self.assertEqual("indicator  example.com  (domain)", lines[0])
        self.assertIn("the input was www.example.com; queried as example.com", lines[1])
        self.assertLess(output.index("the input was"), output.index("VERDICT"))

    def test_no_note_leaves_the_header_as_it_was(self):
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.terminal(ev, verdict)
        self.assertEqual("collected", output.splitlines()[1].split()[0])

    def test_no_answer_does_not_read_as_a_clean_result(self):
        """No field means no check ran; "none of the checks matched" says the opposite."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.fail("Google Public DNS (DoH)", "https://dns.google/resolve", Exception("HTTP 503"))
        verdict = evaluate(ev)
        output = render.terminal(ev, verdict)
        self.assertIn("no source answered, so no check ran against real data", output)
        self.assertNotIn("none of the checks matched", output)

    def test_markdown_no_answer_does_not_read_as_a_clean_result(self):
        """The markdown report had the same wrong sentence the terminal had, and an empty
        evidence table with nothing to explain it."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.fail("Google Public DNS (DoH)", "https://dns.google/resolve", Exception("HTTP 503"))
        verdict = evaluate(ev)
        output = render.markdown(ev, verdict)
        self.assertIn("No source answered, so no check ran against real data", output)
        self.assertIn("no fields to list", output)
        self.assertNotIn("No check matched in the sources that answered", output)

    def test_markdown_with_evidence_keeps_the_ordinary_sentence(self):
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.markdown(ev, verdict)
        self.assertIn("No check matched in the sources that answered", output)
        self.assertNotIn("no fields to list", output)

    def test_a_run_with_evidence_keeps_the_ordinary_sentence(self):
        ev, verdict = evidence_with("v=spf1 -all")
        output = render.terminal(ev, verdict)
        self.assertIn("none of the checks matched in the sources that answered", output)

    def test_the_whole_value_is_in_the_case_file(self):
        """The notice is only honest if the case file really keeps the value."""
        ev, verdict = evidence_with("x" * 200)
        payload = ev.to_dict()
        stored = [f for f in payload["fields"] if f["key"] == "dns.txt"][0]["value"]
        self.assertEqual(200, len(stored))


if __name__ == "__main__":
    unittest.main()
