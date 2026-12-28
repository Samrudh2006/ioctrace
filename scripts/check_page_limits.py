#!/usr/bin/env python3
"""The console's stated limits are the ones the code enforces.

console.html tells a visitor: "A press queries at most ten indicators and stops after 90
seconds; anything it did not reach is listed as not attempted, with the reason, rather
than dropped." Both numbers are real - the extractor's default limit is 10 and the batch
budget is 90 000 ms - but they were typed into the page, and nothing tied them to the
code. Raising the budget to two minutes would leave the page promising ninety seconds
while the run kept going, which is the kind of quiet mismatch this project keeps finding
in its own prose.

This reads both numbers out of the JavaScript and requires the console's sentence to
state them. It also fails when the sentence disappears, because a claim that is dropped
is not the same as one that is checked.

    python3 scripts/check_page_limits.py
    python3 scripts/check_page_limits.py --page some-copy.html
"""

from __future__ import annotations

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "console.html")
EXTRACT = os.path.join(ROOT, "extract.js")
BATCH = os.path.join(ROOT, "batch.js")

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "twenty": 20}
CLAIM = re.compile(r"at most (\d+|%s) indicators and stops after (\d+) seconds"
                   % "|".join(WORDS), re.IGNORECASE)


def code_limits() -> tuple:
    """(indicators per press, seconds per press) as the code sets them."""
    with open(EXTRACT, encoding="utf-8") as fh:
        extract = fh.read()
    with open(BATCH, encoding="utf-8") as fh:
        batch = fh.read()
    limit = re.search(r'opts\.limit === "number" \? opts\.limit : (\d+)', extract)
    budget = re.search(r"DEFAULT_BUDGET_MS = (\d+)", batch)
    if not limit or not budget:
        raise SystemExit("the limits moved in the JavaScript and this check no longer reads them; "
                         "find them before trusting the page's sentence")
    return int(limit.group(1)), int(budget.group(1)) // 1000


def check(page: str) -> list:
    limit, seconds = code_limits()
    with open(page, encoding="utf-8") as fh:
        text = fh.read()
    found = CLAIM.search(text)
    if not found:
        return ["%s no longer states the press limits (expected 'at most %d indicators and stops "
                "after %d seconds')" % (os.path.basename(page), limit, seconds)]
    stated_indicators = found.group(1)
    stated = int(stated_indicators) if stated_indicators.isdigit() else WORDS[stated_indicators.lower()]
    problems = []
    if stated != limit:
        problems.append("%s says at most %d indicators per press; extract.js caps at %d"
                        % (os.path.basename(page), stated, limit))
    if int(found.group(2)) != seconds:
        problems.append("%s says a press stops after %s seconds; batch.js sets %d"
                        % (os.path.basename(page), found.group(2), seconds))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", default=PAGE, help="check this page instead of the committed one")
    args = parser.parse_args(argv)
    problems = check(args.page)
    if problems:
        for problem in problems:
            print("page limits: " + problem, file=sys.stderr)
        return 1
    limit, seconds = code_limits()
    print("page limits: the console states the code's own limits - %d indicators per press, "
          "%d s budget" % (limit, seconds))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
