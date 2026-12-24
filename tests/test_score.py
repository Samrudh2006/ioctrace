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
