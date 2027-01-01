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
import json
import os
import re
import socketserver
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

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


class ASteadilyRefusingSourceIsNotAskedTwiceTests(unittest.TestCase):
    """A source that refuses every ask is not worth a second ask 1.5 s later.

    Measured on 2027-01-02: Cert Spotter answered 1 of 10 asks and the nine refusals each cost
    1.5 s of pause plus a second request that also refused - the retry succeeded 0 of 9 times.
    That pause was 74% of a median run. The record used to decide this is the breaker's own
    per-source history; the breaker's skip stays off, because skipping the ask cost four
    detections in fifty when it was measured.

    What this cannot decide: whether the source would have answered this particular time. That is
    why the first ask is never skipped and why the collector still records the refusal.
    """

    def setUp(self):
        self._servers = []
        self._pause = base.RETRY_PAUSE
        base.RETRY_PAUSE = 0.05
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = os.path.join(self.tmp.name, "breaker.json")
        patcher = mock.patch.dict(os.environ, {"IOCTRACE_BREAKER_STATE": self.state})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        base.RETRY_PAUSE = self._pause
        for server in self._servers:
            server.shutdown()
            server.server_close()

    def _serve(self, recorder):
        server = serve(recorder)
        self._servers.append(server)
        return "http://127.0.0.1:%d/x" % server.server_address[1]

    def _record(self, answered, asked, refusals):
        with open(self.state, "w", encoding="utf-8") as fh:
            json.dump({"sources": {"ct": {"answered": answered, "asked": asked, "refusals": refusals}}}, fh)

    def test_a_steadily_refusing_source_is_asked_once_and_says_why(self):
        self._record(answered=6, asked=25, refusals=19)
        rec = Recorder([429, 429])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True, source_key="ct")
        self.assertEqual(resp.status, 429)
        self.assertEqual(len(rec.seen), 1, "a steadily refusing source must not be asked twice")
        self.assertIn("refused 19 in a row", resp.not_retried)

    def test_a_source_that_answers_still_gets_its_second_ask(self):
        self._record(answered=66, asked=75, refusals=0)
        rec = Recorder([429, 200])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True, source_key="rdap")
        self.assertEqual(resp.status, 200)
        self.assertEqual(len(rec.seen), 2)

    def test_a_source_with_no_record_keeps_the_old_behaviour(self):
        rec = Recorder([429, 429])
        resp = base.get(self._serve(rec), timeout=6, allow_private=True, source_key="geo")
        self.assertEqual(len(rec.seen), 2, "no record is not a reason to stop asking")
        self.assertEqual(resp.retried_after, 429)

    def test_a_refusal_that_is_not_retried_is_still_recorded_by_the_collector(self):
        """The condition on this change: a source that refused must say so, not fall silent."""
        from ioctrace.evidence import Evidence
        from ioctrace.indicator import classify
        from ioctrace.sources import ct

        ind = classify("example.com")
        ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
        refused = base.Response(url="https://api.certspotter.com/v1/issuances",
                                final_url="https://api.certspotter.com/v1/issuances",
                                status=429, headers={}, body=b'{"code": "rate_limited"}',
                                fetched_at="2027-01-02T00:00:00Z", truncated=False)
        refused.not_retried = "ct has refused 19 in a row"
        with mock.patch.object(ct, "get", return_value=refused):
            ct.collect(ev, ind, timeout=6)
        self.assertTrue(ev.errors, "a refused source left no record of the refusal")
        self.assertIn("429", json.dumps(ev.errors))
