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

# Files whose bounds must be accounted for. The tests and bench scripts are left out:
# they are checks, not the tool a visitor or an analyst runs.
SOURCES = [
    "app.js", "batch.js", "collect.js", "extract.js", "mech.js", "score.js",
    "ioctrace/cli.py", "ioctrace/evidence.py", "ioctrace/indicator.py", "ioctrace/render.py",
    "ioctrace/sources/asn.py", "ioctrace/sources/base.py", "ioctrace/sources/blocklists.py",
    "ioctrace/sources/ct.py", "ioctrace/sources/dns.py", "ioctrace/sources/geo.py",
    "ioctrace/sources/rdap.py", "ioctrace/sources/webtls.py",
]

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
    for rel in SOURCES:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                if any(p.search(line) for p in PATTERNS):
                    found.append((rel, number, line.rstrip("\n")))
    return found


def claimed_by(entry: dict, rel: str, line: str) -> bool:
    return any(c["file"] == rel and re.search(c["match"], line) for c in entry.get("claims", []))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="print every hit with its entry")
    args = parser.parse_args()

    registry = load()
    entries = registry["bounds"]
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
    print(f"bounds: {len(found)} bound-shaped lines in {len(SOURCES)} files, "
          f"{len(entries)} entries in bounds.json, every one claimed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
