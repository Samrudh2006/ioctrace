#!/usr/bin/env python3
"""A button that answers the pointer says so in its computed style.

The hero buttons on the landing page shipped with no hover state at all: a computed filter of "none"
and a transition of "0s", which no guard noticed, because every other browser guard asks whether a
control can be pressed, not whether it answers a pointer before it is pressed.

What is checked, on index.html at 390 and 1440, in the light and the dark theme:

* `.btn` and `.btn.alt` each change something computed when a real pointer moves over them - filter,
  transform, border colour or text colour;
* each carries a non-zero transition, so the change is not a jump;
* each returns to its resting values when the pointer leaves;
* the document height does not move on hover, so the lift costs no layout;
* the number of (control, width, theme) combinations examined is printed, and a combination that
  could not be examined fails instead of passing with nothing measured.

It drives file://index.html rather than the live URL on purpose: scripts/check_live.py proves the
served site is the committed site file for file, so a local file is the deployed page, and a guard
that read the network would fail when the network does.

A guard that cannot reach the page says so and exits 3, the way the other browser guards do; every
disagreement between the page and this claim exits 1.

    python3 scripts/check_cta_hover.py
"""

from __future__ import annotations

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
PAGE = "index.html"
SELECTORS = (".btn", ".btn.alt")
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))
THEMES = ("light", "dark")

STYLE_JS = """JSON.stringify((function(){
    var out = {};
    var doc = document.documentElement;
    %s
    return {docH: doc.scrollHeight, styles: out};
})())"""

SNAP = """Array.prototype.forEach.call(%s, function (sel) {
        var el = document.querySelector(sel);
        if (!el) { out[sel] = null; return; }
        var cs = getComputedStyle(el), r = el.getBoundingClientRect();
        out[sel] = {filter: cs.filter, transform: cs.transform, borderColor: cs.borderColor,
                    color: cs.color, background: cs.backgroundColor,
                    transitionDuration: cs.transitionDuration,
                    outlineWidth: cs.outlineWidth, outlineStyle: cs.outlineStyle,
                    outlineColor: cs.outlineColor, outlineOffset: cs.outlineOffset,
                    active: el.matches(':active'), focusVisible: el.matches(':focus-visible'),
                    rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width),
                           Math.round(r.height)]};
    });"""


def _styles(ev, selector_list):
    return json.loads(ev(STYLE_JS % (SNAP % json.dumps(selector_list))))


def _hover(ev, call, selector):
    rect = json.loads(ev(STYLE_JS % (
        "var out = {}; var el = document.querySelector(%s); out.r = el ? "
        "(function(){var q = el.getBoundingClientRect(); return [q.left + q.width / 2, "
        "q.top + q.height / 2];})() : null;" % json.dumps(selector))))
    point = rect["styles"].get("r")
    if not point:
        return None
    call("Input.dispatchMouseEvent", type="mouseMoved", x=point[0], y=point[1], buttons=0)
    return point


def _unhover(call):
    call("Input.dispatchMouseEvent", type="mouseMoved", x=1, y=1, buttons=0)


def _settle(ev, selector, ceiling=2.0, step=0.05):
    """Read the control's computed style until it stops changing, or the ceiling passes.

    A fixed sleep before sampling is a race by construction: too short on a loaded runner, where the
    transition has not finished and the guard reports a control that answers no pointer, and needlessly
    slow on a quiet one. This waits for the value itself to stop moving and returns the settled state,
    so the guard measures the state it means to measure on both. It does not widen what the guard
    accepts: a control that never changes still settles on its resting value and is still reported.
    """
    deadline = time.time() + ceiling
    previous = _styles(ev, [selector])["styles"][selector]
    stable = 0
    while time.time() < deadline:
        time.sleep(step)
        current = _styles(ev, [selector])["styles"][selector]
        if current == previous:
            stable += 1
            if stable >= 2:
                return current
        else:
            stable = 0
            previous = current
    return previous


IDENTITY_FILTER = {"brightness": "1", "contrast": "1", "saturate": "1", "opacity": "1",
                   "grayscale": "0", "sepia": "0", "invert": "0", "blur": "0px",
                   "hue-rotate": "0deg"}


def paints_nothing(field, value):
    """True when a computed value differs from the resting one but paints the same pixels.

    brightness(1), contrast(1), translate(0) and an identity matrix all "change" the computed string
    while leaving the control exactly as it was, which is the no-op this guard must refuse.
    """
    if field == "filter":
        if value in ("none", ""):
            return True
        functions = re.findall(r"([a-z-]+)\(([^)]*)\)", value)
        if not functions:
            return True
        return all(IDENTITY_FILTER.get(name, "?") == arg.strip() for name, arg in functions)
    if field == "transform":
        if value in ("none", ""):
            return True
        match = re.match(r"matrix\(([^)]*)\)$", value)
        if match:
            numbers = [float(n) for n in match.group(1).split(",")]
            return numbers == [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        return re.match(r"translate[XYZ]?\((0px|0)[^)]*\)", value) is not None
    return False


def changed(before, after):
    fields = [f for f in ("filter", "transform", "borderColor", "color") if before[f] != after[f]]
    return fields


def run_page(chrome, ws_client, width, height, theme, port):
    """One page, with a second launch if the first never answered.

    On 31 Dec the cross-platform job for 2e8c8ca went red because this guard said "the browser never
    answered at 390px" on a commit whose guards job was green - a launch that did not come up, not a
    hover that failed. A browser that does not start is an environment fault, and one retry tells that
    apart from a browser that is genuinely absent: if the second launch also fails to answer, the guard
    still exits 3 and still names it. The retry uses a different port so a half-started first process
    cannot hold the second one out.
    """
    # The retry itself lives in chrome_launch now: this guard carried the first copy of it on 31 Dec, and
    # a copy per guard is the shape the module exists to remove.
    return chrome_launch.retry(
        lambda p: _run_page_once(chrome, ws_client, width, height, theme, p), port,
        announce=lambda line: print("cta hover: " + line, file=sys.stderr))


def _run_page_once(chrome, ws_client, width, height, theme, port):
    profile = mkcase(prefix="cdp-hover-")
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
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Emulation.setEmulatedMedia",
             features=[{"name": "prefers-color-scheme", "value": theme}])
        call("Page.navigate", url="file://" + os.path.abspath(os.path.join(ROOT, PAGE)))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.8)
        ev("window.scrollTo(0, 0)")
        time.sleep(0.3)

        result = {"docH": None, "controls": {}}
        for selector in SELECTORS:
            # Each control's resting state and document height are read immediately before its own
            # hover: the page's height can change between controls as a lazy image arrives, and a
            # comparison across that change measures the page loading, not the hover.
            rest = _styles(ev, list(SELECTORS))
            result["docH"] = rest["docH"]
            base = rest["styles"][selector]
            if base is None:
                result["controls"][selector] = {"error": "the page has no %s" % selector}
                continue
            if _hover(ev, call, selector) is None:
                result["controls"][selector] = {"error": "%s has no box to hover" % selector}
                continue
            over = _settle(ev, selector)
            over_doc = _styles(ev, [selector])
            # Press: hold the button down and read it, then move off the element before letting go -
            # releasing over the link navigates the page and ends the measurement.
            point = _hover(ev, call, selector)
            call("Input.dispatchMouseEvent", type="mousePressed", x=point[0], y=point[1],
                 button="left", clickCount=1, buttons=1)
            pressed = _settle(ev, selector)
            call("Input.dispatchMouseEvent", type="mouseMoved", x=1, y=1, buttons=1)
            call("Input.dispatchMouseEvent", type="mouseReleased", x=1, y=1, button="left",
                 clickCount=1, buttons=0)
            _unhover(call)
            back = _settle(ev, selector)
            # Focus by real Tab presses from the top of the page.
            ev("var b=document.querySelector('.brand'); if(b) b.focus();")
            tabs = 0
            for _ in range(16):
                call("Input.dispatchKeyEvent", type="rawKeyDown", key="Tab", code="Tab",
                     windowsVirtualKeyCode=9)
                call("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab",
                     windowsVirtualKeyCode=9)
                time.sleep(0.1)
                tabs += 1
                if ev("document.activeElement && document.activeElement.matches(%s)"
                      % json.dumps(selector)):
                    break
            focused = _settle(ev, selector)
            # Reduced motion: the same hover with the preference forced.
            call("Emulation.setEmulatedMedia",
                 features=[{"name": "prefers-color-scheme", "value": theme},
                           {"name": "prefers-reduced-motion", "value": "reduce"}])
            time.sleep(0.2)
            _hover(ev, call, selector)
            reduced = _settle(ev, selector)
            _unhover(call)
            result["controls"][selector] = {"rest": base, "hover": over, "after": back,
                                            "rest_docH": rest["docH"],
                                            "hover_docH": over_doc["docH"], "press": pressed,
                                            "focus": focused, "tabs": tabs, "reduced": reduced}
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
        print("cta hover: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass" % missing)
        return 3

    problems, examined, port = [], 0, 9560
    for width, height, label in WIDTHS:
        for theme in THEMES:
            port += 1
            data = run_page(chrome, ws_client, width, height, theme, port)
            if data is None:
                print("cta hover: cannot decide - the browser never answered at %dpx, so nothing was measured "
                      "and this is not a pass" % width)
                return 3
            where = "%dpx %s" % (width, theme)
            for selector in SELECTORS:
                item = data["controls"][selector]
                if item.get("error"):
                    problems.append("%s: %s" % (where, item["error"]))
                    continue
                examined += 1
                rest, over, back = item["rest"], item["hover"], item["after"]
                moved = [f for f in changed(rest, over) if not paints_nothing(f, over[f])]
                if not moved:
                    problems.append(
                        "%s: %s does not answer the pointer - filter, transform, border colour and "
                        "text colour are all %r at rest and %r under the pointer"
                        % (where, selector, rest["filter"], over["filter"]))
                duration = over["transitionDuration"].split(",")[0].strip()
                if duration in ("0s", "0ms", ""):
                    problems.append("%s: %s changes with no transition (%r), so the change jumps"
                                    % (where, selector, over["transitionDuration"]))
                if item.get("hover_docH") not in (None, item.get("rest_docH")):
                    problems.append("%s: %s moves the document on hover, %r against %r"
                                    % (where, selector, item["hover_docH"], item.get("rest_docH")))
                press_fields = [f for f in ("filter", "transform", "borderColor", "color",
                                            "background")
                                if item["press"][f] != over[f]]
                if not item["press"]["active"]:
                    problems.append("%s: %s does not report :active while the button is held down"
                                    % (where, selector))
                if not press_fields:
                    problems.append(
                        "%s: %s looks exactly like its hover state while pressed (background %r, "
                        "filter %r, transform %r), so the press is not a state of its own"
                        % (where, selector, item["press"]["background"], item["press"]["filter"],
                           item["press"]["transform"]))
                focus = item["focus"]
                if not focus["focusVisible"]:
                    problems.append("%s: %s reached by %d Tab press(es) does not report "
                                    ":focus-visible" % (where, selector, item["tabs"]))
                if focus["outlineStyle"] in ("none", "") or float(
                        focus["outlineWidth"].replace("px", "") or 0) < 2:
                    problems.append("%s: %s takes focus with outline %r %r, which a keyboard reader "
                                    "cannot see" % (where, selector, focus["outlineWidth"],
                                                    focus["outlineStyle"]))
                reduced = item["reduced"]
                if reduced["transform"] != "none":
                    problems.append("%s: %s still lifts under prefers-reduced-motion:reduce "
                                    "(transform %r)" % (where, selector, reduced["transform"]))
                still = [f for f in ("filter", "borderColor", "color")
                         if reduced[f] != rest[f] and not paints_nothing(f, reduced[f])]
                if not still:
                    problems.append("%s: %s gives no feedback under prefers-reduced-motion:reduce - "
                                    "the lift is gone and nothing took its place" % (where, selector))
                for field in moved:
                    if back[field] != rest[field]:
                        problems.append("%s: %s keeps %s = %r after the pointer leaves; at rest it "
                                        "was %r" % (where, selector, field, back[field], rest[field]))
                if over["rect"] != rest["rect"]:
                    pass  # a lift is expected; the document height below is what must not move
            if data["docH"] is not None:
                heights = [data["docH"]]
                for selector in SELECTORS:
                    item = data["controls"][selector]
                    if item.get("error"):
                        continue
                    if item["hover"]["rect"][2:4] != item["rest"]["rect"][2:4]:
                        problems.append("%s: %s changes size under the pointer, %r against %r"
                                        % (where, selector, item["hover"]["rect"][2:4],
                                           item["rest"]["rect"][2:4]))

    expected = len(SELECTORS) * len(WIDTHS) * len(THEMES)
    if examined != expected:
        problems.append("only %d of %d (control, width, theme) combination(s) could be examined"
                        % (examined, expected))

    if problems:
        for problem in problems[:12]:
            print("HOVER: %s" % problem, file=sys.stderr)
        print("HOVER: %d problem(s) across %d of %d combination(s) examined"
              % (len(problems), examined, expected), file=sys.stderr)
        return 1
    print("cta hover: %d combination(s) examined (%d control(s) at %d width(s) in %d theme(s)) on "
          "file://%s - each answers a real pointer with a computed change, a non-zero transition, "
          "and a return to rest when it leaves, a press that differs from its own hover with "
          ":active set, a focus-visible ring of at least 2px reached by real Tab presses, and no "
          "lift under prefers-reduced-motion:reduce; check_live proves this file is the served page"
          % (examined, len(SELECTORS), len(WIDTHS), len(THEMES), PAGE))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
