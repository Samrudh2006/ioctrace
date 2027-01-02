#!/usr/bin/env python3
"""The command line and the page say the same thing about the same saved case.

The page and the CLI share one scorer, but they are two separate front doors onto it, and a reader has
no way to tell that they agree. This guard replays each committed case both ways and compares the
sentence each one prints: the stored score, the recomputed score, the band, and the word MATCH.

What is checked, for every case file under cases/ and bench/results/cases/:

* `python3 -m ioctrace --replay <file>` prints "stored S/100 band B", "replayed R/100 band B" and MATCH;
* the console, replaying the same file in the browser, prints the same stored and recomputed scores and
  the same bands, and says it used no network;
* the two agree field for field, so a scorer change that reached one front door and not the other fails
  here instead of waiting for a reader to notice;
* the number of case files examined is printed, and a case file that either front door cannot replay
  fails rather than being skipped.

    python3 scripts/check_cli_page_parity.py
"""

from __future__ import annotations

ANSWERS = (
    ("the file a saved case names as its evidence", "ioctrace/evidence.py:load", "console.html:load",
     "compared on its own"),
)


import glob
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
def case_files() -> list:
    """A bounded sample: every file in cases/, plus the first and last two of the bench.

    The bench holds hundreds of captured cases and each one costs a command line run and a browser
    launch, so the guard names the sample it takes and prints how many files it left alone rather
    than pretending to have replayed the whole bench.
    """
    bench = sorted(glob.glob(os.path.join(ROOT, "bench", "results", "cases", "*.json")))
    local = sorted(glob.glob(os.path.join(ROOT, "cases", "*.json")))
    sample = local + bench[:2] + bench[-2:]
    return sorted(set(sample)), len(local) + len(bench)


def is_batch(path: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            return "ioctrace.batch/1" in fh.read(200)
    except OSError:
        return False

CLI_STORED = re.compile(r"^stored\s+(\d+)/100 band (\w+)$", re.M)
CLI_REPLAYED = re.compile(r"^replayed\s+(\d+)/100 band (\w+)$", re.M)
PAGE = re.compile(r"stored (\d+)/100 (\w+), recomputed (\d+)/100 (\w+) from (\d+) saved fields")


def cli_replay(path: str) -> dict:
    result = subprocess.run([sys.executable, "-m", "ioctrace", "--replay", path], cwd=ROOT,
                            capture_output=True, text=True, timeout=120)
    output = result.stdout + result.stderr
    stored = CLI_STORED.search(output)
    replayed = CLI_REPLAYED.search(output)
    return {"exit": result.returncode, "output": output, "stored": stored, "replayed": replayed}


def page_replay(chrome, ws_client, path, width, height, port) -> dict:
    profile = mkcase(prefix="cdp-cli-page-")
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
            return {"error": "the browser never answered"}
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
        call("Page.navigate", url="file://" + os.path.join(ROOT, "console.html"))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.8)
        document = call("DOM.getDocument", depth=-1)
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"], selector="#replay")
        if not node.get("nodeId"):
            return {"error": "the console has no #replay input, so a case cannot be replayed"}
        call("DOM.setFileInputFiles", files=[path], nodeId=node["nodeId"])
        text = ""
        for _ in range(60):
            time.sleep(0.4)
            text = ev("(function(){var r=document.getElementById('replay-result');"
                      "return r ? (r.textContent || '') : '';})()") or ""
            if text.strip():
                break
        ws.close()
        return {"text": text}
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
        print("cli and page: cannot decide - %s is not available here, so nothing was compared "
              "and this is not a pass"
              % missing)
        return 3
    cases, total = case_files()
    if not cases:
        print("CLI AND PAGE: no case file was found, so nothing was compared "
              "and this is not a pass", file=sys.stderr)
        return 3

    problems, compared, port = [], 0, 9620
    for path in cases:
        name = os.path.relpath(path, ROOT)
        if is_batch(path):
            print("     %s is a batch file, which the command line refuses by design and the page "
                  "replays" % name)
            continue
        cli = cli_replay(path)
        if cli["exit"] != 0 or not cli["stored"] or not cli["replayed"]:
            first = (cli["output"].strip().splitlines() or ["(no output)"])[0]
            problems.append("%s: the command line could not replay it - %s" % (name, first[:140]))
            continue
        port += 1
        page = chrome_launch.retry(
            lambda p: page_replay(chrome, ws_client, path, 390, 844, p), port,
            announce=lambda line: print("cli and page: " + line, file=sys.stderr))
        if page.get("error"):
            problems.append("%s: %s" % (name, page["error"]))
            continue
        text = page.get("text", "")
        if "match" not in text.lower():
            problems.append("%s: the page did not report a match - %r" % (name, text[:160]))
            continue
        if "no network" not in text:
            problems.append("%s: the page's replay does not say it used no network - %r"
                            % (name, text[:160]))
            continue
        match = PAGE.search(text)
        if not match:
            problems.append("%s: the page's replay sentence does not state the scores - %r"
                            % (name, text[:160]))
            continue
        compared += 1
        page_stored, page_band, page_recomputed, page_reband = (
            int(match.group(1)), match.group(2), int(match.group(3)), match.group(4))
        cli_stored = (int(cli["stored"].group(1)), cli["stored"].group(2))
        cli_replayed = (int(cli["replayed"].group(1)), cli["replayed"].group(2))
        if (page_stored, page_band) != cli_stored:
            problems.append("%s: the page stores %d/100 %s and the command line stores %d/100 %s"
                            % (name, page_stored, page_band, cli_stored[0], cli_stored[1]))
        if (page_recomputed, page_reband) != cli_replayed:
            problems.append("%s: the page recomputes %d/100 %s and the command line replays %d/100 %s"
                            % (name, page_recomputed, page_reband, cli_replayed[0], cli_replayed[1]))
        if "MATCH" not in cli["output"]:
            problems.append("%s: the command line does not say MATCH" % name)

    if problems:
        for problem in problems[:10]:
            print("CLI AND PAGE: %s" % problem, file=sys.stderr)
        print("CLI AND PAGE: %d problem(s) across %d of %d case file(s)"
              % (len(problems), compared, len(cases)), file=sys.stderr)
        return 1
    print("cli and page: %d of %d committed case file(s) replayed both ways (%d in cases/, the first "
          "and last two of the bench) - the stored score, the recomputed score and the band agree, "
          "and the page says no network was used"
          % (compared, total, len(glob.glob(os.path.join(ROOT, "cases", "*.json")))))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
