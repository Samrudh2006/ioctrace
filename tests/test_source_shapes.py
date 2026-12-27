"""A 200 with the wrong shape is a failed source, not an empty answer.

Each collector trusts a JSON body it did not write. When the shape is wrong the
failure used to be silent, and silence in an evidence model reads as "this source
had nothing to say" - which is a claim, and a wrong one:

- Cert Spotter: a body that is not a list was counted (len of a dict) and then
  walked as rows, so an error object produced a count and a crash;
- RDAP: a 200 carrying an errorCode read as "the domain exists", with no handle,
  events or nameservers;
- ipwho.is: a 200 with none of country, city, connection or type added no field
  and failed nothing;
- Team Cymru over DoH: SERVFAIL or REFUSED has no Answer list, and read as an
  empty list it says the address has no ASN.

Each case below fixes one of those, and one positive case per source proves the
guard does not refuse a real body.
"""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.indicator import classify  # noqa: E402
from ioctrace.sources import asn, ct, geo, rdap  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402


def response(body: bytes, status: int = 200, url: str = "https://example.invalid/") -> Response:
    return Response(url=url, final_url=url, status=status, headers={}, body=body,
                    fetched_at="2026-12-28T00:00:00Z", truncated=False)


def fresh(value: str) -> tuple[Evidence, object, dict]:
    """An empty evidence record, its indicator, and a view of the fields as a dict."""
    ind = classify(value)
    ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
    return ev, ind, {f.key: f.value for f in ev.fields}


def fields_of(ev: Evidence) -> dict:
    return {f.key: f.value for f in ev.fields}


def errors_of(ev: Evidence) -> list:
    return [e["error"] for e in ev.errors]


class CtShapeTests(unittest.TestCase):
    def test_an_error_object_is_a_failed_source(self):
        ev, ind, _ = fresh("example.com")
        body = b'{"code": 401, "message": "invalid token"}'
        with mock.patch.object(ct, "get", return_value=response(body)):
            ct.collect(ev, ind, timeout=5)
        self.assertEqual(fields_of(ev).get("ct.issuance_count"), None,
                         "an error object must not be counted as issuances")
        self.assertTrue(any("not a list of issuances" in e for e in errors_of(ev)), errors_of(ev))

    def test_a_real_list_still_counts(self):
        ev, ind, _ = fresh("example.com")
        body = b'[{"not_before": "2026-12-01T00:00:00Z", "issuer": {"name": "R3"}, "dns_names": ["example.com"]}]'
        with mock.patch.object(ct, "get", return_value=response(body)):
            ct.collect(ev, ind, timeout=5)
        self.assertEqual(fields_of(ev)["ct.issuance_count"], 1)
        self.assertEqual(fields_of(ev)["ct.issuers"], ["R3"])
        self.assertEqual(errors_of(ev), [])


class RdapShapeTests(unittest.TestCase):
    def test_a_200_error_code_is_not_a_registration(self):
        ev, ind, _ = fresh("example.com")
        body = b'{"errorCode": 429, "title": "Too Many Requests"}'
        with mock.patch.object(rdap, "get", return_value=response(body)):
            rdap.collect(ev, ind, timeout=5)
        self.assertIsNone(fields_of(ev).get("rdap.found"),
                          "an errorCode must not be recorded as a registration")
        self.assertTrue(any("errorCode 429" in e for e in errors_of(ev)), errors_of(ev))

    def test_a_404_error_code_is_a_real_not_found(self):
        ev, ind, _ = fresh("example.com")
        body = b'{"errorCode": 404, "title": "Not Found"}'
        with mock.patch.object(rdap, "get", return_value=response(body)):
            rdap.collect(ev, ind, timeout=5)
        self.assertIs(fields_of(ev)["rdap.found"], False)
        self.assertEqual(errors_of(ev), [])

    def test_a_registration_still_reads(self):
        ev, ind, _ = fresh("example.com")
        body = b'{"handle": "2336799_DOMAIN_COM-VRSN", "events": [{"eventAction": "registration", "eventDate": "1995-08-14T04:00:00Z"}]}'
        with mock.patch.object(rdap, "get", return_value=response(body)):
            rdap.collect(ev, ind, timeout=5)
        self.assertIs(fields_of(ev)["rdap.found"], True)
        self.assertEqual(fields_of(ev)["rdap.handle"], "2336799_DOMAIN_COM-VRSN")
        self.assertEqual(errors_of(ev), [])


class GeoShapeTests(unittest.TestCase):
    def test_a_body_with_no_geo_fields_is_a_failed_source(self):
        ev, ind, _ = fresh("8.8.8.8")
        with mock.patch.object(geo, "get", return_value=response(b'{"success": true}')):
            geo.collect(ev, ind, timeout=5)
        self.assertEqual(fields_of(ev), {})
        self.assertTrue(any("none of country" in e for e in errors_of(ev)), errors_of(ev))

    def test_a_real_body_still_reads(self):
        ev, ind, _ = fresh("8.8.8.8")
        body = b'{"success": true, "country": "United States", "connection": {"org": "Google LLC", "asn": 15169}}'
        with mock.patch.object(geo, "get", return_value=response(body)):
            geo.collect(ev, ind, timeout=5)
        self.assertEqual(fields_of(ev)["geo.country"], "United States")
        self.assertEqual(errors_of(ev), [])


class AsnShapeTests(unittest.TestCase):
    def test_a_servfail_is_not_an_answer(self):
        ev, ind, _ = fresh("8.8.8.8")
        with mock.patch.object(asn, "get", return_value=response(b'{"Status": 2}')):
            asn.collect(ev, ind, timeout=5)
        self.assertIsNone(fields_of(ev).get("asn.number"),
                          "a resolver failure must not be recorded as an address with no ASN")
        self.assertTrue(any("DNS Status 2" in e for e in errors_of(ev)), errors_of(ev))

    def test_nxdomain_is_a_real_answer(self):
        ev, ind, _ = fresh("8.8.8.8")
        with mock.patch.object(asn, "get", return_value=response(b'{"Status": 3}')):
            asn.collect(ev, ind, timeout=5)
        self.assertIn("asn.number", fields_of(ev))
        self.assertEqual(errors_of(ev), [])

    def test_a_real_answer_still_reads(self):
        ev, ind, _ = fresh("8.8.8.8")
        body = b'{"Status": 0, "Answer": [{"data": "\\"15169 | 8.8.8.0/24 | US | arin | 2023-12-28\\""}]}'
        with mock.patch.object(asn, "get", return_value=response(body)):
            asn.collect(ev, ind, timeout=5)
        self.assertEqual(fields_of(ev)["asn.number"], 15169)
        self.assertEqual(errors_of(ev), [])


if __name__ == "__main__":
    unittest.main()
