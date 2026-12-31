"""A rate-limited CT request falls back to the cached answer, with its own fetch time.

Measured on 31 December: ten runs of cloudflare.com in a row, the free Cert Spotter API
answered twice and returned HTTP 429 eight times. Each miss cost seven fields, and the run
was otherwise complete, so the verdict was drawn from a source that had not answered.

The fallback is not a retry and not a guess: it serves the answer that was actually fetched,
keeps the timestamp of that fetch on every field it emits, adds a field naming the cache age,
and still records the 429 as a source error, so the partial-answer sentence names it.
"""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.indicator import classify  # noqa: E402
from ioctrace.sources import base, ct  # noqa: E402

ISSUANCES = [{"not_before": "2026-11-01T00:00:00Z", "dns_names": ["www.example.com"],
              "issuer": {"name": "Test CA"}}]


def response(status, body):
    return base.Response(url="https://api.certspotter.com/v1/issuances?domain=example.com",
                         final_url="https://api.certspotter.com/v1/issuances?domain=example.com",
                         status=status, headers={}, body=json.dumps(body).encode(),
                         fetched_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))


def collect(tmp, status, body):
    ind = classify("example.com")
    ev = Evidence(indicator=ind.raw, kind=ind.kind, host=ind.host)
    with unittest.mock.patch.object(ct, "cache_dir", lambda: tmp), \
            unittest.mock.patch.object(ct, "get", lambda *a, **k: response(status, body)):
        ct.collect(ev, ind)
    return ev


class CacheTests(unittest.TestCase):
    def test_a_fresh_answer_is_cached_and_a_rate_limit_serves_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = collect(tmp, 200, ISSUANCES)
            self.assertEqual(first.get("ct.issuance_count"), 1)
            self.assertIsNone(first.get("ct.from_cache"))
            second = collect(tmp, 429, {})
        self.assertEqual(second.get("ct.issuance_count"), 1, "the cached answer was not served")
        marker = second.get("ct.from_cache")
        self.assertIsInstance(marker, dict)
        self.assertIn("cached_at", marker)
        self.assertLess(marker["age_seconds"], 60)
        self.assertTrue(second.errors, "the 429 was not recorded as a source error")

    def test_the_cached_fields_keep_the_time_they_were_fetched(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = collect(tmp, 200, ISSUANCES)
            fresh_at = [f for f in first.fields if f.key == "ct.issuance_count"][0].fetched_at
            second = collect(tmp, 429, {})
        served = [f for f in second.fields if f.key == "ct.issuance_count"][0]
        self.assertEqual(served.fetched_at, fresh_at,
                         "a cached field claimed to have been fetched now")

    def test_a_stale_cache_is_not_served(self):
        with tempfile.TemporaryDirectory() as tmp:
            collect(tmp, 200, ISSUANCES)
            path = os.path.join(tmp, os.listdir(tmp)[0])
            with open(path, encoding="utf-8") as handle:
                body = json.load(handle)
            old = datetime.now(timezone.utc) - timedelta(seconds=ct.CACHE_TTL_SECONDS + 60)
            body["fetched_at"] = old.isoformat().replace("+00:00", "Z")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(body, handle)
            second = collect(tmp, 429, {})
        self.assertIsNone(second.get("ct.issuance_count"))
        self.assertIsNone(second.get("ct.from_cache"))
        self.assertTrue(second.errors)

    def test_no_cache_and_a_rate_limit_is_still_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            ev = collect(tmp, 429, {})
        self.assertIsNone(ev.get("ct.issuance_count"))
        self.assertIn("429", ev.errors[0]["error"])


if __name__ == "__main__":
    unittest.main()
