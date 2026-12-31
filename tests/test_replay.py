import contextlib
import io
import json
import os
import tempfile
import unittest

from ioctrace import cli
from ioctrace.cli import (REPLAY_MATCH, REPLAY_MISMATCH, REPLAY_REORDERED, build_note,
                          load_case, replay, save_case)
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
            back, stored, _ = load_case(path)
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
            back, stored, _ = load_case(path)
        again = evaluate(back)
        self.assertNotEqual(again["score"], stored["score"])


class BuildNoteTests(unittest.TestCase):
    """A case saved by another build says so, because a match is about the scorer.

    A replay proves the saved fields still score the same. It does not prove a fresh run of
    this build would collect the same fields - a source added since would answer, one
    dropped since would not be there. The file records `tool.version`; nothing read it.
    """

    def test_a_case_from_another_build_names_both(self):
        note = build_note({"name": "ioctrace", "version": "1.0.0"})
        self.assertIn("saved by ioctrace 1.0.0", note)
        self.assertIn("replayed by " + cli.__version__, note)
        self.assertIn("not that a fresh run", note)

    def test_a_case_with_no_build_says_so(self):
        for tool in ({}, {"name": "ioctrace"}, {"version": "  "}, None):
            note = build_note(tool)
            self.assertIn("does not say which build collected it", note)

    def test_the_same_build_says_nothing(self):
        self.assertEqual(build_note({"version": cli.__version__}), "")

    def test_the_replay_prints_the_note(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve")
        verdict = evaluate(ev)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "case.json")
            save_case(path, ev, verdict)
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
            payload["tool"]["version"] = "1.0.0"
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = replay(path)
        self.assertEqual(code, REPLAY_MATCH)
        self.assertIn("saved by ioctrace 1.0.0", out.getvalue())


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
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = replay(path)
        self.assertEqual(REPLAY_MATCH, code)
        self.assertIn("MATCH", buffer.getvalue())

    def test_a_case_keeps_the_name_that_was_typed(self):
        """The page's evidence has carried as_typed since 1.1.44; the command line said it
        on the terminal only, so a saved case lost the fact that a name was normalised."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com",
                      as_typed="www.example.com")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve")
        verdict = evaluate(ev)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "www-case.json")
            save_case(path, ev, verdict)
            back, _, _ = load_case(path)
        self.assertEqual("www.example.com", back.as_typed)
        self.assertEqual("example.com", back.indicator)

    def test_a_plain_case_carries_no_as_typed_key(self):
        """A case for an input that was not normalised stays byte-identical to older files."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        self.assertNotIn("as_typed", ev.to_dict())
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "plain.json")
            save_case(path, ev, evaluate(ev))
            with open(path, encoding="utf-8") as fh:
                self.assertNotIn("as_typed", fh.read())

    def test_a_case_whose_only_content_is_failures_round_trips(self):
        """The case file for a no-answer run is its errors and its not-checked list. If
        those did not survive a save and a load, the file would say less than the run."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.fail("Google Public DNS (DoH)", "https://dns.google/resolve", Exception("HTTP 503"))
        ev.not_checked.append("paid reputation services need a key")
        verdict = evaluate(ev)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "failed-case.json")
            save_case(path, ev, verdict)
            back, stored, _ = load_case(path)
        self.assertEqual(0, len(back.fields))
        self.assertEqual(1, len(back.errors))
        self.assertEqual("Google Public DNS (DoH)", back.errors[0]["source"])
        self.assertEqual(["paid reputation services need a key"], back.not_checked)
        self.assertEqual(ev.to_dict(), back.to_dict())
        self.assertTrue(stored.get("no_answer"), "a saved no-answer verdict stays no-answer")
        self.assertTrue(evaluate(back)["no_answer"], "and recomputes as no-answer, not as clean")

    def test_a_case_with_no_fields_matches_an_empty_verdict_and_says_so(self):
        """A no-answer case reproduces nothing; saying "reproducible from the saved fields"
        about a file with no fields is the clean-versus-no-result confusion again."""
        with tempfile.TemporaryDirectory() as tmp:
            ev = Evidence(indicator="example.com", kind="domain", host="example.com")
            ev.fail("Google Public DNS (DoH)", "https://dns.google/resolve", Exception("HTTP 503"))
            verdict = evaluate(ev)
            path = os.path.join(tmp, "empty-case.json")
            save_case(path, ev, verdict)
            code, output = self._replay(path)
        self.assertEqual(REPLAY_MATCH, code)
        self.assertIn("nothing to reproduce", output)
        self.assertIn("no-answer", output)
        self.assertNotIn("reproducible from the saved fields", output)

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


class UnreadableCaseTests(unittest.TestCase):
    """A file that cannot be read is named in the reader's terms, not with a traceback.

    The page's replay control already told an empty file from a truncated one from a
    UTF-16 file saved without a byte-order mark. The command line printed a Python stack
    trace for every one of them, which sends a reader looking for a bug in the tool
    instead of at their download.
    """

    def _write(self, tmp, name, data):
        path = os.path.join(tmp, name)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def _diagnosis(self, path):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = cli.main(["--replay", path])
        return code, errors.getvalue().strip()

    def test_an_empty_file_says_it_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, message = self._diagnosis(self._write(tmp, "empty.json", b""))
        self.assertEqual(2, code)
        self.assertIn("is empty", message)
        self.assertNotIn("Traceback", message)

    def test_a_truncated_file_says_it_may_have_been_cut_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, message = self._diagnosis(
                self._write(tmp, "cut.json", b'{"schema":"ioctrace.case/1","evidence":'))
        self.assertEqual(2, code)
        self.assertIn("not JSON", message)
        self.assertIn("cut short", message)

    def test_a_utf16_case_file_with_a_byte_order_mark_is_read(self):
        """The page has read a UTF-16 case file by its mark since it was written; the command
        line refused it, so one file replayed in a browser and not in a terminal."""
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve")
        verdict = evaluate(ev)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "case-utf16.json")
            save_case(path, ev, verdict)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            with open(path, "wb") as fh:
                fh.write(text.encode("utf-16"))
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = replay(path)
        self.assertEqual(REPLAY_MATCH, code)
        self.assertIn("MATCH", buffer.getvalue())

    def test_a_utf16_file_that_is_not_utf16_still_names_the_mark(self):
        """A byte-order mark that does not decode as UTF-16 is named, not traced back."""
        with tempfile.TemporaryDirectory() as tmp:
            code, message = self._diagnosis(self._write(tmp, "bad.json", b"\xff\xfe" + b"\x00"))
        self.assertEqual(2, code)
        self.assertIn("byte-order mark", message)

    def test_a_batch_file_with_no_decided_row_says_so_rather_than_passing(self):
        # Until 1.1.419 the command line refused every batch file and sent the reader to the page's
        # "Replay a saved batch" control. A batch replays row by row here now, so the refusal is gone and
        # what remains is the honest half: a batch with nothing decided in it replays nothing, and says so
        # with exit 1 rather than reporting a pass over zero rows.
        with tempfile.TemporaryDirectory() as tmp:
            payload = json.dumps({"schema": "ioctrace.batch/1", "rows": []})
            code, message = self._diagnosis(self._write(tmp, "batch.json", payload.encode("utf-8")))
        self.assertEqual(1, code, message)
        self.assertIn("nothing was replayed", message)

    def test_a_missing_file_names_the_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, message = self._diagnosis(os.path.join(tmp, "nope.json"))
        self.assertEqual(2, code)
        self.assertIn("no file at", message)

    def test_a_case_with_no_evidence_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = json.dumps({"schema": "ioctrace.case/1", "verdict": {"score": 1}})
            code, message = self._diagnosis(self._write(tmp, "noev.json", payload.encode("utf-8")))
        self.assertEqual(2, code)
        self.assertIn("no evidence", message)


if __name__ == "__main__":
    unittest.main()
