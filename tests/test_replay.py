import json
import os
import tempfile
import unittest

from ioctrace.cli import load_case, save_case
from ioctrace.evidence import Evidence
from ioctrace.score import evaluate


class ReplayTests(unittest.TestCase):
    def _case(self):
        ev = Evidence(indicator="198.51.100.9", kind="ipv4", host="198.51.100.9")
        ev.add("lists.spamhaus_drop", {"listed": True, "matched": "198.51.100.0/24", "entries": 1},
               "Spamhaus DROP (public download)", "https://www.spamhaus.org/drop/drop.txt")
        ev.add("asn.number", 64500, "Team Cymru IP-to-ASN (DNS)",
               "https://dns.google/resolve?name=9.100.51.198.origin.asn.cymru.com&type=TXT")
        return ev, evaluate(ev)

    def test_saved_case_replays_identically(self):
        ev, verdict = self._case()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "case.json")
            save_case(path, ev, verdict)
            back, stored = load_case(path)
        again = evaluate(back)
        self.assertEqual(again["score"], stored["score"])
        self.assertEqual(again["band"], stored["band"])
        self.assertEqual([s["id"] for s in again["signals"]], [s["id"] for s in stored["signals"]])

    def test_tampered_bundle_is_detected(self):
        ev, verdict = self._case()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "case.json")
            save_case(path, ev, verdict)
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
            payload["evidence"]["fields"] = [
                f for f in payload["evidence"]["fields"] if f["key"] != "lists.spamhaus_drop"
            ]
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            back, stored = load_case(path)
        again = evaluate(back)
        self.assertNotEqual(again["score"], stored["score"])


if __name__ == "__main__":
    unittest.main()
