#!/usr/bin/env python3
"""The numbers on the page's first screen are the committed measurement, not typed prose.

The hero sells two claims, and both are numbers: every field carries its source, URL and UTC fetch time
("1511 of 1511 fields in the committed capture"), and the verdict can be recomputed from the saved case
("75 of 75 saved cases replay to the identical score, band and signal order"). Those are what separate this
from a free reputation service - they tell you an answer, this tells you an answer you can recompute - and
they were typed by hand, which is the fault this repository has spent a night removing: a number nothing
re-reads goes stale the moment the capture changes, and a stale number is usually a real number from an older
run, so it still looks true.

This reads each claim back out of the page and compares it with `results/figures.json`, which the measurement
writes. A claim with no number in it, a number the figures do not carry, or two numbers that disagree are all
faults here.

    python3 scripts/check_page_replay_claim.py
    python3 scripts/check_page_replay_claim.py --page /tmp/index.html

Exit: 0 every claim is the committed figure, 1 one is missing, malformed or disagrees, 3 the figures could not
be read so nothing was compared.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGURES = os.path.join(ROOT, "results", "figures.json")

# The numbers on the first screen: (sentence pattern, the figure that writes the numerator, the figure that
# supplies the denominator, how the claim reads in a sentence).
CLAIMS = (
    (re.compile(r"(\d+)\s+of\s+(\d+)\s+fields in the committed capture", re.IGNORECASE),
     "Fields carrying provenance", "Fields carrying provenance",
     "fields carrying their source, URL and UTC fetch time"),
    (re.compile(r"(\d+)\s+of\s+(\d+)\s+saved cases replay to the identical score", re.IGNORECASE),
     "Saved cases replaying to the identical verdict", "Saved cases replayed",
     "saved cases replaying to the identical score, band and signal order"),
    (re.compile(r"(\d+)\s+of\s+(\d+)\s+rows replay to the identical verdict", re.IGNORECASE),
     "Batch rows replayed to the identical verdict", "Batch rows in the sample",
     "rows of a committed batch replaying to the identical verdict"),
    (re.compile(r"(\d+)\s+sources behind\s+(\d+)\s+collectors", re.IGNORECASE),
     "Sources", "Collectors", "sources behind collectors, as the limits section states it"),
    (re.compile(r"was asked\s+(\d+)\s+of the\s+(\d+)", re.IGNORECASE),
     "Sources asked for one indicator in the batch sample", "Sources",
     "sources an address in the batch sample was asked, of the sources the tool knows"),
    (re.compile(r"(\d+)\s+of the\s+(\d+)\s+were lookups", re.IGNORECASE),
     "Lookups one address costs", "Sources asked for one indicator in the batch sample",
     "lookups one address costs, of the sources that row asked"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*%\s+behind in one round and\s+(\d+(?:\.\d+)?)\s*%\s+ahead", re.IGNORECASE),
     "Batch cost, worst round, percent behind", "Batch cost, best round, percent ahead",
     "how far the batch was behind and then ahead across the measured rounds"),
    (re.compile(r"(\d+)\s+of\s+(\d+)\s+rows decided and the third was kept", re.IGNORECASE),
     "Rows decided in the refusal sample", "Rows in the refusal sample",
     "rows decided in the committed refusal sample, with the refused row kept"),
    (re.compile(r"capped at\s+(\d+)\s+rows: a file of\s+(\d+)\s+is refused", re.IGNORECASE),
     "Rows a batch file may hold", "Rows in the file the cap refused",
     "the row cap, and the file one row over it that was refused"),
)


def _shown(number):
    """A number the way a person reads it: 1511, not 1511.0."""
    return int(number) if float(number).is_integer() else number


def _number(text):
    """A stated number as a float, so a percentage and a count are compared the same way."""
    try:
        return float(str(text).replace(",", ""))
    except (TypeError, ValueError):
        return None


def figures() -> dict:
    """Every committed figure by name, or an empty dict when the file cannot be read."""
    try:
        with open(FIGURES, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        print("page claims: cannot decide - %s could not be read (%s), so nothing was compared"
              % (os.path.relpath(FIGURES, ROOT), exc), file=sys.stderr)
        return {}
    out = {}
    for entry in data.get("figures") or []:
        number = _number(entry.get("value"))
        if number is not None:
            out[entry.get("name")] = number
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "index.html"))
    args = parser.parse_args(argv)

    with open(args.page, encoding="utf-8") as fh:
        page = fh.read()
    # A rendered region carries the generator's newlines, so the sentence is matched with its whitespace
    # collapsed first: a pattern that works on typed prose sees no claim in a rendered page.
    # Tags go first: a number the page styles with a <span> sits between two tags, so a pattern written
    # against the sentence as a person reads it would find nothing in the markup.
    collapsed = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    measured = figures()
    if not measured:
        return 3

    problems, stated = [], []
    for pattern, numerator_name, denominator_name, wording in CLAIMS:
        if numerator_name not in measured or denominator_name not in measured:
            print("page claims: cannot decide - no figure named %r or %r in %s, so the claim about %s has "
                  "nothing to compare with" % (numerator_name, denominator_name,
                                               os.path.relpath(FIGURES, ROOT), wording), file=sys.stderr)
            return 3
        found = pattern.search(collapsed)
        if not found:
            problems.append("the page carries no claim about %s, so the number behind it is not stated"
                            % wording)
            continue
        said, said_total = _number(found.group(1)), _number(found.group(2))
        want, want_total = measured[numerator_name], measured[denominator_name]
        stated.append((said, said_total, wording))
        if said is None or said_total is None or abs(said - want) > 0.05 or abs(said_total - want_total) > 0.05:
            problems.append("the page says %s of %s for %s, and the committed measurement is %s of %s - a "
                            "stale number is usually a real number from an older run"
                            % (said, said_total, wording, want, want_total))

    if problems:
        for problem in problems:
            print("PAGE CLAIM: %s" % problem, file=sys.stderr)
        print("PAGE CLAIM: %d problem(s) across %d claim(s) on the page"
              % (len(problems), len(CLAIMS)), file=sys.stderr)
        return 1
    print("page claims: %s - each is %s's figure"
          % ("; ".join("%s of %s for %s" % (_shown(row[0]), _shown(row[1]), row[2]) for row in stated),
             os.path.relpath(FIGURES, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
