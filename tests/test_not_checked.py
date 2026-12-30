"""A run that skipped a check must say so.

The not-checked list is the command line's promise that a clean verdict says what
it did not look at. `enrich` built that list from a constant and *assigned* it
after the collectors had run, so every reason a collector had already recorded
for skipping work was thrown away before the case file was written:

- a `--no-lists` run carried no line saying the blocklists were skipped, so it
  read exactly like a run that downloaded the lists and found the indicator
  absent from them;
- a name that does not resolve lost the note saying the TLS and HTTP checks were
  skipped, so those fields were simply missing;
- a collector abandoned at its deadline lost the note saying its partial result
  was discarded.

Each case below runs `enrich` with every collector stubbed to answer nothing, so
no network is touched, and then asks what the run says it did not check.
"""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402

# Every source is stubbed except the blocklists, whose own early return is the
# thing under test in the --no-lists case: with enabled=False it appends its reason
# and returns before any request, so nothing here touches the network.
SOURCES = ("dns", "rdap", "asn", "geo", "ct", "webtls")


def silent(ev, ind, timeout=20, refresh=False, enabled=True):
    """A collector that answers nothing and records nothing, like a dead source."""
    return None


class NotCheckedTests(unittest.TestCase):
    def enrich(self, indicator, lists=True):
        patches = [mock.patch.object(getattr(cli, name), "collect", silent) for name in SOURCES]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        ev, _verdict = cli.enrich(indicator, lists=lists)
        return ev.not_checked

    def test_a_run_without_the_blocklists_says_so(self):
        reasons = " | ".join(self.enrich("example.com", lists=False))
        self.assertIn("public blocklists were skipped", reasons)

    def test_a_name_that_does_not_resolve_says_which_checks_were_skipped(self):
        reasons = " | ".join(self.enrich("does-not-resolve.example"))
        self.assertIn("TLS and HTTP response checks were skipped", reasons)

    def test_the_standing_reasons_are_still_listed(self):
        reasons = " | ".join(self.enrich("example.com"))
        self.assertIn("paid reputation services", reasons)
        self.assertIn("sandbox detonation", reasons)
        self.assertIn("passive DNS history", reasons)

    def test_a_hash_run_still_names_the_hash_gap(self):
        reasons = " | ".join(self.enrich("44d88612fea8a8f36de82e1278abb02f"))
        self.assertIn("abuse.ch retired its keyless file exports", reasons)


if __name__ == "__main__":
    unittest.main()


class SavedCaseTest(unittest.TestCase):
    """The saved file must not carry two lists that disagree.

    `verdict["not_checked"]` is a copy taken when the verdict was scored. A reason added to the
    evidence afterwards would leave the file with two answers to "what was not checked", and the
    reader of a saved case has no way to tell which one the run meant.
    """

    def test_a_reason_added_after_scoring_reaches_the_saved_verdict(self):
        import json
        import tempfile

        from ioctrace.evidence import Evidence
        from ioctrace.score import evaluate

        ev = Evidence(indicator="example.com", kind="domain", host="example.com",
                      collected_at="2026-12-30T07:04:18Z")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)",
               "https://dns.google/resolve?name=example.com&type=A", "2026-12-30T07:04:18Z")
        verdict = evaluate(ev)
        ev.not_checked.append("a reason recorded after the verdict was scored")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "case.json")
            cli.save_case(path, ev, verdict)
            with open(path, encoding="utf-8") as fh:
                saved = json.load(fh)
        self.assertEqual(saved["verdict"]["not_checked"], saved["evidence"]["not_checked"],
                         "the saved file carries two not-checked lists that disagree")
        self.assertIn("a reason recorded after the verdict was scored",
                      saved["verdict"]["not_checked"])
