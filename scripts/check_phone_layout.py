#!/usr/bin/env python3
"""The page at phone width: content inside the viewport, nothing wider, captures readable.

Three faults this catches, all of which pass every other check in this repository:

  * content that runs to the viewport edge, so the next pixel of anything overflows
    instead of being absorbed;
  * an element wider than the viewport, which scrolls sideways instead of reflowing;
  * a capture of text rendered so small that its own type cannot be read - a desktop
    screenshot scaled into a phone column, which loads, has a healthy naturalWidth, a
    non-zero box, and is unreadable. Measured as rendered width divided by the capture's
    CSS width (natural / 2, because the captures are 2x), and anything under 0.6 fails.

It needs headless Chrome and the `websocket-client` package, neither of which is a
dependency of the tool. Where they are absent it says it cannot decide and exits 3 rather
than passing silently, so a green run never claims a phone layout it did not look at.

    The launch goes through `chrome_launch.retry`, so a browser that does not come up on the first try is
    tried once more on another port before the guard refuses: on 1 January this guard turned the CI "guards"
    job red because a browser did not start, which is an environment fault and not a layout fault.

    python3 scripts/check_phone_layout.py
    python3 scripts/check_phone_layout.py --url file:///.../index.html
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
WIDTH = 390
INSET = 8          # content must end at least this far inside the viewport
SCALE_FLOOR = 0.6  # a capture of text below this scale cannot be read

JS = r"""
(function () {
  var vw = window.innerWidth;
  function pathOf(el) {
    var parts = [], node = el;
    while (node && node.nodeType === 1 && parts.length < 4) {
      var s = node.tagName.toLowerCase();
      if (node.id) { s += '#' + node.id; parts.unshift(s); break; }
      var cls = (node.className && typeof node.className === 'string') ? node.className.trim().split(/\s+/)[0] : '';
      if (cls) s += '.' + cls;
      parts.unshift(s);
      node = node.parentElement;
    }
    return parts.join(' > ');
  }
  /* Content is what a reader reads: text, images, tables, pre, figures, controls. A
     full-bleed band wrapper is not content and is allowed to reach the edge. */
  var content = [];
  Array.prototype.slice.call(document.querySelectorAll('main *')).forEach(function (el) {
    var cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    var r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 4) return;
    var own = '';
    Array.prototype.slice.call(el.childNodes).forEach(function (n) {
      if (n.nodeType === 3) own += n.textContent;
    });
    var tag = el.tagName;
    var isContent = own.trim().length > 0 || tag === 'IMG' || tag === 'TABLE' || tag === 'PRE' ||
                    tag === 'FIGURE' || tag === 'SVG' || tag === 'INPUT' || tag === 'BUTTON';
    if (!isContent) return;
    content.push({sel: pathOf(el), right: Math.round(r.right), width: Math.round(r.width)});
  });
  var over = content.filter(function (c) { return c.width > vw + 1; });
  var tight = content.filter(function (c) { return c.right > vw - %d; });
  var images = Array.prototype.slice.call(document.images).map(function (i) {
    var r = i.getBoundingClientRect();
    var css = i.naturalWidth / 2;
    return {file: (i.currentSrc || i.src || '').split('/').pop(),
            shown: Math.round(r.width), natural: i.naturalWidth,
            scale: css > 0 ? Math.round((r.width / css) * 100) / 100 : null};
  });
  return JSON.stringify({viewport: vw, scrollWidth: document.documentElement.scrollWidth,
                         content: content.length, over: over, tight: tight, images: images});
})()
""" % INSET


def run_page(chrome, ws_client, url: str, port: int):
    """Load the page at the phone width and read the layout data, or None when no browser answered.

    The launch lives here rather than inside decide() so chrome_launch.retry can call it a second
    time on another port: a browser that does not come up is an environment fault, and this guard
    should report it as one instead of turning the build red for it.
    """
    profile = mkcase(prefix="cdp-phone-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,900" % WIDTH, "--user-data-dir=" + profile, "about:blank"],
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

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=900, deviceScaleFactor=1,
             mobile=True)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.5)
            if call("Runtime.evaluate", expression="document.readyState",
                    returnByValue=True).get("result", {}).get("value") == "complete":
                break
        # A capture below the fold carries loading="lazy", so it is not fetched until a reader
        # scrolls to it. This guard measures every capture's rendered size, so it asks for them
        # all first and waits: otherwise a lazy capture would report naturalWidth 0 and its
        # scale check would be skipped silently - the guard going quiet, not the page improving.
        call("Runtime.evaluate",
             expression="Array.prototype.forEach.call(document.images, function (i) {"
                        " i.loading = 'eager'; });", returnByValue=True)
        for _ in range(40):
            time.sleep(0.5)
            if call("Runtime.evaluate",
                    expression="Array.prototype.every.call(document.images, function (i) "
                               "{ return i.complete && i.naturalWidth > 0; })",
                    returnByValue=True).get("result", {}).get("value"):
                break
        time.sleep(1.0)
        data = json.loads(call("Runtime.evaluate", expression=JS, returnByValue=True)["result"]["value"])
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
        return data

def decide(url: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket  # noqa: F401
    except Exception:
        websocket = None
    if not chrome or websocket is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("phone layout: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    import websocket as ws_client

    data = chrome_launch.retry(
        lambda p: run_page(chrome, ws_client, url, p), 9360,
        announce=lambda line: print("phone layout: " + line, file=sys.stderr))
    if data is None:
        print("phone layout: cannot decide - the browser never answered on either port, so nothing was measured and this is not a pass", file=sys.stderr)
        return 3

    problems = []
    if data["scrollWidth"] != data["viewport"]:
        problems.append("scrollWidth %d does not equal the %dpx viewport"
                        % (data["scrollWidth"], data["viewport"]))
    for item in data["over"]:
        problems.append("%s is %dpx wide, wider than the %dpx viewport"
                        % (item["sel"], item["width"], data["viewport"]))
    for item in data["tight"]:
        problems.append("%s ends %dpx from the left edge, inside the %dpx inset the page keeps"
                        % (item["sel"], data["viewport"] - item["right"], INSET))
    for image in data["images"]:
        if image["scale"] is not None and image["scale"] < SCALE_FLOOR:
            problems.append("%s renders at scale %.2f, under %.1f, so its text cannot be read"
                            % (image["file"], image["scale"], SCALE_FLOOR))
    examined = data["content"] + len(data["images"]) + 1
    if problems:
        for problem in problems:
            print("PHONE: %s" % problem, file=sys.stderr)
        print("PHONE: %d problem(s) across %d examined item(s) at %dpx"
              % (len(problems), examined, WIDTH), file=sys.stderr)
        return 1
    print("phone layout: %d content item(s) and %d image(s) at %dpx, scrollWidth %d, every content "
          "item ends at least %dpx inside, every capture at or above %.1f scale"
          % (data["content"], len(data["images"]), WIDTH, data["scrollWidth"], INSET, SCALE_FLOOR))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=None)
    args = parser.parse_args()
    url = args.url or ("file://" + os.path.join(ROOT, "index.html"))
    return decide(url)


if __name__ == "__main__":
    raise SystemExit(main())
