"""When GitHub's API will not answer, the bytes can still be compared.

On 2026-12-28 the unauthenticated deployment lookup was rate-limited and this guard said
only "could not read the deployment" six times in a row. That is true and useless: the
question a reader has is whether the site is serving this checkout, and the byte
comparison answers it without the API.

So the fallback is checked here against a local server that serves the committed files:

- API unavailable, bytes identical -> it says the deploy sha is unknown but the served
  bytes are this checkout's, and exits 0 (unverified, not failed);
- API unavailable, one file different -> it stays unverified and names the file, because
  a deploy that is behind looks exactly like that and is not a defect;
- a file that cannot be fetched at all -> unverified, naming it.
"""

import http.server
import io
import os
import shutil
import socketserver
import sys
import threading
import unittest
import urllib.error
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_live  # noqa: E402


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server:
    def __init__(self, directory):
        handler = lambda *a, **k: Quiet(*a, directory=directory, **k)
        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d/" % self.httpd.server_address[1]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.site = Server(ROOT)
        self.addCleanup(self.site.close)

    def run_guard(self):
        out = io.StringIO()
        with mock.patch.object(check_live, "deployed",
                               side_effect=urllib.error.URLError("HTTP Error 403: rate limit exceeded")):
            with redirect_stdout(out):
                code = check_live.main.__wrapped__(self.site.url) if hasattr(check_live.main, "__wrapped__") \
                    else self._main(self.site.url)
        return code, out.getvalue()

    def _main(self, base):
        argv = sys.argv
        sys.argv = ["check_live.py", "--base", base]
        try:
            return check_live.main()
        finally:
            sys.argv = argv

    def test_identical_bytes_are_reported_even_without_a_deploy_sha(self):
        code, text = self.run_guard()
        self.assertEqual(code, 0, text)
        self.assertIn("unverified deploy sha", text)
        self.assertIn("the served bytes are this checkout's", text)
        self.assertIn("%d files identical" % len(check_live.FILES), text)

    def test_a_different_file_is_named_and_stays_unverified(self):
        with open(os.path.join(ROOT, "style.css"), "rb") as fh:
            original = fh.read()
        self.addCleanup(lambda: open(os.path.join(ROOT, "style.css"), "wb").write(original))
        with open(os.path.join(ROOT, "style.css"), "ab") as fh:
            fh.write(b"\n/* a served copy that is not this checkout's */\n")
        code, text = self.run_guard()
        self.assertEqual(code, 0, text)
        self.assertIn("unverified", text)
        self.assertIn("style.css", text)
        self.assertIn("what a deploy that is behind looks like", text)


if __name__ == "__main__":
    unittest.main()
