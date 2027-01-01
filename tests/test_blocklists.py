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

    def test_a_list_that_rotates_hourly_is_not_cached_for_six_hours(self):
        """The TTL belongs to the list, because the lists do not rotate at the same pace.

        On 2027-01-01 OpenPhish rotated hourly while every list shared one six-hour TTL: a
        copy fetched at 07:45Z was still answering at 17:44Z, and 93 of the live feed's 252
        hosts were missing from it. Twenty-five hosts from that feed flagged 4 of 25 with the
        stale copy and 21 of 25 once it was refreshed. A shared TTL is a TTL chosen for the
        slowest list, so the fast one is always wrong.
        """
        by_key = {spec.key: spec for spec in blocklists.LISTS}
        self.assertLess(by_key["openphish"].ttl_seconds, 3600,
                        "OpenPhish rotates hourly, so its copy cannot be good for an hour")
        self.assertGreater(by_key["openphish"].ttl_seconds, 0)
        for key in ("spamhaus_drop", "phishing_army", "tor_exit", "feodo_c2"):
            self.assertGreater(by_key[key].ttl_seconds, 0, key)

    def test_a_stale_copy_is_revalidated_rather_than_refetched_blindly(self):
        body_path, meta_path = blocklists._cache_paths(self.spec)
        with open(body_path, "w", encoding="utf-8") as fh:
            fh.write("1.10.16.0/20 ; SBL256894\n")
        with open(meta_path, "w", encoding="utf-8") as fh:
            fh.write('{"fetched_at_epoch": 1, "last_modified": "Wed, 01 Jan 2027 07:45:00 GMT"}')
        not_modified = response(b"", status=304)
        with mock.patch.object(blocklists, "get", return_value=not_modified) as fetched:
            payload = blocklists._fetch_list(self.spec, timeout=5, refresh=False)
        sent = fetched.call_args.kwargs.get("headers") or {}
        self.assertEqual(sent.get("If-Modified-Since"), "Wed, 01 Jan 2027 07:45:00 GMT",
                         "a stale copy with a validator must be revalidated, not refetched")
        self.assertIn("1.10.16.0/20", payload["text"], "a 304 keeps the copy it validated")

    def test_a_real_list_still_parses_and_matches(self):
        good = b"; Spamhaus DROP\n1.10.16.0/20 ; SBL256894\n"
        with mock.patch.object(blocklists, "get", return_value=response(good)):
            payload = blocklists._fetch_list(self.spec, timeout=5, refresh=True)
        networks, names = blocklists._entries(self.spec, payload["text"])
        self.assertEqual(names, set())
        self.assertEqual([str(n) for n in networks], ["1.10.16.0/20"])


class SkippedListTests(unittest.TestCase):
    """A list that does not cover the indicator's kind must say it was not read.

    A live run of `ioctrace 1.10.16.1` returned three list fields and said nothing about
    the two host lists, which were skipped because they do not cover an address. A reader
    could take that silence for a clean answer.
    """

    def collect(self, indicator):
        from ioctrace.evidence import Evidence
        from ioctrace.indicator import classify
        ind = classify(indicator)
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        # Every list is offline for this case, so nothing here touches the network: a
        # skipped list must be named even when the others fail.
        with mock.patch.object(blocklists, "_fetch_list", side_effect=RuntimeError("offline")):
            blocklists.collect(ev, ind, timeout=5)
        return ind, ev

    def test_an_address_says_the_host_lists_were_not_read(self):
        ind, ev = self.collect("1.10.16.1")
        note = " | ".join(ev.not_checked)
        self.assertIn("do not cover ipv4 indicators", note)
        self.assertIn("OpenPhish", note)
        self.assertIn("Phishing Army", note)

    def test_a_domain_says_the_address_lists_were_not_read(self):
        ind, ev = self.collect("example.com")
        note = " | ".join(ev.not_checked)
        self.assertIn("do not cover domain indicators", note)
        self.assertIn("Spamhaus DROP", note)
        self.assertIn("Tor exit list", note)

    def test_every_list_is_answered_named_or_reported_as_failed(self):
        """No list may vanish: each is a field, a skip note, or a failed source."""
        ind, ev = self.collect("example.com")
        answered = {k.split(".", 1)[1] for k in (f.key for f in ev.fields) if k.startswith("lists.")}
        named = " ".join(ev.not_checked) + " " + " ".join(e["source"] for e in ev.errors)
        for spec in blocklists.LISTS:
            if spec.key in answered:
                continue
            self.assertIn(spec.name, named, "%s was neither answered, named, nor reported as failed"
                          % spec.key)


if __name__ == "__main__":
    unittest.main()


class WwwIsTheSameHostTests(unittest.TestCase):
    """The name is canonicalised to the apex before the lists are asked, so a list that
    carries only the www form has to match too. www.1086sss.com was line 26 of the live
    OpenPhish feed on 2027-01-01 and the field said listed: false."""

    spec = [s for s in blocklists.LISTS if s.key == "openphish"][0]

    def names(self, text):
        return blocklists._entries(self.spec, text)[1]

    def match(self, feed_line, indicator):
        from ioctrace.indicator import classify
        return blocklists._match(self.spec, set(), self.names(feed_line), classify(indicator))

    def test_a_feed_entry_with_www_matches_the_name_as_typed(self):
        self.assertEqual(self.match("https://www.1086sss.com/\n", "www.1086sss.com"),
                         "www.1086sss.com")

    def test_a_feed_entry_with_www_matches_the_apex(self):
        self.assertEqual(self.match("https://www.1086sss.com/\n", "1086sss.com"),
                         "www.1086sss.com")

    def test_a_feed_entry_with_www_matches_a_deeper_subdomain(self):
        self.assertEqual(self.match("https://www.evil.example/\n", "login.evil.example"),
                         "www.evil.example")

    def test_the_www_form_does_not_match_a_different_name(self):
        self.assertIsNone(self.match("https://www.evil.example/\n", "other.example"))
