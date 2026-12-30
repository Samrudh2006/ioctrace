#!/usr/bin/env python3
"""The hero's "captured <time>" is the collection time of a run a reader can open.

The landing page's console card carries a bar that says "a real run . 8.8.8.8 . captured
<time>", and the picture's alt text names the same collection time. Until this guard, both
were typed into index.html by hand: no committed file held that timestamp, so no reader could
check it, and the pair would drift the day the picture was re-captured - the same fault as a
figure typed beside a measured one.

The run is now committed as `bench/results/cases/live-8.8.8.8.json`, exported from the live
console, and this compares three statements against it:

  * the bar's "captured <time>" is that run's evidence.collected_at;
  * the picture's alt text names the same collection time;
  * both pictures exist, so the claim has something to be a picture of.

A missing or empty case file fails rather than passing: a comparison with nothing on one side
is not a check. What this cannot do is read the pixels - the picture could show another time -
so it says so rather than implying the image was verified.

    python3 scripts/check_hero_stamp.py
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
CASE = os.path.join(ROOT, "bench", "results", "cases", "live-8.8.8.8.json")
# The pictures are not named here. A list typed in this file is a list that goes stale the day a
# picture is renamed or a third one is added to the card: the page would name a file nobody checks,
# and the guard would keep passing on the two it still remembered. They are read from the page.


def pictures_named_by(page_text: str, root: str) -> list[str]:
    """Every picture the page says shows the card with a collection time, in page order.

    The claim lives in one `<picture>` element: its alt text carries the collection time and its
    `src`/`srcset` name the files. A block that mentions a collection time without a timestamp - the
    hash card's "its collection time" - is not this claim and is not included.
    """
    found: list[str] = []
    for block in re.findall(r"<picture>.*?</picture>", page_text, re.S):
        if not re.search(r"collection time 20\d\d-\d\d-\d\dT", block):
            continue
        for reference in re.findall(r'(?:src|srcset)="([^"]+)"', block):
            for part in reference.split(","):
                path = part.strip().split(" ")[0]
                if not path.endswith(".png"):
                    continue
                full = os.path.normpath(os.path.join(root, path.lstrip("./")))
                if full not in found:
                    found.append(full)
    return found


def examine(page_text: str, root: str, collected: str | None) -> tuple[list[str], int]:
    """The page's statements about the capture, and how many of them were examined."""
    problems: list[str] = []
    examined = 0
    if collected:
        examined += 1
        bar = re.search(r"a real run[^<]*captured (20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ)", page_text)
        if not bar:
            problems.append("the console card's bar states no capture time at all")
        elif bar.group(1) != collected:
            problems.append("the bar says the run was captured %s and the committed run was collected %s"
                            % (bar.group(1), collected))
        examined += 1
        alt = re.search(r"collection time (20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ)", page_text)
        if not alt:
            problems.append("the verdict picture's alt text names no collection time")
        elif alt.group(1) != collected:
            problems.append("the alt text says the picture shows collection time %s and the committed run "
                            "was collected %s" % (alt.group(1), collected))
    pictures = pictures_named_by(page_text, root)
    if not pictures:
        problems.append("the page names no picture showing a collection time, so the bar has nothing to "
                        "be a picture of and this check has nothing to look for")
    examined += len(pictures)
    for path in pictures:
        if not os.path.exists(path):
            problems.append("%s is named by the page and is missing, so the bar has no picture to "
                            "describe" % os.path.relpath(path, root))
    return problems, examined


def main() -> int:
    problems = []
    examined = 0
    collected = None
    if not os.path.exists(CASE):
        problems.append("%s is missing, so the page's capture time has nothing to be compared with"
                        % os.path.relpath(CASE, ROOT))
    else:
        with open(CASE, encoding="utf-8") as fh:
            try:
                payload = json.load(fh)
            except ValueError as exc:
                payload = None
                problems.append("%s is not JSON: %s" % (os.path.relpath(CASE, ROOT), exc))
        if isinstance(payload, dict):
            collected = (payload.get("evidence") or {}).get("collected_at")
            if not collected:
                problems.append("%s has no evidence.collected_at, so it records no collection time"
                                % os.path.relpath(CASE, ROOT))
    if not os.path.exists(PAGE):
        problems.append("index.html is missing")
        page = ""
    else:
        with open(PAGE, encoding="utf-8") as fh:
            page = fh.read()
    page_problems, page_examined = examine(page, ROOT, collected)
    problems.extend(page_problems)
    examined += page_examined
    pictures = pictures_named_by(page, ROOT)
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("HERO STAMP: %d problem(s) across %d statement(s)" % (len(problems), examined), file=sys.stderr)
        return 1
    print("hero stamp: %d statement(s) checked - the bar, the alt text and the %d picture(s) the page "
          "names all describe the run committed as bench/results/cases/live-8.8.8.8.json, collected %s "
          "(the pixels themselves are not read)" % (examined, len(pictures), collected))
    return 0


if __name__ == "__main__":
    sys.exit(main())
