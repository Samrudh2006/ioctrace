import contextlib
import io
import json
import os
import tempfile
import unittest

from ioctrace.cli import (REPLAY_MATCH, REPLAY_MISMATCH, REPLAY_REORDERED, load_case, replay,
                          save_case)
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


class ReplayOutcomeTests(unittest.TestCase):
    """Three outcomes a script can tell apart, and the order is one of them.

    Signals are listed by weight, so a reordering is a real difference and comparing
    sets would hide it. It is not a wrong answer either: a future scorer that reorders
    would otherwise flag every historical case file, which is how a warning becomes
    noise. So it is its own outcome with its own exit code.
    """

    def _case_with_two_signals(self, tmp):
        ev = Evidence(indicator="synthetic.example", kind="domain", host="synthetic.example")
        ev.add("ct.issuances_last_30d", 50, "Cert Spotter (SSLMate) CT API", "https://example.invalid/ct")
        ev.add("rdap.age_days", 10, "RDAP (rdap.org bootstrap)", "https://example.invalid/rdap")
        verdict = evaluate(ev)
        self.assertEqual(2, len(verdict["signals"]), "this case needs two signals to reorder")
        path = os.path.join(tmp, "case.json")
        save_case(path, ev, verdict)
        return path, verdict

    def _replay(self, path):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = replay(path)
        return code, buffer.getvalue()

    def test_a_case_replays_to_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = self._case_with_two_signals(tmp)
            code, output = self._replay(path)
        self.assertEqual(REPLAY_MATCH, code)
        self.assertIn("MATCH", output)

    def test_a_reordered_signal_list_is_its_own_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, verdict = self._case_with_two_signals(tmp)
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
            payload["verdict"]["signals"] = list(reversed(payload["verdict"]["signals"]))
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            code, output = self._replay(path)
        self.assertEqual(REPLAY_REORDERED, code)
        self.assertIn("SIGNALS IN A DIFFERENT ORDER", output)
        self.assertNotIn("MISMATCH", output)
        # both orders are printed, so a reader can see what moved
        self.assertIn("stored    ", output)
        self.assertIn("replayed  ", output)

    def test_a_wrong_score_is_a_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = self._case_with_two_signals(tmp)
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
            payload["verdict"]["score"] = payload["verdict"]["score"] + 10
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            code, output = self._replay(path)
        self.assertEqual(REPLAY_MISMATCH, code)
        self.assertIn("MISMATCH", output)

    def test_a_different_signal_with_the_same_score_is_a_mismatch(self):
        """Same score, different signals: the sets are not equal, so this is not a reorder."""
        with tempfile.TemporaryDirectory() as tmp:
            path, verdict = self._case_with_two_signals(tmp)
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
            signals = payload["verdict"]["signals"]
            payload["verdict"]["signals"] = [signals[0], dict(signals[1], id="not_a_real_signal")]
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            code, output = self._replay(path)
        self.assertEqual(REPLAY_MISMATCH, code)


if __name__ == "__main__":
    unittest.main()
