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

import argparse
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


def main(argv=None) -> int:
    """--page reads a copy instead of the committed page.

    It exists so a check can be pointed at a deliberately broken copy: check_all's
    self-test proves this guard can fail without touching a tracked file.
    """
    parser = argparse.ArgumentParser(description="check the page's figures against the committed run")
    parser.add_argument("--page", default=PAGE, help="page to read (default: the committed index.html)")
    args = parser.parse_args(argv)
    with open(args.page, encoding="utf-8") as fh:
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

    # A claim's denominator is checked where the page shows it, but the page shows the
    # same claim many times, so a page can carry one mangled copy - "1379 of 13799" - and
    # still show the true claim elsewhere, and every check above passes. That is the
    # exact shape a half-restored page left behind on 28 Dec, so it is named: a numerator
    # that belongs to a committed run must sit next to that run's denominator.
    prose_pairs = {(0, 5)}  # "0 of 5 Tranco domains": 0 is also a real numerator, for 0 of 25
    numerators = {}
    for label, num, den in required + optional:
        numerators.setdefault(num, set()).add(den)
    for num, den in shown:
        if den in expected or (num, den) in prose_pairs:
            continue
        if num in numerators:
            problems.append(
                "the page shows %d of %d, and %d is a committed run's numerator whose "
                "denominator is %s" % (num, den, num,
                                       " or ".join(str(d) for d in sorted(numerators[num]))))

    if problems:
        for problem in problems:
            print("page check: " + problem, file=sys.stderr)
        return 1
    print("page numbers match the committed bench (%d figures, %d occurrences)"
          % (len(required), len(shown)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
