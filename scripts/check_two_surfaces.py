#!/usr/bin/env python3
"""Hold docs/TWO-SURFACES.md to its own claims.

The table exists because the expensive defects here were the ones where the command line and the page
answered the same question differently: 378 of 440 saved cases carried a verdict sentence the page worded
another way, and five tokens were read as two different kinds. A table of questions and where each surface
answers them is worth having only while its cells point at real code, and a table in a repository is
exactly the kind of record that rots quietly.

So this refuses a row that names a file that is not there, a symbol that file does not contain, or a guard
that does not exist. It does not judge whether the two answers agree - that is what each guard in the last
column is for - and it does not require every row to have one: a question nothing compares is honest as
long as it is named, and the pass line says how many there are.

    python3 scripts/check_two_surfaces.py
    python3 scripts/check_two_surfaces.py --root /tmp/a-copy

Exit: 0 every cell points at something real, 1 a cell does not, 3 the table is missing or empty - a
question this cannot answer, not a pass.
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join("docs", "TWO-SURFACES.md")
NO_GUARD = "none yet"


def rows(text: str) -> list[list[str]]:
    """The table's body rows, as cells. The header and the rule under it are not rows."""
    found = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 4:
            continue
        if cells[0].lower() == "question" or set(cells[0]) <= set("-: "):
            continue
        found.append(cells[:4])
    return found


def location(cell: str) -> tuple[str, str]:
    path, _, symbol = cell.partition(":")
    return path.strip(), symbol.strip()


def check(root: str) -> int:
    path = os.path.join(root, TABLE)
    if not os.path.exists(path):
        print("TWO SURFACES: cannot decide - %s is not here, so nothing was read and this is not a pass"
              % TABLE, file=sys.stderr)
        return 3
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    body = rows(text)
    if not body:
        print("TWO SURFACES: cannot decide - %s holds no question rows, so this guard has nothing to "
              "check and its silence would mean nothing" % TABLE, file=sys.stderr)
        return 3

    problems = []
    unguarded = []
    for cells in body:
        question = cells[0]
        for side, cell in (("Python", cells[1]), ("JavaScript", cells[2])):
            where, symbol = location(cell)
            if not where or not symbol:
                problems.append("%r names %s as %r, which is not path:symbol" % (question, side, cell))
                continue
            full = os.path.join(root, where)
            if not os.path.exists(full):
                problems.append("%r says the %s surface answers it in %s, and that file is not here"
                                % (question, side, where))
                continue
            with open(full, encoding="utf-8", errors="replace") as fh:
                body_text = fh.read()
            if symbol not in body_text:
                problems.append("%r says the %s surface answers it at %s:%s, and %s does not contain %r"
                                % (question, side, where, symbol, where, symbol))
        guard_cell = cells[3]
        if guard_cell == NO_GUARD:
            unguarded.append(question)
            continue
        for name in [part.strip() for part in guard_cell.split(",") if part.strip()]:
            # A guard may be named with a qualifier - "scripts/check_statement_parity.py (through the
            # sentence)" - because how a question is compared matters as much as that it is. The path is
            # what has to exist; the qualifier is for the reader.
            name = name.split(" (")[0].strip()
            if not os.path.exists(os.path.join(root, name)):
                problems.append("%r says %s compares the two, and that guard is not here"
                                % (question, name))

    for problem in problems:
        print("TWO SURFACES: " + problem, file=sys.stderr)
    if problems:
        print("TWO SURFACES: %d problem(s) across %d question(s); the table points at something that is "
              "not there, so it cannot be telling a reader where an answer comes from"
              % (len(problems), len(body)), file=sys.stderr)
        return 1
    print("two surfaces: %d question(s), every named file, symbol and guard is there, and %d question(s) "
          "have no guard comparing them yet (%s)"
          % (len(body), len(unguarded), ", ".join(unguarded) if unguarded else "none"))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=ROOT, help="the tree to check (default: this repository)")
    args = parser.parse_args(argv)
    return check(os.path.abspath(args.root))


if __name__ == "__main__":
    raise SystemExit(main())
