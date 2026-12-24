import os
import tempfile
import unittest

from ioctrace.evidence import Evidence, Field, ProvenanceError


class ProvenanceTests(unittest.TestCase):
    def test_field_requires_source(self):
        with self.assertRaises(ProvenanceError):
            Field(key="dns.a", value=["1.2.3.4"], source="", source_url="https://x", fetched_at="2026-01-01T00:00:00Z")

    def test_field_requires_url(self):
        with self.assertRaises(ProvenanceError):
            Field(key="dns.a", value=[], source="Google", source_url="", fetched_at="2026-01-01T00:00:00Z")

    def test_field_requires_utc_timestamp(self):
        with self.assertRaises(ProvenanceError):
            Field(key="dns.a", value=[], source="Google", source_url="https://x", fetched_at="2026-01-01 00:00")

    def test_coverage_is_complete_for_added_fields(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.add("dns.status", "NOERROR", "Google Public DNS (DoH)", "https://dns.google/resolve?name=example.com&type=A")
        ev.add("rdap.found", True, "RDAP", "https://rdap.org/domain/example.com")
        self.assertEqual(ev.coverage(), {"fields": 2, "with_provenance": 2, "ratio": 1.0})

    def test_round_trip(self):
        ev = Evidence(indicator="1.1.1.1", kind="ipv4", host="1.1.1.1")
        ev.add("asn.number", 13335, "Team Cymru", "https://dns.google/resolve?name=1.1.1.1.origin.asn.cymru.com&type=TXT")
        ev.fail("Some source", "https://example.com/x", "HTTP 500")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bundle.json")
            ev.save(path)
            back = Evidence.load(path)
        self.assertEqual(back.to_dict()["fields"], ev.to_dict()["fields"])
        self.assertEqual(back.errors[0]["error"], "HTTP 500")
        self.assertEqual(back.get("asn.number"), 13335)


if __name__ == "__main__":
    unittest.main()
