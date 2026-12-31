#!/usr/bin/env python3
"""How far back this clone can see, said out loud.

A shallow clone answers every question about history with a smaller number and no hint that it is
smaller. On 31 Dec this repository's own clone was shallow - `.git/shallow` held 7aead90f, the oldest
reachable commit was 2026-12-28, and 301 commits were visible where CI's full clone saw 451 - and
nothing in the tree said so. `check_commit_identity` reported "every one of the 301 commit(s) in the
whole history" locally and "451" in CI, both in the same words, and only a reader who compared the two
would know the first number had a window under it.

Two things this is not:

* It is not a failure. A shallow clone is a legitimate way to work - several CI jobs use one - and a
  guard that failed here would be red on the checkout rather than on the code.
* It is not a skip either. It exits 0 and states the window, because the number it prints is the whole
  of what it has to say: how many commits this clone holds and the date it stops at.

What a reader of any other guard's history number should take from it: on a shallow clone, that number
has a floor, and this guard is where the floor is recorded.

    python3 scripts/check_history_window.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def git(root: str, *args: str) -> str:
    out = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="the clone to read")
    args = parser.parse_args(argv)

    shallow = git(args.root, "rev-parse", "--is-shallow-repository")
    if shallow not in ("true", "false"):
        print("history window: cannot decide - %r is not a git checkout, so nothing was measured and "
              "this is not a pass" % args.root)
        return 2
    counted = git(args.root, "rev-list", "--count", "HEAD")
    oldest_sha = git(args.root, "rev-list", "--max-parents=0", "HEAD")
    # A shallow clone's oldest visible commit is a boundary, not a root: `--max-parents=0` still names
    # the boundary commit because its parent is not present, which is exactly what makes it readable.
    oldest_date = git(args.root, "log", "--reverse", "--format=%ad", "--date=short")[:10]
    if not counted or not oldest_sha:
        print("history window: cannot decide - git named no commits in %r, so the window was not read "
              "and this is not a pass" % args.root)
        return 2

    if shallow == "true":
        print("history window: this clone is SHALLOW - it holds %s commit(s) back to %s (%s), and a "
              "history-reading guard sees nothing before that date. Unshallow with `git fetch "
              "--unshallow origin` before quoting a history number from it."
              % (counted, oldest_date or "an unknown date", oldest_sha[:12]))
        return 0
    print("history window: this clone is complete - %s commit(s) back to %s (%s), so a history-reading "
          "guard sees the whole history" % (counted, oldest_date or "an unknown date", oldest_sha[:12]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
