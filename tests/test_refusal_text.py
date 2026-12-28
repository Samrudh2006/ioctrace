"""Every collector that can report a status reports the source's reason with it.

"HTTP 503" says a source failed and nothing about why. Each of these collectors used to
raise a bare status, so a reader could not tell a rate limit from a bad request from a
blocked client. The page keeps the same text from its own fetch layer, and
`bench/parity_collectors.py` compares the stated reason for the sources both copies
implement, so a change on one side alone shows up as a divergence.

The requests are stubbed; nothing here touches the network.
"""

import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.indicator import classify  # noqa: E402
from ioctrace.sources import asn, base, dns, geo, rdap  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402

URL = "https://example.invalid/lookup"
BODY = {"code": "rate_limited", "message": "too many requests from this network"}


def refusal(status=503, body=None, raw=None):
    payload = raw if raw is not None else json.dumps(BODY if body is None else body).encode()
    return Response(url=URL, final_url=URL, status=status, headers={}, body=payload,
                    fetched_at="2026-12-28T00:00:00Z")


class RefusalTextTests(unittest.TestCase):
    def test_a_json_reason_is_kept(self):
        self.assertEqual(base.refusal_text(refusal()),
                         "HTTP 503 (code rate_limited: too many requests from this network)")

    def test_an_html_body_adds_nothing(self):
        self.assertEqual(base.refusal_text(refusal(raw=b"<html>Forbidden</html>")), "HTTP 503")

    def test_a_json_body_without_a_reason_adds_nothing(self):
        self.assertEqual(base.refusal_text(refusal(body={"title": "Unavailable"})), "HTTP 503")

    def test_a_body_that_is_not_json_at_all_adds_nothing(self):
        self.assertEqual(base.refusal_text(refusal(raw=b"\xff\xfe not json")), "HTTP 503")


class CollectorTests(unittest.TestCase):
    """Each collector, handed a refusal, records the reason rather than the status."""

    def run_collector(self, module, indicator):
        ev = Evidence(indicator=indicator, kind=classify(indicator).kind, host=indicator)
        with mock.patch.object(module, "get", lambda *a, **k: refusal()):
            module.collect(ev, classify(indicator), timeout=5)
        return ev

    def assert_names_reason(self, module, indicator):
        ev = self.run_collector(module, indicator)
        self.assertTrue(ev.errors, "%s recorded no error at all" % module.__name__)
        self.assertIn("(code rate_limited: too many requests", ev.errors[0]["error"],
                      "%s reported only the status: %r" % (module.__name__, ev.errors[0]["error"]))

    def test_dns(self):
        self.assert_names_reason(dns, "example.com")

    def test_rdap(self):
        self.assert_names_reason(rdap, "example.com")

    def test_geo(self):
        self.assert_names_reason(geo, "8.8.8.8")

    def test_asn(self):
        self.assert_names_reason(asn, "8.8.8.8")


if __name__ == "__main__":
    unittest.main()
