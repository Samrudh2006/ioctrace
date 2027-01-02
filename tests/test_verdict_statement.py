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
    # The whole clause, not a fragment of it: the first version of this sentence shipped
    # "1 source(s) did not answer (...) and were", and a test that asserted "and was left
    # out" alone would have passed a sentence a reader would notice was wrong.
    # The lower-bound clause is appended because a failed source that owns a signal can only have
    # removed it: the sentence names the source once (the clause says "that source"), which is the
    # rule these tests exist to hold.
    LOWER = (" The score is therefore a lower bound: every signal that source owns could only have "
             "raised it.")
    LOWER_MANY = (" The score is therefore a lower bound: every signal those sources own could only "
                  "have raised it.")
    ONE = (" 1 source did not answer (Cert Spotter (SSLMate) CT API) and was left out of the "
           "score. This verdict is drawn from a partial answer." + LOWER)
    TWO = (" 2 sources did not answer (Cert Spotter (SSLMate) CT API, Direct HTTP request "
           "(socket)) and were left out of the score. This verdict is drawn from a partial "
           "answer." + LOWER_MANY)

    def test_one_failed_source_reads_as_one(self):
        text = statement(_verdict(["Cert Spotter (SSLMate) CT API"]))
        self.assertTrue(text.endswith(self.ONE), text)

    def test_two_failed_sources_read_as_two(self):
        text = statement(_verdict(["Direct HTTP request (socket)", "Cert Spotter (SSLMate) CT API"]))
        self.assertTrue(text.endswith(self.TWO), text)

    def test_three_failed_sources_say_what_is_at_stake_rather_than_one_signal(self):
        # A failed source owns every signal whose field it supplies - RDAP alone owns three - so three
        # failed sources are not one signal at stake. The singular clause read "the signal that source
        # owns" over three of them until 2 January. score.js carries the same four strings and
        # scripts/check_statement_parity.py compares them; this is the Python half of that pair.
        text = statement(_verdict(["RDAP (rdap.org bootstrap)", "Cert Spotter (SSLMate) CT API",
                                   "Direct HTTP request (socket)"]))
        self.assertTrue(text.endswith(self.LOWER_MANY), text)
        self.assertNotIn("that source owns", text)

    def test_no_sentence_says_source_s_with_a_number(self):
        for errors in ([], ["A source"], ["A source", "B source"], ["A", "B", "C"]):
            self.assertNotIn("source(s)", statement(_verdict(errors)))

    def test_a_run_with_no_failures_carries_no_partial_clause(self):
        text = statement(_verdict([]))
        self.assertNotIn("partial answer", text)
        self.assertNotIn("did not answer", text)

    def test_the_sentence_carries_the_denominator_not_only_the_answers(self):
        # "from 5 keyless sources" and "from 5 of 6 keyless sources asked" are the same run and
        # not the same statement. One source answered and one failed, so the sentence has to read
        # 1 of 2 - a reader has no other place to learn how much of the tool spoke.
        text = statement(_verdict(["Cert Spotter (SSLMate) CT API"]))
        self.assertIn("from 1 of 2 keyless sources asked", text)
        self.assertEqual(_verdict(["Cert Spotter (SSLMate) CT API"])["basis"]["sources_asked"], 2)

    def test_a_source_that_answered_and_also_failed_is_asked_once(self):
        ind = classify("cloudflare.com")
        ev = Evidence(indicator=ind.raw, kind=ind.kind, host=ind.host)
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve?name=cloudflare.com&type=A")
        ev.fail("Google Public DNS (DoH)", "https://dns.google/resolve?name=cloudflare.com&type=AAAA", "timed out")
        basis = evaluate(ev)["basis"]
        self.assertEqual((basis["sources_answered"], basis["sources_failed"], basis["sources_asked"]), (1, 1, 1))

    def test_a_saved_basis_without_the_denominator_still_reads_truly(self):
        # A verdict saved by an older build has no sources_asked. The sentence must still state a
        # denominator rather than crash or claim every source answered.
        verdict = _verdict(["Cert Spotter (SSLMate) CT API"])
        del verdict["basis"]["sources_asked"]
        self.assertIn("from 1 of 2 keyless sources asked", statement(verdict))

    def _cached(self):
        ind = classify("cloudflare.com")
        ev = Evidence(indicator=ind.raw, kind=ind.kind, host=ind.host)
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve?name=cloudflare.com&type=A")
        ev.fail("Cert Spotter (SSLMate) CT API", "https://api.certspotter.com/v1/issuances?domain=cloudflare.com",
                "rate limited by the free API (HTTP 429)")
        ev.add("ct.from_cache", {"cached_at": "2026-12-31T10:02:13Z", "age_seconds": 4230},
               "Cert Spotter (SSLMate) CT API", "https://api.certspotter.com/v1/issuances?domain=cloudflare.com",
               "2026-12-31T10:02:13Z")
        ev.add("ct.issuance_count", 3, "Cert Spotter (SSLMate) CT API",
               "https://api.certspotter.com/v1/issuances?domain=cloudflare.com", "2026-12-31T10:02:13Z")
        return evaluate(ev)

    def test_a_field_from_a_cached_answer_says_so_in_the_sentence(self):
        # 8 CT fields in the 31 December capture came from a cached answer, marked in the case by
        # ct.from_cache and nowhere a reader looks. A certificate field must not read as something
        # observed for this indicator when it came from one answer fetched 70 minutes earlier.
        text = statement(self._cached())
        # 4230 s is 70.5 minutes: 71 is what score.js prints, and the two scorers have to agree
        # string for string, so Python rounds the same way rather than with banker's rounding.
        # The source is already named in the failure clause, so it is named once.
        self.assertIn("1 field is from a cached answer 71 minutes old.", text)
        self.assertEqual(text.count("Cert Spotter (SSLMate) CT API"), 1, text)

    def test_the_basis_carries_the_cached_answer(self):
        cached = self._cached()["basis"]["cached_answers"]
        self.assertEqual(len(cached), 1)
        self.assertEqual(cached[0]["age_seconds"], 4230)
        self.assertEqual(cached[0]["fields"], 1)

    def test_a_case_with_no_cache_marker_says_nothing_about_caches(self):
        self.assertNotIn("cached answer", statement(_verdict([])))

    def test_the_basis_names_them_once_each(self):
        verdict = _verdict(["A source", "A source", "B source"])
        self.assertEqual(verdict["basis"]["failed_sources"], ["A source", "B source"])
        self.assertEqual(verdict["basis"]["sources_failed"], 3)


if __name__ == "__main__":
    unittest.main()
