"""A refusal keeps the source's own words.

"HTTP 403" says a source refused and nothing about why. Cert Spotter refuses a name it
will not search with a JSON body naming the reason ("not_allowed_by_plan ... not
beneath an eTLD available for public registration"), and that body is the difference
between a reader checking their input and a reader checking the plan.

The page's copy of this rule is in `collect.js` and is compared against this one by
`bench/parity_collectors.py`, which now compares the stated reason and not only which
source failed.
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.sources import ct  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402

URL = "https://api.certspotter.com/v1/issuances?domain=nx.example"


def refusal(body, status=403):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return Response(url=URL, final_url=URL, status=status, headers={}, body=raw,
                    fetched_at="2026-12-28T00:00:00Z")


class RefusalTextTests(unittest.TestCase):
    def test_the_api_s_own_reason_is_kept(self):
        text = ct.http_refusal(refusal({"code": "not_allowed_by_plan",
                                        "message": "not beneath an eTLD available for public registration"}))
        self.assertEqual(text, "HTTP 403 (code not_allowed_by_plan: not beneath an eTLD "
                               "available for public registration)")

    def test_a_body_that_is_not_json_adds_nothing(self):
        self.assertEqual(ct.http_refusal(refusal(b"<html>Forbidden</html>")), "HTTP 403")

    def test_a_json_body_without_a_reason_adds_nothing(self):
        self.assertEqual(ct.http_refusal(refusal({"title": "Forbidden"})), "HTTP 403")

    def test_a_long_message_is_cut_by_the_evidence_bundle_and_says_so(self):
        message = "x" * 400
        ev = Evidence(indicator="nx.example", kind="domain", host="nx.example")
        ev.fail(ct.SOURCE, URL, ct.http_refusal(refusal({"code": "not_allowed_by_plan", "message": message})))
        self.assertIn(" ... [cut from ", ev.errors[0]["error"])

    def test_a_short_message_is_untouched(self):
        ev = Evidence(indicator="nx.example", kind="domain", host="nx.example")
        ev.fail(ct.SOURCE, URL, ct.http_refusal(refusal({"code": "c", "message": "m"})))
        self.assertEqual(ev.errors[0]["error"], "HTTP 403 (code c: m)")


if __name__ == "__main__":
    unittest.main()
