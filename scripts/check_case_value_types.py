#!/usr/bin/env python3
"""No committed case holds a value as Python source text.

A field's value is data: a string, a number, a boolean, a list or an object. On 30 December the
terminal printed a blocklist field as `{'listed': True, ...}`, and the first reading was that the
saved case held Python source where an object belonged - which would have meant a schema change and
a re-write of 295 case files. A sweep of the corpus said otherwise: 295 files, 5,304 fields, none of
them a string that parses as a dict or a list. The printer was wrong, not the evidence.

That sweep is this guard, so the next collector change cannot put Python source back into a case
file quietly. A value that is a string and parses as a Python dict or list is a fault: no consumer
of the JSON should have to parse Python to read what a source returned.

    python3 scripts/check_case_value_types.py
    python3 scripts/check_case_value_types.py --root /tmp/some-tree    # for its own test
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def looks_like_python_source(text: str) -> bool:
    """True when a string value parses as a Python dict or list literal."""
    stripped = text.strip()
    if not stripped or stripped[0] not in "[{" or stripped[-1] not in "]}":
        return False
    try:
        parsed = ast.literal_eval(stripped)
    except (ValueError, SyntaxError):
        return False
    return isinstance(parsed, (dict, list))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=ROOT, help="the tree to sweep (default: this repository)")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    files = sorted(glob.glob(os.path.join(root, "cases", "*.json"))) + \
        sorted(glob.glob(os.path.join(root, "bench", "results", "cases", "*.json")))
    problems, fields, read = [], 0, 0
    for path in files:
        try:
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
        except (OSError, ValueError):
            continue
        evidence = payload.get("evidence") or {}
        if not isinstance(evidence, dict):
            continue
        read += 1
        for field in evidence.get("fields") or []:
            fields += 1
            value = field.get("value")
            if isinstance(value, str) and looks_like_python_source(value):
                problems.append(
                    "%s holds %s as Python source text (%r), so a consumer of the JSON has to parse "
                    "Python to read what the source returned - the value should be the object or the "
                    "array itself" % (os.path.relpath(path, root), field.get("key"), value[:60]))

    if not read:
        print("case value types: no case file could be read under %s, so nothing was examined and "
              "a pass would mean nothing" % root, file=sys.stderr)
        return 3
    if problems:
        for problem in problems[:20]:
            print("case value types: " + problem, file=sys.stderr)
        print("case value types: %d file(s) and %d field(s) read, %d holding Python source"
              % (read, fields, len(problems)), file=sys.stderr)
        return 1

    print("case value types: %d case file(s) and %d field(s) read, every value is data - no string "
          "parses as a Python dict or list" % (read, fields))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
