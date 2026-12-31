"""The sentence an analyst pastes into a report has to say when a source did not answer.

Measured on cloudflare.com, ten runs in a row: the free Cert Spotter API answered 2 times
and was rate limited 8 times, which cost 7 fields, and the band was `no_signal` with the
same wording on all ten. The failures were named on the terminal under SOURCE ERRORS and
counted in the verdict's basis, but the one sentence a reader quotes said "0 corroborating
signals from 5 keyless sources" and stopped there - a partial answer presented as a whole
one.
"""

import unittest

from ioctrace.evidence import Evidence
from ioctrace.indicator import classify
from ioctrace.score import evaluate, statement


def _verdict(errors):
    ind = classify("cloudflare.com")
    ev = Evidence(indicator=ind.raw, kind=ind.kind, host=ind.host)
    ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve?name=cloudflare.com&type=A")
    for source in errors:
        ev.fail(source, "https://example.test/x", "rate limited by the free API (HTTP 429)")
    return evaluate(ev)


class StatementTests(unittest.TestCase):
    def test_a_failed_source_is_named_in_the_sentence(self):
        text = statement(_verdict(["Cert Spotter (SSLMate) CT API"]))
        self.assertIn("Cert Spotter (SSLMate) CT API", text)
        self.assertIn("partial answer", text)

    def test_the_count_matches_the_sources_named(self):
        text = statement(_verdict(["Cert Spotter (SSLMate) CT API", "Direct HTTP request (socket)"]))
        self.assertIn("2 source(s) did not answer", text)
        self.assertIn("Direct HTTP request (socket)", text)

    def test_one_source_is_singular(self):
        self.assertIn("and was left out", statement(_verdict(["A source"])))

    def test_a_run_with_no_failures_carries_no_partial_clause(self):
        text = statement(_verdict([]))
        self.assertNotIn("partial answer", text)
        self.assertNotIn("did not answer", text)

    def test_the_basis_names_them_once_each(self):
        verdict = _verdict(["A source", "A source", "B source"])
        self.assertEqual(verdict["basis"]["failed_sources"], ["A source", "B source"])
        self.assertEqual(verdict["basis"]["sources_failed"], 3)


if __name__ == "__main__":
    unittest.main()
