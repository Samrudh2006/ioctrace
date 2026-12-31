#!/usr/bin/env python3
"""The page's durability sentence is the number in results/durability.json, not a number of its own.

The landing page's comparison table now says what the audit trail is worth: "Re-derived on 2026-12-31: 84
comparisons over 10 committed cases were fetched again - 80 unchanged, 2 rotated since ..., 1 gone, 1 not
comparable". That sentence is the claim the whole page's argument rests on, so its numbers come from the
artefact `bench/durability.py` writes, and this guard holds the two together.

It is the same rule as `check_page_fields.py`, and for the same reason: a number in a sentence is a claim,
and a stale number is usually a real number from an older run. The comparison here is against the
artefact as committed, so a sentence that was right last week and wrong today is a red build rather than a
sentence nobody re-read.

    python3 scripts/check_page_durability.py

Exit: 0 the page's numbers are the artefact's; 1 one of them is not; 3 the artefact or the sentence is
missing, so nothing was checked.
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTEFACT = os.path.join(ROOT, "results", "durability.json")
PAGE = os.path.join(ROOT, "index.html")

# The sentence, with its five numbers in the order the generator writes them. Anchored on the words
# around them so a different sentence on the page cannot be mistaken for this one.
SENTENCE = re.compile(
    r"Re-derived on (\d{4}-\d{2}-\d{2}): (\d+) comparisons over (\d+) committed cases were fetched "
    # The parenthetical after "rotated since" carries commas of its own ("a source behaving normally,
    # not a failure"), so a [^,]* there stops inside it and the whole sentence matches nothing.
    r"again - (\d+) unchanged, (\d+) rotated since.{0,200}?, (\d+) gone, (\d+) did not answer, "
    r"(\d+) the bench has no comparator for")


def main() -> int:
    if not os.path.exists(ARTEFACT):
        print("page durability: cannot decide - results/durability.json is not in this tree, so there is "
              "no measured number for the sentence to be checked against; run "
              "`python3 bench/durability.py --write`", file=sys.stderr)
        return 3
    if not os.path.exists(PAGE):
        print("page durability: cannot decide - index.html is not in this tree", file=sys.stderr)
        return 3
    with open(ARTEFACT, encoding="utf-8") as handle:
        data = json.load(handle)
    counts = data["counts"]
    same = sum(value for key, value in counts.items() if key.endswith("/same"))
    rotated = sum(value for key, value in counts.items() if key.endswith("/rotated"))
    gone = sum(value for key, value in counts.items() if key.endswith("/gone"))
    silent = sum(value for key, value in counts.items() if key.endswith("/no_answer"))
    undecided = sum(value for key, value in counts.items() if key.endswith(("/not_comparable", "/other")))
    wanted = (data["measured_at"][:10], data["comparisons"], len(data["cases"]), same, rotated, gone,
              silent, undecided)
    with open(PAGE, encoding="utf-8") as handle:
        text = handle.read()
    # The sentence sits inside a generated region, so the file carries the markers and the generator's
    # newlines around it: a pattern over the raw file sees "again - \n80 unchanged" and matches nothing,
    # which looks exactly like a page with no claim on it. Collapse the whitespace first - the browser
    # does, and this guard reads what a reader meets.
    found = SENTENCE.search(re.sub(r"\s+", " ", text))
    if not found:
        print("page durability: cannot decide - the page states no durability sentence, so there is "
              "nothing to compare with results/durability.json and this is not a pass. Run "
              "`python3 scripts/render_page.py --write`", file=sys.stderr)
        return 3
    stated = (found.group(1),) + tuple(int(found.group(n)) for n in range(2, 9))
    if stated != wanted:
        print("PAGE DURABILITY: the page says %s and results/durability.json holds %s - the sentence is "
              "stale or was edited by hand" % (stated, wanted), file=sys.stderr)
        print("run `python3 scripts/render_page.py --write` to fill it from the artefact, or "
              "`python3 bench/durability.py --write` to measure again", file=sys.stderr)
        return 1
    print("page durability: the sentence's %d number(s) are results/durability.json's, measured %s over "
          "%d case(s)" % (len(wanted), wanted[0], wanted[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
