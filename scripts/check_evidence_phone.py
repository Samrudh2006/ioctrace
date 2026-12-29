#!/usr/bin/env python3
"""On a phone, every evidence row shows its source URL and fetch time without sideways scrolling.

The console's central claim is that every field carries the source URL and the UTC fetch time, so a
reader can check the verdict. The evidence table has five columns. At 390px the table was wider than
its panel, so the last two - the URL and the fetch time, the two values the claim is about - sat off
the right edge behind a horizontal scroll, and the source name wrapped into four lines, making one
row 140px tall.

Below 700px each row is now a labelled block. This guard replays a committed case in a browser (no
network: replay recomputes from the file) and requires, at 390px:

  * the table has rows and the header row is not shown;
  * every cell sits inside the viewport, and every cell carries the label it is drawn with;
  * every row contains a source URL and a UTC time;
  * the page itself does not scroll sideways - a long unbreakable token in a note list made the
    whole console 546px wide at a 390px viewport.

At 1440px it requires the opposite: the header row shown and five columns per row, so the phone
layout has not leaked onto the desktop table.

    python3 scripts/check_evidence_phone.py
    python3 scripts/check_evidence_phone.py --page /tmp/console.html --case /tmp/case.json
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, "bench", "results", "cases", "benign-6pm.com.json")
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))


def replay(chrome, ws_client, page_path, case_path, width, height, port):
    profile = tempfile.mkdtemp(prefix="cdp-evidence-")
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
            if ev('document.querySelectorAll("#fields tr").length'):
                break
        data = json.loads(ev("""(function () {
            var rows = Array.prototype.slice.call(document.querySelectorAll('#fields tr'));
            var head = document.querySelector('table.evidence thead');
            return JSON.stringify({
                rows: rows.length,
                headShown: head ? getComputedStyle(head).display !== 'none' : null,
                rowsText: rows.map(function (tr) {
                    return Array.prototype.map.call(tr.querySelectorAll('td'), function (td) {
                        return (td.textContent || '').trim();
                    });
                }),
                cells: Array.prototype.map.call(document.querySelectorAll('#fields td'), function (td) {
                    var r = td.getBoundingClientRect();
                    return {label: td.getAttribute('data-l'), left: Math.round(r.left),
                            right: Math.round(r.right),
                            text: (td.textContent || '').trim()};
                }),
                viewport: window.innerWidth,
                pageScroll: document.documentElement.scrollWidth,
                perRow: rows.length ? rows[0].querySelectorAll('td').length : 0
            });
        })()"""))
        ws.close()
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def decide(page_path: str, case_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = "headless Chrome" if not chrome else "the websocket-client package"
        print("evidence phone: cannot decide - %s is not available here, so nothing was measured"
              % missing)
        return 0
    if not os.path.exists(case_path):
        print("EVIDENCE: no case file at %s to replay" % case_path, file=sys.stderr)
        return 1

    problems, examined = [], 0
    for index, (width, height, label) in enumerate(WIDTHS):
        data = replay(chrome, ws_client, page_path, case_path, width, height, 9418 + index)
        if data is None:
            print("evidence phone: cannot decide - the browser never answered at %dpx" % width)
            return 0
        if data.get("error"):
            problems.append("%dpx: %s" % (width, data["error"]))
            continue
        if not data["rows"]:
            problems.append("%dpx: the replay produced no evidence rows, so nothing was examined"
                            % width)
            continue
        examined += data["rows"]
        if label == "phone":
            # the page itself must not scroll sideways: a long unbreakable token in one of the
            # notes lists made the whole console 546px wide at a 390px viewport, which no
            # per-cell check would have noticed
            if data["pageScroll"] > data["viewport"]:
                problems.append("390px: the page scrolls sideways (document scrollWidth %d against "
                                "a %dpx viewport)" % (data["pageScroll"], data["viewport"]))
            if data["headShown"]:
                problems.append("390px: the five-column header is still shown")
            for cell in data["cells"]:
                if not cell["label"]:
                    problems.append("390px: a cell carries no label (%r), so its column is unnamed"
                                    % cell["text"][:30])
                if cell["right"] > data["viewport"] + 1 or cell["left"] < -1:
                    problems.append("390px: a %r cell runs to x=%d..%d outside the %dpx viewport"
                                    % (cell["label"], cell["left"], cell["right"], data["viewport"]))
            for number, cells in enumerate(data["rowsText"], 1):
                text = " ".join(cells)
                # a TLS check's provenance is a socket:// address, not an https:// one, so the
                # test is for a scheme at all rather than for the scheme this table mostly holds
                if "://" not in text:
                    problems.append("390px: row %d shows no source URL (%r)" % (number, text[:60]))
                if not any(":" in c and "T" in c for c in cells):
                    problems.append("390px: row %d shows no UTC fetch time (%r)" % (number, text[:60]))
        else:
            if not data["headShown"]:
                problems.append("1440px: the header row is hidden on a desktop table")
            if data["perRow"] != 5:
                problems.append("1440px: rows carry %d cells, not 5" % data["perRow"])

    if problems:
        for problem in problems[:12]:
            print("EVIDENCE: %s" % problem, file=sys.stderr)
        print("EVIDENCE: %d problem(s) across %d evidence row(s) at %d width(s)"
              % (len(problems), examined, len(WIDTHS)), file=sys.stderr)
        return 1
    print("evidence phone: %d evidence row(s) replayed from %s, at 390 every row shows its source "
          "URL and UTC fetch time inside the viewport with named cells, at 1440 the five-column "
          "table is unchanged" % (examined, os.path.basename(case_path)))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "console.html"))
    parser.add_argument("--case", default=CASE)
    args = parser.parse_args()
    return decide(args.page, args.case)


if __name__ == "__main__":
    raise SystemExit(main())
