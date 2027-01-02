import os
import unittest

from ioctrace.evidence import Evidence
from ioctrace.score import BANDS, evaluate


def evidence_with(**fields):
    ev = Evidence(indicator="example.com", kind="domain", host="example.com")
    for key, value in fields.items():
        ev.add(key.replace("__", "."), value, "test source", "https://example.com/source")
    return ev


class ScoreTests(unittest.TestCase):
    def test_empty_evidence_is_no_signal(self):
        verdict = evaluate(evidence_with())
        self.assertEqual(verdict["score"], 0)
        self.assertEqual(verdict["band"], "no_signal")
        self.assertEqual(verdict["signals"], [])

    def test_single_list_hit_is_suspicious(self):
        verdict = evaluate(evidence_with(lists__openphish={"listed": True, "matched": "x", "entries": 10}))
        self.assertEqual(verdict["score"], 35)
        self.assertEqual(verdict["band"], "suspicious")

    def test_dead_domain_is_low_not_suspicious(self):
        verdict = evaluate(evidence_with(dns__status="RCODE3", rdap__found=False))
        self.assertEqual(verdict["score"], 10)
        self.assertEqual(verdict["band"], "low")

    def test_score_caps_at_100(self):
        verdict = evaluate(evidence_with(
            lists__spamhaus_drop={"listed": True, "matched": "x", "entries": 1},
            lists__feodo_c2={"listed": True, "matched": "x", "entries": 1},
            lists__openphish={"listed": True, "matched": "x", "entries": 1},
            lists__phishing_army={"listed": True, "matched": "x", "entries": 1},
            lists__tor_exit={"listed": True, "matched": "x", "entries": 1},
            tls__verified=False,
        ))
        self.assertEqual(verdict["score"], 100)
        self.assertEqual(verdict["band"], "critical")

    def test_signals_are_ordered_and_stable(self):
        fields = dict(
            lists__openphish={"listed": True, "matched": "x", "entries": 1},
            tls__verified=False,
            rdap__age_days=3,
        )
        first = evaluate(evidence_with(**fields))
        second = evaluate(evidence_with(**fields))
        self.assertEqual(first, second)
        weights = [hit["weight"] for hit in first["signals"]]
        self.assertEqual(weights, sorted(weights, reverse=True))

    def test_bands_are_contiguous(self):
        self.assertEqual([b for _, b in BANDS], ["critical", "high", "suspicious", "low", "no_signal"])


if __name__ == "__main__":
    unittest.main()


class DnsStatusSignalTests(unittest.TestCase):
    """The dead-domain signal fires on the name a run records now, and on the old one.

    f0d32b2 renamed the recorded status from RCODE3 to NXDOMAIN. Left alone, the
    signal would have stopped firing on every new run while continuing to fire on
    old case files - a signal that silently went dead.
    """

    def test_nxdomain_fires(self):
        verdict = evaluate(evidence_with(dns__status="NXDOMAIN"))
        self.assertEqual([s["id"] for s in verdict["signals"]], ["dns_nxdomain"])
        self.assertEqual(verdict["score"], 6)

    def test_the_old_spelling_still_fires_for_saved_files(self):
        verdict = evaluate(evidence_with(dns__status="RCODE3"))
        self.assertEqual([s["id"] for s in verdict["signals"]], ["dns_nxdomain"])

    def test_noerror_does_not_fire(self):
        verdict = evaluate(evidence_with(dns__status="NOERROR"))
        self.assertEqual(verdict["signals"], [])

    def test_servfail_does_not_fire(self):
        # A resolver failure is a failed source now, and must not be read as a dead name.
        verdict = evaluate(evidence_with(dns__status="SERVFAIL"))
        self.assertEqual(verdict["signals"], [])

    def test_the_collector_and_the_scorer_agree_end_to_end(self):
        """The guard that would have caught the regression at the time.

        The collector writes dns.status and the scorer reads it. A test of either
        alone cannot see a rename in one of them: this one runs the collector on a
        real NXDOMAIN response and scores the evidence it produced.
        """
        import json
        from unittest import mock

        from ioctrace.indicator import classify
        from ioctrace.sources import dns
        from ioctrace.sources.base import Response

        ind = classify("example.com")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        resp = Response(url="https://dns.google/resolve", final_url="https://dns.google/resolve",
                        status=200, headers={}, body=json.dumps({"Status": 3}).encode(),
                        fetched_at="2026-12-28T00:00:00Z", truncated=False)
        with mock.patch.object(dns, "get", return_value=resp):
            dns.collect(ev, ind, timeout=5)
        verdict = evaluate(ev)
        self.assertIn("dns_nxdomain", [s["id"] for s in verdict["signals"]],
                      "the collector recorded %r and the scorer did not fire on it"
                      % {f.key: f.value for f in ev.fields}.get("dns.status"))


# One evidence shape per signal, and each must fire exactly its own signal.
# A signal nobody can reach is a claim in the table that the tool never makes good
# on; a case that fires two signals where one was meant is a predicate that is too
# wide. Adding a signal without adding its case here fails the first test below.
#
# The one stated exception: ct_burst only counts on a domain under a year old, so
# every case that reaches it also carries an age signal. The dependency is named in
# COMPANIONS rather than hidden by loosening the test - a case that fires anything
# outside its own signal plus its declared companions still fails.
COMPANIONS = {"ct_burst": ("domain_age_90d",)}

REACHABLE = {
    "spamhaus_drop": {"lists.spamhaus_drop": {"listed": True, "matched": "1.10.16.0/20", "entries": 1}},
    "feodo_c2": {"lists.feodo_c2": {"listed": True, "matched": "1.10.16.1", "entries": 1}},
    "openphish": {"lists.openphish": {"listed": True, "matched": "evil.example", "entries": 1}},
    "phishing_army": {"lists.phishing_army": {"listed": True, "matched": "evil.example", "entries": 1}},
    "tor_exit": {"lists.tor_exit": {"listed": True, "matched": "1.10.16.1", "entries": 1}},
    "domain_age_90d": {"rdap.age_days": 10},
    "domain_age_365d": {"rdap.age_days": 200},
    "dns_nxdomain": {"dns.status": "NXDOMAIN"},
    "rdap_missing": {"rdap.found": False},
    "tls_unverified": {"tls.verified": False},
    "ct_burst": {"ct.issuances_last_30d": 30, "rdap.age_days": 45},
    "http_server_error": {"web.http_status": 503},
}


class EverySignalIsReachableTests(unittest.TestCase):
    def test_every_signal_in_the_table_has_a_case_here(self):
        from ioctrace.score import SIGNALS

        declared = [s.id for s in SIGNALS]
        self.assertEqual(sorted(declared), sorted(REACHABLE),
                         "a signal was added or removed without a case that reaches it")

    def test_each_case_fires_exactly_its_own_signal(self):
        from ioctrace.score import SIGNALS

        for signal in SIGNALS:
            with self.subTest(signal=signal.id):
                case = REACHABLE[signal.id]
                verdict = evaluate(evidence_with(**{k.replace(".", "__"): v for k, v in case.items()}))
                fired = [s["id"] for s in verdict["signals"]]
                allowed = {signal.id} | set(COMPANIONS.get(signal.id, ()))
                self.assertIn(signal.id, fired,
                              "%s did not fire from its own case %r (fired %s)"
                              % (signal.id, case, fired))
                self.assertEqual(set(fired) - allowed, set(),
                                 "%s fired %s from %r, beyond its own signal and companions %s"
                                 % (signal.id, fired, case, sorted(allowed)))
                expected = min(100, sum(s.weight for s in SIGNALS if s.id in allowed))
                self.assertEqual(verdict["score"], expected)

    def test_nothing_fires_on_evidence_that_carries_none_of_them(self):
        verdict = evaluate(evidence_with(
            geo__country="United States",
            web__server="nginx",
            dns__a=["93.184.216.34"],
            rdap__handle="2336799_DOMAIN_COM-VRSN",
        ))
        self.assertEqual(verdict["signals"], [])
        self.assertEqual(verdict["score"], 0)
        self.assertEqual(verdict["band"], "no_signal")

    def test_a_missing_field_is_not_a_false_one(self):
        """Absent evidence must not read as a negative answer that fires a signal."""
        for field, value in (("rdap.found", False), ("tls.verified", False)):
            with self.subTest(field=field):
                absent = evaluate(evidence_with())
                self.assertEqual(absent["signals"], [], "an absent %s fired a signal" % field)


class NoAnswerTests(unittest.TestCase):
    """A run where no source answered is no result, not a low score.

    Every source failing leaves zero fields, and zero fields scores 0 in band
    no_signal - which is exactly what a clean indicator looks like. The verdict now
    says which of the two it is, in both scorers, and the page shows it.
    """

    def test_no_fields_is_no_answer(self):
        verdict = evaluate(evidence_with())
        self.assertIs(verdict["no_answer"], True)
        self.assertIn("no source answered", verdict["band_meaning"])

    def test_one_field_is_an_answer_even_with_no_signals(self):
        verdict = evaluate(evidence_with(geo__country="United States"))
        self.assertIs(verdict["no_answer"], False)
        self.assertEqual(verdict["band"], "no_signal")
        self.assertNotIn("no source answered", verdict["band_meaning"])

    def test_the_statement_does_not_claim_replayability_with_no_evidence(self):
        from ioctrace.score import statement

        text = statement(evaluate(evidence_with()))
        self.assertIn("No source answered", text)
        self.assertNotIn("replays from the saved evidence", text)

    def test_the_javascript_scorer_says_the_same_thing(self):
        """The page and the CLI must not disagree about this one."""
        import json
        import shutil
        import subprocess

        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        script = (
            "const s=require('./score.js');"
            "const empty={fields:[],errors:[{source:'x',error:'y'}],not_checked:[]};"
            "const one={fields:[{key:'geo.country',value:'US',source:'s',source_url:'u',fetched_at:'t'}],errors:[],not_checked:[]};"
            "const a=s.evaluate(empty), b=s.evaluate(one);"
            "console.log(JSON.stringify({empty:{no_answer:a.no_answer,meaning:a.band_meaning,statement:s.statement(a)},"
            "one:{no_answer:b.no_answer,band:b.band}}));"
        )
        result = subprocess.run([node, "-e", script], capture_output=True, text=True,
                                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout)
        py_empty = evaluate(evidence_with())
        py_one = evaluate(evidence_with(geo__country="US"))
        self.assertEqual(got["empty"]["no_answer"], py_empty["no_answer"])
        self.assertEqual(got["empty"]["meaning"], py_empty["band_meaning"])
        self.assertEqual(got["one"], {"no_answer": py_one["no_answer"], "band": py_one["band"]})

    def test_the_page_shows_the_no_answer_note(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "console.html"), encoding="utf-8") as fh:
            page = fh.read()
        with open(os.path.join(root, "app.js"), encoding="utf-8") as fh:
            script = fh.read()
        self.assertIn('id="no-answer"', page)
        self.assertIn('"no-answer"', script)
        self.assertIn("no source answered", script.lower())
        # The wiring, not just the words: the note has to be shown when the verdict
        # says no answer, and the band and score have to stop looking like a result.
        self.assertIn("noAnswerNote.hidden = !noAnswer;", script)
        self.assertIn('noAnswer ? "no answer" : verdict.band.replace("_", " ")', script)
        # The qualifier is on the band, not buried: a lower-bound run says so where a reader looks.
        self.assertIn("a lower bound:", script)
        self.assertIn("lower_bound_because", script)
        self.assertIn('$("score").textContent = noAnswer ? "\\u2014"', script)
        # The "no signals" line has to stop pointing at the wrong list when nothing
        # answered: the failures are the evidence, not the "not checked" list.
        self.assertIn('$("no-signals").textContent = noAnswer', script)


def hash_evidence():
    return Evidence(indicator="44d88612fea8a8f36de82e1278abb02f", kind="md5", host="")


class HashNoAnswerTests(unittest.TestCase):
    """A hash run asks nothing, so it must not be told that sources failed.

    Watched on the live page: for a 32-character hash the card said "every source this
    page tried failed, and each failure is listed below with its reason" while the source
    error list was empty, and the statement said "the failures are listed beside it" over
    the same empty list. No keyless source covers file hashes, so nothing was queried and
    nothing could fail.
    """

    def test_a_hash_run_says_nothing_was_asked(self):
        verdict = evaluate(hash_evidence())
        self.assertIs(verdict["no_answer"], True)
        self.assertIn("no keyless source covers file hashes", verdict["band_meaning"])
        self.assertNotIn("no source answered", verdict["band_meaning"])

    def test_a_hash_statement_points_at_what_was_skipped_not_at_failures(self):
        from ioctrace.score import statement

        text = statement(evaluate(hash_evidence()))
        self.assertIn("No source was asked", text)
        self.assertIn("what was skipped is listed below", text)
        self.assertNotIn("failures", text)

    def test_a_name_or_address_keeps_the_failure_sentence(self):
        from ioctrace.score import statement

        failed = evidence_with()
        failed.fail("dns", "https://dns.example", "servfail")
        verdict = evaluate(failed)
        self.assertIn("no source answered", verdict["band_meaning"])
        self.assertIn("failures are listed beside it", statement(verdict))

    def test_the_page_has_the_hash_branch(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "app.js"), encoding="utf-8") as fh:
            script = fh.read()
        self.assertIn("no keyless source covers file hashes, so nothing was queried", script)
        self.assertIn("No source was asked, so no check was run against real data", script)
        # And it must be reached only for a hash: the branch keys on the indicator kind.
        self.assertIn('["md5", "sha1", "sha256"].indexOf(String(ev.kind || "").toLowerCase()) > -1',
                      script)

    def test_the_two_scorers_agree_on_a_hash(self):
        import json
        import shutil
        import subprocess

        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        script = (
            "const s=require('./score.js');"
            "const ev={kind:'md5',fields:[],errors:[],not_checked:[]};"
            "const v=s.evaluate(ev);"
            "console.log(JSON.stringify({no_answer:v.no_answer,meaning:v.band_meaning,"
            "statement:s.statement(v)}));"
        )
        result = subprocess.run([node, "-e", script], capture_output=True, text=True,
                                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout)
        from ioctrace.score import statement

        py = evaluate(hash_evidence())
        self.assertEqual(got["no_answer"], py["no_answer"])
        self.assertEqual(got["meaning"], py["band_meaning"])
        self.assertEqual(got["statement"], statement(py))


class CtBurstNeedsAYoungDomainTests(unittest.TestCase):
    """The burst is only a signal on a name that is new. On 2027-01-01 this fired at 6 on
    iana.org and python.org, registered in 1994 and 1993: a large site renews in bursts
    too, and age is what separates the two."""

    def test_a_young_domain_with_a_burst_fires(self):
        verdict = evaluate(evidence_with(ct__issuances_last_30d=30, rdap__age_days=45))
        self.assertEqual([s["id"] for s in verdict["signals"]], ["domain_age_90d", "ct_burst"])

    def test_a_thirty_year_old_domain_with_a_burst_does_not_fire(self):
        verdict = evaluate(evidence_with(ct__issuances_last_30d=31, rdap__age_days=12000))
        self.assertEqual([s["id"] for s in verdict["signals"]], [],
                         "a burst on a domain registered in 1993 is a renewal, not infrastructure")

    def test_an_unknown_age_does_not_fire(self):
        """Unknown is not young: a failed RDAP lookup must not turn a renewal into a signal."""
        verdict = evaluate(evidence_with(ct__issuances_last_30d=30))
        self.assertEqual([s["id"] for s in verdict["signals"]], [])
