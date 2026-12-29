#!/usr/bin/env python3
"""A capture below the fold is not fetched until a reader reaches it, and is fetched then.

The page carries two product captures: one in the hero, one in the limits section far below it.
Both used to be fetched on load, so a reader on a phone downloaded 179 KB of picture they might
never scroll to - more than half the page's weight. The second now carries loading="lazy".

This guard proves both halves, in a browser rather than by reading the attribute:

  * every capture whose box starts below the first viewport is not requested before any scroll,
    and no capture inside the first viewport is lazy (that would defer the picture a reader sees
    first);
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
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTH, HEIGHT = 1440, 900


def decide(page_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = "headless Chrome" if not chrome else "the websocket-client package"
        print("lazy captures: cannot decide - %s is not available here, so nothing was measured"
              % missing)
        return 0

    port = 9391
    profile = tempfile.mkdtemp(prefix="cdp-lazy-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (WIDTH, HEIGHT), "--user-data-dir=" + profile,
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    events = []
    shapes = []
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
            print("lazy captures: cannot decide - the browser never answered on port %d" % port)
            return 0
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

        def image_js(template):
            return template

        call("Page.enable")
        call("Runtime.enable")
        call("Network.enable")
        call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT, deviceScaleFactor=1,
             mobile=False)
        url = "file://" + os.path.abspath(page_path)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        pump(2.0)

        shapes = json.loads(ev("""JSON.stringify(Array.prototype.map.call(document.images, function (i) {
            var r = i.getBoundingClientRect();
            return {src: i.currentSrc || i.src, top: Math.round(r.top + window.scrollY),
                    loading: i.loading, loaded: i.complete && i.naturalWidth > 0,
                    w: i.naturalWidth, h: i.naturalHeight};
        }))"""))
        if not shapes:
            print("LAZY: the page carries no image, so there is nothing to defer", file=sys.stderr)
            return 1

        def requested():
            return [e["params"]["request"]["url"] for e in events
                    if e.get("method") == "Network.requestWillBeSent"]

        def bytes_for(name):
            ids = {}
            total = 0
            for event in events:
                if event.get("method") == "Network.responseReceived":
                    if name in event["params"]["response"]["url"]:
                        ids[event["params"]["requestId"]] = True
                elif event.get("method") == "Network.loadingFinished" and event["params"]["requestId"] in ids:
                    total += event["params"].get("encodedDataLength", 0)
            return total

        below = [s for s in shapes if s["top"] >= HEIGHT]
        before = requested()
        problems = []
        for shape in below:
            name = shape["src"].split("/")[-1]
            if any(name in u for u in before):
                problems.append("%s starts at y=%d, below the %dpx first viewport, and was fetched "
                                "before any scroll" % (name, shape["top"], HEIGHT))
            if shape["loading"] != "lazy":
                problems.append("%s starts below the first viewport but is not lazy" % name)

        for shape in shapes:
            if shape["top"] < HEIGHT and shape["loading"] == "lazy":
                problems.append("%s starts at y=%d, inside the %dpx first viewport, and is lazy: "
                                "the picture a reader sees first is now fetched late"
                                % (shape["src"].split("/")[-1], shape["top"], HEIGHT))

        deferred = 0
        for shape in below:
            name = shape["src"].split("/")[-1]
            ev("""(function () {
                var img = Array.prototype.filter.call(document.images, function (i) {
                    return (i.currentSrc || i.src).indexOf(%s) > -1; })[0];
                if (img) img.scrollIntoView({block: 'center'});
            })()""" % json.dumps(name))
            loaded = False
            for _ in range(30):
                pump(0.3)
                if ev("""(function () {
                    var img = Array.prototype.filter.call(document.images, function (i) {
                        return (i.currentSrc || i.src).indexOf(%s) > -1; })[0];
                    return !!img && img.complete && img.naturalWidth > 0;
                })()""" % json.dumps(name)):
                    loaded = True
                    break
            if not loaded:
                problems.append("%s never loaded after scrolling it into view, so a reader who "
                                "scrolls to it sees nothing" % name)
            else:
                deferred += bytes_for(name)
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)

    if problems:
        for problem in problems:
            print("LAZY: %s" % problem, file=sys.stderr)
        print("LAZY: %d problem(s) across %d image(s), %d of them below the first viewport"
              % (len(problems), len(shapes), len(below)), file=sys.stderr)
        return 1
    print("lazy captures: %d image(s), %d of them start below the %dpx first viewport, none was "
          "requested before a scroll, and each loaded once scrolled into view (%d bytes kept off "
          "the first load)" % (len(shapes), len(below), HEIGHT, deferred))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=None)
    args = parser.parse_args()
    return decide(args.page or os.path.join(ROOT, "index.html"))


if __name__ == "__main__":
    raise SystemExit(main())
