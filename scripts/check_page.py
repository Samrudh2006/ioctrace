#!/usr/bin/env python3
"""The page's figures must be the ones the committed bench produces.

ioctrace's page states how many malicious indicators it flagged, how many benign
ones it left alone and how much of the evidence model carries provenance. Those
come from `bench/results/summary.json`; this check compares them so the page cannot
drift from the file it reports.

The rule, and it applies to every check in this repository that reads a figure out of
a document: **enumerate every copy, compare each one to its source, and fail on any
that disagrees.** A check that asks "is this string somewhere in the page" passes
while three of the four copies are right and the fourth is stale.

That is not hypothetical here. The page repeats its headline figures in the hero, in
a card and in a caption, and `scripts/check_generators_fail.py` changed one of the
four "50 of 50" figures to "51 of 50" and watched this check exit 0. The same shape
turned up in `check_source_count.py` (four copies of the collector and source counts,
one expected string looked for) and `check_test_count.py` (only the sentence it owns
was read); both now enumerate every copy too.

A page may also quote an older committed run - it shows 1490 of 1490 fields from
`bench/results/summary-2026-12-24.json` beside the current 1379 of 1379. Those are
checked too, against the file they come from, whenever the page quotes them.

Usage:
    python scripts/check_page.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
RESULTS = os.path.join(ROOT, "bench", "results", "summary.json")
FIGURE = re.compile(r"\b(\d+) of (\d+)\b")


def figures(path: str) -> list:
    """The three claims one committed run makes, as (label, numerator, denominator)."""
    with open(path) as fh:
        s = json.load(fh)
    return [
        ("malicious flagged", s["detection"]["malicious_flagged"], s["sample"]["malicious_total"]),
        ("benign flagged", s["detection"]["benign_flagged"], s["sample"]["benign_total"]),
        ("fields with provenance", s["provenance"]["fields_with_provenance"], s["provenance"]["fields"]),
    ]


def main() -> int:
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    shown = [(int(a), int(b)) for a, b in FIGURE.findall(page)]

    required = figures(RESULTS)
    # Every other committed run the page might quote. Their figures are checked when
    # the page shows that denominator, and required to be consistent when it does.
    optional = []
    for path in sorted(glob.glob(os.path.join(ROOT, "bench", "results", "summary-*.json"))):
        optional += figures(path)

    # One denominator, one answer: a page that shows "51 of 50" next to "50 of 50"
    # is showing two answers for the same run, and both cannot be right.
    expected = {}
    for label, num, den in required + optional:
        expected.setdefault(den, set()).add(num)

    problems = []
    for label, num, den in required:
        hits = [a for a, b in shown if b == den]
        if not hits:
            problems.append(f"{label}: the bench produces {num} of {den} and the page does not show it")
        for found in hits:
            if found != num:
                problems.append(f"{label}: the page shows {found} of {den}, the bench produces {num} of {den}")
    for label, num, den in optional:
        for found in [a for a, b in shown if b == den]:
            if found not in expected[den]:
                problems.append(f"{label}: the page shows {found} of {den}, no committed run produces that")

    if problems:
        for problem in problems:
            print("page check: " + problem, file=sys.stderr)
        return 1
    print("page numbers match the committed bench (%d figures, %d occurrences)"
          % (len(required), len(shown)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
