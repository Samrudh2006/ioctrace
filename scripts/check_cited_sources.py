#!/usr/bin/env python3
"""Every result-shaped path a page cites must be tracked by git.

A page can state a number and cite the file that produced it, and the citation is
worth nothing if the file is not in the repository: a reader who clones cannot
reach it. This walks a checkout, collects the result-shaped paths its pages and
docs cite, and fails on any the repository does not track.

    python scripts/check_cited_sources.py [--root .]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

# The pages a reader can reach, read from the tree rather than typed here. A typed list is a list
# that misses the next page: console.html shipped and this check never read it, so a result path
# cited only there could be absent from the repository and nothing would say so.
PAGE_SUFFIXES = (".html", ".md")
SKIP_PAGES = {"CHANGELOG.md"}  # history: it cites paths as they were in old releases, not as they are


def pages(root: str) -> list[str]:
    """Every page and document a reader can open: the root pages, the docs folder, README."""
    found = []
    for name in sorted(os.listdir(root)):
        if name.endswith(PAGE_SUFFIXES) and os.path.isfile(os.path.join(root, name)) \
                and name not in SKIP_PAGES:
            found.append(name)
    docs = os.path.join(root, "docs")
    if os.path.isdir(docs):
        for name in sorted(os.listdir(docs)):
            if name.endswith(PAGE_SUFFIXES) and os.path.isfile(os.path.join(docs, name)):
                found.append("docs/" + name)
    return found
PATH = re.compile(r"(?<![\w/])((?:[\w.-]+/){1,3}[\w.-]+\.(?:json|jsonl|csv))(?!\w)")
RESULTISH = ("result", "measure", "bench", "eval")

# Intermediates the docs tell a reader to generate (a scoring cache, a sweep output) are cited as the
# input to a command rather than as the source of a published figure, so being untracked is correct
# for them. Three paths used to be excused here - eval/results/scores.jsonl, bench/data/sweep.jsonl
# and bench/data/sweep.json - and no page in the repository cites any of them: the excuses outlived
# the sentences they were written for and would have hidden the next untracked citation. An entry
# here has to prove itself now: it must still be cited by a page and still be untracked, or the run
# fails naming it.
GENERATED: tuple = ()


def tracked(root: str, path: str) -> bool:
    return subprocess.run(["git", "ls-files", "--error-unmatch", path],
                          cwd=root, capture_output=True).returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    cited: dict[str, list[str]] = {}
    read = pages(root)
    if not read:
        print("FAIL no pages were found to read, so nothing was checked - this is not a pass")
        return 3
    for rel in read:
        fp = os.path.join(root, rel)
        if not os.path.exists(fp):
            print("FAIL %s is listed in PAGES but the repository does not carry it; either the "
                  "page was renamed or it was never written, and either way this check is not reading it" % rel)
            return 1
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            for line_no, line in enumerate(fh, 1):
                for m in PATH.findall(line):
                    if any(k in m.lower() for k in RESULTISH):
                        cited.setdefault(m, []).append(f"{rel}:{line_no}")

    # An exception proves itself or it is gone. A path declared generated is excused only while it
    # is still cited and still untracked: an entry that stopped being cited, or that someone
    # committed, is a stale excuse that would hide the next untracked citation.
    stale = []
    for path in GENERATED:
        if path not in cited:
            stale.append("%s is excused as generated and no page cites it any more" % path)
        elif tracked(root, path):
            stale.append("%s is excused as generated and the repository tracks it" % path)
    for item in stale:
        print("FAIL %s" % item)
    missing = {p: where for p, where in cited.items()
               if p not in GENERATED and not tracked(root, p)}
    for p, where in sorted(missing.items()):
        state = "present but untracked" if os.path.exists(os.path.join(root, p)) else "absent"
        print(f"FAIL {p} is cited at {', '.join(where[:3])} and is {state}")
    if missing or stale:
        if missing:
            print(f"{len(missing)} of {len(cited)} cited result paths are not in the repository")
        return 1
    excused = (", %d excused as generated and each still cited and untracked" % len(GENERATED)
               if GENERATED else "")
    print(f"{len(read)} of {len(read)} pages read, every cited result path is tracked ({len(cited)} "
          f"paths{excused})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
