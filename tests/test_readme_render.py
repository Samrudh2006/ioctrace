"""The README render guard must tell "unreachable" from "wrong".

It fetches remote images and a live link, so its verdict depends on other people's
hosts. A transient 5xx used to come back as a problem and turn check_all red with
no code change; a guard that goes red for the weather teaches people to re-run
rather than read. These cases pin the distinction, and pin that the skip is named
in the output instead of passing quietly.
"""

import io
import os
import sys
import unittest
import urllib.error
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_readme_render as guard  # noqa: E402


def http_error(code):
    return urllib.error.HTTPError("https://example.invalid/x.png", code, "err", {}, io.BytesIO(b""))


class Ok:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class TransientTests(unittest.TestCase):
    def setUp(self):
        # The retry pause is real time in production; here it is not.
        patcher = mock.patch.object(guard, "RETRY_PAUSE_SECONDS", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_server_error_that_recovers_is_not_a_problem(self):
        codes = [http_error(503), Ok()]

        def fake(req, timeout=None):
            outcome = codes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        net = guard.Net(offline=False)
        with mock.patch.object(guard.urllib.request, "urlopen", fake):
            self.assertEqual(net.status("https://example.invalid/x.png"), 200)
        self.assertEqual(net.unverified, [], "a recovered request must not be reported as unverified")

    def test_a_server_error_that_persists_is_unverified_and_named(self):
        def fake(req, timeout=None):
            raise http_error(503)

        net = guard.Net(offline=False)
        with mock.patch.object(guard.urllib.request, "urlopen", fake):
            code = net.status("https://example.invalid/x.png")
        self.assertEqual(code, 503)
        self.assertEqual(net.unverified, [("https://example.invalid/x.png", 503)],
                         "a persistent server error has to be recorded as unverified")

    def test_a_missing_file_is_still_a_problem(self):
        def fake(req, timeout=None):
            raise http_error(404)

        net = guard.Net(offline=False)
        with mock.patch.object(guard.urllib.request, "urlopen", fake):
            self.assertEqual(net.status("https://example.invalid/x.png"), 404)
        self.assertEqual(net.unverified, [])

    def test_no_network_is_a_skip_not_a_failure(self):
        def fake(req, timeout=None):
            raise urllib.error.URLError("no route to host")

        net = guard.Net(offline=False)
        with mock.patch.object(guard.urllib.request, "urlopen", fake):
            self.assertIsNone(net.status("https://example.invalid/x.png"))
        self.assertEqual(net.skipped, 1)


if __name__ == "__main__":
    unittest.main()
