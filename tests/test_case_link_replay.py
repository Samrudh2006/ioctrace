"""A link that opens a case replays it, because the replay is the claim the page makes.

The hero picture is a claim about what the console looks like, and the sentence that carries the claim is the
replay line. When ?case= was added to make the picture reproducible, the path rendered the verdict and stopped
there: the picture showed a verdict and no replay, which is the page's argument with the argument missing. So this
drives the real page over http (a file:// page cannot fetch its own case files) and requires the replay sentence.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
CASE = "bench/results/cases/live-8.8.8.8.json"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class CaseLinkTest(unittest.TestCase):
    def test_a_case_link_replays_what_it_loads(self):
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        try:
            import websocket
        except Exception:
            websocket = None
        if not chrome or not websocket:
            self.skipTest("no headless Chrome or no websocket client here, so the page could not be driven")
        with open(os.path.join(ROOT, CASE), encoding="utf-8") as handle:
            case = json.load(handle)
        stored = (case.get("verdict") or {}).get("score")
        port = 9481
        server = ThreadingHTTPServer(("127.0.0.1", port), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        profile = mkcase(prefix="cdp-caselink-")
        proc = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=%d" % (port + 1),
                                 "--no-sandbox", "--disable-gpu", "--window-size=1440,900",
                                 "--user-data-dir=" + profile, "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            targets = None
            for _ in range(40):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:%d/json" % (port + 1), timeout=10) as fh:
                        targets = json.load(fh)
                    break
                except Exception:
                    time.sleep(0.5)
            if not targets:
                self.skipTest("the browser never answered, so the page could not be driven")
            page = [t for t in targets if t["type"] == "page"][0]
            ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=120)
            counter = [0]

            def call(method, **params):
                counter[0] += 1
                ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
                while True:
                    message = json.loads(ws.recv())
                    if message.get("id") == counter[0]:
                        return message.get("result", {})

            def ev(expr):
                return call("Runtime.evaluate", expression=expr, returnByValue=True).get(
                    "result", {}).get("value")

            call("Page.enable")
            call("Runtime.enable")
            call("Page.navigate", url="http://127.0.0.1:%d/console.html?case=%s" % (port, CASE))
            text = None
            for _ in range(60):
                time.sleep(0.5)
                text = ev("(function(){var r=document.getElementById('replay-result');"
                          "return r&&!r.hasAttribute('hidden')?r.textContent:null;})()")
                if text:
                    break
            self.assertIsNotNone(text, "the case link rendered no replay sentence at all")
            self.assertIn("Replay matched", text,
                          "the case link rendered a verdict without replaying it: %r" % text)
            self.assertIn(str(stored), text, "the replay sentence does not name the stored score %r" % stored)
        finally:
            proc.terminate()
            proc.wait(timeout=20)
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
