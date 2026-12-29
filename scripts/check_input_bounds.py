#!/usr/bin/env python3
"""The bounds the page and the README name are the bounds the code enforces.

A chosen file is read whole up to READ_LIMIT characters, the box then shows the first
SHOW_LIMIT of them, and a remembered list is refused above REMEMBER_LIMIT. The page
computes the sentence it shows from those numbers, so the page cannot disagree with
itself. Everything around the page could, and did:

  * the same read bound is written three more times - batch.js's fallback when no limit
    is passed to cutPhrase, extract.js's default when wholeText is called without one,
    and the README's prose. README said "a file read only to its first 2 MB" while the
    page said "one file reads at most 1.9 MB" for the same bound: two figures for one
    bound, in the same README, and nothing looked at either.
  * console.html told the reader "Above 100,000 characters it refuses to store the list"
    - a number typed beside a number the code sets, the same shape as the press limits
    check_page_limits.py pins.

So this reads the bounds out of the JavaScript, requires every copy of each one to agree
with the copy the page uses, and requires the prose that states a bound to state the
figure the code produces, in the unit the prose uses. A claim that disappears fails too:
a claim that is dropped is not the same as one that is checked.

    python3 scripts/check_input_bounds.py
    python3 scripts/check_input_bounds.py --root /tmp/copy   # check a copy of the repo
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fixed1(value: float) -> str:
    """The JavaScript's (n / 1048576).toFixed(1): half away from zero, one decimal."""
    return str(Decimal(repr(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def kb(chars: int) -> str:
    """The JavaScript's Math.max(1, Math.round(n / 1024)) beside " KB"."""
    return str(max(1, int(Decimal(chars / 1024).quantize(Decimal("1"), rounding=ROUND_HALF_UP))))


def comma(n: int) -> str:
    return "{:,}".format(n)


def _read(root: str, name: str) -> str:
    path = os.path.join(root, name)
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        raise SystemExit("input bounds: %s is missing, so the bounds cannot be read" % name)


def code_bounds(root: str) -> dict:
    """(read, display, remember) as the code sets them, or stop."""
    app = _read(root, "app.js")
    batch = _read(root, "batch.js")
    extract = _read(root, "extract.js")
    found = {
        "read": re.search(r"var READ_LIMIT = (\d+);", app),
        "display": re.search(r"var SHOW_LIMIT = (\d+);", app),
        "remember": re.search(r"var REMEMBER_LIMIT = (\d+);", batch),
        # Every other copy of the read bound, which a change to READ_LIMIT does not reach.
        "read_fallback": re.search(r"readLimit \|\| (\d+)", batch),
        "read_default": re.search(r"maxChars > 0 \? maxChars : (\d+)", extract),
        "display_fallback": re.search(r"shownChars : (\d+)", batch),
    }
    missing = [name for name, match in found.items() if not match]
    if missing:
        raise SystemExit("input bounds: the %s moved in the JavaScript and this check no longer "
                         "reads %s; find it before trusting the page's numbers"
                         % (", ".join(missing), "them" if len(missing) > 1 else "it"))
    return {name: int(match.group(1)) for name, match in found.items()}


def check(root: str = ROOT) -> list:
    bounds = code_bounds(root)
    problems = []

    # One bound, one number: every copy has to agree with the copy the page hands down.
    copies = {
        "read_fallback": ("batch.js's cutPhrase fallback", "read", "app.js's READ_LIMIT"),
        "read_default": ("extract.js's wholeText default", "read", "app.js's READ_LIMIT"),
        "display_fallback": ("batch.js's fileLabel fallback", "display", "app.js's SHOW_LIMIT"),
    }
    for copy_name, (where, owner, owner_name) in copies.items():
        if bounds[copy_name] != bounds[owner]:
            problems.append("%s says %d and %s is %d, so a caller that passes no "
                            "limit is cut at a different bound than the page names"
                            % (where, bounds[copy_name], owner_name, bounds[owner]))

    read_mb = fixed1(bounds["read"] / 1048576)
    display_kb = kb(bounds["display"])

    # The prose, in the unit each sentence uses. Every pattern must appear at least once:
    # the numbers are only checked while the sentence that carries them still exists.
    claims = [
        ("README.md", r"up to ([\d,]+) characters", comma(bounds["read"]),
         "the read bound in characters"),
        ("README.md", r"read only to its first ([\d.]+) MB", read_mb,
         "the read bound in MB"),
        ("README.md", r"holds the first ([\d,]+) KB", display_kb,
         "the display bound in KB"),
        ("README.md", r"over ([\d,]+) characters", comma(bounds["remember"]),
         "the remember bound"),
        ("console.html", r"Above ([\d,]+) characters", comma(bounds["remember"]),
         "the remember bound"),
    ]
    for name, pattern, expected, what in claims:
        text = _read(root, name)
        found = re.findall(pattern, text)
        if not found:
            problems.append("%s no longer states %s (expected the sentence '%s' to appear)"
                            % (name, what, pattern.replace("([\\d,]+)", expected)
                               .replace("([\\d.]+)", expected)))
            continue
        for figure in found:
            if figure != expected:
                problems.append("%s states %s as %s; the code makes it %s"
                                % (name, what, figure, expected))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=ROOT, help="check this copy of the repository")
    args = parser.parse_args(argv)
    problems = check(args.root)
    if problems:
        for problem in problems:
            print("input bounds: " + problem, file=sys.stderr)
        return 1
    bounds = code_bounds(args.root)
    print("input bounds: the prose states the code's own bounds - %s characters read "
          "(%s MB), the first %s KB shown, %s characters remembered"
          % (comma(bounds["read"]), fixed1(bounds["read"] / 1048576),
             kb(bounds["display"]), comma(bounds["remember"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
