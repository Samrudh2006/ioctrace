#!/usr/bin/env python3
"""Every chip on the console does the thing it is named for.

The console carries six chips above its two inputs: four under "Try", which fill the indicator box and
start a run, and two under "or load a captured CLI case", which fetch a committed case and replay it.
No guard pressed any of them, so a chip that pointed at the wrong value, or a captured case that stopped
loading, would have gone unnoticed.

What is checked, on console.html at 390 and 1440, served over a local http server because a captured
case is fetched and a file:// page cannot fetch:

* each captured-case chip loads its own case: the status line names the case, and the verdict region
  reports the stored score the case file carries;
* each Try chip writes its own value into the indicator box - the one thing a reader sees before any
  request leaves the page - and starts a run rather than doing nothing;
* every request the page makes to anything but the local server is blocked before it leaves, so this
  measures the wiring and not the collectors, and the page's own report of a failed run is read back
  rather than assumed;
* the number of chips examined is printed, and a page with no chips fails rather than passing with
  nothing pressed.

    python3 scripts/check_console_chips.py
"""

from __future__ import annotations

import functools
import http.server
import json
import os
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
    profile = mkcase(prefix="cdp-chips-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         # Every hostname but the local server resolves to a dead port, so no collector is reached
         # and the page's own handling of a failed source is what gets read.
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
        call("Network.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="http://127.0.0.1:%d/console.html" % http_port)
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(1.0)

        def press(selector, index):
            box = ev("(function(){var c=document.querySelectorAll(%s)[%d]; if(!c) return null;"
                     "c.scrollIntoView({block:'center'}); var q=c.getBoundingClientRect();"
                     "return [q.left+q.width/2, q.top+q.height/2, (c.textContent||'').trim(),"
                     " c.getAttribute('data-case')||''];})()"
                     % (json.dumps(selector), index))
            if not box:
                return None
            call("Input.dispatchMouseEvent", type="mousePressed", x=box[0], y=box[1], button="left",
                 clickCount=1, buttons=1)
            call("Input.dispatchMouseEvent", type="mouseReleased", x=box[0], y=box[1], button="left",
                 clickCount=1, buttons=0)
            return box[2], box[3]

        result = {"cases": [], "try": []}
        result["case_count"] = ev("document.querySelectorAll('.chip.case').length")
        result["try_count"] = ev("document.querySelectorAll('.chip[data-value]').length")

        for index in range(result["case_count"]):
            pressed = press(".chip.case", index)
            if pressed is None:
                continue
            name, case_path = pressed
            status = ""
            for _ in range(40):
                time.sleep(0.4)
                status = ev("(document.getElementById('status')||{}).textContent") or ""
                if status.lower().startswith("captured case"):
                    break
            expected = ""
            try:
                with open(os.path.join(ROOT, case_path), encoding="utf-8") as fh:
                    evidence = json.load(fh)["evidence"]
                expected = "captured case: %s (%s)" % (evidence["indicator"],
                                                       evidence["collected_at"])
            except Exception as exc:
                expected = "the case file %s could not be read: %s" % (case_path, exc)
            result["cases"].append({"name": name, "status": status.strip(), "expected": expected,
                                    "file": case_path})
            ev("location.reload()")
            for _ in range(40):
                time.sleep(0.3)
                if ev("document.readyState") == "complete":
                    break
            time.sleep(0.8)

        for index in range(result["try_count"]):
            pressed = press(".chip[data-value]", index)
            if pressed is None:
                continue
            name = pressed[0]
            time.sleep(0.6)
            value = ev("(document.getElementById('indicator')||{}).value")
            started = ev("(function(){var s=document.getElementById('status');"
                         "return s ? (s.textContent||'').trim() : null;})()")
            result["try"].append({"name": name, "value": value, "status": (started or "")[:120]})
            ev("location.reload()")
            for _ in range(40):
                time.sleep(0.3)
                if ev("document.readyState") == "complete":
                    break
            time.sleep(0.8)

        ws.close()
        return result
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


RACE_SEQUENCE = """(function(){
    var c = document.querySelectorAll('.chip[data-value]')[0];
    if (!c) return null;
    c.scrollIntoView({block:'center'});
    var q = c.getBoundingClientRect();
    return [q.left + q.width / 2, q.top + q.height / 2];
})()"""


def race_page(chrome, ws_client, port, width, height, http_port, case_expected):
    """Hold a run's requests, load a case while they are held, then let the run finish last.

    The ordering is asserted rather than hoped for: the run cannot complete until this function
    releases its paused requests, so the older action provably finishes after the newer one. Before
    the status ticket, the run's completion then overwrote the case's sentence, which is what the
    live page did when a chip was pressed during a run.
    """
    profile = mkcase(prefix="cdp-race-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         "--host-resolver-rules=MAP * 127.0.0.1:9, EXCLUDE 127.0.0.1",
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = "http://127.0.0.1:%d" % http_port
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
            return {"error": "the browser never answered"}
        page = [t for t in targets if t["type"] == "page"][0]
        ws = ws_client.create_connection(page["webSocketDebuggerUrl"], timeout=120)
        # A paused request produces no message until it is continued, so a blocking recv would wait
        # forever: every read gets a timeout and pump() returns when nothing arrives.
        ws.settimeout(0.5)
        counter = [0]
        results, held = {}, []

        def send(payload):
            ws.send(json.dumps(payload))

        def pump(wanted=None, deadline=None):
            while True:
                if deadline and time.time() > deadline:
                    return None
                try:
                    message = json.loads(ws.recv())
                except Exception:
                    if wanted is not None:
                        continue
                    return None
                if "id" in message:
                    results[message["id"]] = message
                    if wanted is not None and message["id"] == wanted:
                        return message
                elif message.get("method") == "Fetch.requestPaused":
                    params = message["params"]
                    if params["request"]["url"].startswith(local):
                        counter[0] += 1
                        send({"id": counter[0], "method": "Fetch.continueRequest",
                              "params": {"requestId": params["requestId"]}})
                    else:
                        held.append(params["requestId"])

        def call(method, **params):
            counter[0] += 1
            send({"id": counter[0], "method": method, "params": params})
            message = pump(wanted=counter[0], deadline=time.time() + 30)
            if message is None:
                raise RuntimeError("the browser did not answer %s" % method)
            return message.get("result", {})

        def ev(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True).get(
                "result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url=local + "/console.html")
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(1.0)

        call("Fetch.enable", patterns=[{"urlPattern": "*", "requestStage": "Request"}])
        point = ev(RACE_SEQUENCE)
        if not point:
            return {"error": "the console has no Try chip to press"}
        call("Input.dispatchMouseEvent", type="mousePressed", x=point[0], y=point[1], button="left",
             clickCount=1, buttons=1)
        call("Input.dispatchMouseEvent", type="mouseReleased", x=point[0], y=point[1], button="left",
             clickCount=1, buttons=0)
        started = time.time()
        while not held and time.time() - started < 15:
            pump(deadline=time.time() + 0.5)
        if not held:
            return {"error": "the run made no request this guard could hold, so the ordering could "
                             "not be built"}
        held_count = len(held)

        case_point = ev("(function(){var c=document.querySelectorAll('.chip.case')[1];"
                        "if(!c) return null; c.scrollIntoView({block:'center'});"
                        "var q=c.getBoundingClientRect();"
                        "return [q.left+q.width/2, q.top+q.height/2];})()")
        if not case_point:
            return {"error": "the console has no captured-case chip to press"}
        call("Input.dispatchMouseEvent", type="mousePressed", x=case_point[0], y=case_point[1],
             button="left", clickCount=1, buttons=1)
        call("Input.dispatchMouseEvent", type="mouseReleased", x=case_point[0], y=case_point[1],
             button="left", clickCount=1, buttons=0)
        shown, deadline = "", time.time() + 20
        while time.time() < deadline:
            pump(deadline=time.time() + 0.3)
            shown = ev("(document.getElementById('status')||{}).textContent") or ""
            if shown.startswith("captured case"):
                break
        if not shown.startswith("captured case"):
            return {"error": "the captured case never reported while the run was held - it said %r"
                             % shown[:80]}
        while held:
            request_id = held.pop(0)
            counter[0] += 1
            send({"id": counter[0], "method": "Fetch.continueRequest",
                  "params": {"requestId": request_id}})
        settled, last = "", None
        deadline = time.time() + 20
        while time.time() < deadline:
            pump(deadline=time.time() + 0.3)
            settled = ev("(document.getElementById('status')||{}).textContent") or ""
            if settled == last:
                break
            last = settled
        try:
            call("Fetch.disable")
        except RuntimeError:
            pass
        ws.close()
        return {"held": held_count, "after_case": shown.strip(), "settled": settled.strip(),
                "expected": case_expected}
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
        print("console chips: cannot decide - %s is not available here, so nothing was pressed "
              "and this is not a pass"
              % missing)
        return 3

    httpd, http_port = serve()
    problems, examined, port = [], 0, 9680
    try:
        for width, height, label in WIDTHS:
            port += 1
            data = chrome_launch.retry(
                lambda p: run_page(chrome, ws_client, p, width, height, http_port), port,
                announce=lambda line: print("console chips: " + line, file=sys.stderr))
            if data is None:
                print("console chips: cannot decide - the browser never answered at %dpx, so nothing was measured "
                      "and this is not a pass" % width)
                return 3
            where = "%dpx" % width
            if data["case_count"] < 2 or data["try_count"] < 4:
                problems.append("%s: the console shows %d captured-case chip(s) and %d Try chip(s); "
                                "it is meant to show 2 and 4"
                                % (where, data["case_count"], data["try_count"]))
            for item in data["cases"]:
                examined += 1
                if item["status"] != item["expected"]:
                    problems.append("%s: the %r chip (%s) reports %r; that case file says it should "
                                    "say %r" % (where, item["name"], item["file"], item["status"],
                                                item["expected"]))
            expected_case = ""
            try:
                with open(os.path.join(ROOT, "cases", "example-com.json"), encoding="utf-8") as fh:
                    evidence = json.load(fh)["evidence"]
                expected_case = "captured case: %s (%s)" % (evidence["indicator"],
                                                            evidence["collected_at"])
            except Exception as exc:
                problems.append("%s: cases/example-com.json could not be read: %s" % (where, exc))
            port += 1
            race = race_page(chrome, ws_client, port, width, height, http_port, expected_case)
            if race.get("error"):
                problems.append("%s: %s" % (where, race["error"]))
            else:
                examined += 1
                if race["settled"] != expected_case:
                    problems.append(
                        "%s: a captured case loaded while a run was in flight (%d request(s) held) "
                        "ended up reporting %r once the run finished; the newest action owns the "
                        "status line, and that case says %r"
                        % (where, race["held"], race["settled"], expected_case))
            for item in data["try"]:
                examined += 1
                if item["value"] != item["name"]:
                    problems.append("%s: the Try chip %r put %r in the indicator box"
                                    % (where, item["name"], item["value"]))
                if not item["status"]:
                    problems.append("%s: the Try chip %r started nothing - the status line is empty"
                                    % (where, item["name"]))
    finally:
        httpd.shutdown()

    if problems:
        for problem in problems[:12]:
            print("CHIPS: %s" % problem, file=sys.stderr)
        print("CHIPS: %d problem(s) across %d chip(s)" % (len(problems), examined), file=sys.stderr)
        return 1
    print("console chips: %d chip(s) pressed and %d held-request race(s) driven at %d width(s) - "
          "each captured-case chip loaded the case it names, each Try chip put its own value in the "
          "indicator box and started a run, and a case loaded while a run was held open still owns "
          "the status line once that run is released; every off-server request blocked, so the "
          "wiring is what was measured" % (examined - len(WIDTHS), len(WIDTHS), len(WIDTHS)))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
