#!/usr/bin/env python3
"""Fail when a generator case's mutation no longer applies to the artefact it names.

Each case in `scripts/check_generators_fail.py` edits an artefact and requires the owning check to
notice. The edit is written against the artefact's current shape - a sentence, a marker, a block of
the workflow - and every one of those shapes can move. When it does, the case raises while CI is
running it, and the run says "the guard could not break it", which reads as a product fault rather
than a stale fixture. That happened on 30 Dec: case 41 mutated a fixed slice block, two cases were
added, the block moved to 33-44, and CI went red on a case whose only problem was that it had been
written against a count that grows.

This guard applies every mutation to a copy of the tree and requires each one to apply. It runs no
guards, so it costs seconds, and it is the check that says "the fixtures still fit the artefacts"
before a run spends minutes discovering they do not.

    python3 scripts/check_generator_fixtures.py
"""

from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_generators_fail as cases  # noqa: E402  - the cases, from the guard that runs them


def main() -> int:
    total = len(cases.CASES)
    if not total:
        print("generator fixtures: the case list is empty, so nothing was applied and this is not a "
              "pass", file=sys.stderr)
        return 1
    problems, applied, added = [], 0, 0
    for number, case in enumerate(cases.CASES, 1):
        path, command, change = case[:3]
        full = os.path.join(cases.ROOT, path)
        exists = os.path.exists(full)
        original = ""
        if exists:
            with open(full, "rb") as fh:
                original = fh.read().decode("utf-8")
        try:
            broken = change(original)
        except Exception as exc:  # the mutation itself failed: the fixture no longer fits
            problems.append("%d. %s: %s" % (number, path, exc))
            continue
        if broken == original:
            problems.append("%d. %s: the mutation changed nothing" % (number, path))
            continue
        if exists:
            applied += 1
        else:
            added += 1
    if problems:
        for problem in problems[:20]:
            print("GENERATOR FIXTURE: %s" % problem, file=sys.stderr)
        print("generator fixtures: %d of %d case(s) no longer fit the artefact they name"
              % (len(problems), total), file=sys.stderr)
        return 1
    print("generator fixtures: %d case(s) applied - %d edit an existing artefact and %d add one - and "
          "every mutation changed the bytes it names" % (total, applied, added))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
