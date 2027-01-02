"""A verdict that does not replay is not a verdict.

On 2 January `2001:db8::1` scored 4/100 "low" with `rdap_missing` on one run and 0/100 "no_signal"
on the next three, and nothing in the case said which of the two a reader was looking at. The cause
was the rdap.org bootstrap's 404 being read as "the registry has no record": rdap.org forwards a query
to the registry that answers for the object, so a 404 that never left the bootstrap means it could not
name a registry - an answer about our run, not about the indicator.

The rule these tests hold: "the registry says there is no record" and "we could not ask a registry" are
never the same absence. Only the first is evidence about the indicator and may fire a signal; the
second is recorded as a named non-answer, contributes no signal, and the verdict it produces says it
was drawn from a partial answer.

The five-run test is the property the tool advertises - the same input, the same verdict, with the
forced failure visible in the words rather than in the score.
"""

import unittest
import unittest.mock

from ioctrace.evidence import Evidence
from ioctrace.indicator import classify
from ioctrace.score import evaluate, statement
from ioctrace.sources import base, rdap


def _response(status, url, final_url=None, body=b"{}"):
    return base.Response(url=url, final_url=final_url or url, status=status, headers={},
                         body=body, fetched_at="2027-01-02T00:00:00Z")


def _collect(indicator, fake_get):
    ind = classify(indicator)
    ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
    with unittest.mock.patch.object(rdap, "get", fake_get):
        rdap.collect(ev, ind)
    return ev


BOOTSTRAP_404 = "https://rdap.org/ip/2001:db8::1"
REGISTRY_404 = "https://rdap.arin.net/registry/ip/1.2.3.4"


class BootstrapTests(unittest.TestCase):
    def test_a_bootstrap_404_is_not_a_record_of_no_registration(self):
        ev = _collect("2001:db8::1",
                      lambda *a, **k: _response(404, BOOTSTRAP_404, BOOTSTRAP_404))
        keys = [field.key for field in ev.fields]
        self.assertNotIn("rdap.found", keys,
                         "the bootstrap's 404 was recorded as a registry answer")
        self.assertTrue(ev.errors, "the non-answer was not recorded at all")
        self.assertIn("without naming a registry", str(ev.errors[0].get("error")))
        verdict = evaluate(ev)
        self.assertEqual(verdict["score"], 0, verdict)
        self.assertNotIn("rdap_missing", [signal["id"] for signal in verdict["signals"]])

    def test_a_registry_404_is_an_answer_and_may_fire_the_signal(self):
        ev = _collect("1.2.3.4",
                      lambda *a, **k: _response(404, REGISTRY_404, REGISTRY_404))
        self.assertIs(ev.get("rdap.found"), False)
        verdict = evaluate(ev)
        self.assertIn("rdap_missing", [signal["id"] for signal in verdict["signals"]])

    def test_a_registry_error_object_that_never_left_the_bootstrap_is_a_non_answer(self):
        body = b'{"errorCode": 404, "title": "Not Found"}'
        ev = _collect("2001:db8::1",
                      lambda *a, **k: _response(200, BOOTSTRAP_404, BOOTSTRAP_404, body))
        self.assertNotIn("rdap.found", [field.key for field in ev.fields])
        self.assertTrue(ev.errors, "the non-answer was not recorded at all")


class ReplayTests(unittest.TestCase):
    """The same input five times, one run forced to fail at the bootstrap."""

    def _verdict(self, indicator, fake_get):
        ev = _collect(indicator, fake_get)
        # A second source answers, so the run is not "no source answered": the subject here is the
        # RDAP signal and the words around it, not an empty case.
        ev.add("dns.ptr", ["one.one.one.one."], "Google Public DNS (DoH)",
               "https://dns.google/resolve?name=1.1.1.1.in-addr.arpa&type=PTR")
        return ev, evaluate(ev)

    def test_five_runs_agree_and_the_forced_failure_says_so(self):
        answers = []
        for _ in range(5):
            answers.append(self._verdict(
                "2001:db8::1", lambda *a, **k: _response(404, BOOTSTRAP_404, BOOTSTRAP_404)))
        for _ in range(5):
            answers.append(self._verdict(
                "2001:db8::1",
                unittest.mock.Mock(side_effect=OSError("connection reset by peer"))))
        scores = {verdict["score"] for _ev, verdict in answers}
        bands = {verdict["band"] for _ev, verdict in answers}
        signals = {tuple(signal["id"] for signal in verdict["signals"]) for _ev, verdict in answers}
        self.assertEqual(len(scores), 1, "the same input scored differently across runs: %r" % scores)
        self.assertEqual(len(bands), 1, "the same input landed in different bands: %r" % bands)
        self.assertEqual(len(signals), 1, "the same input fired different signals: %r" % signals)
        failed = [statement(verdict) for _ev, verdict in answers
                  if verdict["basis"]["sources_failed"]]
        self.assertTrue(failed, "the forced failures were not recorded")
        for sentence in failed:
            self.assertIn("partial answer", sentence)
            self.assertIn("RDAP", sentence)


if __name__ == "__main__":
    unittest.main()


class LowerBoundTests(unittest.TestCase):
    """A failed source that owns a signal makes the score a lower bound, and says so.

    The parent's rule, 2 January: a band called "cannot decide" would fire on most runs - certificate
    transparency refuses often - so the band stays and the case states the direction the answer could
    move and why. A source that owns no signal gets no label, because a qualifier on every run is a
    qualifier nobody reads.
    """

    def _domain(self, fail_source=None):
        ev = Evidence(indicator="young.example", kind="domain", host="young.example")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)",
               "https://dns.google/resolve?name=young.example&type=A")
        if fail_source:
            ev.fail(fail_source, "https://rdap.org/domain/young.example", "connection reset by peer")
        return ev

    def test_a_failed_rdap_on_a_domain_makes_the_score_a_lower_bound(self):
        answered = evaluate(self._domain())
        failed = evaluate(self._domain("RDAP (rdap.org bootstrap)"))
        self.assertFalse(answered["lower_bound"])
        self.assertTrue(failed["lower_bound"], failed)
        self.assertEqual(failed["lower_bound_because"], ["RDAP (rdap.org bootstrap)"])
        self.assertLessEqual(failed["score"], answered["score"],
                             "a failed source must never raise the score")
        sentence = statement(failed)
        self.assertIn("lower bound", sentence)
        self.assertIn("RDAP", sentence)

    def test_a_failed_source_that_owns_no_signal_gets_no_label(self):
        verdict = evaluate(self._domain("ipwho.is"))
        self.assertFalse(verdict["lower_bound"], verdict)
        self.assertNotIn("lower bound", statement(verdict))

    def test_the_label_names_every_source_that_could_have_moved_it(self):
        ev = self._domain()
        ev.fail("RDAP (rdap.org bootstrap)", "https://rdap.org/domain/young.example", "connection reset")
        ev.fail("Cert Spotter (SSLMate) CT API", "https://api.certspotter.com/v1/issuances", "refused")
        verdict = evaluate(ev)
        self.assertTrue(verdict["lower_bound"])
        self.assertIn("RDAP (rdap.org bootstrap)", verdict["lower_bound_because"])
        self.assertIn("Cert Spotter (SSLMate) CT API", verdict["lower_bound_because"])
