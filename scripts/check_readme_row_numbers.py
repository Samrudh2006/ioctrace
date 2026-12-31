#!/usr/bin/env python3
"""Report README table rows that state a number their own named source file does not carry.

This is a report, not a guard, until it has been refined and tested: its resolver is still
naive about percentages stored as fractions, JSON pointers that stop short of the node holding
the number, and a source cell that is prose. A guard that reports 37 problems, most of them
noise, is one people switch off. docs/readme-check-findings.md records the first run.

A README row is a claim with a footnote: "Read from `eval/results.json` -> `suites[0]`".
The page guards check the built pages; this checks the markdown the pages are built from,
row by row, against the file each row names. Three failures, worded apart because they are
different defects:

  STALE                     the row states a number its named source does not carry, so the
                            number is from a run that has moved;
  UNOWNED                   the row states numbers and names no source, so nothing can ever
                            check it - the case where nobody chose the file;
  RIGHT NUMBER, WRONG COLUMN
                            the row states a number that is real, but belongs to a different
                            row's source. A pair check passes this; a column check catches it.

Cross-repository rows name the repository in the source cell: `loghawk:eval/results.json`.
Such a source is read at the commit this repository pins that repository at, not at its
origin/main, because a number checked against a newer commit than the one drawn is stale in
the way the pin exists to prevent.

    python3 scripts/readme_numbers_report.py --repo .
    python3 scripts/readme_numbers_report.py --repo ../loghawk
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
SOURCE = re.compile(r"`?(?:([A-Za-z0-9_.-]+):)?`?`?([\w./-]+\.(?:json|csv|md|txt|html))`?"
                    r"(?:\s*(?:->|→)\s*`?([\w.\[\]]+)`?)?")
CELL = re.compile(r"^\|(.*)\|\s*$")
POINTER = re.compile(r"([A-Za-z_][\w-]*)((?:\[\d+\])*)")
SOURCE_HEADER = re.compile(r"read from|source", re.I)


def git(repo: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit("git %s failed in %s: %s" % (" ".join(args), repo, result.stderr.strip()))
    return result.stdout


def norm(number: str) -> str:
    number = str(number).replace(",", "").rstrip(".")
    if "." in number:
        number = number.rstrip("0").rstrip(".")
    return number


def rounds_to(stated: str, known: set[str]) -> bool:
    """Does a number written to fewer places match a source value written to more?

    A row says 0.413 and the file says 0.4134. Comparing the strings calls that stale, and it
    is not: the row rounded. Only the places the row actually wrote are compared.
    """
    try:
        value = float(stated.replace(",", ""))
    except ValueError:
        return False
    places = len(stated.split(".")[1]) if "." in stated else 0
    if places == 0:
        return False
    for other in known:
        try:
            theirs = float(other)
        except ValueError:
            continue
        if abs(round(theirs, places) - value) < 1e-9:
            return True
    return False


def scaled(stated: str, known: set[str]) -> tuple[float, str] | None:
    """A row in MB against a file in bytes, or the reverse."""
    try:
        value = float(stated.replace(",", ""))
    except ValueError:
        return None
    # Only a byte count against a megabyte count, and only when the byte count is large enough
    # that the conversion is unambiguous. A "1 against 1004" match is arithmetic, not a unit.
    for factor, name in ((1e6, "bytes against MB"), (1e-6, "MB against bytes")):
        for other in known:
            try:
                theirs = float(other)
            except ValueError:
                continue
            if abs(theirs) < 1e5 and factor < 1:
                continue
            if theirs and abs(theirs * factor - value) <= max(abs(value) * 0.001, 0.05):
                return (theirs, name)
    return None


def numbers_of(node) -> set[str]:
    """Every number in a pointed node, including numbers inside strings."""
    out: set[str] = set()
    if isinstance(node, dict):
        for value in node.values():
            out |= numbers_of(value)
    elif isinstance(node, list):
        for value in node:
            out |= numbers_of(value)
    elif isinstance(node, bool) or node is None:
        pass
    elif isinstance(node, (int, float)):
        out.add(norm(str(node)))
    else:
        out |= {norm(n) for n in NUMBER.findall(str(node))}
    return out


def walk(doc, pointer: str):
    node = doc
    if not pointer:
        return node
    for name, indexes in POINTER.findall(pointer):
        if isinstance(node, dict) and name in node:
            node = node[name]
        else:
            return None
        for index in re.findall(r"\[(\d+)\]", indexes):
            if isinstance(node, list) and int(index) < len(node):
                node = node[int(index)]
            else:
                return None
    return node


def pin_of(repo: str, other: str, ref: str = "HEAD") -> str | None:
    """The commit this repository pins `other` at, read from the record at `ref`.

    `ref` is the commit under test, not origin/main: on a push to the base branch origin/main is the
    commit before this one, so a commit that moves a pin would be read against the old record.
    """
    for path in ("figures.json", "results/figures.json"):
        try:
            doc = json.loads(git(repo, "show", "%s:%s" % (ref, path)))
        except (SystemExit, ValueError):
            continue
        spec = (doc.get("tools") or {}).get(other) or {}
        commit = (spec.get("source") or {}).get("commit")
        if commit:
            return commit
    return None


def source_numbers(repo: str, name: str, path: str, pointer: str, cache: dict,
                   ref: str = "HEAD") -> set[str] | None:
    key = (name, path, pointer, ref)
    if key in cache:
        return cache[key]
    target = repo
    # A file in this repository is read at the same commit the README was read at, so a row and the
    # file it quotes always come from one commit. Reading the README at HEAD and its source at
    # origin/main compares two different commits and reports the row as stale when it is not.
    own_ref = ref
    # A lane that writes "phishscope/weights.json" inside phishscope means weights.json: the
    # path repeats the repository it is already in. Strip it rather than resolve a doubled path.
    own = os.path.basename(repo.rstrip("/"))
    strip = (name or own).lower()
    # A path may repeat the repository it is already in ("phishscope/weights.json" inside
    # phishscope) or may genuinely live in a subdirectory of that name. Try the path as written
    # first, then the stripped one, so neither reading is lost.
    candidates = [path]
    if path.lower().startswith(strip + "/"):
        candidates.append(path[len(strip) + 1:])
    if name and name != own:
        target = os.path.join(os.path.dirname(os.path.abspath(repo)), name)
        if not os.path.isdir(target):
            cache[key] = None
            return None
        # A sibling is read at the commit this repository pins it at, never at its own HEAD or
        # origin/main: a number checked against a newer commit than the one drawn is stale in the
        # way the pin exists to prevent. With no pin recorded, origin/main is the only ref left to
        # ask, and that is a drift question rather than a check.
        ref = pin_of(repo, name, own_ref) or "origin/main"
    raw = None
    for candidate in candidates:
        result = subprocess.run(["git", "-C", target, "show", "%s:%s" % (ref, candidate)],
                                capture_output=True, text=True)
        if result.returncode == 0:
            raw = result.stdout
            path = candidate
            break
    if raw is None:
        cache[key] = None
        return None
    if path.endswith(".json"):
        try:
            node = walk(json.loads(raw), pointer)
        except ValueError:
            cache[key] = None
            return None
        cache[key] = numbers_of(node) if node is not None else None
    else:
        # In a CSV a comma separates fields, so it is not a thousands separator: reading
        # "191,0,191,0.0" as one number hid 191 entirely and reported the row as stale.
        text = raw.replace(",", " ") if path.endswith(".csv") else raw
        cache[key] = {norm(n) for n in NUMBER.findall(text)}
    return cache[key]


def rows_of(text: str):
    """(row label, cells, header cells) for every markdown table row with a source column."""
    header = None
    for line in text.splitlines():
        if line.startswith("#"):
            section = line.lstrip("#").strip()
            header = None
            yield ("section", section, None)
            continue
        if not line.strip().startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in CELL.match(line.strip()).group(1).split("|")] if CELL.match(line.strip()) else []
        if not cells or all(set(c) <= set("-: ") for c in cells):
            continue
        if header is None:
            header = cells
            continue
        yield ("row", header, cells)


def check(repo: str, ref: str = "HEAD") -> tuple[list[str], int, int]:
    """Check the README's rows as they are at `ref`.

    The default is HEAD, not origin/main. On a push to the base branch the remote-tracking ref is
    the commit before this one, so a commit that fixes a stale row would be checked against the row
    it just fixed and could never pass - the guard would be reading the past and calling it the
    present. A caller that wants another commit says so with --ref.
    """
    text = git(repo, "show", "%s:README.md" % ref)
    problems: list[str] = []
    cache: dict = {}
    notes: list[str] = []
    claims = {}
    try:
        claims = json.loads(git(repo, "show", "%s:docs/readme-claims.json" % ref))
    except (SystemExit, ValueError):
        claims = {}
    sections = {k.lower(): v for k, v in (claims.get("sections") or {}).items()}
    # A row can be declared not-a-detection-figure - a self-test count, a generator case count -
    # in docs/readme-claims.json. Such a row is reported as a NOTE, not as stale: a check that
    # cannot tell a self-test count from a detection figure must say so rather than make a lane
    # reword a correct sentence to get past it.
    not_figures = {k.lower(): v for k, v in (claims.get("not_detection_figures") or {}).items()}
    parsed = []
    notes: list[str] = []
    skipped = 0
    section = ""
    for kind, header, cells in rows_of(text):
        if kind == "section":
            section = header
            continue
        if not any(SOURCE_HEADER.search(h) for h in header):
            continue
        column = next(i for i, h in enumerate(header) if SOURCE_HEADER.search(h))
        if column >= len(cells):
            continue
        label = cells[0].replace("*", "").strip()
        # The first cell is the claim - "13 results, 10 rules" states its figure there - so it is
        # compared like any other cell. It was dropped until 31 Dec: `body` excluded index 0 as "the
        # label", which meant a row whose figure lives in its first cell had that figure never read.
        # Measured on this README before the change: 20 rows cite a source and 0 of them state a number
        # in the first cell, so nothing was being missed here - which is why the gap could sit
        # unnoticed. The next row written in that shape would have been unchecked.
        body = [c for i, c in enumerate(cells) if i != column]
        # A one-digit number ("1 of 300", "0 false positives") appears in every file on the
        # page; it cannot be evidence that a row is stale or in the wrong column.
        if label.lower() in not_figures:
            notes.append("NOTE %r: %s - not compared against a result file" %
                         (label, not_figures[label.lower()]))
            continue
        # "per 1,000 events" is a scale, not a measurement: 1,000 appears in every row that
        # states a rate, so it says nothing about where a number belongs.
        body = [re.sub(r"per\s+1,?000", "per thousand", cell) for cell in body]
        every = [norm(n) for cell in body for n in NUMBER.findall(cell)]
        # Every number in a VALUE cell is compared, single digits included. This filtered on
        # `len(n) > 1` until 31 Dec, which silently exempted every one-digit figure in every row -
        # and those are the figures these tables are made of: this page's own source table states 6,
        # 3, 0 and 1. A row changed from 9 to 8 was accepted while the same row changed from 9 to 77
        # was caught, and the checked-count moved by one between them, which was the only sign.
        # `len(...) > 1` reads as a reasonable noise filter; it is a silent exemption.
        stated = set(every)
        # The one-digit numbers this row states are not compared, and the guard's line says how many
        # there were: on 31 Dec a row's answered count went from 6 to 7 and the guard passed, and
        # "19 number(s) checked" read to a person as "the row was checked". A count of what was not
        # compared is the difference between a line that is true and a line that is taken as more.
        # Nothing is skipped now: the count of what was not compared is zero, and it stays in the
        # line so a reader can see that it is zero rather than trusting that it is.
        skipped += 0
        found = SOURCE.findall(cells[column])
        matches = []
        for name, path, pointer in found:
            if not name and sections.get(section.lower()):
                name = sections[section.lower()]
            matches.append((name, path, pointer))
        # A row may name more than one file - the metrics in one, the corpus total in another.
        # Every named file is read and their numbers are unioned; a row is only unowned when it
        # names none.
        parsed.append((label, stated, matches))

    owned: list[tuple[str, set[str]]] = []
    for label, stated, matches in parsed:
        if not matches:
            if stated:
                problems.append("UNOWNED %r: states %s and names no source file, so nothing can "
                                "check it" % (label, ", ".join(sorted(stated)[:4])))
            continue
        known: set[str] = set()
        resolved = False
        for name, path, pointer in matches:
            numbers = source_numbers(repo, name, path, pointer or "", cache, ref)
            if numbers is None:
                problems.append("UNOWNED %r: names %s%s, which does not resolve" %
                                (label, (name + ":" if name else ""), path))
                continue
            resolved = True
            known |= numbers
        if not resolved:
            continue
        owned.append((label, known))

    checked = 0
    for label, stated, matches in parsed:
        if not matches:
            continue
        known = set()
        names = []
        for name, path, pointer in matches:
            numbers = source_numbers(repo, name, path, pointer or "", cache, ref)
            if numbers is None:
                continue
            known |= numbers
            names.append("%s%s" % (name + ":" if name else "", path))
        if not names:
            continue
        name = names[0]
        for number in sorted(stated):
            checked += 1
            if number in known or rounds_to(number, known):
                continue
            # A small integer turns up in half the files on a page: 5 and 50 are not evidence
            # that a number sat under the wrong header. Only a distinctive number - three or
            # more digits, or a decimal - is worth calling a column error.
            distinctive = len(number.split(".")[0]) >= 3 or "." in number
            elsewhere = [other for other, theirs in owned
                         if other != label and number in theirs] if distinctive else []
            unit = None
            try:
                value = float(number)
            except ValueError:
                value = None
            if value is not None and ("." in number or value != int(value)):
                for other_unit, label_unit in ((value / 100, "a fraction"), (value * 100, "a percentage")):
                    if ("%g" % other_unit) in known:
                        unit = (other_unit, label_unit)
                        break
            if unit is None:
                scale = scaled(number, known)
                if scale is not None:
                    problems.append("NOTE UNIT %r: states %s, and the source carries %g - %s" %
                                    (label, number, scale[0], scale[1]))
                    continue
            if unit is not None:
                problems.append("UNIT %r: states %s, and the source carries %g - the row says a "
                                "percentage where the file stores %s, or the reverse"
                                % (label, number, unit[0], "a fraction" if unit[1] == "a fraction"
                                   else "a percentage"))
                continue
            if elsewhere:
                problems.append("RIGHT NUMBER, WRONG COLUMN %r: states %s, which is real but belongs "
                                "to %r" % (label, number, elsewhere[0]))
            else:
                problems.append("STALE %r: states %s and %s does not carry it" %
                                (label, number, ", ".join(names)))
    # A unit mismatch is information, not a defect: the row states the right number in the unit
    # a reader wants and the file stores it in another. It is printed as a note and does not fail.
    problems = notes + [("NOTE " + p if p.startswith("UNIT ") else p) for p in problems]
    return problems, len(parsed), checked, skipped


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--ref", default="HEAD",
                    help="git ref to read (default HEAD: on a push to the base branch origin/main "
                         "is the commit before this one, so the commit that fixes a row could not "
                         "pass the check that reads it)")
    args = ap.parse_args(argv)
    repo = os.path.abspath(args.repo)
    name = os.path.basename(repo.rstrip("/"))
    try:
        problems, rows, checked, skipped = check(repo, args.ref)
    except SystemExit as exc:
        # Not a pass. This branch caught a SystemExit from the check itself - a ref that is not there,
        # a repository without the file - and answered 0 with the word "skip", which is the shape
        # vajra found in its own copy of this file on 31 Dec: a branch that prints and returns 0 is
        # invisible to any guard looking for a fault by its message. Nothing was compared for this
        # repository, so the answer is "could not decide": 3.
        print("cannot decide %s: %s - nothing was compared for this repository, so this is not a pass"
              % (name, exc))
        return 3
    # A unit note is not a defect: the row states the right number in the unit a reader wants,
    # and the file stores it in another. It is worth printing and not worth failing.
    notes = [p for p in problems if p.startswith("NOTE")]
    failures = [p for p in problems if not p.startswith("NOTE")]
    for note in notes:
        print("  .", note)
    for problem in failures:
        print("  -", problem)
    kinds = {}
    for problem in failures:
        kinds[problem.split(" ")[0].rstrip(":")] = kinds.get(problem.split(" ")[0].rstrip(":"), 0) + 1
    print("%-14s %d row(s) with a named source, %d number(s) checked, %d problem(s), %d note(s), "
          "%d single-digit number(s) not compared%s"
          % (name, rows, checked, len(failures), len(notes), skipped,
             "".join(" %s=%d" % (k, v) for k, v in sorted(kinds.items()))))
    if checked == 0:
        print("  - EXAMINED NOTHING %s: no row with a named source and a number, so this run is "
              "not a pass" % name)
        return 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
