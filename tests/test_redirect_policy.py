"""A fetch goes where this tool decided it may go, or it does not happen.

The exposure this closes: `webtls` fetches `https://{indicator host}/`, and the
indicator is hostile by definition. A page there could answer 302 to a plain-HTTP
address on the analyst's own machine - no certificate needed - and the tool would
fetch it and write fragments of it into a case file the analyst shares. A decision
about the original host is not a decision about the final one.

So: http(s) only, a public address only (checked on the address actually resolved, not
on the name), the same host unless the caller asked otherwise, and every hop recorded.
A refusal is a source error with its reason and the chain - never an empty answer.
"""

import http.server
import os
import socketserver
import sys
import threading
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.sources import base, webtls  # noqa: E402


socketserver.TCPServer.allow_reuse_address = True


def serve(handler, port=0):
    """Bind an ephemeral port: two test runs in a row must not fight over a number."""
    server = socketserver.TCPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


PORTS = {"redirect": 0, "other": 0}


class Other(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<html><title>the other host</title></html>")

    def log_message(self, *args):
        pass


class Redirects(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/off-host":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:%d/landing" % PORTS["other"])
            self.end_headers()
        elif self.path == "/same-host":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:%d/landing" % PORTS["redirect"])
            self.end_headers()
        elif self.path == "/landing":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"landed")
        elif self.path == "/loop":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:%d/loop" % PORTS["redirect"])
            self.end_headers()
        elif self.path == "/401":
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="analyst"')
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"no such thing")

    def log_message(self, *args):
        pass


REDIRECT_PORT = 0
OTHER_PORT = 0


class TargetRefusalTests(unittest.TestCase):
    def test_a_loopback_address_is_refused_before_anything_connects(self):
        with self.assertRaises(base.FetchRefused) as caught:
            base.check_target("http://127.0.0.1:1/")
        self.assertIn("not a public address", str(caught.exception))

    def test_a_name_that_resolves_to_loopback_is_refused(self):
        with self.assertRaises(base.FetchRefused):
            base.check_target("http://localhost:1/")

    def test_the_metadata_address_is_refused(self):
        with self.assertRaises(base.FetchRefused) as caught:
            base.check_target("http://169.254.169.254/latest/meta-data/")
        self.assertIn("169.254.169.254", str(caught.exception))

    def test_a_non_http_scheme_is_refused(self):
        with self.assertRaises(base.FetchRefused) as caught:
            base.check_target("ftp://example.com/file")
        self.assertIn("not an http(s) URL", str(caught.exception))

    def test_a_private_address_can_be_allowed_for_a_test_server(self):
        base.check_target("http://127.0.0.1:1/", allow_private=True)  # does not raise


class RedirectPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = serve(Other)
        cls.a = serve(Redirects)
        cls.other_port = cls.b.server_address[1]
        cls.port = cls.a.server_address[1]
        PORTS["other"] = cls.other_port
        PORTS["redirect"] = cls.port

    @classmethod
    def tearDownClass(cls):
        cls.a.shutdown()
        cls.b.shutdown()

    def test_leaving_the_host_it_asked_about_is_refused(self):
        with self.assertRaises(base.FetchRefused) as caught:
            base.get("http://127.0.0.1:%d/off-host" % self.port, timeout=5, allow_private=True)
        self.assertIn("not the host it was asked about", str(caught.exception))
        self.assertEqual(len(caught.exception.hops), 1)

    def test_a_same_host_redirect_is_followed_and_recorded(self):
        response = base.get("http://127.0.0.1:%d/same-host" % self.port, timeout=5, allow_private=True)
        self.assertEqual(response.status, 200)
        self.assertEqual(response.body, b"landed")
        self.assertEqual(len(response.hops), 1)
        self.assertEqual(response.hops[0]["status"], 302)
        self.assertIn("/landing", response.hops[0]["to"])

    def test_a_caller_that_asks_may_leave_the_host_and_the_chain_is_kept(self):
        response = base.get("http://127.0.0.1:%d/off-host" % self.port, timeout=5,
                            allow_private=True, allow_cross_host=True)
        self.assertEqual(response.status, 200)
        self.assertIn(b"the other host", response.body)
        self.assertEqual(len(response.hops), 1)
        self.assertIn("127.0.0.1:%d" % self.other_port, response.hops[0]["to"])

    def test_a_loop_reads_as_a_loop(self):
        with self.assertRaises(base.FetchRefused) as caught:
            base.get("http://127.0.0.1:%d/loop" % PORTS["redirect"], timeout=5,
                     allow_private=True, allow_cross_host=True)
        self.assertIn("reads as a loop", str(caught.exception))
        self.assertGreaterEqual(len(caught.exception.hops), base.MAX_REDIRECTS)

    def test_an_error_response_keeps_its_status_and_headers(self):
        response = base.get("http://127.0.0.1:%d/401" % self.port, timeout=5, allow_private=True)
        self.assertEqual(response.status, 401)
        self.assertEqual(response.headers.get("www-authenticate"), 'Basic realm="analyst"')


class WebTlsEvidenceTests(unittest.TestCase):
    def test_the_challenge_and_the_chain_land_in_the_case_file(self):
        response = base.Response(
            url="https://example.com/", final_url="https://example.com/", status=401,
            headers={"www-authenticate": 'Basic realm="admin"'},
            body=b"<html></html>", fetched_at="2026-12-28T00:00:00Z",
            hops=[{"from": "http://example.com/", "status": 301, "to": "https://example.com/"}])
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        with mock.patch.object(webtls, "get", return_value=response):
            webtls._http(ev, "example.com", 5)
        self.assertEqual(ev.get("web.auth_challenge"), 'Basic realm="admin"')
        self.assertEqual(ev.get("web.redirect_chain"),
                         ["http://example.com/ -> https://example.com/ (301)"])

    def test_the_tls_check_refuses_a_host_that_resolves_to_loopback(self):
        ev = Evidence(indicator="localhost", kind="domain", host="localhost")
        webtls._tls(ev, "localhost", 5)
        self.assertEqual(len(ev.errors), 1)
        self.assertIn("not a public address", ev.errors[0]["error"])


class PageFetchTests(unittest.TestCase):
    """The page's own fetch path, which cannot use the policy above.

    A browser follows redirects itself and the Fetch API does not expose the hops, so the
    page cannot refuse an off-origin hop the way the command line does. What it can do is
    send nothing of the visitor's with the request, and this is a text check on that: the
    two options are in the one call that makes every page request. It is weaker than the
    tests above - it reads the source, it does not run a browser - and it is here because
    the alternative is no check at all.
    """

    def test_the_page_sends_no_credentials_and_no_referrer(self):
        with open(os.path.join(ROOT, "collect.js"), encoding="utf-8") as fh:
            source = fh.read()
        call = source[source.index("await fetch(url, {"):]
        call = call[:call.index("});")]
        self.assertIn('credentials: "omit"', call)
        self.assertIn('referrerPolicy: "no-referrer"', call)


if __name__ == "__main__":
    unittest.main()
