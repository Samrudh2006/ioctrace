#!/usr/bin/env python3
"""Which line of its owner file each published figure is computed from.

`results/figures.json` publishes 29 numbers with the file and the key path each came from, but not the
line. `docs/figures-staleness.md` asks for the line, because "the owner file changed" is not the same
question as "the line that computes this number changed" - the first fires on every commit that touches
the file, and a tripwire that fires on ordinary work is satisfied without looking.

The mapping is DERIVED, never typed: for an owner that is JSON, the key path the figure already
publishes is walked through the file's own text, and the line is wherever that leaf value sits. A figure
whose owner is a directory is not mapped here and is printed by name with the reason, so the guard that
uses this cannot silently claim to cover it.

    python3 scripts/figure_lines.py            # the table, and what is not covered
    python3 scripts/figure_lines.py --check    # exit 1 if a JSON-owned figure has no line

Nothing here is a verdict about staleness. It answers one question - where does this number come from -
and says so.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGURES = os.path.join(ROOT, "results", "figures.json")


def positions(path: str, text: str | None = None) -> dict:
    """Every leaf value in a JSON file, mapped to the path that reaches it and the line it starts on.

    A stack machine over the text rather than the standard decoder: `json` throws positions away, and
    the position is the whole question. Each frame is one container and remembers the member it is
    parsing; a frame's key is cleared only when the next key is read, never when a value ends, or a
    nested object loses the name of the member it belongs to.
    """
    if text is None:
        with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
            text = fh.read()
    found: dict[tuple, int] = {}
    stack: list = []          # ["obj", key_or_None, expecting_a_key] or ["arr", index]
    line, i, n = 1, 0, len(text)

    def current_path() -> tuple:
        parts = []
        for frame in stack:
            parts.append(frame[1] if frame[0] == "obj" else frame[1])
        return tuple(parts)

    while i < n:
        ch = text[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r,:":
            i += 1
            continue
        if ch == "{":
            stack.append(["obj", None, True])
            i += 1
            continue
        if ch == "[":
            stack.append(["arr", 0])
            i += 1
            continue
        if ch in "}]":
            if not stack:
                # A closing brace with nothing open: this file is not the JSON-shaped thing this mapper
                # assumes. On 1 January a figure's owner became a Python file (the constant that enforces a
                # bound), and the first f-string brace took the stack under and crashed the guard - a guard
                # that cannot map a file must say so, never die on it. The character is stepped over and the
                # scan continues; what the mapper could not place simply gets no line.
                i += 1
                continue
            stack.pop()
            # the container was the value of the member above it, so that frame is now waiting for
            # its next member name. Without this the next key is read as a VALUE, and every path after
            # the first nested object is named after a member that has already ended.
            if stack and stack[-1][0] == "obj":
                stack[-1][2] = True
            elif stack and stack[-1][0] == "arr":
                stack[-1][1] += 1
            i += 1
            continue
        if ch == '"':
            j = i + 1
            out = []
            while j < n:
                if text[j] == "\\":
                    out.append(text[j + 1])
                    j += 2
                    continue
                if text[j] == '"':
                    break
                if text[j] == "\n":
                    line += 1
                out.append(text[j])
                j += 1
            word = "".join(out)
            i = j + 1
            if stack and stack[-1][0] == "obj" and stack[-1][2]:
                stack[-1][1] = word      # this string is a member name, not a value
                stack[-1][2] = False
            else:
                found[current_path()] = line
                if stack and stack[-1][0] == "obj":
                    stack[-1][2] = True
                elif stack and stack[-1][0] == "arr":
                    stack[-1][1] += 1
            continue
        j = i
        while j < n and text[j] not in ",]}\n \t\r":
            j += 1
        found[current_path()] = line
        if stack and stack[-1][0] == "obj":
            stack[-1][2] = True
        elif stack and stack[-1][0] == "arr":
            stack[-1][1] += 1
        i = j
    return found


def mapping() -> tuple[list, list]:
    """(mapped, unmapped). A mapped row is (name, owner, line, text)."""
    with open(FIGURES, encoding="utf-8") as fh:
        record = json.load(fh)
    cache: dict[str, dict] = {}
    mapped, unmapped = [], []
    for figure in record["figures"]:
        owner = figure.get("file", "")
        keys = figure.get("keys") or []
        full = os.path.join(ROOT, owner)
        if not os.path.isfile(full):
            unmapped.append((figure["name"], owner,
                             "the owner is not a single file, so it has no one line to name", False))
            continue
        if owner not in cache:
            cache[owner] = positions(owner)
        # a key path's numeric parts are array indices, and the scanner stores those as ints: "0" is
        # not the same path element as 0, and a mismatch reads as "this figure has no line"
        if keys == ["len"]:
            # Not a value inside the file: the number of entries in it. Every line inside the array
            # computes it, so no single line is the answer and saying "line N" would be a fiction.
            unmapped.append((figure["name"], owner,
                             "its value is the number of entries in the file, so every line inside it "
                             "computes the number and no single line does", False))
            continue
        path = tuple(int(part) if part.isdigit() else part
                     for part in ".".join(keys).split(".") if part != "")
        line = cache[owner].get(path)
        if line is None:
            unmapped.append((figure["name"], owner,
                             "the key path %s is not in the owner's text" % ".".join(keys), True))
            continue
        with open(full, encoding="utf-8") as fh:
            text = fh.read().splitlines()[line - 1].strip()
        mapped.append((figure["name"], owner, line, text))
    return mapped, unmapped


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="exit 1 when a figure owned by one JSON file has no line")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    mapped, unmapped = mapping()
    if args.verbose:
        for name, owner, line, text in mapped:
            print("  %-56s %s:%d  %s" % (name[:56], owner, line, text[:60]))
    print("figure lines: %d of %d figure(s) mapped to the line that computes them in their owner file"
          % (len(mapped), len(mapped) + len(unmapped)))
    for name, owner, why, _blocking in unmapped:
        print("  not mapped: %s - %s" % (name, why))
    if args.check:
        # A figure whose value is a leaf in one file must have a line; the two named classes - a count
        # of a file's entries, and an owner that is a directory - have no single line by their nature,
        # and calling those a failure would be the guard inventing work for itself.
        broken = [row for row in unmapped if row[3]]
        if broken:
            print("FIGURE LINES: %d figure(s) are owned by one file and have no line, so a guard could "
                  "not tell a comment from a computation for them" % len(broken), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
