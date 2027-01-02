#!/usr/bin/env python3
"""The console's list controls do what they say, including the one that stores something.

The batch panel has three controls nobody pressed: "Analyse list", "Clear", and the "remember this list"
box. The box is the one that matters most - it is the only control on the page that writes to the
visitor's device - and its promise is narrow: nothing is stored unless it is ticked, what is stored is
named out loud with its size and time, and Clear deletes it.

What is checked, on console.html at 390 and 1440, served over a local http server so the page is the
real one:

* the box starts unticked and nothing is stored when the page loads;
* typing a two-line list and pressing "Analyse list" with a real mouse event reports "found 2 entries",
  shows the batch section, stores the list, and says so in the note under the box;
* pressing "Clear" empties the box, hides the section, clears the status, unticks the box, deletes the
  stored list, and says it deleted it;
* with the box unticked, analysing a list stores nothing at all;
* the number of (control, width) checks examined is printed, and a page missing any of the three
  controls fails rather than passing with nothing pressed.

Every hostname but the local server resolves to a dead port, so no collector is reached: this measures
the controls, not the sources.

    python3 scripts/check_console_batch.py
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import chrome_launch
from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))
STORE_KEY = "ioctrace.batch.input/1"
LIST = "example.com\n8.8.8.8"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple:
    handler = functools.partial(Quiet, directory=ROOT)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def run_page(chrome, ws_client, port, width, height, http_port):
    profile = mkcase(prefix="cdp-batch-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         "--host-resolver-rules=MAP * 127.0.0.1:9, EXCLUDE 127.0.0.1",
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
            return {
                "remember_checked": ev("!!(document.getElementById('batch-remember')||{}).checked"),
                "stored": ev("(function(){try{return localStorage.getItem(%s);}catch(e){return 'threw';}})()"
                             % json.dumps(STORE_KEY)),
                "note": (ev("(document.getElementById('batch-remember-note')||{}).textContent") or "").strip(),
                "status": (ev("(document.getElementById('batch-status')||{}).textContent") or "").strip(),
                "box": ev("(document.getElementById('batch-input')||{}).value"),
                "section_hidden": ev("(document.getElementById('batch-section')||{}).hidden"),
            }

        def press(selector):
            box = ev("(function(){var c=document.querySelector(%s); if(!c) return null;"
                     "c.scrollIntoView({block:'center'}); var q=c.getBoundingClientRect();"
                     "return [q.left+q.width/2, q.top+q.height/2];})()" % json.dumps(selector))
            if not box:
                return False
            call("Input.dispatchMouseEvent", type="mousePressed", x=box[0], y=box[1], button="left",
                 clickCount=1, buttons=1)
            call("Input.dispatchMouseEvent", type="mouseReleased", x=box[0], y=box[1], button="left",
                 clickCount=1, buttons=0)
            return True

        def type_list(text):
            """Type into the list box the way a paste does, through the browser's own insertion.

            Per-character key events landed nowhere when the box was not the focused element; an
            insertText into the focused box is what a paste is, and it fires the same input events.
            """
            ev("var b=document.getElementById('batch-input'); b.focus(); b.value='';"
               "b.dispatchEvent(new Event('input'));")
            call("Input.insertText", text=text)
            time.sleep(0.3)

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="http://127.0.0.1:%d/console.html" % http_port)
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.8)
        ev("try{localStorage.removeItem(%s);}catch(e){}" % json.dumps(STORE_KEY))

        result = {}
        result["at_load"] = state()

        if not press("#batch-input"):
            return {"error": "the console has no #batch-input, so the list controls are not there"}
        # The box is opt-in: tick it the way a visitor does, then analyse.
        if not press("#batch-remember"):
            return {"error": "the console has no remember box"}
        result["after_tick"] = state()
        type_list(LIST)
        if not press("#batch-run"):
            return {"error": "the console has no #batch-run button"}
        time.sleep(0.4)
        result["status_early"] = state()["status"]
        time.sleep(1.2)
        result["after_analyse"] = state()

        if not press("#batch-clear"):
            return {"error": "the console has no Clear button"}
        time.sleep(0.6)
        result["after_clear"] = state()

        # Unticked: analysing a list must store nothing. Clear unticked it already.
        type_list(LIST)
        press("#batch-run")
        time.sleep(1.5)
        result["unticked"] = state()

        # The 100,000-character boundary the page states. A list under the cap is stored and named;
        # a list over it is refused with both numbers, and the record already stored is left alone
        # rather than replaced by a shorter copy. Typing is what stores: the box is ticked here.
        press("#batch-remember")
        time.sleep(0.3)
        type_list("b" * 99999)
        time.sleep(1.2)
        result["under_cap"] = state()
        type_list("c" * 100001)
        time.sleep(1.2)
        result["over_cap"] = state()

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
        print("console list controls: cannot decide - %s is not available here, so nothing was pressed "
              "and this is not a pass"
              % missing)
        return 3

    httpd, http_port = serve()
    problems, examined, port = [], 0, 9700
    try:
        for width, height, label in WIDTHS:
            port += 1
            data = chrome_launch.retry(
                lambda p: run_page(chrome, ws_client, p, width, height, http_port), port,
                announce=lambda line: print("console batch: " + line, file=sys.stderr))
            if data is None:
                print("console list controls: cannot decide - the browser never answered at %dpx"
                      % width)
                return 3
            if data.get("error"):
                problems.append("%dpx: %s" % (width, data["error"]))
                continue
            where = "%dpx" % width

            examined += 1
            at_load = data["at_load"]
            if at_load["remember_checked"]:
                problems.append("%s: the remember box is already ticked when the page loads, so a "
                                "visitor who never asked for it would have their list stored" % where)
            if at_load["stored"]:
                problems.append("%s: something is already stored under %s before the visitor ticked "
                                "anything" % (where, STORE_KEY))

            examined += 1
            examined += 1
            if not data["after_tick"]["remember_checked"]:
                problems.append("%s: pressing the remember box did not tick it" % where)
            after = data["after_analyse"]
            early = data.get("status_early") or ""
            # The page names the count in whichever sentence it is on: "found 2 entries",
            # "querying 1/2", "done: 2 queried". Any of them proves it read the whole list.
            if not re.search(r"2 entries|1/2|2 queried", early + " " + after["status"]):
                problems.append("%s: pressing Analyse list on a two-line list reports %r and then "
                                "%r, neither of which names 2 entries"
                                % (where, early[:80], after["status"][:80]))
            if after["section_hidden"]:
                problems.append("%s: pressing Analyse list left the batch section hidden" % where)
            if not after["stored"]:
                problems.append("%s: the list was analysed with the remember box ticked and nothing "
                                "was stored" % where)
            if not after["note"].startswith("Remembered "):
                problems.append("%s: the box was ticked and the note says %r instead of naming what "
                                "was stored" % (where, after["note"][:90]))

            examined += 1
            cleared = data["after_clear"]
            if cleared["box"]:
                problems.append("%s: Clear left %r in the box" % (where, cleared["box"][:40]))
            if not cleared["section_hidden"]:
                problems.append("%s: Clear left the batch section on screen" % where)
            if cleared["status"]:
                problems.append("%s: Clear left the status line reading %r"
                                % (where, cleared["status"][:60]))
            if cleared["remember_checked"]:
                problems.append("%s: Clear left the remember box ticked" % where)
            if cleared["stored"]:
                problems.append("%s: Clear left the list stored on the device" % where)
            if "Deleted the remembered list" not in cleared["note"]:
                problems.append("%s: Clear left the note reading %r instead of saying it deleted the "
                                "list" % (where, cleared["note"][:90]))

            examined += 1
            under = data["under_cap"]
            if "Remembered 99999 characters" not in under["note"]:
                problems.append("%s: a 99,999-character list under the cap is not remembered - the note "
                                "reads %r" % (where, under["note"][:100]))
            if not under["stored"]:
                problems.append("%s: a 99,999-character list under the cap stored nothing" % where)

            examined += 1
            over = data["over_cap"]
            if "100001" not in over["note"] or "100000" not in over["note"]:
                problems.append("%s: a 100,001-character list is over the cap and the note does not name "
                                "both numbers - it reads %r" % (where, over["note"][:120]))
            if "nothing was stored" not in over["note"]:
                problems.append("%s: a 100,001-character list is over the cap and the note does not say "
                                "nothing was stored - it reads %r" % (where, over["note"][:120]))
            if over["stored"] != under["stored"]:
                problems.append("%s: refusing a list over the cap changed what was stored: %s characters "
                                "became %s, so the device now holds a copy the visitor did not ask for"
                                % (where, len(under["stored"] or ""), len(over["stored"] or "")))
            if not (over["box"] or "").startswith("c"):
                problems.append("%s: the box no longer holds the list the visitor typed after the refusal"
                                % where)

            examined += 1
            unticked = data["unticked"]
            if unticked["stored"]:
                problems.append("%s: with the remember box unticked, analysing a list still stored it "
                                "on the device" % where)
            if not unticked["status"]:
                problems.append("%s: with the box unticked the list was not analysed at all - the "
                                "status line is empty" % where)
    finally:
        httpd.shutdown()

    if problems:
        for problem in problems[:12]:
            print("LIST CONTROLS: %s" % problem, file=sys.stderr)
        print("LIST CONTROLS: %d problem(s) across %d check(s)" % (len(problems), examined),
              file=sys.stderr)
        return 1
    print("console list controls: %d check(s) at %d width(s) - the remember box starts unticked with "
          "nothing stored, Analyse list reports the entries it found, stores the list only when the "
          "box is ticked, a list under the 100,000-character cap is stored and a list over it is refused "
          "naming both numbers with the stored record left untouched, and Clear empties the box, hides "
          "the section, deletes the stored list and says so; with every off-server request blocked"
          % (examined, len(WIDTHS)))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
