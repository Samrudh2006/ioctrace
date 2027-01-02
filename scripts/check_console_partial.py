#!/usr/bin/env python3
"""When nothing answers, the page says so instead of showing a low score.

The console's own prose makes three promises about a browser run: it cannot read the public blocklists or
another site's TLS and HTTP headers, a run that is missing them says it is partial, and the "not checked"
list names what was skipped. Those promises are the page's argument - a score without the list of what was
skipped is the failure mode the tool exists to avoid - and no guard drove a run to check them.

This does: it serves the repository over a local http server, points every other hostname at a dead port so
no collector can answer, types an indicator, presses Enrich with a real mouse event, and reads what the page
says when every source fails.

What is checked, at 390 and 1440:

* the run finishes and the status line reports zero fields and at least one source error;
* the verdict card says "no answer" and says in words that this is no result rather than a low score - the
  difference the whole tool is about;
* a "Partial run:" sentence names both missing things, the public blocklists and the TLS and HTTP headers;
* a "Not checked" list is on the page;
* the number of claims examined is printed, and a page that never finishes its run fails rather than passing
  with nothing driven.

    python3 scripts/check_console_partial.py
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


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple:
    handler = functools.partial(Quiet, directory=ROOT)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def run_page(chrome, ws_client, port, width, height, http_port):
    profile = mkcase(prefix="cdp-partial-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         # Every hostname but the local server resolves to a dead port, so no collector answers.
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

        ev("var i=document.getElementById('indicator'); i.focus();")
        call("Input.insertText", text="example.com")
        box = ev("(function(){var b=document.getElementById('run'); if(!b) return null;"
                 "b.scrollIntoView({block:'center'}); var q=b.getBoundingClientRect();"
                 "return [q.left+q.width/2, q.top+q.height/2];})()")
        if not box:
            return {"error": "the console has no Enrich button"}
        call("Input.dispatchMouseEvent", type="mousePressed", x=box[0], y=box[1], button="left",
             clickCount=1, buttons=1)
        call("Input.dispatchMouseEvent", type="mouseReleased", x=box[0], y=box[1], button="left",
             clickCount=1, buttons=0)

        status = ""
        for _ in range(60):
            time.sleep(0.5)
            status = (ev("(document.getElementById('status')||{}).textContent") or "").strip()
            if status.startswith("done in") or status.startswith("done:"):
                break

        leaves = """JSON.stringify(Array.prototype.map.call(document.querySelectorAll('body *'),
            function (el) { return el.children.length === 0 ? (el.textContent || '').trim() : ''; })
            .filter(function (t) { return t; }))"""
        text = json.loads(ev(leaves) or "[]")
        verdict = (ev("(document.querySelector('.verdict, #verdict')||{}).textContent") or "").strip()
        ws.close()
        return {"status": status, "verdict": re.sub(r"\s+", " ", verdict), "leaves": text}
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
        print("console partial run: cannot decide - %s is not available here, so nothing was driven "
              "and this is not a pass"
              % missing)
        return 3

    httpd, http_port = serve()
    problems, examined, port = [], 0, 9720
    try:
        for width, height, label in WIDTHS:
            port += 1
            data = chrome_launch.retry(
                lambda p: run_page(chrome, ws_client, p, width, height, http_port), port,
                announce=lambda line: print("console partial: " + line, file=sys.stderr))
            if data is None:
                print("console partial run: cannot decide - the browser never answered at %dpx"
                      % width)
                return 3
            if data.get("error"):
                problems.append("%dpx: %s" % (width, data["error"]))
                continue
            where = "%dpx" % width
            status, leaves = data["status"], data["leaves"]

            examined += 1
            if not status.startswith("done in"):
                problems.append("%s: the run never finished - the status line reads %r"
                                % (where, status[:100]))
                continue
            if not re.search(r"\b0 fields\b", status):
                problems.append("%s: every source failed and the status line does not say 0 fields "
                                "- it reads %r" % (where, status[:100]))
            if not re.search(r"\b([1-9]\d*) source error", status):
                problems.append("%s: every source failed and the status line reports no source "
                                "errors - it reads %r" % (where, status[:100]))

            examined += 1
            verdict = data["verdict"]
            if "no answer" not in verdict.lower():
                problems.append("%s: the verdict card does not say no answer - it reads %r"
                                % (where, verdict[:120]))
            if "no result rather than a low score" not in verdict.lower():
                problems.append("%s: the verdict card does not say this is no result rather than a "
                                "low score - it reads %r" % (where, verdict[:160]))

            examined += 1
            partial = [t for t in leaves if t.lower().startswith("partial run")]
            if not partial:
                problems.append("%s: nothing on the page says the run is partial" % where)
            else:
                said = partial[0].lower()
                for needed in ("blocklists", "tls"):
                    if needed not in said:
                        problems.append("%s: the partial-run sentence does not name %s - it reads %r"
                                        % (where, needed, partial[0][:160]))

            examined += 1
            if not [t for t in leaves if t.lower() == "not checked"]:
                problems.append("%s: the page has no 'Not checked' list, which the partial-run "
                                "sentence promises" % where)
    finally:
        httpd.shutdown()

    if problems:
        for problem in problems[:12]:
            print("PARTIAL: %s" % problem, file=sys.stderr)
        print("PARTIAL: %d problem(s) across %d check(s)" % (len(problems), examined),
              file=sys.stderr)
        return 1
    print("console partial run: %d check(s) at %d width(s) - with every source dead, the status "
          "reports 0 fields and its source errors, the verdict says no answer rather than a low "
          "score, the partial-run sentence names the blocklists and the TLS and HTTP headers, and "
          "the not-checked list is there"
          % (examined, len(WIDTHS)))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
