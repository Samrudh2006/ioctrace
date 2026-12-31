#!/usr/bin/env python3
"""The page's replay claim states a number, and that number is the committed measurement.

The hero says "75 of 75 saved cases replay to the identical score, band and signal order". That sentence is
the differentiator the page is selling - a free reputation service tells you an answer, this tells you an
answer you can recompute - and it was typed by hand, which is the fault this repository has spent a night
removing: a number that nothing re-reads goes stale the moment the capture changes, and a stale number is
usually a real number from an older run, so it looks true.

This reads the claim out of the page and compares it with `results/figures.json`, which is written by the
measurement itself. A claim with no number in it, a number the figures do not carry, or two numbers that
disagree are all faults here.

    python3 scripts/check_page_replay_claim.py
    python3 scripts/check_page_replay_claim.py --page /tmp/index.html

Exit: 0 the claim is the committed figure, 1 it is missing, malformed or disagrees, 3 the figures could not be
read so nothing was compared.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGURES = os.path.join(ROOT, "results", "figures.json")
CLAIM = re.compile(r"(\d+)\s+of\s+(\d+)\s+saved cases replay to the identical score", re.IGNORECASE)
FIGURE_NAME = "Saved cases replaying to the identical verdict"


def figure() -> tuple:
    """(the figure's value, the total it is out of) from the committed measurement, or (None, None)."""
    try:
        with open(FIGURES, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        print("replay claim: cannot decide - %s could not be read (%s), so nothing was compared"
              % (os.path.relpath(FIGURES, ROOT), exc), file=sys.stderr)
        return None, None
    figures = data.get("figures") or []
    named = next((f for f in figures if f.get("name") == FIGURE_NAME), None)
    if named is None:
        print("replay claim: cannot decide - no figure named %r in %s, so the claim has nothing to compare "
              "with" % (FIGURE_NAME, os.path.relpath(FIGURES, ROOT)), file=sys.stderr)
        return None, None
    total = next((f.get("value") for f in figures
                  if f.get("name") == "Saved cases replayed"), None)
    try:
        return int(named.get("value")), int(total)
    except (TypeError, ValueError):
        print("replay claim: cannot decide - the figure %r is %r, which is not a whole number"
              % (FIGURE_NAME, named.get("value")), file=sys.stderr)
        return None, None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "index.html"))
    args = parser.parse_args(argv)

    with open(args.page, encoding="utf-8") as fh:
        page = fh.read()
    # A rendered region carries the generator's newlines, so the sentence is matched with its whitespace
    # collapsed first: a pattern that works on typed prose sees no claim in a rendered page.
    collapsed = re.sub(r"\s+", " ", page)
    found = CLAIM.search(collapsed)
    value, total = figure()
    if value is None:
        return 3
    if not found:
        print("REPLAY CLAIM: the page carries no 'N of M saved cases replay to the identical score' sentence, "
              "so the one number behind its main claim is not stated", file=sys.stderr)
        return 1
    said, said_total = int(found.group(1)), int(found.group(2))
    if said != value or said_total != total:
        print("REPLAY CLAIM: the page says %d of %d saved cases replay, and the committed measurement is %d "
              "of %d - a stale number is usually a real number from an older run"
              % (said, said_total, value, total), file=sys.stderr)
        return 1
    print("replay claim: the page states %d of %d saved cases replaying to the identical score, band and "
          "signal order, which is %s's figure" % (said, said_total, os.path.relpath(FIGURES, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
