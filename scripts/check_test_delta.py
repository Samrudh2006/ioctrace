#!/usr/bin/env python3
"""No test may disappear without a note saying why.

On 31 December a file was written to `tests/test_redirect_policy.py`, which already existed.
`cat >` overwrote it and thirteen tests of the fetch boundary were gone. Every guard passed:
the suite and the count in the README agreed with each other because both measured the tree,
and the tree was self-consistent. The only witness was a count that moved - 534 to 530 - and
it took a subtraction nobody had asked for to see it.

So the counts are recorded, per file, in `results/test_counts.json`, and a file that now has
fewer tests than it recorded must be named in `results/test_removals.json` with a reason. A
removal with a reason is a decision; a removal without one is a fault, and it is red.

    python3 scripts/check_test_delta.py            # check
    python3 scripts/check_test_delta.py --write    # record today's counts

Exit: 0 every change is explained, 1 a test disappeared and nothing says why, 2 usage.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COUNTS = os.path.join(ROOT, "results", "test_counts.json")
REMOVALS = os.path.join(ROOT, "results", "test_removals.json")
TEST_FILE = re.compile(r"^tests/test_[A-Za-z0-9_]+\.py$")
DEF_TEST = re.compile(r"^\s*def test_", re.MULTILINE)


def counts() -> dict:
    """The number of test methods in every tests/test_*.py, by path relative to the root."""
    found = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "tests", "test_*.py"))):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        if not TEST_FILE.match(rel):
            continue
        with open(path, encoding="utf-8") as handle:
            found[rel] = len(DEF_TEST.findall(handle.read()))
    return found


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        raise SystemExit("cannot read %s: %s" % (os.path.relpath(path, ROOT), exc))


def check(recorded: dict, notes: dict, current: dict) -> list:
    problems = []
    explained = {}
    for note in notes.get("removals", []):
        if not note.get("file") or not note.get("why") or not isinstance(note.get("removed"), int):
            problems.append("a removal note is missing its file, its count or its reason: %r" % (note,))
            continue
        explained[note["file"]] = explained.get(note["file"], 0) + note["removed"]
    for path, was in sorted(recorded.get("counts", {}).items()):
        now = current.get(path, 0)
        if now < was:
            gone = was - now
            allowed = explained.get(path, 0)
            if allowed < gone:
                problems.append(
                    "%s had %d test(s) and has %d: %d disappeared and %s"
                    % (path, was, now, gone,
                       "the note explains %d of them" % allowed if allowed
                       else "no note in results/test_removals.json says why"))
    for path in explained:
        if current.get(path, 0) >= recorded.get("counts", {}).get(path, 0):
            problems.append("results/test_removals.json explains a removal in %s, and nothing was removed" % path)
    return problems


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="record today's per-file counts")
    args = parser.parse_args(argv)

    current = counts()
    if not current:
        # Nothing examined is not the same as nothing wrong.
        sys.stderr.write("cannot decide: no tests/test_*.py were found under %s\n" % ROOT)
        return 1
    total = sum(current.values())

    if args.write:
        # Read-modify-write, not overwrite: results/test_counts.json also carries the collected
        # count and the hash of the tree it was collected from (scripts/check_test_count.py), and a
        # writer that replaced the file would drop them, so the next landing would pay the whole
        # suite again for a number that had not moved.
        try:
            with open(COUNTS, encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload, dict):
                payload = {}
        except (OSError, ValueError):
            payload = {}
        payload.update({"counts": current, "total": total})
        with open(COUNTS, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        print("recorded %d test(s) in %d file(s)" % (total, len(current)))
        return 0

    recorded = load(COUNTS)
    if not recorded.get("counts"):
        sys.stderr.write("cannot decide: %s records no counts; run --write once\n"
                         % os.path.relpath(COUNTS, ROOT))
        return 1
    problems = check(recorded, load(REMOVALS), current)
    if problems:
        for problem in problems:
            sys.stderr.write(problem + "\n")
        sys.stderr.write("add the reason to results/test_removals.json, or restore the tests\n")
        return 1
    recorded_total = recorded.get("total", sum(recorded["counts"].values()))
    print("test delta: %d file(s) recorded, %d test(s) then and %d now, every removal explained"
          % (len(recorded["counts"]), recorded_total, total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
