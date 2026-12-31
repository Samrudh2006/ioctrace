"""The abuse contact RDAP already sends, and that neither side reported.

`rdap.abuse_email` was written, wired to the collector's output and never landed on a
real indicator: the vcard property it read is a bare string in every registry response
checked (APNIC, ARIN, Verisign, MarkMonitor), and the code only accepted a list. A field
that exists and never appears is worse than a field that is absent, because the page and
the case file both imply the source had nothing to say.

The payloads below are the shapes those registries actually return, reduced to the
entity that matters.
"""

import json
import unittest
import unittest.mock

from ioctrace.evidence import Evidence
from ioctrace.indicator import classify
from ioctrace.sources import base, rdap


def _response(payload, url):
    return base.Response(url=url, final_url=url, status=200, headers={},
                         body=json.dumps(payload).encode(), fetched_at="2026-12-31T08:00:00Z")


def _collect(payload, text):
    ind = classify(text)
    ev = Evidence(indicator=ind.raw, kind=ind.kind, host=ind.host)
    url = "https://rdap.apnic.net/ip/1.1.1.1"
    with unittest.mock.patch.object(rdap, "get", lambda *a, **k: _response(payload, url)):
        rdap.collect(ev, ind)
    return ev


class AbuseContactTests(unittest.TestCase):
    def test_a_string_email_is_read(self):
        # APNIC's answer for 1.1.1.1: the abuse entity carries the address as a string.
        payload = {
            "handle": "1.1.1.0 - 1.1.1.255",
            "name": "APNIC-LABS",
            "entities": [
                {"roles": ["administrative", "technical"],
                 "vcardArray": ["vcard", [["fn", {}, "text", "APNIC Contact"],
                                          ["email", {}, "text", "research@apnic.net"]]]},
                {"roles": ["abuse"],
                 "vcardArray": ["vcard", [["fn", {}, "text", "IRT-APNICRANDNET-AU"],
                                          ["email", {}, "text", "helpdesk@apnic.net"]]]},
            ],
        }
        ev = _collect(payload, "1.1.1.1")
        self.assertEqual(ev.get("rdap.abuse_email"), ["helpdesk@apnic.net"])

    def test_an_abuse_entity_nested_under_the_registrar_is_read(self):
        # Verisign's answer for github.com: abuse sits inside the registrar's entity.
        payload = {
            "handle": "1322133_DOMAIN_COM-VRSN",
            "entities": [
                {"roles": ["registrar"],
                 "vcardArray": ["vcard", [["fn", {}, "text", "MarkMonitor Inc."]]],
                 "entities": [
                     {"roles": ["abuse"],
                      "vcardArray": ["vcard", [["fn", {}, "text", ""],
                                               ["email", {}, "text", "abusecomplaints@markmonitor.com"]]]},
                 ]},
            ],
        }
        ev = _collect(payload, "github.com")
        self.assertEqual(ev.get("rdap.abuse_email"), ["abusecomplaints@markmonitor.com"])

    def test_a_list_of_emails_is_read_and_deduplicated(self):
        payload = {
            "handle": "X",
            "entities": [
                {"roles": ["abuse"],
                 "vcardArray": ["vcard", [["email", {}, "text", ["abuse@a.example", "abuse@a.example"]],
                                          ["email", {}, "text", "security@a.example"]]]},
            ],
        }
        ev = _collect(payload, "example.com")
        self.assertEqual(ev.get("rdap.abuse_email"), ["abuse@a.example", "security@a.example"])

    def test_an_answer_with_no_abuse_entity_carries_no_abuse_field(self):
        # The reserved IANA registration for example.com is this shape: a registrar and
        # nothing to write to. The field must be absent, not empty.
        payload = {"handle": "2336799_DOMAIN_COM-VRSN",
                   "entities": [{"roles": ["registrar"],
                                 "vcardArray": ["vcard", [["fn", {}, "text", "RESERVED-IANA"]]]}]}
        ev = _collect(payload, "example.com")
        self.assertIsNone(ev.get("rdap.abuse_email"))

    def test_the_field_carries_the_url_it_came_from(self):
        payload = {"handle": "X",
                   "entities": [{"roles": ["abuse"],
                                 "vcardArray": ["vcard", [["email", {}, "text", "abuse@a.example"]]]}]}
        ev = _collect(payload, "1.1.1.1")
        field = [f for f in ev.fields if f.key == "rdap.abuse_email"][0]
        self.assertEqual(field.source_url, "https://rdap.apnic.net/ip/1.1.1.1")
        self.assertEqual(field.source, rdap.SOURCE)
        self.assertTrue(field.fetched_at.endswith("Z"))


if __name__ == "__main__":
    unittest.main()
