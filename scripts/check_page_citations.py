#!/usr/bin/env python3
"""The numbers the landing page cites from a committed file are that file's numbers.

Two sentences in the landing page's limits section carry figures that live in files:
the spot check ("Ten fresh indicators ... came back suspicious or worse, 10 of 10, and
0 of 5 Tranco domains were flagged, from `bench/results/spot-check-2026-12-27.json`") and
the case card ("fields per case 41 here", about the case the page loads). Both were typed
beside a file that holds the answer, which is the shape that produced every stale number
found in this repository tonight - a figure a reader could check only by opening the file
themselves, with nothing making the page do it first.

So this reads each cited file and requires the page to state what it holds, and fails when
the sentence disappears: a claim that is dropped is not the same as one that is checked.

    python3 scripts/check_page_citations.py
    python3 scripts/check_page_citations.py --page some-copy.html
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
SPOT = os.path.join(ROOT, "bench", "results", "spot-check-2026-12-27.json")
CASE = os.path.join(ROOT, "cases", "example-com.json")

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "twenty": 20}
NUMERAL = r"(\d+|%s)" % "|".join(WORDS)


def as_number(token: str) -> int:
    return int(token) if token.isdigit() else WORDS[token.lower()]


def spot_counts() -> dict:
    with open(SPOT, encoding="utf-8") as fh:
        payload = json.load(fh)
    detection = payload["detection"]
    sample = payload["sample"]
    return {
        "flagged": detection["malicious_flagged"],
        "listed": sample["malicious_total"],
        "benign_flagged": detection["benign_flagged"],
        "benign": sample["benign_total"],
        "checked_at": payload["checked_at"],
    }


def case_fields() -> int:
    with open(CASE, encoding="utf-8") as fh:
        payload = json.load(fh)
    return len(payload.get("evidence", {}).get("fields", []))


def check(page: str = PAGE) -> list:
    with open(page, encoding="utf-8") as fh:
        text = fh.read()
    problems = []
    spot = spot_counts()

    sentence = re.search(r"came back suspicious or worse, %s of %s, and %s of %s Tranco"
                         % (NUMERAL, NUMERAL, NUMERAL, NUMERAL), text)
    if not sentence:
        problems.append("%s no longer states the spot check's figures ('came back suspicious or "
                        "worse, N of N, and N of N Tranco')" % os.path.basename(page))
    else:
        shown = [as_number(token) for token in sentence.groups()]
        expected = [spot["flagged"], spot["listed"], spot["benign_flagged"], spot["benign"]]
        if shown != expected:
            problems.append("%s states the spot check as %s; %s holds %s"
                            % (os.path.basename(page), shown,
                               os.path.basename(SPOT), expected))
    cited = os.path.basename(SPOT)
    if cited not in text:
        problems.append("%s no longer names %s, so a reader cannot reach the spot check's file"
                        % (os.path.basename(page), cited))
    day = spot["checked_at"][8:10].lstrip("0")
    month = {"12": "Dec"}.get(spot["checked_at"][5:7], spot["checked_at"][5:7])
    if not re.search(r"re-checked on %s %s" % (day, month), text):
        problems.append("%s no longer says when the matching path was re-checked (the spot check "
                        "file says %s, which is %s %s)" % (os.path.basename(page), spot["checked_at"],
                                                           day, month))

    fields = case_fields()
    card = re.search(r"fields per case</span>\s*<b[^>]*>%s here</b>" % NUMERAL, text)
    if not card:
        problems.append("%s no longer states how many fields a loaded case carries "
                        "(expected 'fields per case' beside 'N here')" % os.path.basename(page))
    elif as_number(card.group(1)) != fields:
        problems.append("%s says a loaded case carries %s fields; %s has %d"
                        % (os.path.basename(page), card.group(1), os.path.basename(CASE), fields))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--page", default=PAGE, help="check this page instead of the committed one")
    args = parser.parse_args(argv)
    problems = check(args.page)
    if problems:
        for problem in problems:
            print("page citations: " + problem, file=sys.stderr)
        return 1
    spot = spot_counts()
    print("page citations: the spot check (%d of %d, %d of %d Tranco, %s) and the loaded case "
          "(%d fields) are the numbers their files hold"
          % (spot["flagged"], spot["listed"], spot["benign_flagged"], spot["benign"],
             spot["checked_at"], case_fields()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
