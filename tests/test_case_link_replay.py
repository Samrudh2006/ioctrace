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
        # Port 0, not 9481: a fixed port is a port some other run already holds. This test went red
        # about one run in three across the matrix on 2 January, and the failure named nothing but an
        # unclosed socket and "Address already in use" - two runs of the suite, or a browser left by the
        # previous one, collided on the same number. The kernel assigns now, and the port used for the
        # page is read back from the server it assigned.
        server = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        profile = mkcase(prefix="cdp-caselink-")
        # The debugger port is 0 as well, and Chrome writes the one it took into the profile's
        # DevToolsActivePort file. A second fixed port was the same fault twice.
        proc = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=0",
                                 "--no-sandbox", "--disable-gpu", "--window-size=1440,900",
                                 "--user-data-dir=" + profile, "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ws = None
        try:
            targets = None
            active = os.path.join(profile, "DevToolsActivePort")
            debug_port = None
            for _ in range(60):
                if debug_port is None and os.path.exists(active):
                    with open(active, encoding="utf-8") as fh:
                        first = fh.readline().strip()
                    debug_port = int(first) if first.isdigit() else None
                if debug_port is not None:
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:%d/json" % debug_port,
                                                    timeout=10) as fh:
                            targets = json.load(fh)
                        break
                    except Exception:
                        pass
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
            if ws is not None:
                # The connection to the browser is a socket too, and it was the one the warning named
                # after the listening socket was closed: fd=4 with a peer address, one per run.
                ws.close()
            proc.terminate()
            proc.wait(timeout=20)
            server.shutdown()
            # Closing the listening socket as well as stopping the loop: shutdown() ends serve_forever
            # and leaves the socket open, which is where the two "unclosed <socket.socket fd=...>"
            # ResourceWarnings in the landing gate's captured output came from.
            server.server_close()


if __name__ == "__main__":
    unittest.main()
