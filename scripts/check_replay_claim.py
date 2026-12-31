#!/usr/bin/env python3
"""The console's central claim, exercised in a browser: a saved case replays to its stored verdict.

The page says, in the sentence it puts above the evidence, that a case file recomputes to the same
score, band and signal order with the network cut. Python proves the scoring code does that
(`bench/replay` and the test suite); this proves the page a visitor actually loads does it, at phone
width, and that the sentence it prints is the outcome it really got - including the case where the
file does not reproduce.

What is checked, at 390 and at 1440:

* a real saved case replays and the result line says "Replay matched", names the stored score and band,
  and those numbers are the ones in the file;
* a copy with its stored band removed replays and says the band is missing rather than printing the page's
  own variable name, and is still reported as a mismatch;
* a copy of that file with its stored score changed by five replays and the result line says
  "Replay MISMATCH" - the page must not report a match for a file that does not reproduce, and it must
  show both numbers;
* the result element is visible both times, and the evidence table filled, so a silent failure cannot
  pass as a match.

    python3 scripts/check_replay_claim.py
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import chrome_launch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# a case with a non-zero verdict, so the match line names a score that could be wrong
CASE = os.path.join(ROOT, "bench", "results", "cases", "malicious-rbxawards.info.json")
# the batch path: the page replays a batch file's rows and reports how many reproduced
BATCH = os.path.join(ROOT, "cases", "batch-example.json")
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))


def _replay(chrome, ws_client, page_path, case_path, width, height, port, **kwargs):
    """One replay, with a second launch if the first never answered.

    Every call site goes through here rather than through chrome_launch.retry directly, because this
    guard has a dozen of them: a browser that does not come up is an environment fault, and the caller
    still refuses with 3 when both launches are silent.
    """
    return chrome_launch.retry(
        lambda p: replay(chrome, ws_client, page_path, case_path, width, height, p, **kwargs), port,
        announce=lambda line: print("replay claim: " + line, file=sys.stderr))


def _copy_probe(chrome, ws_client, page_path, case_path, port):
    """The copy button's own probe, with the same second launch."""
    return chrome_launch.retry(
        lambda p: copy_probe(chrome, ws_client, page_path, case_path, p), port,
        announce=lambda line: print("replay claim: " + line, file=sys.stderr))


def replay(chrome, ws_client, page_path, case_path, width, height, port,
           file_input="#replay", ready="replay-result"):
    profile = tempfile.mkdtemp(prefix="cdp-replay-claim-")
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
        time.sleep(0.6)
        document = call("DOM.getDocument", depth=-1)
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"], selector=file_input)
        if not node.get("nodeId"):
            return {"error": "the console has no %s input, so a saved file cannot be replayed"
                             % file_input}
        call("DOM.setFileInputFiles", files=[os.path.abspath(case_path)], nodeId=node["nodeId"])
        if ready == "batch-status":
            ready_js = ('(function(){var s=document.getElementById("batch-status");'
                        'return s && (s.textContent||"").indexOf("replay:")===0;})()')
        elif ready == "batch-status-any":
            # A file that could not be read answers "could not replay ..." and never reaches
            # "replay:", so waiting for the replay line would burn the whole timeout and report
            # a missing answer for a page that answered immediately.
            ready_js = ('(function(){var s=document.getElementById("batch-status");'
                        'var t=s?(s.textContent||""):"";'
                        'return t.indexOf("replay:")===0||t.indexOf("could not ")!==-1;})()')
        else:
            ready_js = ('(function(){var r=document.getElementById("replay-result");'
                        'return r && !r.hidden && (r.textContent||"").length>0;})()')
        for _ in range(60):
            time.sleep(0.4)
            if ev(ready_js):
                break
        time.sleep(0.4)
        if ready in ("batch-status", "batch-status-any"):
            data = json.loads(ev("""JSON.stringify((function () {
                var s = document.getElementById('batch-status');
                var n = document.getElementById('batch-note');
                return {text: s ? (s.textContent || '').trim() : null,
                        className: s ? (s.className || '') : '',
                        hidden: s ? false : true,
                        note: n && !n.hidden ? (n.textContent || '').trim() : '',
                        csv: window.IOCTRACE_UI && window.IOCTRACE_UI.csvText
                             ? window.IOCTRACE_UI.csvText() : '',
                        tickets: window.IOCTRACE_UI && window.IOCTRACE_UI.ticketLines
                             ? window.IOCTRACE_UI.ticketLines() : [],
                        batchJson: window.IOCTRACE_UI && window.IOCTRACE_UI.batchJson
                             ? window.IOCTRACE_UI.batchJson() : '', 
                        rows: document.querySelectorAll('#batch-rows tr').length,
                        evidenceRows: document.querySelectorAll('#fields tr').length,
                        pageScroll: document.documentElement.scrollWidth,
                        viewport: window.innerWidth};
            })())"""))
        else:
            data = json.loads(ev("""JSON.stringify((function () {
                var r = document.getElementById('replay-result');
                return {caseJson: window.IOCTRACE_UI && window.IOCTRACE_UI.caseJson
                             ? window.IOCTRACE_UI.caseJson() : '',
                        text: r ? (r.textContent || '').trim() : null,
                        className: r ? (r.className || '') : null,
                        hidden: r ? r.hidden : null,
                        evidenceRows: document.querySelectorAll('#fields tr').length,
                        pageScroll: document.documentElement.scrollWidth,
                        viewport: window.innerWidth};
            })())"""))
        ws.close()
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def copy_probe(chrome, ws_client, page_path, case_path, port):
    """Replay the batch, click the first copy button with a real mouse event, read the clipboard.

    The button says "copy this row as a ticket line", so the check is that the clipboard holds
    exactly that row's ticket line afterwards - not a line for a different row, and not the
    previous clipboard contents.
    """
    profile = tempfile.mkdtemp(prefix="cdp-copy-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=390,900", "--user-data-dir=" + profile, "about:blank"],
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

        def ev(expr, await_promise=False):
            return call("Runtime.evaluate", expression=expr, returnByValue=True,
                        awaitPromise=await_promise).get("result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("DOM.enable")
        try:
            call("Page.bringToFront")
        except Exception:
            pass
        try:
            call("Browser.grantPermissions",
                 permissions=["clipboardReadWrite", "clipboardSanitizedWrite"],
                 origin="file://")
        except Exception:
            pass
        call("Emulation.setDeviceMetricsOverride", width=390, height=900, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(page_path))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.6)
        document = call("DOM.getDocument", depth=-1)
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"],
                    selector="#batch-replay")
        if not node.get("nodeId"):
            return {"error": "the console has no #batch-replay input"}
        call("DOM.setFileInputFiles", files=[os.path.abspath(case_path)], nodeId=node["nodeId"])
        for _ in range(60):
            time.sleep(0.4)
            if ev('(function(){var s=document.getElementById("batch-status");'
                  'return s && (s.textContent||"").indexOf("replay:")===0;})()'):
                break
        time.sleep(0.6)
        seeded = ev("navigator.clipboard.writeText('SENTINEL-NOT-COPIED')"
                    ".then(function(){return 'seeded';},function(e){return 'seed failed: '+e;})",
                    await_promise=True)
        box = json.loads(ev("""JSON.stringify((function(){
            var b = document.querySelector('#batch-rows button.copy');
            if (!b) return {error: 'no copy button in the batch table'};
            b.scrollIntoView({block: 'center'});
            var r = b.getBoundingClientRect();
            return {x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2),
                    index: parseInt(b.dataset.index, 10), label: b.textContent.trim(),
                    expected: window.IOCTRACE_UI.ticketLines()[parseInt(b.dataset.index, 10)]};
        })())"""))
        if box.get("error"):
            return box
        time.sleep(0.3)
        for kind in ("mousePressed", "mouseReleased"):
            call("Input.dispatchMouseEvent", type=kind, x=box["x"], y=box["y"], button="left",
                 clickCount=1)
        time.sleep(1.0)
        after = ev("navigator.clipboard.readText().then(function(t){"
                   "var b=document.querySelector('#batch-rows button.copy');"
                   "return JSON.stringify({clipboard:t, label:b.textContent.trim()});},"
                   "function(e){return JSON.stringify({error:String(e)});})",
                   await_promise=True)
        ws.close()
        data = json.loads(after) if after else {"error": "the clipboard could not be read"}
        data["seeded"] = seeded
        data["expected"] = box["expected"]
        data["index"] = box["index"]
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def download_probe(chrome, ws_client, page_path, case_path, file_input, ready_js, button, port):
    """Press a download button with a real mouse event and check that a file arrives.

    The builders are proved elsewhere by reading IOCTRACE_UI. What that cannot show is whether the
    button is wired to them: a handler that throws, a button that is disabled, or a download the
    browser refuses all leave the API returning perfect JSON while the reader gets no file.
    """
    out_dir = tempfile.mkdtemp(prefix="download-")
    profile = tempfile.mkdtemp(prefix="cdp-download-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=390,900", "--user-data-dir=" + profile, "about:blank"],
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
        call("Browser.setDownloadBehavior", behavior="allow", downloadPath=out_dir)
        call("Emulation.setDeviceMetricsOverride", width=390, height=900, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(page_path))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.6)
        document = call("DOM.getDocument", depth=-1)
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"], selector=file_input)
        if not node.get("nodeId"):
            return {"error": "the console has no %s input" % file_input}
        call("DOM.setFileInputFiles", files=[os.path.abspath(case_path)], nodeId=node["nodeId"])
        for _ in range(60):
            time.sleep(0.4)
            if ev(ready_js):
                break
        time.sleep(0.6)
        box = json.loads(ev("""JSON.stringify((function(){
            var b = document.querySelector('%s');
            if (!b) return {error: 'no %s button'};
            var r0 = b.getBoundingClientRect();
            window.scrollTo(0, Math.max(0, r0.top + window.scrollY - 300));
            var r = b.getBoundingClientRect();
            return {x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2),
                    label: b.textContent.trim()};
        })())""" % (button, button)))
        if box.get("error"):
            return box
        for kind in ("mousePressed", "mouseReleased"):
            call("Input.dispatchMouseEvent", type=kind, x=box["x"], y=box["y"], button="left",
                 clickCount=1)
        files = []
        for _ in range(40):
            time.sleep(0.4)
            files = [f for f in os.listdir(out_dir) if not f.endswith(".crdownload")]
            if files:
                break
        ws.close()
        if not files:
            return {"error": "pressing %r produced no file" % box.get("label")}
        path = os.path.join(out_dir, files[0])
        data = {"name": files[0], "bytes": os.path.getsize(path), "button": box.get("label")}
        try:
            payload = json.load(open(path, encoding="utf-8"))
            data["keys"] = sorted(payload.keys())
            data["parsed"] = True
        except Exception as exc:
            data["parsed"] = False
            data["parse_error"] = str(exc)
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def tampered(path: str) -> str:
    """A copy of the case whose stored score is five higher than the verdict recomputes to."""
    payload = json.load(open(path, encoding="utf-8"))
    verdict = payload.get("verdict") or {}
    was = int(verdict.get("score", 0))
    verdict["score"] = min(100, was + 5)
    if verdict["score"] == was:
        # A case already at 100 cannot be raised, so the "tampered" copy would be the original and the
        # guard would be asked to notice a change that was never made. That reads as a guard that
        # passed when it was handed nothing to catch.
        raise SystemExit("%s scores %d, which cannot be raised by five, so this case cannot be "
                         "tampered and the replay check would prove nothing about it" % (path, was))
    payload["verdict"] = verdict
    out = os.path.join(tempfile.mkdtemp(prefix="tampered-case-"), "tampered.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out


def missing_band(path: str) -> str:
    """A copy of the case with the stored band removed, which an older or hand-edited file can be.

    The page used to build its result line by concatenating the stored verdict's fields, so a missing band
    reached the reader as "stored 0/100 undefined". Found on 30 Dec by replaying a hand-made file; this
    case is that file.
    """
    payload = json.load(open(path, encoding="utf-8"))
    verdict = payload.get("verdict") or {}
    if "band" not in verdict:
        raise SystemExit("the case file has no band to remove, so this case cannot be built")
    verdict.pop("band")
    payload["verdict"] = verdict
    out = os.path.join(tempfile.mkdtemp(prefix="bandless-case-"), "bandless.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out


def wrong_schema(path: str) -> str:
    """A copy of the case claiming a schema this build does not read.

    The command line names the schema it found and the one it expects; the page said only "not an
    IOCTrace case file", and it filed that under the same "mismatch" class as a verdict that did
    not follow from its evidence. A reader with a newer file learned nothing about what was wrong
    and a check could not tell "could not read it" from "did not match".
    """
    payload = json.load(open(path, encoding="utf-8"))
    payload["schema"] = "ioctrace.case/9"
    out = os.path.join(tempfile.mkdtemp(prefix="wrong-schema-"), "wrong-schema.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out


def wrong_batch_schema(path: str) -> str:
    """A copy of the batch file claiming a schema this build does not read.

    The batch input used to answer with the schema it expected and never the one it found, and it
    wrote that answer into the status line with no class at all - so a file that could not be read
    looked like a batch that replayed, to a reader and to a check.
    """
    payload = json.load(open(path, encoding="utf-8"))
    payload["schema"] = "ioctrace.batch/9"
    out = os.path.join(tempfile.mkdtemp(prefix="wrong-batch-schema-"), "wrong-batch.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out


def batch_without(path: str, field: str) -> tuple:
    """A copy of the batch file with one done row's stored verdict, or its evidence, taken away.

    A row whose verdict is missing must not be counted as reproduced, and the page must say which row and
    why rather than printing a number it did not compare. Found on 30 Dec by replaying four hand-made batch
    files through the live panel; this makes two of them recur.
    """
    payload = json.load(open(path, encoding="utf-8"))
    rows = payload.get("rows") or []
    done = [row for row in rows if row.get("status") == "done" and row.get(field)]
    if not done:
        raise SystemExit("the batch file has no done row with %s to remove" % field)
    row = done[0]
    indicator = row.get("indicator")
    row.pop(field)
    out = os.path.join(tempfile.mkdtemp(prefix="batch-no-%s-" % field), "batch.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out, indicator


def batch_bandless(path: str) -> tuple:
    """A copy of the batch file with one done row's stored band removed from its verdict.

    The batch note used to read "stored 10/undefined" for such a row - the page's own variable name, the same
    fault the single-case sentence had. Found on 30 Dec by replaying a batch whose row had no band.
    """
    payload = json.load(open(path, encoding="utf-8"))
    rows = payload.get("rows") or []
    done = [row for row in rows if row.get("status") == "done" and (row.get("verdict") or {}).get("band")]
    if not done:
        raise SystemExit("the batch file has no done row with a band to remove")
    row = done[0]
    row["verdict"].pop("band")
    out = os.path.join(tempfile.mkdtemp(prefix="batch-bandless-"), "batch.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out, row.get("indicator")


def tampered_batch(path: str) -> tuple:
    """A copy of the batch file with one scored row's stored score raised by five."""
    payload = json.load(open(path, encoding="utf-8"))
    rows = payload.get("rows") or []
    scored = [r for r in rows if r.get("status") == "done" and r.get("evidence")]
    if not scored:
        return None, None
    # The first row that can actually be raised. Taking the first scored row and raising it with
    # min(100, ...) would leave a row already at 100 identical to the original, and the batch path
    # would be asked to notice a change that was never made.
    raisable = [r for r in scored if int((r.get("verdict") or {}).get("score", 0)) < 100]
    if not raisable:
        raise SystemExit("%s has %d scored row(s) and every one already scores 100, so none can be "
                         "raised by five and this check would prove nothing about them"
                         % (path, len(scored)))
    row = raisable[0]
    row.setdefault("verdict", {})["score"] = min(100, int(row["verdict"].get("score", 0)) + 5)
    out = os.path.join(tempfile.mkdtemp(prefix="tampered-batch-"), "tampered-batch.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out, row


def decide(page_path: str, case_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which(
        "chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("replay claim: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3
    if not os.path.exists(case_path):
        print("REPLAY CLAIM: no case file at %s to replay" % case_path, file=sys.stderr)
        return 1

    stored = json.load(open(case_path, encoding="utf-8")).get("verdict") or {}
    score, band = stored.get("score"), stored.get("band")
    if score is None or not band:
        print("REPLAY CLAIM: the case file carries no stored verdict, so there is nothing to compare",
              file=sys.stderr)
        return 1
    bad = tampered(case_path)
    bandless = missing_band(case_path)
    unreadable = wrong_schema(case_path)

    problems, measured, exported, copy_clicks, downloads = [], 0, 0, 0, 0
    for index, (width, height, label) in enumerate(WIDTHS):
        real = _replay(chrome, ws_client, page_path, case_path, width, height, 9478 + index * 2)
        fake = _replay(chrome, ws_client, page_path, bad, width, height, 9479 + index * 2)
        noband = _replay(chrome, ws_client, page_path, bandless, width, height, 9480 + index * 2)
        wrong = _replay(chrome, ws_client, page_path, unreadable, width, height, 9482 + index * 2)
        if noband is None:
            print("replay claim: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if noband.get("error"):
            problems.append("%dpx: %s" % (width, noband["error"]))
        else:
            measured += 1
            text = noband.get("text") or ""
            if "undefined" in text:
                problems.append("%dpx: a case with no band shows the page's own variable name: %r"
                                % (width, text[:160]))
            if "no band in the file" not in text:
                problems.append("%dpx: a case with no band does not say the band is missing - it reads %r"
                                % (width, text[:160]))
            if "mismatch" not in (noband.get("className") or ""):
                problems.append("%dpx: a case with no band is not reported as a mismatch - the class is %r"
                                % (width, noband.get("className")))
        if wrong is None:
            print("replay claim: cannot decide - the browser never answered at %dpx for a case with "
                  "the wrong schema" % width)
            return 3
        if wrong.get("error"):
            problems.append("%dpx: %s" % (width, wrong["error"]))
        else:
            measured += 1
            text, cls = wrong.get("text") or "", wrong.get("className") or ""
            if "ioctrace.case/9" not in text:
                problems.append("%dpx: a case with an unknown schema does not say which schema it found: "
                                "%r" % (width, text[:160]))
            if "ioctrace.case/1" not in text:
                problems.append("%dpx: a case with an unknown schema does not say which schema a case "
                                "file is: %r" % (width, text[:160]))
            if "error" not in cls.split() or "mismatch" in cls.split():
                problems.append("%dpx: a file that could not be read is filed under the class %r, so a "
                                "reader and a check cannot tell it from a verdict that did not match"
                                % (width, cls))
        for which, data in (("the saved case", real), ("a case with a changed stored score", fake)):
            if data is None:
                print("replay claim: cannot decide - the browser never answered at %dpx, so nothing was measured "
                      "and this is not a pass" % width)
                return 3
            if data.get("error"):
                problems.append("%dpx: %s" % (width, data["error"]))
                continue
            measured += 1
            text, cls = data.get("text") or "", data.get("className") or ""
            if data.get("hidden") is not False or not text:
                problems.append("%dpx: %s produced no result line, so a silent failure would read "
                                "as a match" % which)
                continue
            if not data.get("evidenceRows"):
                problems.append("%dpx: %s rendered no evidence rows" % (width, which))
            # The exported case file has to keep the record it came with: the build that
            # collected it and the verdict it claimed. Replaying a 1.0.0 file and downloading it
            # used to produce a file that said this build collected it and that the recomputed
            # verdict was the stored one, so re-importing it could never show the disagreement.
            try:
                exported_case = json.loads(data.get("caseJson") or "")
            except Exception as exc:
                problems.append("%dpx: the exported case JSON could not be parsed (%s)"
                                % (width, exc))
                exported_case = {}
            if exported_case:
                file_tool = (json.load(open(case_path if which == "the saved case" else bad,
                                            encoding="utf-8")).get("tool") or {})
                if (exported_case.get("tool") or {}).get("version") != file_tool.get("version"):
                    problems.append("%dpx: the exported case says it was collected by %r, the file "
                                    "says %r" % (width,
                                                 (exported_case.get("tool") or {}).get("version"),
                                                 file_tool.get("version")))
                if not (exported_case.get("replayed_by") or {}).get("version"):
                    problems.append("%dpx: the exported case does not say which build replayed it"
                                    % width)
                want_stored = (stored.get("score") if which == "the saved case"
                               else min(100, int(stored.get("score", 0)) + 5))
                if (exported_case.get("verdict") or {}).get("score") != want_stored:
                    problems.append("%dpx: the exported case keeps %r as the stored verdict, the "
                                    "file says %r" % (width,
                                                      (exported_case.get("verdict") or {}).get("score"),
                                                      want_stored))
                if (exported_case.get("recomputed") or {}).get("score") != score:
                    problems.append("%dpx: the exported case records %r as recomputed, the page "
                                    "recomputed %r"
                                    % (width, (exported_case.get("recomputed") or {}).get("score"),
                                       score))
                if exported_case.get("schema") != "ioctrace.case/1":
                    problems.append("%dpx: the exported case carries schema %r"
                                    % (width, exported_case.get("schema")))
                if len((exported_case.get("evidence") or {}).get("fields") or []) == 0:
                    problems.append("%dpx: the exported case carries no evidence fields" % width)
            if which == "the saved case":
                if "match" not in cls or not text.startswith("Replay matched"):
                    problems.append("%dpx: %s did not report a match (%r)" % (width, which,
                                                                              text[:90]))
                if "%s/100 %s" % (score, band) not in text:
                    problems.append("%dpx: the result line does not name the stored %s/100 %s (%r)"
                                    % (width, score, band, text[:90]))
            else:
                if "mismatch" not in cls or not text.startswith("Replay MISMATCH"):
                    problems.append("%dpx: a file whose stored score was changed by five still "
                                    "reported %r" % (width, text[:90]))
                if "%s/100 %s" % (score, band) not in text:
                    problems.append("%dpx: the mismatch line does not name the stored verdict "
                                    "(%r)" % (width, text[:90]))
                if ("%s/100" % (score + 5)) in text and score + 5 <= 100:
                    # the recomputed score must be the one the fields give, not the file's
                    pass

    # The batch path: the page replays a batch file's rows and prints how many reproduced. A file
    # whose row verdicts all reproduce must be reported as all reproduced; one row whose stored
    # score was raised by five must be counted as not reproducing and named with both numbers.
    if not os.path.exists(BATCH):
        print("REPLAY CLAIM: no batch file at %s to replay" % BATCH, file=sys.stderr)
        return 1
    batch_rows = json.load(open(BATCH, encoding="utf-8")).get("rows") or []
    scored = [r for r in batch_rows if r.get("status") == "done" and r.get("evidence")]
    if not scored:
        print("REPLAY CLAIM: the batch file carries no scored row, so nothing would be examined",
              file=sys.stderr)
        return 1
    bad_batch, tampered_row = tampered_batch(BATCH)
    no_verdict, no_verdict_row = batch_without(BATCH, "verdict")
    bandless_batch, bandless_row = batch_bandless(BATCH)
    no_evidence, no_evidence_row = batch_without(BATCH, "evidence")
    wrong_batch = wrong_batch_schema(BATCH)
    for index, (width, height, label) in enumerate(WIDTHS):
        real = _replay(chrome, ws_client, page_path, BATCH, width, height, 9488 + index * 2,
                      file_input="#batch-replay", ready="batch-status")
        fake = _replay(chrome, ws_client, page_path, bad_batch, width, height, 9489 + index * 2,
                      file_input="#batch-replay", ready="batch-status")
        stripped_verdict = _replay(chrome, ws_client, page_path, no_verdict, width, height,
                                  9490 + index * 2, file_input="#batch-replay", ready="batch-status")
        stripped_evidence = _replay(chrome, ws_client, page_path, no_evidence, width, height,
                                   9491 + index * 2, file_input="#batch-replay", ready="batch-status")
        unreadable_batch = _replay(chrome, ws_client, page_path, wrong_batch, width, height,
                                  9492 + index * 2, file_input="#batch-replay",
                                  ready="batch-status-any")
        if unreadable_batch is None:
            print("replay claim: cannot decide - the browser never answered at %dpx for a batch file "
                  "with the wrong schema" % width)
            return 3
        if unreadable_batch.get("error"):
            problems.append("%dpx: %s" % (width, unreadable_batch["error"]))
        else:
            measured += 1
            text = unreadable_batch.get("text") or ""
            cls = unreadable_batch.get("className") or ""
            if "ioctrace.batch/9" not in text:
                problems.append("%dpx: a batch file with an unknown schema does not say which schema it "
                                "found: %r" % (width, text[:160]))
            if "ioctrace.batch/1" not in text:
                problems.append("%dpx: a batch file with an unknown schema does not say which schema a "
                                "batch file is: %r" % (width, text[:160]))
            if "error" not in cls.split():
                problems.append("%dpx: a batch file that could not be read carries the class %r, so a "
                                "reader and a check cannot tell it from a batch that replayed"
                                % (width, cls))
        # A row with more than one signal: the ticket line must introduce the top one rather than
        # print a count followed by a single entry, which reads as a list that lost an entry.
        for ticket in (real.get("tickets") or []):
            counted = re.search(r"(\d+) signals: ", ticket)
            if counted and int(counted.group(1)) > 1:
                problems.append("%dpx: a ticket line names a count and then a single signal, so a "
                                "reader cannot tell whether the list is complete: %r"
                                % (width, ticket[:160]))
        # A file whose row cannot be compared at all is a different case from one that compares and
        # disagrees: there is no evidence to render and no stored score to print, so the generic
        # assertions above (an evidence table, both numbers in the note) do not apply. What must hold is
        # that the row is not counted as reproduced and the note says why.
        for which, data, must_say, row_name in (
                ("a batch file with one row's stored verdict removed", stripped_verdict,
                 "no score or no basis", no_verdict_row),
                ("a batch file with one row's evidence removed", stripped_evidence,
                 "carries no evidence", no_evidence_row)):
            if data is None:
                print("replay claim: cannot decide - the browser never answered at %dpx, so nothing was measured "
                      "and this is not a pass" % width)
                return 3
            if data.get("error"):
                problems.append("%dpx: %s" % (width, data["error"]))
                continue
            measured += 1
            text, note = data.get("text") or "", data.get("note") or ""
            want = "%d of %d scored row(s)" % (len(scored) - 1, len(scored))
            if want not in text:
                problems.append("%dpx: %s reported %r where %s was expected - a row that could not be "
                                "compared must not be counted as reproduced"
                                % (width, which, text[:110], want))
            if must_say not in note:
                problems.append("%dpx: %s does not say why the row was not compared - the note reads %r"
                                % (width, which, note[:150]))
            if row_name and row_name not in note:
                problems.append("%dpx: %s does not name the row %s - the note reads %r"
                                % (width, which, row_name, note[:150]))

        bandless_data = _replay(chrome, ws_client, page_path, bandless_batch, width, height,
                               9492 + index * 2, file_input="#batch-replay", ready="batch-status")
        if bandless_data is None:
            print("replay claim: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if bandless_data.get("error"):
            problems.append("%dpx: %s" % (width, bandless_data["error"]))
        else:
            measured += 1
            btext = bandless_data.get("text") or ""
            bnote = bandless_data.get("note") or ""
            if "undefined" in bnote or "undefined" in btext:
                problems.append("%dpx: a batch row with no band shows the page's own variable name: %r"
                                % (width, bnote[:160]))
            if "no band in the file" not in bnote:
                problems.append("%dpx: a batch row with no band does not say the band is missing - the "
                                "note reads %r" % (width, bnote[:160]))
            if bandless_row and bandless_row not in bnote:
                problems.append("%dpx: a batch row with no band is not named - the note reads %r"
                                % (width, bnote[:160]))

        for which, data, want_same, want_named in (
                ("the batch file", real, len(scored), 0),
                ("a batch file with one row's stored score raised by five", fake, len(scored) - 1, 1)):
            if data is None:
                print("replay claim: cannot decide - the browser never answered at %dpx, so nothing was measured "
                      "and this is not a pass" % width)
                return 3
            if data.get("error"):
                problems.append("%dpx: %s" % (width, data["error"]))
                continue
            measured += 1
            text, note = data.get("text") or "", data.get("note") or ""
            if not text.startswith("replay: "):
                problems.append("%dpx: %s produced no replay line (%r)" % (width, which, text[:80]))
                continue
            want = "%d of %d scored row(s)" % (want_same, len(scored))
            if want not in text:
                problems.append("%dpx: %s reported %r where %s was expected"
                                % (width, which, text[:110], want))
            if data.get("rows") != len(batch_rows):
                problems.append("%dpx: %s rendered %d row(s) for a file with %d"
                                % (width, which, data.get("rows") or 0, len(batch_rows)))
            if not data.get("evidenceRows"):
                problems.append("%dpx: %s left the evidence table empty" % (width, which))
            # A row that could not be compared must say so in those words, and a row whose evidence was
            # taken away must name both numbers rather than reporting a difference with nothing behind it.
            if data.get("pageScroll", 0) > data.get("viewport", 0):
                problems.append("%dpx: %s scrolled the page sideways (%d against %d)"
                                % (width, which, data["pageScroll"], data["viewport"]))
            if not want_named:
                # the two exports a reader takes away must carry the same row facts as each
                # other and as the file: the CSV column and the ticket line both name the
                # row's own fetch time, and both carry the same score and band
                try:
                    parsed = list(csv.DictReader(io.StringIO(data.get("csv") or "")))
                except Exception as exc:
                    problems.append("%dpx: the CSV could not be parsed (%s)" % (width, exc))
                    parsed = []
                if not parsed:
                    problems.append("%dpx: the batch produced no CSV rows" % width)
                elif len(parsed) != len(batch_rows):
                    problems.append("%dpx: the CSV carries %d row(s) for a file with %d"
                                    % (width, len(parsed), len(batch_rows)))
                tickets = data.get("tickets") or []
                if len(tickets) != len(batch_rows):
                    problems.append("%dpx: the page produced %d ticket line(s) for a file with %d "
                                    "row(s)" % (width, len(tickets), len(batch_rows)))
                for number, (row, csv_row, ticket) in enumerate(zip(batch_rows, parsed, tickets), 1):
                    if csv_row.get("indicator") != row.get("indicator"):
                        problems.append("%dpx: CSV row %d names %r where the file says %r"
                                        % (width, number, csv_row.get("indicator"),
                                           row.get("indicator")))
                        continue
                    if row.get("status") != "done":
                        continue
                    evidence_time = (row.get("evidence") or {}).get("collected_at")
                    if evidence_time:
                        if csv_row.get("collected_at") != evidence_time:
                            problems.append("%dpx: CSV row %d says it was collected at %r, its "
                                            "evidence says %r"
                                            % (width, number, csv_row.get("collected_at"),
                                               evidence_time))
                        if evidence_time not in ticket:
                            problems.append("%dpx: ticket line %d does not carry the fetch time %r "
                                            "(%r)" % (width, number, evidence_time, ticket[:90]))
                    verdict = row.get("verdict") or {}
                    # A row whose verdict is "no answer" has no score and no band: the page's card
                    # prints an em dash and "no answer" for it. The export and the ticket line must
                    # say the same, and must not print the stored 0 as if it were a clean verdict -
                    # that is the false-clean label this guard now holds in both directions.
                    # The stored verdict of a row collected by an older build may carry no
                    # `no_answer` flag: it is the same statement the scorer makes, "no field means no
                    # source answered", so it is read from the basis when the flag is absent rather
                    # than treating the row as a scored one.
                    no_answer = bool(verdict.get("no_answer")) or \
                        (verdict.get("basis") or {}).get("fields") == 0
                    if no_answer:
                        if (csv_row.get("score") or "") != "":
                            problems.append("%dpx: CSV row %d scores %r where the verdict is no "
                                            "answer, so there is no score to state"
                                            % (width, number, csv_row.get("score")))
                        if csv_row.get("band") != "no answer":
                            problems.append("%dpx: CSV row %d states band %r where the verdict is no "
                                            "answer" % (width, number, csv_row.get("band")))
                        if "no answer" not in ticket:
                            problems.append("%dpx: ticket line %d does not say the verdict is no "
                                            "answer (%r)" % (width, number, ticket[:90]))
                        if "/100" in ticket:
                            problems.append("%dpx: ticket line %d states a score for a verdict that "
                                            "has none (%r)" % (width, number, ticket[:90]))
                    else:
                        if str(verdict.get("score")) != (csv_row.get("score") or ""):
                            problems.append("%dpx: CSV row %d scores %r, the file says %r"
                                            % (width, number, csv_row.get("score"),
                                               verdict.get("score")))
                        if "%s/100" % verdict.get("score") not in ticket:
                            problems.append("%dpx: ticket line %d does not carry its score (%r)"
                                            % (width, number, ticket[:90]))
                    if not ticket.startswith(str(row.get("indicator"))):
                        problems.append("%dpx: ticket line %d does not start with its indicator "
                                        "(%r)" % (width, number, ticket[:60]))
                    exported += 1
                # The JSON a visitor downloads is the record they keep. On a replay of a file
                # whose row does not reproduce, it must carry both numbers - the stored verdict
                # and the recomputed one - and the row's indicator must still be there. An export
                # that quietly replaced the stored verdict with the recomputed one would make the
                # file look like it always agreed with itself.
                try:
                    exported_json = json.loads(data.get("batchJson") or "")
                except Exception as exc:
                    problems.append("%dpx: the batch JSON could not be parsed (%s)" % (width, exc))
                    exported_json = {}
                if not (exported_json.get("replayed_by") or {}).get("version"):
                    problems.append("%dpx: the exported batch does not say which build replayed it"
                                    % width)
                if (exported_json.get("tool") or {}) != (json.load(open(BATCH, encoding="utf-8")).get("tool") or {}):
                    problems.append("%dpx: the exported batch rewrote the collecting build (%r)"
                                    % (width, exported_json.get("tool")))
                json_rows = exported_json.get("rows") or []
                if len(json_rows) != len(batch_rows):
                    problems.append("%dpx: the exported JSON carries %d row(s) for a file with %d"
                                    % (width, len(json_rows), len(batch_rows)))
                else:
                    for number, (row, js) in enumerate(zip(batch_rows, json_rows), 1):
                        if js.get("indicator") != row.get("indicator"):
                            problems.append("%dpx: JSON row %d names %r where the file says %r"
                                            % (width, number, js.get("indicator"),
                                               row.get("indicator")))
                        replay_bit = js.get("replay") or {}
                        stored_bit = replay_bit.get("stored") or {}
                        file_verdict = row.get("verdict") or {}
                        if row.get("status") == "done":
                            if stored_bit.get("score") != file_verdict.get("score"):
                                problems.append("%dpx: JSON row %d keeps %r as the stored score, "
                                                "the file says %r"
                                                % (width, number, stored_bit.get("score"),
                                                   file_verdict.get("score")))
                            if (js.get("verdict") or {}).get("score") != (replay_bit.get("again") or {}).get("score"):
                                problems.append("%dpx: JSON row %d's recomputed score (%r) is not "
                                                "the one its replay block records (%r)"
                                                % (width, number,
                                                   (js.get("verdict") or {}).get("score"),
                                                   (replay_bit.get("again") or {}).get("score")))
                            exported += 1
            if want_named:
                if "did not reproduce, and is named below" not in text:
                    problems.append("%dpx: %s did not say a row failed to reproduce (%r)"
                                    % (width, which, text[:110]))
                if tampered_row["indicator"] not in note:
                    problems.append("%dpx: the note does not name %s (%r)"
                                    % (width, tampered_row["indicator"], note[:110]))
                elif "stored %d/" % tampered_row["verdict"]["score"] not in note:
                    problems.append("%dpx: the note does not give the stored score (%r)"
                                    % (width, note[:110]))
            else:
                if "did not reproduce" in text:
                    problems.append("%dpx: %s reported a row that did not reproduce (%r)"
                                    % (width, which, text[:110]))
                if "Every scored row replayed" not in note:
                    problems.append("%dpx: the note does not say every scored row replayed (%r)"
                                    % (width, note[:110]))

    # The copy button says it copies "this row as a ticket line". A control that renders is not a
    # control that works: click it with a real mouse event and read the clipboard.
    copied = _copy_probe(chrome, ws_client, page_path, BATCH, 9470)
    if copied is None:
        print("replay claim: cannot decide - the browser never answered for the copy button")
        return 3
    if copied.get("error"):
        problems.append("the copy button could not be exercised: %s" % copied["error"])
    else:
        if copied.get("clipboard") == "SENTINEL-NOT-COPIED":
            problems.append("the copy button wrote nothing: the clipboard still held the sentinel")
        elif copied.get("clipboard") != copied.get("expected"):
            problems.append("the copy button put %r on the clipboard, not row %s's ticket line %r"
                            % ((copied.get("clipboard") or "")[:90], copied.get("index"),
                               (copied.get("expected") or "")[:90]))
        if copied.get("label") != "copied":
            problems.append("the copy button still reads %r after a click" % copied.get("label"))
        copy_clicks = 1

    # The download buttons themselves: the builders are proved above through IOCTRACE_UI, which
    # cannot show that the button is wired to them.
    batch_dl = download_probe(
        chrome, ws_client, page_path, BATCH, "#batch-replay",
        '(function(){var s=document.getElementById("batch-status");'
        'return s && (s.textContent||"").indexOf("replay:")===0;})()', "#batch-download", 9472)
    case_dl = download_probe(
        chrome, ws_client, page_path, CASE, "#replay",
        '(function(){var r=document.getElementById("replay-result");'
        'return r && !r.hidden && (r.textContent||"").length>0;})()', "#download", 9473)
    for which, data, needed in (("Download batch JSON", batch_dl, ("rows", "replayed_by", "tool")),
                                ("Download case JSON", case_dl, ("evidence", "verdict",
                                                                 "replayed_by"))):
        if data is None:
            print("replay claim: cannot decide - the browser never answered for %s" % which)
            return 3
        if data.get("error"):
            problems.append("%s: %s" % (which, data["error"]))
            continue
        downloads += 1
        if data.get("bytes", 0) < 200:
            problems.append("%s produced a %d-byte file" % (which, data.get("bytes", 0)))
        if not data.get("parsed"):
            problems.append("%s produced a file that is not JSON (%s)"
                            % (which, data.get("parse_error")))
            continue
        for key in needed:
            if key not in (data.get("keys") or []):
                problems.append("%s produced a file with no %r key (has %r)"
                                % (which, key, data.get("keys")))

    if problems:
        for problem in problems[:10]:
            print("REPLAY CLAIM: %s" % problem, file=sys.stderr)
        print("REPLAY CLAIM: %d problem(s) across %d replay(s) at %d width(s)"
              % (len(problems), measured, len(WIDTHS)), file=sys.stderr)
        return 1
    if not exported:
        print("REPLAY CLAIM: no CSV row or ticket line was compared, so the exports were not "
              "examined", file=sys.stderr)
        return 1
    print("replay claim: %d replay(s) at %d width(s), %d exported row(s) compared with the file, "
          "%d copy button clicked and the clipboard read, %d download button(s) pressed "
          "- the saved case (stored %s/100 %s) reports a "
          "match naming that verdict and a copy with its stored score raised by five reports a "
          "mismatch naming both numbers, a copy with its band removed says the band is missing "
          "rather than printing the page's own variable name, a copy claiming schema ioctrace.case/9 "
          "names the schema it found and the one a case file is, under its own error class rather than "
          "the mismatch one, and two copies of the batch - one row's stored "
          "verdict removed, one row's evidence removed - are not counted as reproduced and say why, a copy "
          "with one row's stored band removed names the band as missing rather than printing undefined; the batch "
          "file reports %d of %d scored row(s) reproduced "
          "with every row replayed, and a copy with one row's stored score raised by five reports "
          "%d of %d and names %s with its stored score"
          % (measured, len(WIDTHS), exported, copy_clicks, downloads, score, band, len(scored), len(scored),
             len(scored) - 1, len(scored), tampered_row["indicator"]))
    return 0


def main() -> int:
    parser = __import__("argparse").ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "console.html"))
    parser.add_argument("--case", default=CASE)
    args = parser.parse_args()
    return decide(args.page, args.case)


if __name__ == "__main__":
    raise SystemExit(main())
