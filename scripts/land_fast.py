#!/usr/bin/env python3
"""The cheap half of the landing gate: what can be answered before a branch is pushed.

This sandbox caps one command at two minutes and the full ci profile takes about eight, with two guards that
each exceed the cap on their own. So the landing path is two gates rather than one that lies about its coverage:

* this one, before a push: the unittest suite, and a count of the guards it does not run, so the number is
  something a reader sees rather than a gap nobody mentions;
* the exhaustive CI job, on the pushed branch, which runs every guard. Main only moves when that run is green.

    python3 scripts/land_fast.py

Exit 0 the suite passed, 1 it failed, 3 it could not be run.
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--failed-file", default="")
    parser.add_argument("--undecided-file", default="")
    args = parser.parse_args(argv)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sys.path.insert(0, ROOT)
    import check_all

    guards = [os.path.relpath(path, check_all.ROOT) for path, _ in check_all.guards()]
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                          cwd=ROOT, capture_output=True, text=True)
    tail = (done.stderr or done.stdout).strip().splitlines()
    print("fast gate: %s" % (tail[-1] if tail else "the suite said nothing"))
    if done.returncode != 0:
        if args.failed_file:
            with open(args.failed_file, "w", encoding="utf-8") as handle:
                handle.write("the test suite\n")
        for line in tail[-8:]:
            print("  " + line, file=sys.stderr)
        print("REFUSED: the test suite failed, so nothing was pushed", file=sys.stderr)
        return 1
    print("fast gate: this gate covers the suite and no guard; %d guard(s) run in the exhaustive CI job on the "
          "pushed branch, and main moves only when that run is green" % len(guards))
    return 0


if __name__ == "__main__":
    sys.exit(main())
