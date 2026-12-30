#!/usr/bin/env python3
"""Render the README's screenshots from the committed page, and record where they came from.

A screenshot is a number a guard cannot read: the figures on the landing page are baked
into pixels, so `check_page.py`, `render_page.py` and `check_header_svg.py` all read past
the three PNGs in `docs/img`. What can be checked is provenance, and only if the renderer
writes it rather than a person: this script renders each region of the committed page with
headless Chrome, and writes `docs/img/screenshots.json` beside the images with the commit
it rendered from and the figures that commit's `results/figures.json` held.

    python3 scripts/render_screenshots.py            # render and rewrite the sidecar
    python3 scripts/render_screenshots.py --dry-run  # say what it would render

It needs Chrome and the `websocket-client` package. Neither is a dependency of the tool:
`scripts/check_screenshots.py` is the guard and runs everywhere.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDECAR = os.path.join(ROOT, "docs", "img", "screenshots.json")
CHROME = "/usr/bin/google-chrome"
PORT = 9333
WIDTH = 1440

# The three images and the part of the page each shows. The selector is what the region is;
# a region that moves keeps working, and a region that disappears fails the render.
VIEWS = [
    ("ioctrace-hero-1440.png", "#top", "the hero, with the header image"),
    ("ioctrace-numbers-1440.png", "#numbers", "the measured strip"),
    ("ioctrace-mech-1440.png", "#mechanisms", "the mechanisms list"),
]

# The figures these images show, by the name figures.json gives them. Declared here so the
# sidecar records a known set rather than whatever happens to be in the file.
FIGURES = [
    "Listed malicious indicators flagged",
    "Listed malicious indicators in the sample",
    "Popular domains flagged",
    "Popular domains in the sample",
    "p95 latency",
]


def git(*args: str) -> str:
    return subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def figures_now() -> dict:
    with open(os.path.join(ROOT, "results", "figures.json"), encoding="utf-8") as fh:
        payload = json.load(fh)
    known = {item["name"]: item["value"] for item in payload["figures"]}
    return {name: known[name] for name in FIGURES if name in known}


def capture(views) -> None:
    import websocket  # noqa: PLC0415  (only the renderer needs it)

    # A profile under the system temporary directory, not a literal /tmp: CI runs this suite on
    # Windows, where /tmp does not exist, and a hardcoded path there is a FileNotFoundError in a
    # step that looks fine on Linux.
    profile = os.path.join(tempfile.mkdtemp(prefix="ioctrace-screenshots-"), "profile")
    proc = subprocess.Popen(
        [CHROME, "--headless=new", "--remote-debugging-port=%d" % PORT, "--no-sandbox",
         "--disable-gpu", "--hide-scrollbars", "--window-size=%d,1400" % WIDTH,
         "--user-data-dir=" + profile, "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        targets = None
        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=10) as fh:
                    targets = json.load(fh)
                break
            except Exception:
                time.sleep(0.5)
        if not targets:
            raise SystemExit("chrome did not start a debugging port")
        page = [t for t in targets if t["type"] == "page"][0]
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=120)
        counter = [0]

        def call(method, **params):
            counter[0] += 1
            ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
            while True:
                message = json.loads(ws.recv())
                if message.get("id") == counter[0]:
                    return message.get("result", {})

        def evaluate(expression):
            result = call("Runtime.evaluate", expression=expression, returnByValue=True,
                          awaitPromise=True)
            return result.get("result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("Emulation.setDeviceMetricsOverride", width=WIDTH, height=1400,
             deviceScaleFactor=1, mobile=False)
        call("Page.navigate", url="file://" + os.path.join(ROOT, "index.html"))
        for _ in range(60):
            time.sleep(0.5)
            if evaluate("document.readyState") == "complete":
                break
        for name, selector, _ in views:
            # The hero is the top of the page, not every section it anchors: a region shot of
            # #top is the whole main column. Everything else is its own region.
            if selector == "#top":
                box = {"x": 0, "y": 0, "w": WIDTH, "h": 900}
            else:
                box = evaluate(
                    "(function(){var el=document.querySelector(%r); if(!el) return null;"
                    "var r=el.getBoundingClientRect();"
                    "return {x:r.x+window.scrollX,y:r.y+window.scrollY,w:r.width,h:r.height};})()"
                    % selector)
            if not box:
                raise SystemExit("the page has no %s to render" % selector)
            shot = call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                        clip={"x": box["x"], "y": box["y"], "width": box["w"],
                              "height": box["h"], "scale": 1})
            with open(os.path.join(ROOT, "docs", "img", name), "wb") as fh:
                fh.write(base64.b64decode(shot["data"]))
            print("rendered docs/img/%s from %s" % (name, selector))
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


CAPTURED = ("index.html", "style.css", "app.js", "results/figures.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="say what it would render")
    args = parser.parse_args(argv)
    commit = git("rev-parse", "HEAD")
    figures = figures_now()
    dirty = [line[3:] for line in git("status", "--porcelain", "--untracked-files=no").splitlines()
             if line[3:] in CAPTURED]
    if dirty and not args.dry_run:
        print("refusing to render: %s differ(s) from %s, and this sidecar names that commit - a "
              "record that says the images are of a commit they are not of is worse than no record"
              % (", ".join(dirty), commit[:7]))
        return 1
    if args.dry_run:
        for name, selector, what in VIEWS:
            print("would render docs/img/%s from %s (%s)" % (name, selector, what))
        print("would record commit %s and %d figure(s)" % (commit[:7], len(figures)))
        return 0
    capture(VIEWS)
    payload = {
        "_comment": "Written by scripts/render_screenshots.py. Each image is of the page at "
                    "this commit, and these are the figures that commit's results/figures.json "
                    "held. Nothing reads the pixels: this records provenance, not content, and "
                    "scripts/check_screenshots.py says so when it reports.",
        "rendered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit": commit,
        "images": [{"file": name, "selector": selector, "shows": what} for name, selector, what in VIEWS],
        "figures": figures,
    }
    with open(SIDECAR, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
        fh.write("\n")
    print("wrote docs/img/screenshots.json: commit %s, %d figure(s)" % (commit[:7], len(figures)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
