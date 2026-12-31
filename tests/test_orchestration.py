"""Which collectors a run decides to call, pinned on both copies.

`bench/collect_snapshot.py` drives the collector modules directly, so the parity
harness compares the collectors' *implementations* and never sees the decision
about which of them run. That gap was not theoretical: the command line skipped
certificate transparency for a name with no address while the page queried it, and
the harness reported parity throughout, because on the command line side it never
called the code that makes the decision.

So the decision is pinned here, for the command line, and in
`tests/collect_sources_test.js` for the page. A change to either side that stops
querying a source - or starts querying one it cannot read - has to change a test.

The collectors are stubbed, so no request is made.
"""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402

WATCHED = ("dns", "rdap", "asn", "geo", "ct", "webtls", "blocklists")


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        # The source breaker is a machine-level control with a file behind it. These tests are about
        # which collectors a run decides to call, so the breaker is off: without this, a sandbox that
        # has cooled Cert Spotter down fails them, and the failure says nothing about the code.
        patcher = mock.patch.dict(os.environ, {"IOCTRACE_BREAKER": "off"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_enrich(self, indicator, addresses=None):
        """Run enrich with every collector stubbed, returning (called, not_checked)."""
        called = []

        def recorder(name):
            def collect(ev, ind, timeout=20, refresh=False, enabled=True):
                called.append(name)
                if name == "dns" and addresses:
                    ev.add("dns.a", addresses, "test source", "https://example.invalid/dns",
                           fetched_at="2026-12-28T00:00:00Z")
            return collect

        for name in WATCHED:
            patcher = mock.patch.object(getattr(cli, name), "collect", recorder(name))
            patcher.start()
            self.addCleanup(patcher.stop)
        ev, _verdict = cli.enrich(indicator, lists=False)
        return called, ev.not_checked

    def test_a_name_that_does_not_resolve_still_asks_certificate_transparency(self):
        called, _ = self.run_enrich("does-not-resolve.example")
        self.assertIn("ct", called)
        self.assertNotIn("webtls", called)

    def test_a_name_that_does_not_resolve_names_what_was_skipped(self):
        _, reasons = self.run_enrich("does-not-resolve.example")
        joined = " | ".join(reasons)
        self.assertIn("TLS and HTTP response checks were skipped", joined)
        self.assertIn("Certificate transparency was still queried", joined)

    def test_a_name_that_resolves_gets_tls_and_http_too(self):
        called, reasons = self.run_enrich("example.com", addresses=["93.184.216.34"])
        self.assertIn("ct", called)
        self.assertIn("webtls", called)
        self.assertNotIn("TLS and HTTP response checks were skipped", " | ".join(reasons))

    def test_a_hash_asks_no_network_source(self):
        called, reasons = self.run_enrich("44d88612fea8a8f36de82e1278abb02f")
        for name in ("ct", "webtls"):
            self.assertNotIn(name, called)
        self.assertIn("abuse.ch retired its keyless file exports", " | ".join(reasons))

    def test_a_name_without_an_address_says_asn_and_geo_were_not_queried(self):
        _, reasons = self.run_enrich("does-not-resolve.example")
        self.assertIn("ASN and geolocation were not queried", " | ".join(reasons))

    def test_an_address_says_certificate_transparency_does_not_apply(self):
        _, reasons = self.run_enrich("8.8.8.8")
        self.assertIn("certificate transparency covers names, not addresses", " | ".join(reasons))

    def test_a_hash_says_asn_geo_and_ct_do_not_apply(self):
        _, reasons = self.run_enrich("44d88612fea8a8f36de82e1278abb02f")
        self.assertIn("do not apply to a file hash", " | ".join(reasons))

    def test_an_address_asks_no_certificate_transparency(self):
        called, _ = self.run_enrich("8.8.8.8")
        self.assertNotIn("ct", called)
        self.assertNotIn("webtls", called)


if __name__ == "__main__":
    unittest.main()
