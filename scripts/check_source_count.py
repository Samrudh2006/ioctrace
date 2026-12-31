#!/usr/bin/env python3
"""The tool's inventory, read from the artefact that owns it instead of from prose.

The README says "seven keyless collectors" in one place and "twelve keyless sources" in another, and
both were right: seven modules, twelve feeds and endpoints inside them. Two numbers wearing the same
word is how one of them becomes wrong later, so this keeps both true.

It went red three times on 31 December, every time for a sentence that was true:

  - "Twelve keyless collectors" - a real drift, and the fault this guard was written for;
  - "it asks five to seven sources instead of one" - a range, read as a total;
  - "The verdicts in this capture cite 4 sources: Phishing Army blocklist (50), RDAP (61), ..." - the
    length of a list, read as the size of the inventory.

Each fix narrowed the prose pattern and the next true sentence found the gap, because a guard that
greps prose for a figure cannot tell one true statement from another. So the count now lives where a
figure belongs: `results/figures.json`, written by `scripts/render_figures.py` from the source modules,
with a "Collectors" and a "Sources" entry whose `computed` value is the number read from the code.

Two checks, in this order:

  1. the code against the artefact - a number with one owner, which no sentence can confuse;
  2. the documents against that same number, but only for sentences that state the inventory total.
     One exclusion is built into the pattern and stated here: a number immediately followed by a
     colon is the length of a list ("cite 4 sources: a, b, c, d"), not the size of the inventory. A
     range bound is excluded too ("five to seven sources", "5-7 sources"): that is how many one run
     asks, not how many the tool has.

It refuses when it finds nothing: no inventory figure in the artefact is exit 3 naming the command that
writes it, and no total claim in any document is exit 3 as well. A guard that examined nothing has not
verified anything.

    python3 scripts/check_source_count.py           # check

Exit: 0 the code, the artefact and every document copy agree; 1 one of them is wrong; 3 this cannot
decide, and says which input is missing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
# The one place the inventory is counted. A second copy of these two regular expressions in this file
# would be a second answer to "how many sources are there", which is the fault this guard exists for.
from render_figures import source_counts  # noqa: E402

ARTEFACT = os.path.join("results", "figures.json")
# label in this guard -> the figure name in the artefact
FIGURE_NAMES = {"collectors": "Collectors", "sources": "Sources"}
DOCUMENTS = ("README.md", "index.html", "console.html", "FACTS.md")
CAPTURED = re.compile(r"^```[^\n]*captured[^\n]*\n.*?^```", re.S | re.M)

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20}
NUMERAL = r"(\d+|%s)" % "|".join(WORDS)

# A sentence that states the inventory total: a number in front of the noun, not a range bound (the
# lookbehinds skip a number that follows "to " or a hyphen), and not the length of a list (the
# lookahead skips a number whose noun is followed by a colon). The adjectives the documents put
# between the number and the noun are part of the copy: the comparison table says "twelve public
# sources" and a pattern that allowed only "keyless" read past it.
TOTAL = re.compile(r"(?<!to )(?<!-)\b%s\s+(?:keyless\s+|public\s+)?(sources|collectors)\b(?!\s*:)"
                   % NUMERAL, re.IGNORECASE)


def _without_captured_blocks(text: str) -> str:
    """Drop fenced blocks that say they are captured output.

    A sample of what the tool prints is a record of one run, not a claim about what the code
    contains: this run asked 7 of the 12 sources, and reading that "7 ... sources" as the inventory
    failed the guard on its own README. A block marked `captured` is checked by
    tests/test_readme_sample_is_real.py instead - it has to be the head of a real transcript and to
    name the current build.
    """
    return CAPTURED.sub("", text)


def as_number(token: str) -> int:
    return int(token) if token.isdigit() else WORDS[token.lower()]


def recorded(root: str) -> tuple:
    """(values, missing, note) - the inventory as the artefact records it.

    values maps "collectors"/"sources" to the recorded number; missing names the figures the artefact
    does not carry, which is a cannot-decide rather than a pass, because this guard's subject is the
    artefact and an absent subject is not a true one.
    """
    path = os.path.join(root, ARTEFACT)
    if not os.path.exists(path):
        return {}, sorted(FIGURE_NAMES.values()), "%s does not exist" % ARTEFACT
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    by_name = {entry.get("name"): entry for entry in data.get("figures", [])}
    values, missing = {}, []
    for label, name in sorted(FIGURE_NAMES.items()):
        entry = by_name.get(name)
        if entry is None:
            missing.append(name)
            continue
        try:
            values[label] = int(entry["computed"])
        except (KeyError, TypeError, ValueError):
            missing.append(name)
    return values, missing, ""


def total_claims(root: str) -> list:
    """(document, line, said, label, text) for every sentence that states the inventory total."""
    found = []
    for name in DOCUMENTS:
        path = os.path.join(root, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        if name == "README.md":
            text = _without_captured_blocks(text)
        for match in TOTAL.finditer(text):
            found.append((name, text.count("\n", 0, match.start()) + 1, as_number(match.group(1)),
                          match.group(2).lower(), match.group(0)))
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.parse_args()
    values, missing, note = recorded(ROOT)
    if missing:
        sys.stderr.write("source count: cannot decide - %s carries no %s figure%s. The inventory is a "
                         "figure, and this guard's subject is the artefact that owns it; write it with "
                         "`python3 scripts/render_figures.py --write`.\n"
                         % (ARTEFACT, " or ".join('"%s"' % name for name in missing),
                            " (%s)" % note if note else ""))
        return 3
    fresh = dict(zip(("collectors", "sources"), source_counts()))
    artefact_problems, prose_problems = [], []
    for label in ("collectors", "sources"):
        if values[label] != fresh[label]:
            artefact_problems.append("%s records %d %s and the code counts %d"
                                     % (ARTEFACT, values[label], label, fresh[label]))
    claims = total_claims(ROOT)
    for name, line, said, label, text in claims:
        if said != fresh[label]:
            prose_problems.append("%s line %d says %r and the code has %d %s"
                                  % (name, line, text, fresh[label], label))
    if artefact_problems:
        for problem in artefact_problems:
            sys.stderr.write(problem + "\n")
        sys.stderr.write("run `python3 scripts/render_figures.py --write`: the artefact is written from "
                         "the source modules, so a number that differs from the code is a stale artefact\n")
    if prose_problems:
        for problem in prose_problems:
            sys.stderr.write(problem + "\n")
        # There is no --write here, and there was one until 30 Dec: the flag was accepted, the failure
        # told the operator to run it, and running it changed nothing and failed again. The copies live
        # in prose in four documents and the fix is to edit the sentence, so the message says that
        # instead of naming a remedy that does not exist.
        sys.stderr.write("edit the sentence named above in the document that carries it; this guard reads "
                         "prose it does not own and has no --write\n")
    if artefact_problems or prose_problems:
        return 1
    if not claims:
        sys.stderr.write("source count: cannot decide - the code counts %d collectors and %d sources and "
                         "%s records the same, but no document states the inventory total, so the prose "
                         "half of this guard examined nothing. It reads %s; a total claim there is a "
                         "number in front of \"sources\" or \"collectors\".\n"
                         % (fresh["collectors"], fresh["sources"], ARTEFACT, ", ".join(DOCUMENTS)))
        return 3
    documents = len({claim[0] for claim in claims})
    print("source count: %s records %d collectors and %d sources, the code counts the same, and %d "
          "sentence(s) across %d document(s) state the total and agree"
          % (ARTEFACT, values["collectors"], values["sources"], len(claims), documents))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
