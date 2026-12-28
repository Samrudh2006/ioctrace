"""A throttled source is retried once on the command line too, not only in the browser.

The gap this closes: the page's fetch layer retried a 429 or 503 once after a 1.5 s
pause, and the command line did not. For the same indicator in the same minute the
browser could carry a field where the CLI recorded a source error, so two runs of "the
same tool" disagreed about a fact neither had changed.

The retry is sized to fit inside the caller's own timeout, because a collector is
abandoned after 8 s and one 6 s request plus a pause plus another 6 s request would not
fit: it happens only when the refusal arrived within the first half of the timeout, and
the second attempt gets what is left after the pause. A refusal that comes back too late
is reported as the answer, with the reason kept on the response.
"""

import http.server
import os
import re
import socketserver
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.sources import base  # noqa: E402

socketserver.TCPServer.allow_reuse_address = True


class Recorder:
    """What the server saw: how many requests, and what it was told to answer."""

    def __init__(self, statuses, delay_first=0.0):
        self.statuses = list(statuses)
        self.delay_first = delay_first
        self.seen = []

    def next_status(self, index):
        if index < len(self.statuses):
            return self.statuses[index]
        return self.statuses[-1]


def serve(recorder):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server's spelling
            index = len(recorder.seen)
            recorder.seen.append(self.path)
            if index == 0 and recorder.delay_first:
                time.sleep(recorder.delay_first)
            status = recorder.next_status(index)
            body = b'{"code": "rate_limited", "message": "slow down"}' if status >= 400 else b'{"ok": true}'
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class RetryParityTests(unittest.TestCase):
    def setUp(self):
        self._servers = []
        # The pause is a real 1.5 s in the tool; the tests shrink it so the suite does not
        # spend that twice per case. The rule under test is the sizing, not the number.
        self._pause = base.RETRY_PAUSE
        base.RETRY_PAUSE = 0.2

    def tearDown(self):
        base.RETRY_PAUSE = self._pause
        for server in self._servers:
            server.shutdown()
            server.server_close()

    def _serve(self, recorder):
        server = serve(recorder)
        self._servers.append(server)
        return "http://127.0.0.1:%d/x" % server.server_address[1]

    def test_a_429_is_retried_once_and_the_second_answer_is_used(self):
        rec = Recorder([429, 200])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.retried_after, 429)
        self.assertEqual(len(rec.seen), 2, "the source was not asked a second time")
        self.assertEqual(resp.json(), {"ok": True})

    def test_a_503_is_retried_too(self):
        rec = Recorder([503, 200])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.retried_after, 503)
        self.assertEqual(len(rec.seen), 2)

    def test_a_second_refusal_is_the_answer(self):
        rec = Recorder([429, 429])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertEqual(resp.status, 429)
        self.assertEqual(resp.retried_after, 429, "the retry happened and also refused")
        self.assertEqual(len(rec.seen), 2)
        self.assertIn("rate_limited", base.refusal_text(resp))

    def test_a_late_refusal_is_not_retried_and_says_why(self):
        rec = Recorder([429, 200], delay_first=4.0)
        resp = base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertEqual(resp.status, 429)
        self.assertEqual(resp.retried_after, 0)
        self.assertEqual(len(rec.seen), 1, "a late refusal must not be asked again")
        self.assertIn("would not fit", resp.not_retried)
        # The elapsed time is the time it actually took, so pinning the digit made
        # this test a load detector: a loaded macOS or Windows runner answered in
        # 4.1 s and the suite went red on a claim that was still true. What matters
        # is that the message carries the real elapsed time and the real budget, and
        # that the elapsed time is the delay that was injected plus overhead.
        match = re.search(r"after (\d+\.\d) s of a (\d+) s request", resp.not_retried)
        self.assertIsNotNone(match, resp.not_retried)
        elapsed, budget = float(match.group(1)), int(match.group(2))
        self.assertEqual(budget, 6)
        self.assertGreaterEqual(elapsed, 4.0, "the elapsed time cannot be shorter than the delay")
        self.assertLess(elapsed, 5.0, "the elapsed time must be measured, not a constant")

    def test_a_status_that_is_not_a_refusal_is_not_retried(self):
        rec = Recorder([404])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertEqual(resp.status, 404)
        self.assertEqual(resp.retried_after, 0)
        self.assertEqual(resp.not_retried, "")
        self.assertEqual(len(rec.seen), 1)

    def test_the_retry_cannot_outlast_the_timeout_it_was_given(self):
        # A 429 at once, then a second attempt: the whole call must still finish inside
        # the timeout the caller asked for, or the 8 s collector deadline would be
        # exceeded by a request given 6 s.
        rec = Recorder([429, 200])
        started = time.monotonic()
        base.get(self._serve(rec), timeout=6, allow_private=True)
        self.assertLess(time.monotonic() - started, 6.0)


if __name__ == "__main__":
    unittest.main()
