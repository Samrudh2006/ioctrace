#!/usr/bin/env python3
"""Render docs/TWO-SURFACES.md from the guards that compare the two surfaces.

Every question this project answers twice - once on the command line and once on the page - is compared by
a guard, and until now the table of those questions was written by hand beside the guards. It was wrong
within the hour: five rows said `none yet` when check_statement_parity.py had been comparing two of them
directly all along. A record written beside the thing it describes drifts from it, and this repository has
spent a day removing records like that.

So the rows come from the guards themselves. Each parity guard declares the questions it compares and the
two places it reads, as ANSWERS, and this renders the table from those declarations. The only hand-written
rows left are the questions nothing compares yet - they are in REMAINDER below, they are named as such in
the document, and the day one of them gets a guard it moves into that guard's ANSWERS and out of here.

    python3 scripts/render_two_surfaces.py --write    # write the document
    python3 scripts/render_two_surfaces.py --check    # fail if the document is not what this would write

Exit: 0 the document is what the guards say, 1 it is not, 3 a guard could not be imported so nothing was
compared - a question this cannot answer, not a pass.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join("docs", "TWO-SURFACES.md")

# The guards that compare two surfaces. Naming them here is deliberate: a guard added without being named
# is a question the table cannot show, and the pass line counts what it read so a shrinking list is
# visible in the output rather than only in a diff.
GUARDS = (
    "check_statement_parity.py",
    "check_same_phrases.py",
    "check_token_parity.py",
    "check_value_rendering.py",
    "check_cli_page_parity.py",
)

# The only hand-written part: questions both surfaces answer and nothing compares yet. A row here is a
# claim that a reader can check by opening the two files, and the guard over this document verifies that
# the places it names exist. The day one of them gets a guard, its row moves into that guard's ANSWERS.
REMAINDER = (
    ("the age of a source, in words", "ioctrace/score.py:_age_text", "score.js:ageText"),
    ("the phrase for a condition that lowered the score", "ioctrace/score.py:_condition_phrase",
     "score.js:conditionPhrase"),
    ("whether a source is listed on a blocklist", "ioctrace/score.py:_listed", "score.js:listed"),
)

HEADER = """# Two surfaces, one answer

Every question this project answers is answered more than once: the command line and the report answer it
in Python, the landing page and the console answer it in JavaScript. The defects that have cost this
repository the most are the ones where the two answers drifted - 378 of 440 saved cases carried a verdict
sentence the page worded differently, and five tokens were read as two different kinds.

This file is rendered from the guards that compare those answers. Each guard declares the questions it
compares and the two places it reads, in `ANSWERS`, and `scripts/render_two_surfaces.py` writes the table
below from those declarations. Do not edit the table by hand: run the renderer. A table maintained beside
the thing it describes drifts from it, which this document did within an hour of being written by hand.

Two rules about what a row's last column means.

**A comparison that passes through a rendered artefact tests the renderer as well as the field.** When it
fails you cannot tell which surface moved. Comparing the field directly isolates the disagreement;
comparing through the sentence catches it only when the sentence happens to carry the difference, and
attributes it to neither. `through the sentence` in the last column is therefore the weaker claim, and
those rows want a guard of their own.

**A branch no committed case reaches is invisible to both.** The same shape as a fault whose premise has
rotted: the comparison passes because nothing asked it about the branch. So the case that matters for a
sentence-only row is the one for a branch nothing currently exercises - if every branch is reached, the
guard has nothing to add and the sentence comparison was enough.

"""


def load(name: str):
    path = os.path.join(ROOT, "scripts", name)
    spec = importlib.util.spec_from_file_location("two_surfaces_" + name.replace(".py", ""), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows() -> tuple[list, int]:
    """Every row the guards declare, then the hand-written remainder. Returns (rows, guards read)."""
    found = []
    read = 0
    for name in GUARDS:
        module = load(name)
        declared = getattr(module, "ANSWERS", None)
        if declared is None:
            raise SystemExit("two surfaces: %s declares no ANSWERS, so the table cannot show what it "
                             "compares - a guard without a declaration is invisible here" % name)
        read += 1
        for question, python_place, page_place, how in declared:
            where = "scripts/" + name
            if how != "compared on its own":
                where = "%s (%s)" % (where, how)
            found.append((question, python_place, page_place, where))
    for question, python_place, page_place in REMAINDER:
        found.append((question, python_place, page_place, "none yet"))
    return found, read


def render() -> str:
    found, read = rows()
    lines = [HEADER]
    lines.append("| Question | Python | JavaScript | Compared by |")
    lines.append("|---|---|---|---|")
    for question, python_place, page_place, how in found:
        lines.append("| %s | %s | %s | %s |" % (question, python_place, page_place, how))
    unguarded = [row[0] for row in found if row[3] == "none yet"]
    lines.append("")
    lines.append("Rendered from %d guard(s) and %d hand-written row(s); %d question(s) have no guard yet%s."
                 % (read, len(REMAINDER), len(unguarded),
                    (": " + ", ".join(unguarded)) if unguarded else ""))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    wanted = render()
    path = os.path.join(ROOT, TABLE)
    current = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            current = fh.read()
    if args.check or not args.write:
        if current != wanted:
            print("TWO SURFACES: %s is not what the guards say it is; run "
                  "scripts/render_two_surfaces.py --write" % TABLE, file=sys.stderr)
            return 1
        print("two surfaces: %s is the table %d guard(s) declare" % (TABLE, len(GUARDS)))
        return 0
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(wanted)
    print("written: %s (%d row(s))" % (TABLE, len([line for line in wanted.splitlines() if line.startswith("| ")]) - 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
