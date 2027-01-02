#!/usr/bin/env python3
"""Every control a reader can see is a control a reader can hit.

A button that renders, reads correctly and even responds to a scripted click can still be unusable if
something sits on top of it: a sticky bar, an absolutely positioned badge, an overlay left at
`position: fixed`. The scripted clicks in the other guards would not notice, because a synthetic click
does not care what is painted over the element.

What is checked, on both pages at 390 and at 1440:

* every visible `button`, link, input, select, textarea and `[role=button]` is scrolled into the viewport
  and hit-tested at the middle of its first line box;
* the element under that point must be the control itself or something inside it, or the control is
  reported with what was on top of it instead;
* an element that sits off-canvas (a skip link, reachable by keyboard and not by pointer) is counted
  separately rather than failed;
* the number of controls examined is printed, with a floor per page, so a page that lost its controls
  fails instead of passing with nothing checked.

    python3 scripts/check_controls_hittable.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import chrome_launch
from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, "cases", "batch-example.json")
# The third number is a ratchet, not a target: how many controls each page had when this was last
# raised. It cannot be derived from the page - the count is the thing being guarded, so deriving it
# would compare the page with itself. A drop fails with both numbers named; a rise is a commit that
# adds a control and raises the number in the same change. The recorded and measured counts print on
# every run, so the number is visible before the day it fires.
PAGES = (("index.html", False, {"phone": 15, "desktop": 19}),
         ("console.html", True, {"phone": 25, "desktop": 25}))
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))

HIT_JS = """JSON.stringify((function(){
    document.documentElement.style.scrollBehavior = 'auto';
    var blocked = [], checked = 0, offcanvas = [], names = [];
    var els = document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, [role=button]');
    Array.prototype.forEach.call(els, function (el) {
        var cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        if (el.offsetParent === null && cs.position !== 'fixed') return;
        var r0 = el.getBoundingClientRect();
        if (r0.width < 2 || r0.height < 2) return;
        window.scrollTo(0, Math.max(0, r0.top + window.scrollY - window.innerHeight / 2));
        var rects = el.getClientRects();
        var q = rects.length ? rects[0] : el.getBoundingClientRect();
        if (q.right < 0 || q.left > window.innerWidth) {
            offcanvas.push((el.textContent || el.value || '').trim().slice(0, 30));
            return;
        }
        var x = Math.round(q.left + Math.min(q.width / 2, 40));
        var y = Math.round(q.top + q.height / 2);
        checked++;
        names.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '')
                   + ' ' + (el.textContent || el.value || '').trim().replace(/\s+/g, ' ').slice(0, 30));
        var hit = document.elementFromPoint(x, y);
        if (!hit || !(hit === el || el.contains(hit))) {
            blocked.push({tag: el.tagName.toLowerCase(), id: el.id,
                          text: (el.textContent || el.value || '').trim().slice(0, 40),
                          hit: hit ? hit.tagName.toLowerCase() + (hit.id ? '#' + hit.id : '') : null,
                          at: [x, y]});
        }
    });
    return {checked: checked, names: names, blocked: blocked, offcanvas: offcanvas,
            pageScroll: document.documentElement.scrollWidth, viewport: window.innerWidth};
})())"""


def run_page(chrome, ws_client, page_path, replay, width, height, port):
    profile = mkcase(prefix="cdp-hit-")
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
        call("DOM.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(page_path))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.8)
        if replay:
            document = call("DOM.getDocument", depth=-1)
            node = call("DOM.querySelector", nodeId=document["root"]["nodeId"],
                        selector="#batch-replay")
            if not node.get("nodeId"):
                return {"error": "the console has no #batch-replay input, so the batch buttons "
                                 "were never shown"}
            call("DOM.setFileInputFiles", files=[os.path.abspath(CASE)], nodeId=node["nodeId"])
            for _ in range(60):
                time.sleep(0.4)
                if ev('(function(){var s=document.getElementById("batch-status");'
                      'return s && (s.textContent||"").indexOf("replay:")===0;})()'):
                    break
            time.sleep(0.8)
        data = json.loads(ev(HIT_JS))
        ws.close()
        # What the guard read, printed by the caller: a mutation that does not move the count is
        # either a mutation that never reached this file or a count that is not counting what the
        # selector suggests, and only the path, mtime and size can tell those two apart.
        stat = os.stat(page_path)
        data["source"] = {"path": os.path.abspath(page_path), "size": stat.st_size,
                          "mtime": time.strftime("%Y-%m-%d %H:%M:%S",
                                                 time.localtime(stat.st_mtime))}
        data["controls"] = [c for c in data.get("names", []) if c]
        data["source"]["port"] = port
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def drop_problem(page_name, width, checked, floor):
    """The ratchet's one decision: a page may not hold fewer controls than are recorded for it.

    Pure, so the drop direction is proved by a test rather than by editing a page and hoping the
    number moves. Returns None when the page still holds what is recorded.
    """
    if checked >= floor:
        return None
    return ("%s at %dpx: %d control(s) could be examined and %d is recorded, so the page has lost "
            "%d control(s) or they are hidden - raise the recorded number in PAGES if the change "
            "was deliberate" % (page_name, width, checked, floor, floor - checked))


def decide() -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which(
        "chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("controls hittable: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    problems, checked_total, offcanvas_total, port = [], 0, 0, 9510
    for page_name, replay, floors in PAGES:
        path = os.path.join(ROOT, page_name)
        if not os.path.exists(path):
            problems.append("%s is missing" % page_name)
            continue
        for width, height, label in WIDTHS:
            floor = floors[label]
            port += 1
            data = chrome_launch.retry(
                lambda p: run_page(chrome, ws_client, path, replay, width, height, p), port,
                announce=lambda line: print("controls: " + line, file=sys.stderr))
            if data is None:
                print("controls hittable: cannot decide - the browser never answered for %s at %dpx, so nothing was measured "
                      "and this is not a pass"
                      % (page_name, width))
                return 3
            if data.get("error"):
                problems.append("%s at %dpx: %s" % (page_name, width, data["error"]))
                continue
            source = data["source"]
            print("  %s at %dpx: read %s (%d bytes, mtime %s)"
                  % (page_name, width, source["path"], source["size"], source["mtime"]))
            checked_total += data["checked"]
            offcanvas_total += len(data["offcanvas"])
            # Recorded and measured, side by side on every run: the ratchet is only useful if the
            # number is visible before the day it fires.
            print("  %s at %dpx: %d control(s) examined, %d recorded"
                  % (page_name, width, data["checked"], floor))
            dropped = drop_problem(page_name, width, data["checked"], floor)
            if dropped:
                problems.append(dropped)
                # What the page holds instead: the count says a control went missing, this says
                # which ones are left, so the missing one can be named by comparison.
                print("  %s at %dpx counted: %s" % (page_name, width, "; ".join(data["controls"])))
            for item in data["blocked"]:
                problems.append("%s at %dpx: %r (%s%s) is covered - the point at %s hits %s instead"
                                % (page_name, width, item["text"], item["tag"],
                                   "#" + item["id"] if item["id"] else "", item["at"],
                                   item["hit"] or "nothing"))
            if data["pageScroll"] > data["viewport"]:
                problems.append("%s at %dpx: the page scrolls sideways (%d against %d), so some "
                                "controls can sit outside the viewport"
                                % (page_name, width, data["pageScroll"], data["viewport"]))

    if problems:
        for problem in problems[:12]:
            print("CONTROLS: %s" % problem, file=sys.stderr)
        print("CONTROLS: %d problem(s) across %d control(s) on %d page(s) at %d width(s)"
              % (len(problems), checked_total, len(PAGES), len(WIDTHS)), file=sys.stderr)
        return 1
    print("controls hittable: %d control(s) on %d page(s) at %d width(s) - every one was scrolled "
          "into the viewport and the element at its middle was the control itself, with %d off-canvas "
          "keyboard-only element(s) counted separately"
          % (checked_total, len(PAGES), len(WIDTHS), offcanvas_total))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
