#!/usr/bin/env python3
"""Render BOUNDS.md from bounds.json, and check that the file on disk matches.

The list is data (`bounds.json`) so a guard can read it; the document is generated
from that data so the two cannot disagree.

    python3 scripts/render_bounds.py --check    # fail when BOUNDS.md is out of date
    python3 scripts/render_bounds.py --write    # regenerate it
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "bounds.json")
TARGET = os.path.join(ROOT, "BOUNDS.md")
README = os.path.join(ROOT, "README.md")
# The README states the same split in prose, and a sentence written by hand next to a
# generated one is the copy that goes stale: flipping one bound's status regenerates
# BOUNDS.md and leaves the README claiming a number that is no longer true. Nothing read
# that sentence until now.
README_CLAIM = re.compile(
    r"\*\*(\d+) bounds, (\d+) named when hit, (\d+) display only, (\d+) that cut nothing\*\*")

STATUS = {
    "named": "named when hit",
    "display": "display only",
    "no-cut": "nothing cut",
}

HEADER = """# Bounds

Every limit in this tool either says when it is reached, or is proved not to cut
anything. This page is that list, generated from `bounds.json`; `scripts/check_bounds.py`
fails the build when a bound-shaped line in the code has no entry here, so a limit
cannot ship without someone writing down what happens when it is hit.

The reason it exists: a bound nobody wrote down is how input goes missing. On
2026-12-27 the console cut every uploaded file to 20,000 characters before the
extractor saw it and said nothing, so a 305 KB proxy log was read as its first
20 KB and the page reported no indicators found.

"""


def summary_numbers(bounds: list) -> tuple:
    counts = {}
    for entry in bounds:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    return (len(bounds), counts.get("named", 0), counts.get("display", 0), counts.get("no-cut", 0))


def readme_problem(bounds: list) -> str:
    """The README's copy of the split, when it disagrees with bounds.json."""
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    found = README_CLAIM.search(text)
    if not found:
        return ("README.md no longer states the bound split "
                "(\"**N bounds, N named when hit, N display only, N that cut nothing**\"); "
                "the sentence is either gone or reworded, so nothing checks it")
    stated = tuple(int(n) for n in found.groups())
    expected = summary_numbers(bounds)
    if stated != expected:
        return (f"README.md says {stated[0]} bounds, {stated[1]} named when hit, {stated[2]} display "
                f"only, {stated[3]} that cut nothing; bounds.json says {expected[0]}, {expected[1]}, "
                f"{expected[2]}, {expected[3]}")
    return ""


def render() -> str:
    with open(REGISTRY, encoding="utf-8") as fh:
        bounds = json.load(fh)["bounds"]
    counts = {}
    for entry in bounds:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    summary = ", ".join(f"{counts.get(k, 0)} {STATUS[k]}" for k in ("named", "display", "no-cut"))
    lines = [HEADER.rstrip("\n"), "", f"**{len(bounds)} bounds: {summary}.**", ""]
    for surface, title in (("page", "The page"), ("cli", "The command line")):
        rows = [b for b in bounds if b["surface"] == surface]
        if not rows:
            continue
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Bound | Value | Where | What happens when it is reached |")
        lines.append("| --- | --- | --- | --- |")
        for entry in rows:
            cell = entry["when_hit"].replace("|", "\\|")
            lines.append(f"| {entry['what']} | {entry['value']} | {entry['where']} | {cell} |")
        lines.append("")
    lines.append("## What this page does not claim")
    lines.append("")
    lines.append("It does not claim every bound is generous, or that a named bound makes the "
                 "answer complete. It claims that none of them is quiet: when one is reached, "
                 "the page or the case file says which one and what was left undone.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--write", action="store_true")
    args = parser.parse_args()

    text = render()
    if args.write:
        with open(TARGET, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {os.path.relpath(TARGET, ROOT)}")
        return 0

    try:
        with open(TARGET, encoding="utf-8") as fh:
            current = fh.read()
    except OSError:
        print("BOUNDS.md is missing; run scripts/render_bounds.py --write")
        return 1
    if current != text:
        print("BOUNDS.md does not match bounds.json; run scripts/render_bounds.py --write")
        return 1
    with open(REGISTRY, encoding="utf-8") as fh:
        bounds = json.load(fh)["bounds"]
    problem = readme_problem(bounds)
    if problem:
        print(problem)
        return 1
    print(f"BOUNDS.md matches bounds.json ({len(bounds)} bounds), and so does the README's split")
    return 0


if __name__ == "__main__":
    sys.exit(main())
