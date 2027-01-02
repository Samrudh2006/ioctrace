#!/usr/bin/env python3
"""Columns of one grid that end at different heights, and boxes that paint empty space.

Two faults a gap measure cannot see, because in both cases the row is painted:

  * trailing emptiness - the space below the last painted thing inside a column's own box.
    It counts only when the box paints something in that space (a background different from
    its parent's, or a top or bottom border): a stretched but transparent grid item is the
    layout doing its job, and treating every equal-height row as a fault would fail the web.
  * column imbalance - the region where only the taller column has content. A column that
    hugs its content has no trailing emptiness at all, so the only way to see this is to
    compare columns against each other.

Two exclusions, both learned the hard way elsewhere: a child wider than two thirds of its
grid spans columns and is not a column, and a column whose whole content is one short word
is a label rail. Painted elements count as content, not just text and images, because a
chart drawn in spans is painted.

Needs headless Chrome and websocket-client; where either is absent it says it cannot decide
and exits 3 rather than passing silently: exit 0 means measured, never could-not-measure.

    python3 scripts/check_column_balance.py
    python3 scripts/check_column_balance.py --url file:///.../index.html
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
WIDTH = 1440
IMBALANCE_LIMIT = 120   # a band, not a line: two lines of type between columns is normal
TRAILING_LIMIT = 40     # painted emptiness under the last painted thing

JS = r"""
(function () {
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
  function paintsSelf(el) {
    var cs = getComputedStyle(el);
    var parentBg = el.parentElement ? getComputedStyle(el.parentElement).backgroundColor : 'rgba(0, 0, 0, 0)';
    var ownBg = cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== parentBg;
    var border = parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderBottomWidth) > 0;
    return ownBg || border;
  }
  function contentBottom(col) {
    var bottom = null;
    var all = [col].concat(Array.prototype.slice.call(col.querySelectorAll('*')));
    all.forEach(function (el) {
      var cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.05) return;
      var r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      var own = '';
      Array.prototype.slice.call(el.childNodes).forEach(function (n) {
        if (n.nodeType === 3) own += n.textContent;
      });
      var tag = el.tagName;
      var painted = own.trim().length > 0 || tag === 'IMG' || tag === 'SVG' || tag === 'CANVAS' ||
                    tag === 'HR' || tag === 'INPUT' || tag === 'BUTTON' || tag === 'TABLE' ||
                    tag === 'PRE' || paintsSelf(el);
      if (!painted) return;
      var b = r.bottom + window.scrollY;
      if (bottom === null || b > bottom) bottom = b;
    });
    return bottom;
  }
  var out = [];
  Array.prototype.slice.call(document.querySelectorAll('main *, header, footer')).forEach(function (grid) {
    if (getComputedStyle(grid).display.indexOf('grid') < 0) return;
    var gr = grid.getBoundingClientRect();
    if (gr.width < 300 || gr.height < 60) return;
    var kids = Array.prototype.slice.call(grid.children).filter(function (c) {
      var k = getComputedStyle(c);
      return k.display !== 'none' && k.position !== 'absolute' && k.position !== 'fixed';
    });
    var cols = kids.filter(function (c) { return c.getBoundingClientRect().width <= gr.width * (2 / 3) + 1; });
    if (cols.length < 2) return;
    var info = cols.map(function (c) {
      var r = c.getBoundingClientRect();
      var text = (c.textContent || '').trim();
      var cb = contentBottom(c);
      return {sel: pathOf(c), top: Math.round(r.top + window.scrollY),
              bottom: Math.round(r.bottom + window.scrollY),
              content: cb === null ? null : Math.round(cb),
              trailing: cb === null ? null : Math.round(r.bottom + window.scrollY - cb),
              paints: paintsSelf(c),
              rail: text.length > 0 && text.length < 24 && !c.querySelector('img,svg,table')};
    }).filter(function (i) { return !i.rail; });
    if (info.length < 2) return;
    /* Columns are compared inside their row, never across rows: a grid with two rows has
       columns that legitimately end at different heights, and comparing every column with
       every other one measures the distance between the rows instead of an imbalance a
       reader sees. */
    var rows = {};
    info.forEach(function (i) {
      var key = Math.round(i.top / 20) * 20;
      (rows[key] = rows[key] || []).push(i);
    });
    var rowKeys = Object.keys(rows).sort(function (a, b) { return a - b; });
    var worst = 0, worstRow = 0, trailing = [];
    rowKeys.forEach(function (key, index) {
      var row = rows[key];
      if (row.length < 2) return;
      var bottoms = row.map(function (i) { return i.content; }).filter(function (v) { return v !== null; });
      if (bottoms.length < 2) return;
      var spread = Math.max.apply(null, bottoms) - Math.min.apply(null, bottoms);
      if (spread > worst) { worst = spread; worstRow = index + 1; }
      row.filter(function (i) { return i.paints && i.trailing > 40; }).forEach(function (i) {
        trailing.push({sel: i.sel, px: i.trailing});
      });
    });
    if (!worst && !trailing.length) return;
    out.push({grid: pathOf(grid), columns: info.length, rows: rowKeys.length,
              spanning: kids.length - cols.length, imbalance: worst, row: worstRow,
              trailing: trailing});
  });
  return JSON.stringify(out);
})()
"""


def run_page(chrome, ws_client, url: str, port: int):
    """Load the page and read the grid rows, or None when no browser answered.

    The launch lives here rather than inside decide() so chrome_launch.retry can call it a second
    time on another port: a browser that does not come up is an environment fault, not a column
    fault.
    """
    profile = mkcase(prefix="cdp-cols-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,1000" % WIDTH, "--user-data-dir=" + profile, "about:blank"],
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
        call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=1000, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.5)
            if call("Runtime.evaluate", expression="document.readyState",
                    returnByValue=True).get("result", {}).get("value") == "complete":
                break
        time.sleep(1.5)
        rows = json.loads(call("Runtime.evaluate", expression=JS, returnByValue=True)["result"]["value"])
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
        return rows

def decide(url: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket  # noqa: F401
    except Exception:
        websocket = None
    if not chrome or websocket is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("column balance: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    import websocket as ws_client

    rows = chrome_launch.retry(
        lambda p: run_page(chrome, ws_client, url, p), 9361,
        announce=lambda line: print("column balance: " + line, file=sys.stderr))
    if rows is None:
        print("column balance: cannot decide - the browser never answered on either port, so nothing was measured and this is not a pass", file=sys.stderr)
        return 3

    problems = []
    for row in rows:
        if row["imbalance"] > IMBALANCE_LIMIT:
            problems.append("%s: columns in row %d of %d end %dpx apart, over the %dpx limit"
                            % (row["grid"], row["row"], row["rows"], row["imbalance"], IMBALANCE_LIMIT))
        for item in row["trailing"]:
            problems.append("%s: %dpx painted empty space under its last painted element"
                            % (item["sel"], item["px"]))
    worst = max([row["imbalance"] for row in rows], default=0)
    if problems:
        for problem in problems:
            print("COLUMNS: %s" % problem, file=sys.stderr)
        print("COLUMNS: %d problem(s) across %d grid(s) at %dpx"
              % (len(problems), len(rows), WIDTH), file=sys.stderr)
        return 1
    if not rows:
        # The same shape as check_chart_text: with index.html deleted from a copy this printed
        # "0 grid(s) at 1440px, worst column imbalance 0px" and exited 0. Nothing measured is not a
        # pass; it is cannot-decide, and it says so.
        print("column balance: cannot decide - no grid was found at %dpx, so no column was measured and "
              "this is not a pass" % WIDTH, file=sys.stderr)
        return 3
    detail = ", ".join("%s row %d of %d: %dpx" % (r["grid"].split(" > ")[-1], r["row"], r["rows"], r["imbalance"])
                       for r in rows)
    print("column balance: %d grid(s) at %dpx, worst column imbalance %dpx (limit %d), "
          "no painted trailing emptiness over %dpx%s"
          % (len(rows), WIDTH, worst, IMBALANCE_LIMIT, TRAILING_LIMIT,
             (" - " + detail) if detail else ""))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=None)
    args = parser.parse_args()
    url = args.url or ("file://" + os.path.join(ROOT, "index.html"))
    return decide(url)


if __name__ == "__main__":
    raise SystemExit(main())
