"""A blocklist that is not a list must fail, not answer.

Every "listed" field in a case file is built from a downloaded text list, and the
answer "not listed" is a claim about the whole list. A URL that answers HTTP 200
with an HTML block page, a captcha wall or a "this feed has moved" notice parses to
zero entries, and zero entries means every indicator is absent - a clean-looking
answer built on nothing. These cases fix the refusal, and fix that a body is
checked before it is cached, because a page written to the cache is reused for six
hours.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.sources import blocklists  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402


def response(body: bytes, status: int = 200) -> Response:
    return Response(url="https://example.invalid/list.txt",
                    final_url="https://example.invalid/list.txt",
                    status=status, headers={}, body=body,
                    fetched_at="2026-12-28T00:00:00Z", truncated=False)


class ListBodyTests(unittest.TestCase):
    def setUp(self):
        self.spec = blocklists.LISTS[0]  # Spamhaus DROP, a CIDR list
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"IOCTRACE_CACHE": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_an_html_page_is_refused_rather_than_parsed(self):
        page = b"<!DOCTYPE html><html><head><title>Access blocked</title></head><body>no</body></html>"
        with mock.patch.object(blocklists, "get", return_value=response(page)):
            with self.assertRaises(RuntimeError) as caught:
                blocklists._fetch_list(self.spec, timeout=5, refresh=True)
        self.assertIn("HTML page", str(caught.exception))

    def test_a_body_with_no_entries_is_refused(self):
        body = b"# a list with nothing in it\n; only comments\n\n"
        with mock.patch.object(blocklists, "get", return_value=response(body)):
            with self.assertRaises(RuntimeError) as caught:
                blocklists._fetch_list(self.spec, timeout=5, refresh=True)
        self.assertIn("0 entries", str(caught.exception))

    def test_a_refused_body_is_not_cached(self):
        page = b"<html><body>moved</body></html>"
        with mock.patch.object(blocklists, "get", return_value=response(page)):
            with self.assertRaises(RuntimeError):
                blocklists._fetch_list(self.spec, timeout=5, refresh=True)
        body_path, meta_path = blocklists._cache_paths(self.spec)
        self.assertFalse(os.path.exists(body_path), "a refused body must not be cached")
        self.assertFalse(os.path.exists(meta_path), "a refused body must not leave metadata behind")

    def test_a_cached_page_is_refetched_instead_of_trusted(self):
        body_path, meta_path = blocklists._cache_paths(self.spec)
        with open(body_path, "w", encoding="utf-8") as fh:
            fh.write("<html><body>cached block page</body></html>")
        with open(meta_path, "w", encoding="utf-8") as fh:
            fh.write('{"fetched_at_epoch": 9999999999, "fetched_at": "2026-12-28T00:00:00Z"}')
        good = b"1.10.16.0/20 ; SBL256894\n"
        with mock.patch.object(blocklists, "get", return_value=response(good)) as fetched:
            payload = blocklists._fetch_list(self.spec, timeout=5, refresh=False)
        self.assertTrue(fetched.called, "a cached body that cannot be a list must be refetched")
        self.assertIn("1.10.16.0/20", payload["text"])

    def test_a_real_list_still_parses_and_matches(self):
        good = b"; Spamhaus DROP\n1.10.16.0/20 ; SBL256894\n"
        with mock.patch.object(blocklists, "get", return_value=response(good)):
            payload = blocklists._fetch_list(self.spec, timeout=5, refresh=True)
        networks, names = blocklists._entries(self.spec, payload["text"])
        self.assertEqual(names, set())
        self.assertEqual([str(n) for n in networks], ["1.10.16.0/20"])


if __name__ == "__main__":
    unittest.main()
