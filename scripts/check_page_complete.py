#!/usr/bin/env python3
"""A generated page is either whole or it is the one before it, and this proves both.

A page written with a plain `open(path, "w")` is truncated and then filled. A run killed between those
two leaves a prefix of the new text - a file that still draws its header and has lost its footer and its
console script. That is plausible-but-wrong rather than obviously broken, so it ships. Measured on 30
December across five rounds: five of five in-place writes left a prefix, five of five temp-then-replace
writes were intact.

Two things are checked here:

* every page in the tree ends with `</html>`, ends with a newline, and is above a size floor, so a page
  that lost its tail fails even when the head still looks right;
* every script that writes a tracked page or a JSON a page reads goes through `scripts/atomic_io.py`
  and holds no plain in-place write of its own, so the failure cannot be created in the first place.

The size floor is what makes the second half of the first check usable: a page that lost its footer is
still tens of kilobytes, so the floor catches the empty and near-empty states while the closing tag
catches the truncated one.

    python3 scripts/check_page_complete.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The floor is deliberately low: it is here to catch an empty or near-empty file, not to police page
# size. A page that lost its tail is caught by the closing tag, which is the check that matters.
FLOOR_BYTES = 2000

# Scripts that write a tracked page, a document a page states numbers from, or a JSON a page reads.
# Every one of them has to write through atomic_io; a new writer belongs on this list.
WRITERS = ("scripts/render_page.py", "scripts/stamp_assets.py", "scripts/stamp_build.py",
           "scripts/render_bounds.py", "scripts/render_figures.py", "scripts/render_screenshots.py",
           "scripts/check_test_count.py", "scripts/check_page_weight.py",
           "bench/render_facts.py", "bench/render_readme.py", "bench/derive.py", "bench/measure.py")

# Text mode only: a binary write to a cache file is not a page, and "wb" is not the fault this guards.
IN_PLACE = re.compile(r"""open\(\s*[^,)]+,\s*["']w["']""")


def pages(root: str) -> list[str]:
    return sorted(n for n in os.listdir(root)
                  if n.endswith(".html") and os.path.isfile(os.path.join(root, n)))


def examine_page(root: str, name: str) -> list[str]:
    path = os.path.join(root, name)
    problems: list[str] = []
    with open(path, "rb") as fh:
        raw = fh.read()
    if len(raw) < FLOOR_BYTES:
        problems.append("%s is %d bytes, under the %d-byte floor, so it is empty or nearly empty"
                        % (name, len(raw), FLOOR_BYTES))
    if not raw.endswith(b"\n"):
        problems.append("%s does not end with a newline, so it was cut at the last line it wrote"
                        % name)
    text = raw.decode("utf-8", errors="replace").rstrip()
    if not text.endswith("</html>"):
        problems.append("%s does not end with </html> - it ends %r, so it was written part way"
                        % (name, text[-40:]))
    return problems


def examine_writer(root: str, name: str) -> list[str]:
    path = os.path.join(root, name)
    if not os.path.exists(path):
        return ["%s is listed as a writer and is not in the tree" % name]
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    problems = []
    if "import atomic_io" not in source:
        problems.append("%s writes a tracked artefact and does not import atomic_io, so a run killed "
                        "mid-write can leave half of it" % name)
    for number, line in enumerate(source.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if IN_PLACE.search(line):
            problems.append("%s:%d writes in place, so a killed run leaves a prefix of the new text: %s"
                            % (name, number, line.strip()[:90]))
    return problems


def main() -> int:
    names = pages(ROOT)
    if not names:
        print("page complete: cannot decide - no page was found in %s, so nothing was checked and "
              "this is not a pass" % os.path.relpath(ROOT, ROOT), file=sys.stderr)
        return 2
    problems: list[str] = []
    for name in names:
        problems.extend(examine_page(ROOT, name))
    for writer in WRITERS:
        problems.extend(examine_writer(ROOT, writer))
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("PAGE COMPLETE: %d problem(s) across %d page(s) and %d writer(s)"
              % (len(problems), len(names), len(WRITERS)), file=sys.stderr)
        return 1
    print("page complete: %d page(s) end with </html> and a newline above the %d-byte floor, and %d "
          "writer(s) go through atomic_io with no in-place write of their own"
          % (len(names), FLOOR_BYTES, len(WRITERS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
