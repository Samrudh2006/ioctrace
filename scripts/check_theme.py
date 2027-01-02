#!/usr/bin/env python3
"""The page's dark theme is reachable, sticks, and stays one palette.

The page shipped a dark palette that only a devtools user could reach: the head script
honoured a stored `theme`, nothing on the page could store one, and the terminal block kept
its light surface on the dark ground. Three faults, none of which a reader could see:

  * no control - a visitor who wants the dark palette has no way to ask for it;
  * a control that renders but does not persist - the fault one level down;
  * a surface that ignores the palette - a fixed light background inside the dark theme.

What it examines, in order:

  1. the built page carries the control, with aria-pressed, and a head script that reads a
     stored choice and falls back to prefers-color-scheme;
  2. five behaviour cases in headless Chrome: OS dark with nothing stored gives dark; a
     click writes the choice and flips the label; a second click flips it back; a stored
     light beats an OS dark; a stored dark beats an OS light;
  3. contrast, measured in whichever themes the page has: every text node against its
     painted background, WCAG AA (4.5:1, 3:1 for large type);
  4. in the dark theme, no painted surface is lighter than the dark ground.

It needs headless Chrome and the `websocket-client` package. Where they are absent it says
it cannot decide and exits 3 rather than passing silently, so a green run never claims a
theme it did not operate.

    python3 scripts/check_theme.py
    python3 scripts/check_theme.py --page /tmp/index.html
"""

from __future__ import annotations

import argparse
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
CONTRAST_FLOOR = 4.5
# WCAG's two levels for normal text. A ratio alone makes a reader do the comparison; the level is the claim.
AA = 4.5
AAA = 7.0


def level(ratio: float) -> str:
    """The level a lowest ratio meets, stated rather than left to the reader."""
    if ratio >= AAA:
        return "meets AAA"
    if ratio >= AA:
        return "meets AA, not AAA"
    return "under AA"
LARGE_FLOOR = 3.0
LIGHT_SURFACE = 0.55   # a painted background brighter than this on the dark page is a fault
SURFACE_AREA = 8000    # ...if it covers more than this many square pixels

CONTRAST_JS = r"""
(function () {
  function bgOf(el) {
    var node = el;
    while (node && node.nodeType === 1) {
      var m = getComputedStyle(node).backgroundColor.match(/rgba?\(([^)]+)\)/);
      if (m) {
        var p = m[1].split(',').map(parseFloat);
        if ((p.length > 3 ? p[3] : 1) > 0.5) return [p[0], p[1], p[2]];
      }
      node = node.parentElement;
    }
    return [255, 255, 255];
  }
  function lum(rgb) {
    var c = rgb.map(function (v) {
      v = v / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  function ratio(a, b) {
    var la = lum(a), lb = lum(b);
    return Math.round(((Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)) * 100) / 100;
  }
  var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  var seen = [], nodes = 0, failures = [], lowest = null;
  while (walker.nextNode()) {
    var t = walker.currentNode, s = (t.textContent || '').trim();
    if (!s) continue;
    var el = t.parentElement;
    if (!el || seen.indexOf(el) > -1) continue;
    seen.push(el);
    var cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.1) continue;
    var r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    var m = cs.color.match(/rgba?\(([^)]+)\)/);
    if (!m) continue;
    var fg = m[1].split(',').map(parseFloat).slice(0, 3);
    var size = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10) || 400;
    var need = (size >= 24 || (size >= 18.66 && weight >= 700)) ? LARGEFLOOR : FLOOR;
    var got = ratio(fg, bgOf(el));
    nodes += 1;
    if (!lowest || got < lowest.ratio) lowest = {ratio: got, text: s.slice(0, 40)};
    if (got < need) failures.push({ratio: got, need: need, text: s.slice(0, 40)});
  }
  return JSON.stringify({nodes: nodes, failures: failures, lowest: lowest});
})()
"""

SURFACE_JS = r"""
(function () {
  var light = [], painted = 0;
  Array.prototype.forEach.call(document.querySelectorAll('body *'), function (el) {
    if (el.tagName === 'IMG' || el.tagName === 'VIDEO' || el.tagName === 'SVG') return;
    var m = getComputedStyle(el).backgroundColor.match(/rgba?\(([^)]+)\)/);
    if (!m) return;
    var p = m[1].split(',').map(parseFloat);
    if ((p.length > 3 ? p[3] : 1) < 0.5) return;
    var r = el.getBoundingClientRect();
    if (r.width * r.height < AREA) return;
    painted += 1;
    var c = p.slice(0, 3).map(function (v) {
      v = v / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    var lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    if (lum > LIGHT) {
      light.push({tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 30),
                  bg: 'rgb(' + p.slice(0, 3).join(', ') + ')', lum: Math.round(lum * 100) / 100});
    }
  });
  return JSON.stringify({painted: painted, light: light});
})()
"""


def js(src: str) -> str:
    """Substitute the thresholds by name, so the JS keeps its own words for them."""
    return (src.replace("LARGEFLOOR", repr(LARGE_FLOOR))
               .replace("FLOOR", repr(CONTRAST_FLOOR))
               .replace("AREA", str(SURFACE_AREA))
               .replace("LIGHT", repr(LIGHT_SURFACE)))


def linked_stylesheets(page: str, base: str) -> str:
    """The text of every local stylesheet the page links, so the palette can live in a file both pages share.

    A palette in a linked file is the same palette a reader meets: the browser applies it and the behaviour
    cases measure the painted result. Reading only the page's own text would fail a page whose palette moved
    into the shared file - which is what happened when the console gained the same control and the palette moved
    to theme.css so the two pages could not drift.
    """
    text = []
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', page):
        path = os.path.join(base, href.split("?")[0])
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                text.append(handle.read())
    return "\n".join(text)


def static_problems(page: str, base: str = ".") -> tuple:
    """What the markup must carry for a visitor to reach and keep the dark palette."""
    problems = []
    button = re.search(r'<button[^>]*id="theme-toggle"[^>]*>', page)
    if not button:
        problems.append("no element with id theme-toggle, so a visitor has no control to click")
    elif "aria-pressed" not in button.group(0):
        problems.append("the theme control carries no aria-pressed, so its state is not exposed")
    head = re.search(r"<script>(.*?)</script>", page, re.S)
    script = head.group(1) if head else ""
    if "localStorage" not in script:
        problems.append("the head script does not read a stored theme, so a choice would not stick")
    if "prefers-color-scheme" not in script:
        problems.append("the head script does not fall back to prefers-color-scheme")
    palette = page + "\n" + linked_stylesheets(page, base)
    if 'data-theme="dark"' not in palette:
        problems.append("no dark palette: nothing the page loads sets data-theme=dark")
    return problems, 5


def cases(url: str, chrome: str, ws_client):
    """Operate the control in a browser, with a second launch if the first never answered.

    The retry lives in chrome_launch: a browser that does not come up is an environment fault, and the
    caller still refuses with 3 when both launches are silent.
    """
    # 9361 is check_column_balance.py's; two guards on one port in a sweep lose the socket
    return chrome_launch.retry(
        lambda p: _cases_once(url, chrome, ws_client, p), 9364,
        announce=lambda line: print("theme: " + line, file=sys.stderr))


def _cases_once(url: str, chrome: str, ws_client, port: int):
    """One launch: five cases, each with the state it must produce."""
    profile = mkcase(prefix="cdp-theme-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=1440,900", "--user-data-dir=" + profile, "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    problems, contrast, surfaces = [], {}, None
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
        call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1,
             mobile=False)

        READY = ("document.readyState === 'complete' && "
                 "!!document.getElementById('theme-toggle')")
        # A wait that only asks "is a ready page loaded" is satisfied by the page that is already
        # there: after Page.navigate the old document still reports readyState complete and still has
        # the control, so the loop can break before the new navigation commits and every reading after
        # it describes the previous load. On 31 Dec the exhaustive job caught exactly that - "a stored
        # light with an OS dark gave data-theme='dark'", which is the state before the stored value
        # was written - and the same job passed on the next commit. Marking the old document and
        # requiring the mark to be gone is what makes the wait wait for the NEW page.
        STALE = "document.documentElement.getAttribute('data-guard-load') !== 'stale'"
        FRESH = READY + " && " + STALE

        def navigate(target, complaint):
            """Load `target` and wait for the document that arrives, not the one already there."""
            ev("document.documentElement && "
               "document.documentElement.setAttribute('data-guard-load', 'stale')")
            call("Page.navigate", url=target)
            for _ in range(40):
                time.sleep(0.4)
                if ev(FRESH):
                    return True
            problems.append(complaint)
            return False

        def load(scheme, stored=None):
            """Load the page and wait for it to be the page, not the blank tab before it.

            readyState alone is not enough: an about:blank tab is already 'complete', so
            sampling on that answer reads a document with no control on it and reports the
            control missing. Waiting for the control itself is the honest signal, and a page
            that never renders one is a problem the guard names instead of timing out.
            """
            call("Emulation.setEmulatedMedia",
                 features=[{"name": "prefers-color-scheme", "value": scheme}])
            if not navigate(url, "the page never rendered the theme control, so its behaviour was "
                                 "not observed"):
                return False
            # The stored value is seeded into the NEW document, before its head script runs, rather
            # than written into the current one and hoped for across a reload. On a file:// page the
            # origin is opaque and Chrome does not always carry storage from one load to the next: the
            # exhaustive job on 1 January read "a stored dark with an OS light gave data-theme=None"
            # while the same case passed three times in a row on a workstation, and the page's head
            # script is identical in both. Seeding the document tests the page's rule - a stored choice
            # outranks the system - instead of the browser's file-origin storage behaviour.
            seed = ("try{localStorage.setItem('theme', %s);}catch(e){}" % json.dumps(stored)
                    if stored is not None else "try{localStorage.removeItem('theme');}catch(e){}")
            added = call("Page.addScriptToEvaluateOnNewDocument", source=seed)
            try:
                if not navigate(url, "the page never rendered the theme control on a second load"):
                    return False
            finally:
                if added.get("identifier"):
                    call("Page.removeScriptToEvaluateOnNewDocument", identifier=added["identifier"])
            time.sleep(0.4)
            return True

        def state():
            return {
                "theme": ev("document.documentElement.getAttribute('data-theme')"),
                "pressed": ev("(function(){var b=document.getElementById('theme-toggle');"
                              "return b?b.getAttribute('aria-pressed'):null;})()"),
                "stored": ev("localStorage.getItem('theme')"),
            }

        load("dark")
        got = state()
        if got["theme"] != "dark" or got["pressed"] != "true":
            problems.append("OS dark with nothing stored gave data-theme=%r aria-pressed=%r, "
                            "expected dark/true" % (got["theme"], got["pressed"]))
        contrast["dark"] = json.loads(ev(js(CONTRAST_JS)))
        surfaces = json.loads(ev(js(SURFACE_JS)))

        ev("document.getElementById('theme-toggle').click()")
        time.sleep(0.2)
        got = state()
        if got["theme"] is not None or got["stored"] != "light" or got["pressed"] != "false":
            problems.append("one click gave data-theme=%r stored=%r aria-pressed=%r, expected "
                            "none/light/false: a control that renders but does not persist"
                            % (got["theme"], got["stored"], got["pressed"]))

        ev("document.getElementById('theme-toggle').click()")
        time.sleep(0.2)
        got = state()
        if got["theme"] != "dark" or got["stored"] != "dark" or got["pressed"] != "true":
            problems.append("a second click gave data-theme=%r stored=%r aria-pressed=%r, "
                            "expected dark/dark/true" % (got["theme"], got["stored"], got["pressed"]))

        load("dark", stored="light")
        got = state()
        if got["theme"] is not None or got["pressed"] != "false":
            problems.append("a stored light with an OS dark gave data-theme=%r aria-pressed=%r, "
                            "expected none/false: the stored choice must beat the system"
                            % (got["theme"], got["pressed"]))
        contrast["light"] = json.loads(ev(js(CONTRAST_JS)))

        load("light", stored="dark")
        got = state()
        if got["theme"] != "dark" or got["pressed"] != "true":
            problems.append("a stored dark with an OS light gave data-theme=%r aria-pressed=%r, "
                            "expected dark/true" % (got["theme"], got["pressed"]))
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)

    for name, data in contrast.items():
        for failure in data["failures"]:
            problems.append("%s theme: %r is %.2f:1 against its background, under %.1f:1"
                            % (name, failure["text"], failure["ratio"], failure["need"]))
    if surfaces:
        for surface in surfaces["light"]:
            problems.append("the dark theme paints <%s class=%r> %s (luminance %.2f), a light "
                            "surface on the dark ground" % (surface["tag"], surface["cls"],
                                                            surface["bg"], surface["lum"]))
    return problems, contrast, surfaces


def decide(page_path: str) -> int:
    with open(page_path, encoding="utf-8") as fh:
        page = fh.read()
    problems, examined = static_problems(page, os.path.dirname(os.path.abspath(page_path)) or ".")

    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket  # noqa: F401
        ws_client = websocket
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        for problem in problems:
            print("THEME: %s" % problem, file=sys.stderr)
        if problems:
            print("THEME: %d markup problem(s) across %d examined" % (len(problems), examined),
                  file=sys.stderr)
            return 1
        print("theme: markup ok (%d examined); cannot decide the behaviour - %s is not available "
              "here, so nothing was operated" % (examined, missing))
        return 3

    url = "file://" + os.path.abspath(page_path)
    measured = cases(url, chrome, ws_client)
    if measured is None:
        # Until 1.1.411 this returned 0: a browser that never answered made this guard report a pass
        # without operating the control at all, which is the fault the exit-code contract exists to
        # stop. Nothing measured is cannot-decide, and it says so.
        for problem in problems:
            print("THEME: %s" % problem, file=sys.stderr)
        print("theme: cannot decide - the browser never answered on either port, so the control was not "
              "operated and this is not a pass", file=sys.stderr)
        return 3
    case_problems, contrast, surfaces = measured
    problems += case_problems

    if problems:
        for problem in problems:
            print("THEME: %s" % problem, file=sys.stderr)
        print("THEME: %d problem(s) across %d markup item(s) and 5 behaviour case(s)"
              % (len(problems), examined), file=sys.stderr)
        return 1

    dark, light = contrast.get("dark", {}), contrast.get("light", {})
    print("theme: control present with aria-pressed (%d markup item(s)); 5 behaviour case(s) pass - "
          "OS dark with nothing stored gives dark, a click writes the choice and flips the label, "
          "a second click flips it back, a stored choice beats the system both ways; "
          "contrast light %d text node(s) lowest %.2f:1 (%s), dark %d text node(s) lowest %.2f:1 (%s), "
          "none under %.1f:1; the dark theme paints %d surface(s), none above luminance %.2f, and that "
          "ceiling fails the run rather than printing when a panel creeps lighter"
          % (examined, light.get("nodes", 0), (light.get("lowest") or {}).get("ratio", 0),
             level((light.get("lowest") or {}).get("ratio", 0)),
             dark.get("nodes", 0), (dark.get("lowest") or {}).get("ratio", 0),
             level((dark.get("lowest") or {}).get("ratio", 0)), CONTRAST_FLOOR,
             (surfaces or {}).get("painted", 0), LIGHT_SURFACE))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=None)
    args = parser.parse_args()
    return decide(args.page or os.path.join(ROOT, "index.html"))


if __name__ == "__main__":
    raise SystemExit(main())
