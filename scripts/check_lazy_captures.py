#!/usr/bin/env python3
"""A capture below the fold is not fetched until a reader reaches it, and is fetched then.

The page carries two product captures: one in the hero, one in the limits section far below it.
Both used to be fetched on load, so a reader on a phone downloaded 179 KB of picture they might
never scroll to - more than half the page's weight. The second now carries loading="lazy".

This guard proves all three halves, in a browser rather than by reading the attribute, at a
desktop viewport and a phone one:

  * every capture whose box starts below the first viewport is not requested before any scroll,
    and no capture inside the first viewport is lazy (that would defer the picture a reader sees
    first);
  * the box reserves the picture's height before it arrives, so the page does not jump when a
    lazy capture loads - deferring a capture without reserving its space just moves the cost to
    the reader who scrolls. The phone captures are a different shape from the desktop ones, so
    this is measured at both widths;
  * scrolling it into view loads it, with a real natural size, and the bytes it costs are
    reported (a lazy image that never arrives is a picture the page silently drops).

    python3 scripts/check_lazy_captures.py
    python3 scripts/check_lazy_captures.py --page /tmp/index.html
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

import chrome_launch
from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTHS = ((1440, 900), (390, 844))   # a desktop viewport and a phone one
SHIFT = 2                            # px of tolerance between the reserved box and the loaded one


def check_width(chrome: str, ws_client, url: str, width: int, height: int, port: int):
    """Measure one viewport. Returns (problems, image count, deferred count, deferred bytes)."""
    profile = mkcase(prefix="cdp-lazy-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    events, shapes = [], []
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
            return None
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
                events.append(message)

        def ev(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True).get(
                "result", {}).get("value")

        def pump(seconds):
            end = time.time() + seconds
            ws.settimeout(0.4)
            while time.time() < end:
                try:
                    events.append(json.loads(ws.recv()))
                except Exception:
                    pass
            ws.settimeout(120)

        call("Page.enable")
        call("Runtime.enable")
        call("Network.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        pump(2.0)

        shapes = json.loads(ev("""JSON.stringify(Array.prototype.map.call(document.images, function (i, n) {
            var r = i.getBoundingClientRect();
            return {i: n, src: i.currentSrc || i.src, top: Math.round(r.top + window.scrollY),
                    loading: i.loading, loaded: i.complete && i.naturalWidth > 0,
                    box: [Math.round(r.width), Math.round(r.height)],
                    w: i.naturalWidth, h: i.naturalHeight};
        }))"""))
        if not shapes:
            return ["the page carries no image, so there is nothing to defer"], 0, 0, 0

        def requested():
            return [e["params"]["request"]["url"] for e in events
                    if e.get("method") == "Network.requestWillBeSent"]

        def bytes_for(name):
            ids, total = {}, 0
            for event in events:
                if event.get("method") == "Network.responseReceived":
                    if name in event["params"]["response"]["url"]:
                        ids[event["params"]["requestId"]] = True
                elif (event.get("method") == "Network.loadingFinished"
                      and event["params"]["requestId"] in ids):
                    total += event["params"].get("encodedDataLength", 0)
            return total

        def find(index):
            """Look the capture up by position: a <picture> swaps currentSrc at phone width, so a
            filename that matched before the load may not match after it."""
            return """(function () {
                var img = document.images[%d];
                if (!img) return null;
                var r = img.getBoundingClientRect();
                return {complete: img.complete && img.naturalWidth > 0,
                        src: img.currentSrc || img.src,
                        box: [Math.round(r.width), Math.round(r.height)]};
            })()""" % index

        below = [s for s in shapes if s["top"] >= height]
        before = requested()
        problems = []
        for shape in below:
            name = shape["src"].split("/")[-1]
            if any(name in u for u in before):
                problems.append("%dpx: %s starts at y=%d, below the %dpx first viewport, and was "
                                "fetched before any scroll" % (width, name, shape["top"], height))
            if shape["loading"] != "lazy":
                problems.append("%dpx: %s starts below the first viewport but is not lazy"
                                % (width, name))
            if shape["box"][1] <= 0:
                problems.append("%dpx: %s reserves no height before it loads (box %dx%d), so the "
                                "page grows by the picture's height when it arrives and everything "
                                "below it jumps" % (width, name, shape["box"][0], shape["box"][1]))
        for shape in shapes:
            if shape["top"] < height and shape["loading"] == "lazy":
                problems.append("%dpx: %s starts at y=%d, inside the %dpx first viewport, and is "
                                "lazy: the picture a reader sees first is now fetched late"
                                % (width, shape["src"].split("/")[-1], shape["top"], height))

        deferred = 0
        for shape in below:
            name = shape["src"].split("/")[-1]
            ev("""(function () {
                var img = document.images[%d];
                if (img) img.scrollIntoView({block: 'center'});
            })()""" % shape["i"])
            loaded = None
            for _ in range(30):
                pump(0.3)
                loaded = ev(find(shape["i"]))
                if loaded and loaded["complete"]:
                    break
            if not loaded or not loaded["complete"]:
                problems.append("%dpx: %s never loaded after scrolling it into view, so a reader "
                                "who scrolls to it sees nothing" % (width, name))
                continue
            deferred += bytes_for((loaded.get("src") or name).split("/")[-1])
            jump = loaded["box"][1] - shape["box"][1]
            if abs(jump) > SHIFT:
                problems.append("%dpx: %s reserved %dpx of height and became %dpx when it loaded, "
                                "a %dpx jump" % (width, name, shape["box"][1], loaded["box"][1], jump))
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
    return problems, len(shapes), len(below), deferred


def decide(page_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("lazy captures: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    url = "file://" + os.path.abspath(page_path)
    problems, images, deferred_count, deferred_bytes = [], 0, 0, 0
    for index, (width, height) in enumerate(WIDTHS):
        # One launch that does not come up is an environment fault, not a fault in the captures, and
        # the retry lives in one module so sixteen guards do not each carry a copy of it.
        measured = chrome_launch.retry(
            lambda p: check_width(chrome, ws_client, url, width, height, p), 9391 + index,
            announce=lambda line: print("lazy captures: " + line, file=sys.stderr))
        if measured is None:
            print("lazy captures: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        found, count, below, cost = measured
        problems += found
        images += count
        deferred_count += below
        deferred_bytes += cost

    if problems:
        for problem in problems:
            print("LAZY: %s" % problem, file=sys.stderr)
        print("LAZY: %d problem(s) across %d image(s) at %d width(s), %d of them below a first "
              "viewport" % (len(problems), images, len(WIDTHS), deferred_count), file=sys.stderr)
        return 1
    print("lazy captures: %d image(s) at %d width(s), %d of them start below the first viewport, "
          "none was requested before a scroll, each reserves its height before it loads and "
          "loaded when scrolled into view (%d bytes kept off the first load)"
          % (images, len(WIDTHS), deferred_count, deferred_bytes))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=None)
    args = parser.parse_args()
    return decide(args.page or os.path.join(ROOT, "index.html"))


if __name__ == "__main__":
    raise SystemExit(main())
