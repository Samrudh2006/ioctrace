#!/usr/bin/env python3
"""A script that offers --write must contain a write.

On 30 Dec `check_source_count.py --write` was accepted, the guard's failure message told the operator to run
it, and running it changed nothing and failed again - a remedy that exists as a flag and as an instruction
and does not exist as code. `check_test_count.py --write` was the same fault in another shape: it wrote one
of the three files it checked, so its remedy could never clear its own failure.

This is the cheap structural half of that fault: every script that advertises --write has to contain
something that writes a file. It cannot prove the write is the right one - only that a reader told to run
--write is not being sent to a flag that does nothing.

    python3 scripts/check_no_write_flag_without_writing.py
"""

from __future__ import annotations

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FLAG = re.compile(r"""add_argument\(\s*["']--write["']""")
WRITES = (
    re.compile(r"""open\([^)]*["']w["']"""),
    re.compile(r"json\.dump\("),
    re.compile(r"\.write\("),
    re.compile(r"write_text\("),
    re.compile(r"os\.replace\("),
    re.compile(r"shutil\.copy"),
)

# script -> why it may accept --write without a write in its own source. An entry here is a decision, and
# it is printed every run so a reader can see it standing.
ALLOWED = {}


def scripts() -> list:
    found = []
    for folder in ("scripts", "bench"):
        found += glob.glob(os.path.join(ROOT, folder, "*.py"))
    return sorted(found)


def main() -> int:
    read = scripts()
    if not read:
        print("WRITE FLAGS: no script was found to read, so this guard examined nothing", file=sys.stderr)
        return 1
    offering = 0
    problems = []
    for path in read:
        relative = os.path.relpath(path, ROOT).replace(os.sep, "/")
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            problems.append("%s: cannot be read (%s)" % (relative, exc.strerror))
            continue
        if not FLAG.search(text):
            continue
        offering += 1
        if relative in ALLOWED:
            continue
        if not any(pattern.search(text) for pattern in WRITES):
            problems.append("%s accepts --write and contains nothing that writes a file, so an operator "
                            "told to run it would run a flag that cannot change anything" % relative)
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("WRITE FLAGS: %d problem(s) across %d script(s) offering --write of %d read"
              % (len(problems), offering, len(read)), file=sys.stderr)
        return 1
    print("write flags: %d script(s) read, %d offer --write and every one of them contains a write, "
          "%d exception(s) standing (%s)"
          % (len(read), offering, len(ALLOWED), ", ".join(sorted(ALLOWED)) or "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
