#!/usr/bin/env python3
"""The permalink button is pressed, its clipboard read, and the link it gives is opened again.

"Copy a permalink" claims a visitor can hand the same list to a colleague: the list lives in the part of the
URL after the `#`, so it never reaches a server. Nothing in this repository had pressed the button. A button
that copies a link to the page without the list, or a link whose fragment the page cannot read back, would
have passed every other check here, and the reader would find out only after sending it to someone.

What is checked, at 390 and 1440:

* after a batch is loaded, the button puts a URL on the clipboard, and the box under it shows the same URL;
* the URL carries the list in its fragment (`#i=` with the text), not only the page address;
* opening that URL in the same browser restores exactly the list that was typed, with no sideways scroll -
  and the list is 300 indicators (about 4,000 characters), so a cap in the encode path fails here rather
  than passing a three-indicator case;
* a page that copies nothing, or a link that comes back empty, fails rather than passing.

    python3 scripts/check_permalink.py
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
CASE = os.path.join(ROOT, "cases", "batch-example.json")
# A long list, not a short one. A permalink that carries three indicators proves the fragment works; it
# does not prove the fragment carries a list a reader would actually send, and a cap somewhere in the
# encode path - a slice, a URL length check, a "too long, use the file instead" branch - would pass the
# three-indicator case. 300 indicators is about 4,000 characters, well past anything a hand-typed list
# reaches and still inside every browser's URL limit, so a failure here is the page's cap and not Chrome's.
LIST = ", ".join("10.%d.%d.%d" % (i // 65536 % 256, i // 256 % 256, i % 256) for i in range(300))
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))


def probe(chrome, ws_client, page_path, width, height, port):
    profile = mkcase(prefix="cdp-permalink-")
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
                 permissions=["clipboardReadWrite", "clipboardSanitizedWrite"], origin="file://")
        except Exception:
            pass
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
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
        call("DOM.setFileInputFiles", files=[os.path.abspath(CASE)], nodeId=node["nodeId"])
        for _ in range(60):
            time.sleep(0.4)
            if ev('(function(){var s=document.getElementById("batch-status");'
                  'return s && (s.textContent||"").indexOf("replay:")===0;})()'):
                break
        time.sleep(0.6)
        ev("(function(){var b=document.getElementById('batch-input');b.value=%s;"
           "b.dispatchEvent(new Event('input',{bubbles:true}));return 1;})()" % json.dumps(LIST))
        time.sleep(0.4)
        box = json.loads(ev("""JSON.stringify((function(){
            var b = document.getElementById('batch-link');
            if (!b) return {error: 'no permalink button'};
            b.scrollIntoView({block: 'center'});
            var r = b.getBoundingClientRect();
            return {x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2),
                    label: b.textContent.trim()};
        })())"""))
        if box.get("error"):
            return box
        time.sleep(0.3)
        for kind in ("mousePressed", "mouseReleased"):
            call("Input.dispatchMouseEvent", type=kind, x=box["x"], y=box["y"], button="left",
                 clickCount=1)
        time.sleep(1.0)
        copied = ev("navigator.clipboard.readText().then(function(t){"
                    "var b=document.getElementById('link-box');"
                    "return JSON.stringify({clipboard:t, shown:(b&&!b.hidden)?b.value:null,"
                    "status:(document.getElementById('batch-status')||{textContent:''})"
                    ".textContent.trim()});},"
                    "function(e){return JSON.stringify({error:String(e)});})", True)
        data = json.loads(copied) if copied else {"error": "the clipboard could not be read"}
        data["button"] = box.get("label")
        link = data.get("clipboard") or ""
        if not data.get("error") and link:
            # Leave the document before opening the link. Navigating from console.html to
            # console.html#i=... is a same-document navigation: the page does not reload, the box keeps
            # the text that was typed, and "the link gave back the list" is then true whatever the
            # fragment holds. Found on 30 Dec by capping the encoder at 400 characters and watching the
            # guard still pass. A blank page in between makes the next navigation a real load.
            call("Page.navigate", url="about:blank")
            for _ in range(40):
                time.sleep(0.2)
                if ev("document.readyState") == "complete":
                    break
            time.sleep(0.3)
            call("Page.navigate", url=link)
            for _ in range(60):
                time.sleep(0.3)
                if ev("document.readyState") == "complete":
                    break
            time.sleep(1.0)
            data["opened"] = json.loads(ev("""JSON.stringify({
                input: (document.getElementById('batch-input') || {value: ''}).value,
                pageScroll: document.documentElement.scrollWidth,
                viewport: window.innerWidth,
                fragment: location.hash.slice(0, 120)
            })"""))
        ws.close()
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def decide(page_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which(
        "chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("permalink: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3

    problems, measured = [], 0
    for index, (width, height, label) in enumerate(WIDTHS):
        # One launch that does not come up is an environment fault, not a fault in the button, and
        # the retry lives in one module so sixteen guards do not each carry a copy of it.
        data = chrome_launch.retry(
            lambda p: probe(chrome, ws_client, page_path, width, height, p), 9490 + index,
            announce=lambda line: print("permalink: " + line, file=sys.stderr))
        if data is None:
            print("permalink: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if data.get("error"):
            problems.append("%dpx: %s" % (width, data["error"]))
            continue
        measured += 1
        link = data.get("clipboard") or ""
        if not link:
            problems.append("%dpx: the button copied nothing" % width)
            continue
        if data.get("shown") != link:
            problems.append("%dpx: the box under the button shows %r, the clipboard holds %r"
                            % (width, (data.get("shown") or "")[:80], link[:80]))
        if "#" not in link or "i=" not in link.split("#", 1)[1]:
            problems.append("%dpx: the copied link carries no list in its fragment (%r)"
                            % (width, link[:100]))
        opened = data.get("opened") or {}
        if opened.get("input") != LIST:
            problems.append("%dpx: opening the link gave back %r, not the list that was typed %r"
                            % (width, (opened.get("input") or "")[:80], LIST))
        if opened.get("pageScroll", 0) > opened.get("viewport", 0):
            problems.append("%dpx: the opened link scrolls the page sideways (%d against %d)"
                            % (width, opened["pageScroll"], opened["viewport"]))

    if problems:
        for problem in problems[:10]:
            print("PERMALINK: %s" % problem, file=sys.stderr)
        print("PERMALINK: %d problem(s) across %d pressed button(s) at %d width(s)"
              % (len(problems), measured, len(WIDTHS)), file=sys.stderr)
        return 1
    print("permalink: %d pressed button(s) at %d width(s) - each copied a link whose fragment holds "
          "the list, the box showed the same link, and opening it gave back exactly the text that "
          "was typed" % (measured, len(WIDTHS)))
    return 0


def main() -> int:
    parser = __import__("argparse").ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "console.html"))
    return decide(parser.parse_args().page)


if __name__ == "__main__":
    raise SystemExit(main())
