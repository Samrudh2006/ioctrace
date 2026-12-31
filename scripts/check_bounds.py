#!/usr/bin/env python3
"""Every bound in the code is either named when it is hit, or proved not to cut.

The list lives in `bounds.json` and is rendered into `BOUNDS.md`. This script is the
other half: it finds every bound-shaped construct in the source - a slice, a limit,
a max, a timeout, a budget constant - and requires each one to be claimed by an
entry in that list. A bound added tomorrow cannot ship without someone writing down
what happens when it is reached.

    python3 scripts/check_bounds.py           # fail on an unclaimed bound
    python3 scripts/check_bounds.py --list    # print every hit and the entry claiming it
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "bounds.json")

# The files whose bounds must be accounted for are read from the tree, not listed here. A typed list
# is a list that misses the module someone adds next week: `value_text.js` shipped in 1.1.222 and
# nothing scanned it for bounds, because nobody remembered to add it to this list. The tool a visitor
# or an analyst runs is the browser scripts at the root plus the package; the tests and bench scripts
# are checks, not the tool, and are not scanned.
SKIP_FOLDERS = {"__pycache__", ".git", "tests", "bench", "node_modules"}


def sources(root: str = ROOT) -> list[str]:
    """Every module the tool ships: the root browser scripts and every module in the package."""
    found = [name for name in os.listdir(root)
             if name.endswith(".js") and os.path.isfile(os.path.join(root, name))]
    package = os.path.join(root, "ioctrace")
    for folder, dirs, files in os.walk(package):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_FOLDERS)
        for name in files:
            if name.endswith(".py"):
                found.append(os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/"))
    return sorted(found)


# Bound-shaped: a construct that can drop, cut or stop something.
PATTERNS = [
    re.compile(r"\.slice\(\s*[^)\n]*\d"),
    re.compile(r"\[:\s*\d+\]|\[\s*\d+\s*:\s*\d*\s*\]|\[\s*-\s*\d+\s*:\s*\]"),
    re.compile(r"\b(limit|max_bytes|max_chars|max_lines|maxScanLines|maxChars|max_length|maxsize)\b\s*[:=]"),
    re.compile(r"\b[A-Z][A-Z0-9_]{2,}_(LIMIT|BUDGET|TIMEOUT|PAUSE|MS|LINES|CHARS|CAP|BYTES|TTL|DEADLINE)\b"),
    re.compile(r"\b(timeout|budget|deadline)\s*[:=]"),
    re.compile(r"\b(DEFAULT|MAX|MIN)_[A-Z_]+\s*="),
]


def load() -> dict:
    with open(REGISTRY, encoding="utf-8") as fh:
        return json.load(fh)


def hits() -> list:
    found = []
    for rel in sources():
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            # A source that is listed and not there means the scan is reading a tree it does not
            # understand. Saying so beats skipping it: a skipped file is a file whose bounds are
            # silently not accounted for.
            raise SystemExit("bounds: %s is a source and is not in the tree, so nothing was scanned "
                             "in it - this is not a pass" % rel)
        with open(path, encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                if any(p.search(line) for p in PATTERNS):
                    found.append((rel, number, line.rstrip("\n")))
    return found


def claimed_by(entry: dict, rel: str, line: str) -> bool:
    return any(c["file"] == rel and re.search(c["match"], line) for c in entry.get("claims", []))


def malformed(entries) -> list:
    """What is wrong with the registry's shape, named by position, so a bad file is judged not crashed on.

    On 30 December a probe removed the `id` from one entry and this guard died with `KeyError: 'id'` -
    a traceback instead of a verdict. A crash in a gate reads as a red for the wrong reason, and it
    tells the reader nothing about which entry to fix.
    """
    problems = []
    if not isinstance(entries, list):
        return ["bounds.json holds %s where the list of bounds belongs" % type(entries).__name__]
    for position, entry in enumerate(entries):
        if not isinstance(entry, dict):
            problems.append("bounds.json entry %d is %s, not an object"
                            % (position, type(entry).__name__))
            continue
        if not str(entry.get("id") or "").strip():
            problems.append("bounds.json entry %d has no id, so a claim in it cannot be named when it "
                            "goes stale" % position)
        claims = entry.get("claims")
        if claims is not None and not isinstance(claims, list):
            problems.append("bounds.json entry %r has %s where its claims belong"
                            % (entry.get("id") or position, type(claims).__name__))
            continue
        for claim_position, claim in enumerate(claims or []):
            if not isinstance(claim, dict) or not claim.get("file") or not claim.get("match"):
                problems.append("bounds.json entry %r claim %d needs both file and match"
                                % (entry.get("id") or position, claim_position))
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="print every hit with its entry")
    args = parser.parse_args()

    registry = load()
    entries = registry.get("bounds")
    problems = malformed(entries)
    if problems:
        for problem in problems:
            print("BOUNDS: " + problem, file=sys.stderr)
        print("BOUNDS: %d malformed entr%s in bounds.json, so nothing was decided - this is not a pass"
              % (len(problems), "y" if len(problems) == 1 else "ies"), file=sys.stderr)
        return 3
    found = hits()
    unclaimed = []
    for rel, number, line in found:
        owners = [e["id"] for e in entries if claimed_by(e, rel, line)]
        if not owners:
            unclaimed.append((rel, number, line))
        elif args.list:
            print(f"{rel}:{number}  [{', '.join(owners)}]  {line.strip()[:110]}")

    # A claim that no longer matches anything is drift: the code moved and the entry
    # stayed, so the table would describe a bound that is not there any more.
    stale = []
    for entry in entries:
        for claim in entry.get("claims", []):
            path = os.path.join(ROOT, claim["file"])
            pattern = re.compile(claim["match"])
            alive = False
            if os.path.exists(path):
                with open(path, encoding="utf-8") as fh:
                    alive = any(pattern.search(line) for line in fh)
            if not alive:
                stale.append(f"{entry['id']}: {claim['file']} no longer matches {claim['match']!r}")

    if unclaimed:
        print(f"{len(unclaimed)} bound(s) in the code are not in bounds.json:")
        for rel, number, line in unclaimed:
            print(f"  {rel}:{number}  {line.strip()[:120]}")
        print("Add an entry to bounds.json saying what happens when the bound is hit,")
        print("or remove the bound. A bound nobody wrote down is how input goes missing.")
    if stale:
        print(f"{len(stale)} claim(s) point at code that is gone:")
        for item in stale:
            print("  " + item)
    if unclaimed or stale:
        return 1
    print(f"bounds: {len(found)} bound-shaped lines in {len(sources())} files, "
          f"{len(entries)} entries in bounds.json, every one claimed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
