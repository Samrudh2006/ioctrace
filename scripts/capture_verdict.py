#!/usr/bin/env python3
"""Capture the console's verdict card from a committed case, at the two widths the page shows.

The landing page's hero pictures are a claim about what the console looks like. They were captured by hand until
now, which is why a palette change left them showing inks the console no longer uses and the only way to put them
right was another hand capture. This does it from the repository: it opens the console with ?case=<a committed
case file>, waits for the verdict card, and writes the element's own box at 1440 and at 390, quantised the way
docs/img/README.md says.

    python3 scripts/capture_verdict.py                        # both widths, the committed 8.8.8.8 case
    python3 scripts/capture_verdict.py --case cases/example-com.json --out docs/img/console-verdict

Exit 0 written, 1 a picture could not be taken, 3 cannot decide (no headless Chrome or no websocket client).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# (viewport width, viewport height, filename suffix, window width, window height). The window is the framing the
# landing page already showed: a fixed window over the console's column, not the element's own box, so the picture
# is the same picture at the same size as the one it replaces.
WIDTHS = ((1440, 900, "", 1250, 890), (390, 844, "-390", 335, 588))


def capture(chrome, ws_client, page_url, width, height, out_path, port, window_w, window_h):
    profile = mkcase(prefix="cdp-verdict-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox", "--disable-gpu",
         "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile, "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        targets = None
        for _ in range(40):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json" % port, timeout=10) as fh:
                    targets = json.load(fh)
                break
            except Exception:
                time.sleep(0.5)
        if not targets:
            return "the browser never answered on port %d" % port
        page = [t for t in targets if t["type"] == "page"][0]
        ws = ws_client.create_connection(page["webSocketDebuggerUrl"], timeout=120)
        counter = [0]

        def call(method, **params):
            counter[0] += 1
            ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
            while True:
                message = json.loads(ws.recv())
                if message.get("id") == counter[0]:
                    return message.get("result", {})

        def ev(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True).get("result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
        call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        call("Page.navigate", url=page_url)
        box = None
        for _ in range(60):
            time.sleep(0.5)
            # The framing the page already had: the console's main column, a fixed window from just above the
            # verdict card down through the evidence table, at the width the column has on this viewport. A card
            # alone was a different picture from the one the landing page shows, and the hero is a claim about
            # the console, not about one card.
            box = ev("(function(){var v=document.getElementById('verdict');"
                     "if(!v||v.hasAttribute('hidden'))return null;"
                     "var r=v.getBoundingClientRect();"
                     "var wrap=v.closest('.wrap')||document.body;var w=wrap.getBoundingClientRect();"
                     "var left=Math.max(0,Math.round(w.x+(w.width-%d)/2));"
                     "return r.width>100?{x:left,y:r.top-33,w:%d,h:%d}:null;})()"
                     % (window_w, window_w, window_h))
            if box:
                break
        if not box:
            return "the verdict card never rendered at %d px" % width
        shot = call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                    clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1})
        data = base64.b64decode(shot.get("data", ""))
        if len(data) < 10000:
            return "the screenshot came back at %d bytes" % len(data)
        with open(out_path, "wb") as handle:
            handle.write(data)
        return None
    finally:
        proc.terminate()
        proc.wait(timeout=20)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(root: str, port: int):
    """Serve the repository over http: a file:// page cannot fetch its own case files, and the console does."""
    handler = lambda *a, **k: Quiet(*a, directory=root, **k)  # noqa: E731
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def quantise(path: str) -> None:
    from PIL import Image
    image = Image.open(path).convert("RGB")
    image.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE).save(path, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--case", default="bench/results/cases/live-8.8.8.8.json")
    parser.add_argument("--out", default="docs/img/console-verdict-8.8.8.8")
    parser.add_argument("--port", type=int, default=9471)
    args = parser.parse_args()
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client  # noqa: F401
    except Exception:
        ws_client = None
    if not chrome or not ws_client:
        print("capture: cannot decide - %s" % ("no headless Chrome" if not chrome
                                               else "no websocket client (pip install websocket-client)"),
              file=sys.stderr)
        return 3
    server = serve(ROOT, args.port + 10)
    page_url = "http://127.0.0.1:%d/console.html?case=%s" % (args.port + 10, args.case)
    for index, (width, height, suffix, window_w, window_h) in enumerate(WIDTHS):
        out_path = os.path.join(ROOT, args.out + suffix + ".png")
        problem = capture(chrome, ws_client, page_url, width, height, out_path, args.port + index,
                          window_w, window_h)
        if problem:
            print("capture: %s" % problem, file=sys.stderr)
            return 1
        quantise(out_path)
        print("capture: %s at %dx%d, %d bytes" % (os.path.relpath(out_path, ROOT), width, height,
                                                  os.path.getsize(out_path)))
    server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
