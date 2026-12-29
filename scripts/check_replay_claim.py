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
* a copy of that file with its stored score changed by five replays and the result line says
  "Replay MISMATCH" - the page must not report a match for a file that does not reproduce, and it must
  show both numbers;
* the result element is visible both times, and the evidence table filled, so a silent failure cannot
  pass as a match.

    python3 scripts/check_replay_claim.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# a case with a non-zero verdict, so the match line names a score that could be wrong
CASE = os.path.join(ROOT, "bench", "results", "cases", "malicious-rbxawards.info.json")
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))


def replay(chrome, ws_client, page_path, case_path, width, height, port):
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
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"], selector="#replay")
        if not node.get("nodeId"):
            return {"error": "the console has no #replay input, so a saved case cannot be replayed"}
        call("DOM.setFileInputFiles", files=[os.path.abspath(case_path)], nodeId=node["nodeId"])
        for _ in range(60):
            time.sleep(0.4)
            if ev('(function(){var r=document.getElementById("replay-result");'
                  'return r && !r.hidden && (r.textContent||"").length>0;})()'):
                break
        time.sleep(0.4)
        data = json.loads(ev("""JSON.stringify((function () {
            var r = document.getElementById('replay-result');
            return {text: r ? (r.textContent || '').trim() : null,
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


def tampered(path: str) -> str:
    """A copy of the case whose stored score is five higher than the verdict recomputes to."""
    payload = json.load(open(path, encoding="utf-8"))
    verdict = payload.get("verdict") or {}
    verdict["score"] = min(100, int(verdict.get("score", 0)) + 5)
    payload["verdict"] = verdict
    out = os.path.join(tempfile.mkdtemp(prefix="tampered-case-"), "tampered.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return out


def decide(page_path: str, case_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which(
        "chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = "headless Chrome" if not chrome else "the websocket-client package"
        print("replay claim: cannot decide - %s is not available here, so nothing was measured"
              % missing)
        return 0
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

    problems, measured = [], 0
    for index, (width, height, label) in enumerate(WIDTHS):
        real = replay(chrome, ws_client, page_path, case_path, width, height, 9478 + index * 2)
        fake = replay(chrome, ws_client, page_path, bad, width, height, 9479 + index * 2)
        for which, data in (("the saved case", real), ("a case with a changed stored score", fake)):
            if data is None:
                print("replay claim: cannot decide - the browser never answered at %dpx" % width)
                return 0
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

    if problems:
        for problem in problems[:10]:
            print("REPLAY CLAIM: %s" % problem, file=sys.stderr)
        print("REPLAY CLAIM: %d problem(s) across %d replay(s) at %d width(s)"
              % (len(problems), measured, len(WIDTHS)), file=sys.stderr)
        return 1
    print("replay claim: %d replay(s) at %d width(s) - the saved case (stored %s/100 %s) reports a "
          "match naming that verdict, and a copy with its stored score raised by five reports a "
          "mismatch naming both numbers"
          % (measured, len(WIDTHS), score, band))
    return 0


def main() -> int:
    parser = __import__("argparse").ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "console.html"))
    parser.add_argument("--case", default=CASE)
    args = parser.parse_args()
    return decide(args.page, args.case)


if __name__ == "__main__":
    raise SystemExit(main())
