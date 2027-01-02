#!/usr/bin/env python3
"""The section number badge sits in its rail, never on top of the section's own words.

Every section carries a counter badge - 01, 02, 03 - drawn by a ::before at left:0, and the
section reserves a left padding for it. A later media query reset that padding at phone width, so
at 390 every section painted its number on top of its eyebrow: "03" over "THE MEASURED NUMBERS".
A computed-style check would have seen nothing wrong, because the badge is a pseudo-element with
no box of its own in the DOM.

This guard computes the badge's box from the pseudo-element's own computed style, then requires:

  * the badge's box does not overlap the section's first text block;
  * the badge sits inside the viewport, not clipped off the left edge;
  * the section's content still fits the viewport (the rail must not push it out).

It runs at 1440 and 390.

    python3 scripts/check_section_badges.py
    python3 scripts/check_section_badges.py --page /tmp/index.html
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
WIDTHS = ((1440, 900), (390, 844))

JS = r"""
(function () {
  function px(v) { return parseFloat(v) || 0; }
  var out = [];
  Array.prototype.forEach.call(document.querySelectorAll('section'), function (s, i) {
    var before = getComputedStyle(s, '::before');
    if (!before || before.content === 'none' || before.content === 'normal') return;
    var sb = s.getBoundingClientRect();
    var badge = {
      left: sb.left + px(before.left) + px(before.marginLeft),
      top: sb.top + px(before.top) + px(before.marginTop),
      width: px(before.width) + px(before.paddingLeft) + px(before.paddingRight)
             + px(before.borderLeftWidth) + px(before.borderRightWidth),
      height: px(before.height) + px(before.paddingTop) + px(before.paddingBottom)
              + px(before.borderTopWidth) + px(before.borderBottomWidth),
      text: before.content.replace(/^"|"$/g, '')
    };
    var first = s.querySelector('.shead .k, .shead h2, .k, h2, p, li');
    var fb = first ? first.getBoundingClientRect() : null;
    out.push({
      id: s.id || ('section ' + i), text: badge.text,
      badge: [Math.round(badge.left), Math.round(badge.top), Math.round(badge.width), Math.round(badge.height)],
      first: fb ? [Math.round(fb.left), Math.round(fb.top), Math.round(fb.width), Math.round(fb.height)] : null,
      firstText: first ? (first.textContent || '').trim().slice(0, 34) : '',
      padLeft: px(getComputedStyle(s).paddingLeft),
      scrollWidth: document.documentElement.scrollWidth, viewport: window.innerWidth
    });
  });
  return JSON.stringify({width: window.innerWidth, sections: out});
})()
"""


def measure(chrome, ws_client, url, width, height, port):
    profile = mkcase(prefix="cdp-badge-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         "about:blank"],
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

        def ev(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True).get(
                "result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.6)
        data = json.loads(ev(JS))
        ws.close()
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def decide(page_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("section badges: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    url = "file://" + os.path.abspath(page_path)
    problems, examined, closest = [], 0, None
    for index, (width, height) in enumerate(WIDTHS):
        # One launch that does not come up is an environment fault, not a fault in the badges, and the
        # retry lives in one module so sixteen guards do not each carry a copy of it.
        data = chrome_launch.retry(
            lambda p: measure(chrome, ws_client, url, width, height, p), 9402 + index,
            announce=lambda line: print("section badges: " + line, file=sys.stderr))
        if data is None:
            print("section badges: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        for section in data["sections"]:
            examined += 1
            bx, by, bw, bh = section["badge"]
            if section["first"] is None:
                problems.append("%dpx %s: the section has no text block to compare the badge with"
                                % (width, section["id"]))
                continue
            fx, fy, fw, fh = section["first"]
            # a rectangle overlap needs both axes: beside the text the badge shares its y range,
            # above the text (phone width) it shares the x range, and either is fine as long as
            # the boxes do not intersect
            overlap = (fx < bx + bw) and (fx + fw > bx) and (fy < by + bh) and (fy + fh > by)
            beside = (fy < by + bh) and (fy + fh > by)
            gap = (fx - (bx + bw)) if beside else (fy - (by + bh))
            if not overlap and (closest is None or gap < closest[0]):
                closest = (gap, width, section["id"])
            if overlap:
                problems.append("%dpx %s: badge %r occupies %d,%d %dx%d and the text starts at "
                                "%d,%d %dx%d, so the number paints over the section's own words (%r)"
                                % (width, section["id"], section["text"], bx, by, bw, bh,
                                   fx, fy, fw, fh, section["firstText"]))
            if bx < 0:
                problems.append("%dpx %s: badge %r starts at x=%d, off the left edge"
                                % (width, section["id"], section["text"], bx))
            if section["scrollWidth"] > section["viewport"]:
                problems.append("%dpx %s: the page scrolls sideways (scrollWidth %d against a %dpx "
                                "viewport), so the rail pushed the content out"
                                % (width, section["id"], section["scrollWidth"], section["viewport"]))

    if problems:
        for problem in problems:
            print("BADGE: %s" % problem, file=sys.stderr)
        print("BADGE: %d problem(s) across %d section(s) at %d width(s)"
              % (len(problems), examined, len(WIDTHS)), file=sys.stderr)
        return 1
    if not examined:
        # Deleting index.html from a copy left this guard printing "0 section(s) at 2 width(s), every
        # number badge clears the section's own words" and exiting 0. Zero sections is not a pass.
        print("section badges: cannot decide - no section with a number badge was found at either width, "
              "so no badge was measured and this is not a pass", file=sys.stderr)
        return 3
    print("section badges: %d section(s) at %d width(s), every number badge clears the section's "
          "own words (closest %.0fpx, %s at %dpx) and every page fits its viewport"
          % (examined, len(WIDTHS), closest[0] if closest else 0,
             closest[2] if closest else "-", closest[1] if closest else 0))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=None)
    args = parser.parse_args()
    return decide(args.page or os.path.join(ROOT, "index.html"))


if __name__ == "__main__":
    raise SystemExit(main())
