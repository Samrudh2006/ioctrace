"""A run that skipped a check must say so.

The not-checked list is the command line's promise that a clean verdict says what
it did not look at. `enrich` built that list from a constant and *assigned* it
after the collectors had run, so every reason a collector had already recorded
for skipping work was thrown away before the case file was written:

- a `--no-lists` run carried no line saying the blocklists were skipped, so it
  read exactly like a run that downloaded the lists and found the indicator
  absent from them;
- a name that does not resolve lost the note saying certificate transparency,
  TLS and HTTP checks were skipped, so those fields were simply missing;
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

    def test_a_name_that_does_not_resolve_says_ct_and_tls_were_skipped(self):
        reasons = " | ".join(self.enrich("does-not-resolve.example"))
        self.assertIn("certificate transparency, TLS and HTTP checks were skipped", reasons)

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
