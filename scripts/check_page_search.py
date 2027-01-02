#!/usr/bin/env python3
"""The page's own search finds the page's own sections, from the keyboard and from the pointer.

The landing page ships a search dialog behind a button in the header, with a "/" and Cmd-K shortcut, a
filtered list of the page's sections, Enter to open the first match and ESC to close. Nothing measured
any of it: no guard touched `.searchbtn` or `#syssearch`, so the whole feature could have stopped
working without a single check going red. This guard drives it the way a reader does.

What is checked, on index.html at 390 and 1440:

* a real mouse click on the header button opens the dialog and puts the cursor in its input;
* the unfiltered list names every section the page has, so the search covers the page it sits on;
* a query taken from a section's own words narrows the list, and that section is among the matches;
* a query that matches nothing says so instead of showing an empty box;
* Enter opens the first match: the dialog closes, the address carries the section, and the section's
  top lands at or below the sticky header's bottom edge rather than under it;
* ESC closes the dialog and returns the cursor to the button, and "/" opens it again;
* the number of queries and sections examined is printed, and a dialog that never opens fails rather
  than passing with nothing driven.

    python3 scripts/check_page_search.py
"""

from __future__ import annotations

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
PAGE = "index.html"
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))
QUERIES = (("limits", "limits"), ("install", "install"), ("mechanism", "mechanisms"))

OPEN_JS = """(function(){
    var b = document.querySelector('.searchbtn');
    if (!b) return null;
    var r = b.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
})()"""

STATE_JS = """JSON.stringify((function(){
    var panel = document.getElementById('syssearch'), q = document.getElementById('sysq');
    var list = document.getElementById('syslist');
    var items = Array.prototype.map.call(list ? list.querySelectorAll('li a b') : [],
                                         function (b) { return (b.textContent || '').trim(); });
    var links = Array.prototype.map.call(list ? list.querySelectorAll('li a') : [],
                                         function (a) { return a.getAttribute('href') || ''; });
    return {
        open: !!(panel && panel.hasAttribute('open')),
        focused: document.activeElement ? (document.activeElement.id ||
                 (document.activeElement.className || '')) : '',
        count: items.length,
        items: items,
        links: links,
        hash: location.hash,
        headerBottom: Math.round((document.querySelector('.topbar') || {getBoundingClientRect: function () { return {bottom: 0}; }}).getBoundingClientRect().bottom),
        sections: Array.prototype.map.call(document.querySelectorAll('main section[id]'),
                                           function (s) { return s.id; }),
        targetTop: (function () {
            var el = location.hash ? document.querySelector(location.hash) : null;
            return el ? Math.round(el.getBoundingClientRect().top) : null;
        })()
    };
})())"""


def run_page(chrome, ws_client, width, height, port):
    profile = mkcase(prefix="cdp-search-")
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

        def state():
            return json.loads(ev(STATE_JS))

        def click_search_button():
            point = ev(OPEN_JS)
            if not point:
                return False
            call("Input.dispatchMouseEvent", type="mousePressed", x=point[0], y=point[1],
                 button="left", clickCount=1, buttons=1)
            call("Input.dispatchMouseEvent", type="mouseReleased", x=point[0], y=point[1],
                 button="left", clickCount=1, buttons=0)
            time.sleep(0.4)
            return True

        def type_query(text):
            ev("var q=document.getElementById('sysq'); q.value=''; q.dispatchEvent(new Event('input'))")
            for character in text:
                call("Input.dispatchKeyEvent", type="keyDown", text=character, key=character)
                call("Input.dispatchKeyEvent", type="keyUp", key=character)
            time.sleep(0.4)

        def key(name, code, virtual):
            call("Input.dispatchKeyEvent", type="keyDown", key=name, code=code,
                 windowsVirtualKeyCode=virtual)
            call("Input.dispatchKeyEvent", type="keyUp", key=name, code=code,
                 windowsVirtualKeyCode=virtual)
            time.sleep(0.5)

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(os.path.join(ROOT, PAGE)))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(1.0)
        ev("document.documentElement.style.scrollBehavior='auto'")

        result = {"states": {}, "sections": [], "queries": []}
        if not click_search_button():
            return {"error": "the page has no .searchbtn, so there is no search to drive"}
        opened = state()
        result["opened"] = opened
        result["sections"] = opened["sections"]

        for query, expected in QUERIES:
            if not state()["open"]:
                click_search_button()
            type_query(query)
            filtered = state()
            result["queries"].append({"query": query, "expected": expected, "state": filtered})
            key("Enter", "Enter", 13)
            result["states"][query] = state()
            ev("window.scrollTo(0, 0)")

        if not state()["open"]:
            click_search_button()
        type_query("zzzznotathing")
        result["nomatch"] = state()

        if not state()["open"]:
            click_search_button()
        type_query("limits")
        key("Escape", "Escape", 27)
        result["after_escape"] = state()

        key("/", "Slash", 191)
        result["after_slash"] = state()

        ws.close()
        return result
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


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
        print("page search: cannot decide - %s is not available here, so nothing was driven "
              "and this is not a pass"
              % missing)
        return 3

    problems, examined, port = [], 0, 9660
    for width, height, label in WIDTHS:
        port += 1
        data = chrome_launch.retry(
            lambda p: run_page(chrome, ws_client, width, height, p), port,
            announce=lambda line: print("page search: " + line, file=sys.stderr))
        if data is None:
            print("page search: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if data.get("error"):
            problems.append("%dpx: %s" % (width, data["error"]))
            continue
        where = "%dpx" % width
        opened = data["opened"]
        examined += 1
        if not opened["open"]:
            problems.append("%s: pressing the header search button left the dialog closed" % where)
            continue
        if opened["focused"] != "sysq":
            problems.append("%s: the dialog opened with the cursor on %r instead of its input"
                            % (where, opened["focused"]))
        if not opened["sections"]:
            problems.append("%s: the page has no main section with an id, so nothing is searchable"
                            % where)
        if opened["count"] != len(opened["sections"]):
            problems.append("%s: the unfiltered list offers %d section(s) and the page has %d, so "
                            "the search does not cover the page"
                            % (where, opened["count"], len(opened["sections"])))
        for item in data["queries"]:
            examined += 1
            state = item["state"]
            expected = item["expected"]
            if state["count"] >= opened["count"] and state["count"] > 1:
                problems.append("%s: the query %r did not narrow the list (%d of %d)"
                                % (where, item["query"], state["count"], opened["count"]))
            if ("#" + expected) not in state["links"]:
                problems.append("%s: the query %r does not offer #%s - it offers %r"
                                % (where, item["query"], expected, state["links"][:5]))
            after = data["states"][item["query"]]
            if after["open"]:
                problems.append("%s: ENTER on the query %r left the dialog open"
                                % (where, item["query"]))
            if after["hash"] != "#" + expected:
                problems.append("%s: ENTER on the query %r went to %r instead of #%s"
                                % (where, item["query"], after["hash"], expected))
            if after["targetTop"] is not None and after["targetTop"] < after["headerBottom"]:
                problems.append("%s: #%s landed at %dpx, under the sticky header that ends at %dpx"
                                % (where, expected, after["targetTop"], after["headerBottom"]))
        nomatch = data["nomatch"]
        if nomatch["count"] != 1 or "no section matches" not in (nomatch["items"][0] or "").lower():
            problems.append("%s: a query that matches nothing shows %r instead of saying so"
                            % (where, nomatch["items"][:3]))
        escape = data["after_escape"]
        if escape["open"]:
            problems.append("%s: ESC left the dialog open" % where)
        if escape["focused"] != "searchbtn":
            problems.append("%s: ESC left the cursor on %r instead of the search button"
                            % (where, escape["focused"]))
        if not data["after_slash"]["open"]:
            problems.append("%s: the \"/\" shortcut did not open the dialog" % where)

    if problems:
        for problem in problems[:12]:
            print("SEARCH: %s" % problem, file=sys.stderr)
        print("SEARCH: %d problem(s) across %d of %d check(s)"
              % (len(problems), examined, len(WIDTHS) * (1 + len(QUERIES))), file=sys.stderr)
        return 1
    print("page search: %d check(s) at %d width(s) - the header button opens the dialog on the "
          "pointer and the cursor lands in its input, the unfiltered list names all %d section(s), "
          "%d quer(ies) narrow to the section they name, a miss says so, ENTER lands the section "
          "below the sticky header, ESC returns the cursor to the button and \"/\" reopens it"
          % (examined, len(WIDTHS), len(data["sections"]), len(QUERIES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
