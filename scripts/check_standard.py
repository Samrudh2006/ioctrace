#!/usr/bin/env python3
"""The layout grid is measured from computed styles on the served page, not read from the stylesheet.

A stylesheet reader scores a collapse rule as present whether or not it works. Two ways that goes wrong, both seen
in the fleet:

  * A child with `grid-column: span 12` inside `grid-template-columns: minmax(0, 1fr)` produces twelve resolved
    tracks holding one column of content. Counting tracks calls that a twelve-column grid; a reader sees a
    collapsed single column with eleven empty tracks.
  * A phone rule written as `.wrap > *` loses to `.wrap > input` on specificity, so the rule exists and does
    nothing.

So this opens the page at 1440 and at 390, reads `grid-template-columns` from the computed style of every grid
container with the spans still in force, and asks three things:

  1. does the page have a grid at all (exit 3 if not - an empty page is not a pass);
  2. does every container that holds more than one track at 1440 resolve to one track at 390;
  3. is there a container whose children all span its whole track count - a one-column layout wearing a grid.

Exit 0 clean, 1 a regression, 3 nothing to check (no browser, no grid, or the site could not be reached).

    python3 scripts/check_standard.py
    python3 scripts/check_standard.py --base http://127.0.0.1:8000/ --page index.html
"""

from __future__ import annotations

import argparse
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
BASE = "https://samrudh2006.github.io/ioctrace/"
PAGE = "index.html"
WIDE, NARROW = (1440, 900), (390, 844)

PROBE = """(function(){
  var out = [];
  document.querySelectorAll('*').forEach(function(el){
    var cs = getComputedStyle(el);
    if (cs.display !== 'grid' && cs.display !== 'inline-grid') return;
    var tracks = cs.gridTemplateColumns.split(' ').filter(Boolean).length;
    var kids = [].slice.call(el.children).filter(function(k){ return getComputedStyle(k).display !== 'none'; });
    var full = 0;
    kids.forEach(function(k){
      var kcs = getComputedStyle(k);
      var start = parseInt(kcs.gridColumnStart, 10), end = parseInt(kcs.gridColumnEnd, 10);
      if (!isNaN(start) && !isNaN(end) && (end - start) >= tracks && tracks > 1) full += 1;
    });
    out.push({ sel: el.tagName + (el.id ? '#' + el.id : ''),
               tracks: tracks, kids: kids.length, kids_spanning_all: full,
               width: Math.round(el.getBoundingClientRect().width) });
  });
  return JSON.stringify(out);
})()"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def measure(base: str) -> list:
    """Every grid container, measured at both widths, through the browser."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket
    except Exception:
        websocket = None
    if not chrome or websocket is None:
        return None
    server = None
    if base.startswith("http://127.0.0.1"):
        port = int(base.split(":")[2].split("/")[0])
        server = ThreadingHTTPServer(("127.0.0.1", port), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
        threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = mkcase(prefix="standard-")
    debug = 9493
    proc = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=%d" % debug, "--no-sandbox",
                             "--disable-gpu", "--user-data-dir=" + profile, "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rows = []
    try:
        target = None
        for _ in range(40):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json" % debug, timeout=5) as fh:
                    pages = [t for t in json.load(fh) if t.get("type") == "page"]
                if pages:
                    target = pages[0]
                    break
            except Exception:
                time.sleep(0.5)
        if not target:
            return []
        ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=90)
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
        for width, height in (WIDE, NARROW):
            call("Emulation.setDeviceMetricsOverride", width=width, height=height,
                 deviceScaleFactor=1, mobile=width < 500)
            call("Page.navigate", url=base + PAGE)
            time.sleep(2.0)
            value = call("Runtime.evaluate", expression=PROBE, returnByValue=True).get("result", {}).get("value")
            for row in json.loads(value or "[]"):
                row["at"] = width
                rows.append(row)
    finally:
        proc.terminate()
        proc.wait(timeout=20)
        if server:
            server.shutdown()
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--page", default=PAGE)
    args = parser.parse_args()
    try:
        with urllib.request.urlopen(args.base + "build.json", timeout=20) as fh:
            served = (json.load(fh).get("commit") or "")[:7]
    except Exception as exc:
        print("STANDARD: cannot decide - the site could not be reached (%s), so nothing was measured; this is not a "
              "pass" % exc)
        return 3
    print("checked against build %s served at %s" % (served or "(unnamed)", args.base))
    rows = measure(args.base)
    if rows is None:
        print("STANDARD: cannot decide - headless Chrome and the websocket-client package are not both available "
              "here, so the grid could not be measured; this is not a pass")
        return 3
    if not rows:
        print("STANDARD: cannot decide - the page at %s%s resolves no grid container at all, so there is nothing to "
              "measure; this is not a pass" % (args.base, args.page))
        return 3
    wide = [r for r in rows if r["at"] == WIDE[0]]
    narrow = [r for r in rows if r["at"] == NARROW[0]]
    problems = []
    if not wide:
        print("STANDARD: cannot decide - no grid container at %d, so nothing was measured at the wide width; this is "
              "not a pass" % WIDE[0])
        return 3
    if not narrow:
        print("STANDARD: cannot decide - no grid container at %d, so the collapse could not be read; this is not a "
              "pass" % NARROW[0])
        return 3
    multi = [r for r in wide if r["tracks"] > 1]
    still_multi = [r for r in narrow if r["tracks"] > 1]
    if still_multi:
        problems.append("%d container(s) hold more than one track at %d: %s"
                        % (len(still_multi), NARROW[0],
                           ", ".join("%s (%d tracks)" % (r["sel"], r["tracks"]) for r in still_multi[:5])))
    wearing = [r for r in wide if r["tracks"] > 1 and r["kids"] and r["kids_spanning_all"] == r["kids"]]
    if wearing:
        problems.append("%d container(s) resolve more than one track and every child spans all of them, which is a "
                        "one-column layout wearing a grid: %s"
                        % (len(wearing), ", ".join("%s (%d tracks)" % (r["sel"], r["tracks"]) for r in wearing[:5])))
    for problem in problems:
        print("STANDARD: " + problem, file=sys.stderr)
    if problems:
        return 1
    print("ok   %d grid container(s) at %d, %d with more than one track (%d at most), every one of them a single "
          "track at %d" % (len(wide), WIDE[0], len(multi), max([r["tracks"] for r in wide] or [0]), NARROW[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
