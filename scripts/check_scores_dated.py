#!/usr/bin/env python3
"""Every score in docs/SCORES.md is dated and names the build it measured.

The page's scoreboard said 100 across the board, undated, and had not been re-run since the mechanisms figure
was added - so it was true once and false for however many releases, and nothing in the repository would
ever have caught it. A number in a generated table has a place to be regenerated from; an undated
scoreboard does not.

This holds the shape and nothing else: every row carries a date and a build, and the document carries the
command that produces a row. It cannot tell whether the scores are still right - that needs a run of
Lighthouse, which is a world claim and lives in the document as a dated observation.

    python3 scripts/check_scores_dated.py

A pass line that overstates what was compared is the same fault as a scoreboard without a date. This one
says "the first reads", not "the newest", because the rows are grouped per page and ordering is not
something this guard checks.
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "SCORES.md")

ROW = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2}),\s*build\s*([0-9]+\.[0-9]+\.[0-9]+)\s*\|", re.M)
ANY_ROW = re.compile(r"^\|(?!\s*(?:measured on|---))", re.M)
COMMAND = "npx lighthouse@12"


def main() -> int:
    if not os.path.exists(DOC):
        print("SCORES: docs/SCORES.md is missing, so no score is dated", file=sys.stderr)
        return 1
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    rows = [line for line in text.splitlines() if ANY_ROW.match(line)]
    dated = ROW.findall(text)
    problems = []
    if not rows:
        problems.append("the document states no score row, so this guard examined nothing")
    if len(dated) != len(rows):
        undated = [line.strip()[:90] for line in rows if not ROW.match(line)]
        for line in undated:
            problems.append("a score row is not dated with a build: %r" % line)
    if COMMAND not in text:
        problems.append("the document does not carry the command that produces a row, so a reader cannot "
                        "repeat the measurement")
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("SCORES: %d problem(s) across %d row(s), %d dated" % (len(problems), len(rows), len(dated)),
              file=sys.stderr)
        return 1
    # The first row in the document, named as such: the rows are grouped per page, so the first row is not
    # "the newest" and saying so would be a claim this guard does not check.
    first = dated[0] if dated else ("", "")
    print("scores: %d score row(s), every one dated and naming a build (the first reads %s on build %s); "
          "the measurement command is in the document" % (len(rows), first[0], first[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
