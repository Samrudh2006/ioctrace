#!/usr/bin/env python3
"""Every drawing on the page is either readable or replaced by its list.

A drawing is drawn on a fixed canvas (its viewBox) and scaled to whatever width the column
gives it, so its labels shrink with the page. The phone rule used to hide the drawings below
700px and show the text fallbacks, which left a band of viewports where the drawing was still
shown and its own labels painted under the page's 13px type floor: at 720px of viewport the
pipeline's sub-labels painted at 8.0px, and at 900px they were still 10.3px. Nothing caught
it - the phone check looks at 390, the desktop audit at 1440, and neither looks between.

This guard measures the band. At each width it asks, for every figure with a drawing: is the
drawing shown, and if so, what is its smallest rendered label in CSS pixels? A drawing may be
shown only while its smallest label is at or above the floor, and a drawing that is hidden must
have its list shown in its place. A drawing with no text at all (the replay matrix is cells)
is exempt from the floor but not from the second rule.

It also asks whether each label fits its own canvas. A label wider than the viewBox is clipped at
the edge, so the drawing drops a number it appears to show: the latency chart carried
"median 2.774 s . p95 7.063 s" 52 units past a 720-unit canvas, and the p95 was cut off at every
width while the drawing still rendered, screenshot and all.

    python3 scripts/check_chart_text.py
    python3 scripts/check_chart_text.py --page /tmp/index.html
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
FLOOR = 13.0                 # the page's smallest type step
WIDTHS = (1440, 1240, 1200, 1000, 900, 880, 700, 390)

JS = r"""
(function () {
  var out = [];
  Array.prototype.forEach.call(document.querySelectorAll('figure.chart'), function (f, i) {
    var svg = f.querySelector('svg');
    var fb = f.querySelector('.chart-fallback');
    var shown = svg ? getComputedStyle(svg).display !== 'none' : false;
    var minUnits = null, sample = '', outside = [];
    if (svg) {
      var vb = svg.viewBox.baseVal, w = svg.getBoundingClientRect().width;
      var scale = (vb && vb.width) ? w / vb.width : 1;
      Array.prototype.forEach.call(svg.querySelectorAll('text'), function (t) {
        var fs = parseFloat(getComputedStyle(t).fontSize);
        if (minUnits === null || fs < minUnits) { minUnits = fs; sample = (t.textContent || '').slice(0, 30); }
        // a label the canvas cuts off is a number the drawing silently drops
        var b = t.getBBox();
        if (b.x < -0.5 || b.y < -0.5 || b.x + b.width > vb.width + 0.5 ||
            b.y + b.height > vb.height + 0.5) {
          outside.push({text: (t.textContent || '').slice(0, 40),
                        over: Math.round((b.x + b.width) - vb.width)});
        }
      });
      minUnits = (minUnits === null) ? null : Math.round(minUnits * scale * 10) / 10;
    }
    out.push({i: i, drawing: !!svg, shown: shown, min: minUnits, sample: sample,
              outside: outside, list: fb ? getComputedStyle(fb).display !== 'none' : false});
  });
  return JSON.stringify({width: window.innerWidth, figures: out});
})()
"""


def measure(chrome: str, ws_client, url: str, width: int, port: int):
    profile = mkcase(prefix="cdp-charttext-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,1000" % width, "--user-data-dir=" + profile, "about:blank"],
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
        call("Emulation.setDeviceMetricsOverride", width=width, height=1000, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.4)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.5)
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
        print("chart text: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    url = "file://" + os.path.abspath(page_path)
    problems, examined, worst = [], 0, None
    for index, width in enumerate(WIDTHS):
        # One launch that does not come up is an environment fault, not a fault in the chart, and the
        # retry lives in one module so sixteen guards do not each carry a copy of it.
        data = chrome_launch.retry(
            lambda p: measure(chrome, ws_client, url, width, p), 9384 + index,
            announce=lambda line: print("chart text: " + line, file=sys.stderr))
        if data is None:
            print("chart text: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        for fig in data["figures"]:
            if not fig["drawing"]:
                continue
            examined += 1
            if fig["shown"]:
                if fig["min"] is not None and fig["min"] < FLOOR:
                    problems.append("at %dpx drawing %d is shown with its smallest label at "
                                    "%.1fpx (%r), under the %.0fpx floor"
                                    % (width, fig["i"], fig["min"], fig["sample"], FLOOR))
                elif fig["min"] is not None:
                    if worst is None or fig["min"] < worst[0]:
                        worst = (fig["min"], width, fig["i"])
            elif not fig["list"]:
                problems.append("at %dpx drawing %d is hidden and its list is hidden too, so "
                                "the figure shows neither" % (width, fig["i"]))
            for label in fig.get("outside", []):
                problems.append("at %dpx drawing %d cuts off %r, %d unit(s) past the canvas edge"
                                % (width, fig["i"], label["text"], label["over"]))

    if problems:
        for problem in problems:
            print("CHART TEXT: %s" % problem, file=sys.stderr)
        print("CHART TEXT: %d problem(s) across %d figure(s) at %d width(s)"
              % (len(problems), examined, len(WIDTHS)), file=sys.stderr)
        return 1
    if not examined:
        # Zero figures is not a pass: on 31 Dec, deleting index.html from a copy left this guard
        # printing "0 figure(s) at 8 width(s), every shown drawing keeps its smallest label at or above
        # 13px" and exiting 0. A measurement of nothing is not a measurement, and the rule for that is
        # exit 3, naming what was missing.
        print("chart text: cannot decide - no figure on either page was found at any of the %d width(s), "
              "so no drawing was measured and this is not a pass" % len(WIDTHS), file=sys.stderr)
        return 3
    print("chart text: %d figure(s) at %d width(s), every shown drawing keeps its smallest label "
          "at or above %.0fpx (tightest %.1fpx at %dpx, drawing %d), every hidden drawing shows "
          "its list" % (examined, len(WIDTHS), FLOOR, worst[0] if worst else 0.0,
                        worst[1] if worst else 0, worst[2] if worst else 0))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=None)
    args = parser.parse_args()
    return decide(args.page or os.path.join(ROOT, "index.html"))


if __name__ == "__main__":
    raise SystemExit(main())
