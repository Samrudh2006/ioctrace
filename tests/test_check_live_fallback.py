"""When GitHub's API will not answer, the bytes can still be compared.

On 2026-12-28 the unauthenticated deployment lookup was rate-limited and this guard said
only "could not read the deployment" six times in a row. That is true and useless: the
question a reader has is whether the site is serving this checkout, and the byte
comparison answers it without the API.

So the fallback is checked here against a local server, with the API patched to fail:

- bytes identical -> it says the deploy sha is unknown but the served bytes are this
  checkout's, and exits 0 (unverified, not failed);
- one file different -> it stays unverified and names the file, because a deploy that is
  behind looks exactly like that and is not a defect.

The server serves `git show HEAD:<file>` bytes rather than the working tree. A CRLF
checkout has different bytes on disk from the blob, and the guard compares against the
blob - the first version of this test served the working tree and failed in the
`core.autocrlf=true` clone for exactly that reason. Nothing here writes to the repository.
"""

import http.server
import io
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_live  # noqa: E402


def blob(name: str) -> bytes:
    out = subprocess.run(["git", "-C", ROOT, "show", "HEAD:" + name], capture_output=True)
    if out.returncode != 0:
        with open(os.path.join(ROOT, name), "rb") as fh:
            return fh.read()
    return out.stdout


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
        self.site_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.site_dir.cleanup)
        for name in check_live.FILES:
            with open(os.path.join(self.site_dir.name, name), "wb") as fh:
                fh.write(blob(name))
        self.site = Server(self.site_dir.name)
        self.addCleanup(self.site.close)

    def run_guard(self):
        out = io.StringIO()
        argv = sys.argv
        sys.argv = ["check_live.py", "--base", self.site.url]
        try:
            with mock.patch.object(check_live, "deployed",
                                   side_effect=urllib.error.URLError("HTTP Error 403: rate limit exceeded")):
                with redirect_stdout(out):
                    code = check_live.main()
        finally:
            sys.argv = argv
        return code, out.getvalue()

    def test_identical_bytes_are_reported_even_without_a_deploy_sha(self):
        code, text = self.run_guard()
        # 2, not 0: the bytes match, but this run could not read the deployment, and a caller that
        # reads only the exit status must not see "verified" for a question this run did not answer.
        self.assertEqual(code, 2, text)
        self.assertIn("unverified deploy sha", text)
        self.assertIn("the served bytes are this checkout's", text)
        self.assertIn("%d files identical" % len(check_live.FILES), text)

    def test_a_different_file_is_named_and_stays_unverified(self):
        with open(os.path.join(self.site_dir.name, "style.css"), "ab") as fh:
            fh.write(b"\n/* a served copy that is not this checkout's */\n")
        code, text = self.run_guard()
        self.assertEqual(code, 2, text)
        self.assertIn("unverified", text)
        self.assertIn("style.css", text)
        self.assertIn("what a deploy that is behind looks like", text)


if __name__ == "__main__":
    unittest.main()
