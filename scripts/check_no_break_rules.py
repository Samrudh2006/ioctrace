#!/usr/bin/env python3
"""The stylesheet says which cells may not break inside a value, and this reads the rules.

The batch table's cells hold a hash, a score, a line number and a fetch time, and none of them may
split: `table.batch td, table.batch th { white-space: nowrap; }` is what guarantees it, with
`td.muted` released because a batch row's explanation is prose. The evidence table's fetch time is
`nowrap` and its URL is one line with an ellipsis for the same reason.

An attempt to prove that from the rendered page failed: four mutations - a 320px fixed batch table,
a 26px font, a 420px fixed table, and the nowrap rule deleted with 420px forced - never made a value
split, so a rendering assertion could not be shown to fail. This checks the rule instead, because
the output cannot be wrong while the rule holds, and says plainly that it reads the stylesheet and
not the page.

    python3 scripts/check_no_break_rules.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = os.path.join(ROOT, "style.css")

# selector -> the declaration that must be there, and why
REQUIRED = [
    ("table.batch td, table.batch th",
     "white-space: nowrap",
     "the batch table's cells hold a hash, a score and a line number, and none of them may split"),
    ("table.batch td.muted",
     "white-space: normal",
     "a batch row's explanation is prose and must be allowed to wrap"),
    (".panel table.evidence td[data-l='fetched (utc)']",
     "white-space: nowrap",
     "a UTC timestamp split in half reads as a complete and different date"),
]


def blocks(text: str):
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", text):
        yield match.group(1).strip(), match.group(2)


def main() -> int:
    if not os.path.exists(CSS):
        print("NO-BREAK: style.css is missing, so no rule was read", file=sys.stderr)
        return 1
    with open(CSS, encoding="utf-8") as fh:
        text = fh.read()
    # strip comments first: a rule preceded by a comment parsed as a selector that contains the
    # comment, so the lookup missed the rule it was looking for
    rules = list(blocks(re.sub(r"/\*.*?\*/", "", text, flags=re.S)))
    problems = []
    checked = 0
    for selector, declaration, why in REQUIRED:
        checked += 1
        found = [body for sel, body in rules if sel == selector]
        if not found:
            problems.append("no rule for %r, so nothing stops a value in it from splitting (%s)"
                            % (selector, why))
            continue
        if not any(declaration.replace(" ", "") in body.replace(" ", "").replace("\n", "")
                   for body in found):
            problems.append("the rule for %r does not say %r, so a value there can split (%s)"
                            % (selector, declaration, why))
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("NO-BREAK: %d problem(s) across %d rule(s)" % (len(problems), checked), file=sys.stderr)
        return 1
    print("no-break rules: %d rule(s) read from style.css - the batch table's cells and its muted "
          "explanation, and the evidence table's fetch time - and each carries the declaration that "
          "keeps a value from splitting (this reads the stylesheet, not the page)" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
