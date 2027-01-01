"""A url whose host is an address is an address, not a name.

The fault this holds: `ioctrace http://1.1.1.1/` asked rdap.org for a DOMAIN called 1.1.1.1, asked
Google DNS for an A record of a literal address, got NXDOMAIN and a 404, and scored 6/100 "low" with
two signals - "domain does not resolve in DNS (dead, or taken down)" and "no registration record
exists for the name" - on a resolver that is up. The same address pasted on its own scored 0. The page
had branched on the host since it was written (collect.js: isIp(ind.host) ? "/ip/" : "/domain/"), so
the two surfaces gave two answers for one input and the command line's was the wrong one.

So the tests below are about the subject of each question, not about a verdict: which RDAP path, which
DNS record type, and whether certificate transparency - a query about names - was asked at all.
"""

import json
import unittest
import unittest.mock

from ioctrace.evidence import Evidence
from ioctrace.indicator import classify
from ioctrace.score import evaluate
from ioctrace.sources import base, ct, dns, rdap


def _response(payload, url):
    return base.Response(url=url, final_url=url, status=200, headers={},
                         body=json.dumps(payload).encode(), fetched_at="2027-01-02T00:00:00Z")


class HostKindTests(unittest.TestCase):
    def test_a_url_with_an_ipv4_host_is_an_address(self):
        ind = classify("http://1.1.1.1/x")
        self.assertEqual(ind.kind, "url")
        self.assertEqual(ind.host, "1.1.1.1")
        self.assertEqual(ind.host_kind, "ipv4")
        self.assertTrue(ind.host_is_ip)

    def test_a_bracketed_ipv6_host_loses_its_brackets(self):
        ind = classify("http://[2001:db8::1]/x")
        self.assertEqual(ind.host, "2001:db8::1")
        self.assertEqual(ind.host_kind, "ipv6")
        self.assertTrue(ind.host_is_ip)

    def test_a_url_with_a_name_host_is_a_name(self):
        ind = classify("http://evil.example/x")
        self.assertEqual(ind.host_kind, "domain")
        self.assertFalse(ind.host_is_ip)

    def test_a_bare_address_is_its_own_host_kind(self):
        ind = classify("1.1.1.1")
        self.assertTrue(ind.host_is_ip)
        self.assertEqual(ind.kind, "ipv4")


class CollectorSubjectTests(unittest.TestCase):
    def test_rdap_asks_the_registry_about_the_address(self):
        ind = classify("http://1.1.1.1/x")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        asked = []

        def fake_get(url, **kwargs):
            asked.append(url)
            return _response({"handle": "1.1.1.0 - 1.1.1.255"}, url)

        with unittest.mock.patch.object(rdap, "get", fake_get):
            rdap.collect(ev, ind)
        self.assertTrue(asked, "RDAP was not asked anything")
        self.assertIn("/ip/1.1.1.1", asked[0])

    def test_dns_asks_for_the_reverse_name_not_an_a_record(self):
        ind = classify("http://1.1.1.1/x")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        asked = []

        def fake_query(name, rtype, timeout=20):
            asked.append((name, rtype))
            return {"Answer": [{"data": '"one.one.one.one."'}]}, "https://dns.google/resolve"

        with unittest.mock.patch.object(dns, "_query", fake_query):
            dns.collect(ev, ind)
        self.assertEqual(asked[0][1], "PTR")
        self.assertTrue(asked[0][0].endswith("in-addr.arpa"))

    def test_certificate_transparency_is_not_asked_about_an_address(self):
        ind = classify("http://1.1.1.1/x")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)

        def refuse(*args, **kwargs):
            raise AssertionError("certificate transparency was asked about an address")

        with unittest.mock.patch.object(ct, "get", refuse):
            ct.collect(ev, ind)
        self.assertFalse([field for field in ev.fields
                          if str(getattr(field, "key", "")).startswith("ct.")])


class VerdictTests(unittest.TestCase):
    def test_a_live_address_url_carries_no_missing_name_signals(self):
        ind = classify("http://1.1.1.1/x")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        ev.add("dns.ptr", ["one.one.one.one."], "Google Public DNS (DoH)",
               "https://dns.google/resolve?name=1.1.1.1.in-addr.arpa&type=PTR")
        ev.add("rdap.found", True, "RDAP (rdap.org bootstrap)", "https://rdap.org/ip/1.1.1.1")
        verdict = evaluate(ev)
        fired = [signal["id"] for signal in verdict["signals"]]
        self.assertNotIn("dns_nxdomain", fired)
        self.assertNotIn("rdap_missing", fired)


if __name__ == "__main__":
    unittest.main()
