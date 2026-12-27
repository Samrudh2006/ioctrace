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
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "bounds.json")
TARGET = os.path.join(ROOT, "BOUNDS.md")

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
        count = len(json.load(fh)["bounds"])
    print(f"BOUNDS.md matches bounds.json ({count} bounds)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
