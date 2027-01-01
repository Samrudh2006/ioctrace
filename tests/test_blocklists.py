"""A blocklist that is not a list must fail, not answer.

Every "listed" field in a case file is built from a downloaded text list, and the
answer "not listed" is a claim about the whole list. A URL that answers HTTP 200
with an HTML block page, a captcha wall or a "this feed has moved" notice parses to
zero entries, and zero entries means every indicator is absent - a clean-looking
answer built on nothing. These cases fix the refusal, and fix that a body is
checked before it is cached, because a page written to the cache is reused for six
hours.
"""

import json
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


class EveryEntryIsReachableTests(unittest.TestCase):
    """An entry the matcher can never reach is a silent miss, and the www row was exactly that.

    www.1086sss.com was line 26 of the live OpenPhish feed and the field said listed: false,
    because the name is canonicalised to its apex before the lists are asked and the walk from
    there only went up. These cases fix the whole class rather than the one spelling: for each
    list kind, an entry must be reachable from every way a person can hand the same site to the
    tool - as typed, with a www prefix, with a trailing dot, upper case, as a URL, and as a URL
    with a port.

    Measured on the five live lists on 2027-01-01 after the fix: 148,042 entries, no line
    dropped by the parser, and 4,252 sampled entries across six spellings with no misses.
    What this cannot decide: whether a list changes its spelling tomorrow. It measures the
    copies read that day, which is why it is a test over fixtures and a recorded measurement,
    not a one-off pass.
    """

    SPELLINGS = {
        "as typed": lambda n: n,
        "www prefixed": lambda n: "www." + n,
        "trailing dot": lambda n: n + ".",
        "upper case": lambda n: n.upper(),
        "as a URL": lambda n: "https://" + n + "/login?x=1",
        "as a URL with a port": lambda n: "https://" + n + ":8443/login",
    }

    FIXTURES = {
        "openphish": "https://evil.example/\nhttps://www.two.example/path\nhttps://sub.three.example/\n",
        "phishing_army": "evil.example\n*.wild.example\nwww.two.example\n",
    }

    def spec(self, key):
        return [s for s in blocklists.LISTS if s.key == key][0]

    def test_every_entry_is_reachable_from_every_spelling(self):
        from ioctrace.indicator import classify
        for key, text in self.FIXTURES.items():
            spec = self.spec(key)
            networks, names = blocklists._entries(spec, text)
            for name in names:
                for label, spell in self.SPELLINGS.items():
                    with self.subTest(list=key, entry=name, spelling=label):
                        hit = blocklists._match(spec, networks, names, classify(spell(name)))
                        self.assertIsNotNone(
                            hit, "%s: the entry %r is unreachable when the same site is given %s"
                                  % (key, name, label))

    def test_a_www_entry_is_reachable_when_the_name_is_stripped_to_its_apex(self):
        from ioctrace.indicator import classify
        spec = self.spec("openphish")
        networks, names = blocklists._entries(spec, "https://www.1086sss.com/\n")
        self.assertEqual(blocklists._match(spec, networks, names, classify("1086sss.com")),
                         "www.1086sss.com")

    def test_a_cidr_entry_is_reachable_from_an_address_inside_it(self):
        from ioctrace.indicator import classify
        spec = self.spec("spamhaus_drop")
        networks, names = blocklists._entries(spec, "1.10.16.0/20 ; SBL256894\n")
        for address in ("1.10.16.1", "1.10.31.254"):
            with self.subTest(address=address):
                self.assertEqual(blocklists._match(spec, networks, names, classify(address)),
                                 "1.10.16.0/20")


class TtlFollowsMeasuredRotationTests(unittest.TestCase):
    """A TTL is only as good as the rotation it was chosen against.

    OpenPhish and the Tor exit list were both measured hourly on 2027-01-01, and a six-hour TTL
    against an hourly list is six rotations of staleness - the defect that made a listed host
    read as unlisted. A list whose rotation has not been measured carries None, and this test
    says so instead of pretending the default was chosen.

    What it cannot decide: whether a list's rotation changes. It checks the TTL against the
    measured interval recorded beside it, not against the feed's behaviour today.
    """

    def test_every_measured_list_revalidates_well_inside_its_rotation(self):
        measured = [s for s in blocklists.LISTS if s.rotation_seconds]
        self.assertTrue(measured, "no list records a measured rotation")
        for spec in measured:
            with self.subTest(list=spec.key):
                self.assertLessEqual(spec.ttl_seconds, spec.rotation_seconds // 4,
                                     "%s reuses a copy for %ds against a measured rotation of %ds"
                                     % (spec.key, spec.ttl_seconds, spec.rotation_seconds))

    def test_the_unmeasured_lists_are_named_rather_than_assumed(self):
        unmeasured = sorted(s.key for s in blocklists.LISTS if not s.rotation_seconds)
        # Not a wish list: this is the set the note in docs/feed-rotation.md calls unmeasured.
        # A list moving out of it means its rotation was measured, and the doc moves with it.
        self.assertEqual(unmeasured, ["feodo_c2", "spamhaus_drop"])


class ARevalidatedCopyIsAsOldAsItsRevalidationTests(unittest.TestCase):
    """A 304 confirms the copy is current now, and the answer has to say so.

    Measured on 2027-01-02: a Tor copy fetched at 18:00:01Z and revalidated at 18:41:52Z still
    reported 18:00:01Z, so a reader saw a 42-minute-old answer on a copy the server had just
    confirmed. Both times are kept - the bytes are from the fetch - but the age is the
    revalidation.

    What this cannot decide: whether the server's 304 is truthful. That is the list's own
    statement about its copy, and the only check available is that a changed body comes back
    as 200 with the new bytes, which the rotation measurement watches.
    """

    def setUp(self):
        self.spec = [s for s in blocklists.LISTS if s.key == "openphish"][0]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"IOCTRACE_CACHE": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def seed(self):
        body, meta = blocklists._cache_paths(self.spec)
        with open(body, "w", encoding="utf-8") as fh:
            fh.write("https://evil.example/\n")
        with open(meta, "w", encoding="utf-8") as fh:
            json.dump({"url": self.spec.url, "final_url": self.spec.url,
                       "fetched_at": "2027-01-02T18:00:01Z",
                       "fetched_at_epoch": 1,  # long past any TTL
                       "last_modified": "Fri, 01 Jan 2027 17:51:47 GMT",
                       "bytes": 21}, fh)

    def test_a_304_keeps_the_bytes_and_records_the_revalidation(self):
        self.seed()
        not_modified = response(b"", status=304)
        with mock.patch.object(blocklists, "get", return_value=not_modified):
            payload = blocklists._fetch_list(self.spec, timeout=5, refresh=False)
        self.assertEqual(payload["text"], "https://evil.example/\n")
        self.assertIn("revalidated_at", payload["meta"])
        self.assertEqual(payload["meta"]["fetched_at"], "2027-01-02T18:00:01Z")
