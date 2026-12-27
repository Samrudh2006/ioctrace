"""Bounds that must name themselves.

Every limit in this repository either says when it is hit or is proved not to
truncate anything. The page's side of that is checked in the browser harness; this
file checks the command line's, where a limit that stays quiet can turn a real
answer into a clean-looking one:

- a blocklist body cut at its byte bound would report every entry past the cut as
  absent, so the truncation must be refused rather than parsed;
- a collector that raises inside its thread must leave a source error behind, not
  only a traceback on stderr;
- an error string cut at 300 characters must say it was cut.
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402
from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.sources import blocklists  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402


class TruncatedBodyTests(unittest.TestCase):
    def test_a_cut_list_is_refused_rather_than_parsed(self):
        cut = Response(url="https://example.invalid/list.txt", final_url="https://example.invalid/list.txt",
                       status=200, headers={}, body=b"203.0.113.9\n", fetched_at="2026-12-27T19:00:00Z",
                       truncated=True)
        spec = blocklists.LISTS[0]
        with tempfile.TemporaryDirectory() as cache, \
                mock.patch.dict(os.environ, {"IOCTRACE_CACHE": cache}), \
                mock.patch.object(blocklists, "get", return_value=cut):
            with self.assertRaises(RuntimeError) as caught:
                blocklists._fetch_list(spec, timeout=5, refresh=True)
        self.assertIn("partial list is not parsed", str(caught.exception))

    def test_a_complete_response_is_not_marked_cut(self):
        self.assertFalse(Response(url="u", final_url="u", status=200, headers={}, body=b"x",
                                  fetched_at="2026-12-27T19:00:00Z").truncated)


class CollectorFailureTests(unittest.TestCase):
    def test_a_collector_that_raises_leaves_a_source_error(self):
        def explodes(buffer, ind, timeout):
            raise ValueError("a parse this collector never guarded")

        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        err = io.StringIO()
        with redirect_stderr(err):
            cli._run_collector(ev, "dns", explodes, None, 5, 2.0, "https://example.invalid/dns")
        self.assertEqual(len(ev.errors), 1, ev.errors)
        self.assertIn("collector raised ValueError", ev.errors[0]["error"])
        self.assertEqual(ev.errors[0]["source"], "dns")


class ErrorTextTests(unittest.TestCase):
    def test_a_cut_error_says_it_was_cut(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.fail("rdap", "https://example.invalid", "x" * 900)
        self.assertIn("cut from 900 characters", ev.errors[0]["error"])

    def test_a_short_error_is_untouched(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        ev.fail("rdap", "https://example.invalid", "HTTP 404")
        self.assertEqual(ev.errors[0]["error"], "HTTP 404")


if __name__ == "__main__":
    unittest.main()


class BoundsCountTests(unittest.TestCase):
    """The README's bound counts are a copy of a figure `bounds.json` owns.

    Three numbers in one sentence - how many bounds there are, how many name
    themselves when hit, how many are display only and how many cut nothing - and
    each of them drifts the moment a bound is added. Reading all of them from the
    registry is the only way the sentence stays true.
    """

    def test_the_readme_counts_are_the_registry_counts(self):
        import collections
        import json
        import re

        with open(os.path.join(ROOT, "bounds.json"), encoding="utf-8") as fh:
            bounds = json.load(fh)["bounds"]
        counts = collections.Counter(b["status"] for b in bounds)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        stated = re.search(r"\*\*(\d+) bounds, (\d+) named when hit, (\d+) display only, (\d+) that cut nothing\*\*", readme)
        self.assertIsNotNone(stated, "README no longer states the bound counts this check reads")
        got = tuple(int(n) for n in stated.groups())
        want = (len(bounds), counts["named"], counts["display"], counts["no-cut"])
        self.assertEqual(got, want,
                         "README says %s bounds, bounds.json holds %s" % (got, want))
