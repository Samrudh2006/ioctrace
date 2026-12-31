#!/usr/bin/env python3
"""Refresh ioctrace/data/public_suffixes.txt from the Public Suffix List.

The redirect rule allows a hop to the host's own registrable name, and the registrable name
is the last label plus the longest public suffix. That makes the suffix list a boundary
rather than a detail: with no list, 'example.co.uk -> co.uk' would read as a hop to the same
site. So the list is a committed snapshot with the date it was taken, read from disk at run
time - a redirect decision must not depend on a network call, and a boundary that changes
when a URL changes is not a boundary.

    python3 scripts/fetch_public_suffixes.py            # rewrite the snapshot
    python3 scripts/fetch_public_suffixes.py --check    # is the snapshot still the list's?

Only the multi-label ICANN suffixes are kept: every single-label TLD is treated as a suffix
in code, and the private section registers delegated subdomains rather than the boundary
this file is used for.
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "ioctrace", "data", "public_suffixes.txt")
SOURCE = "https://publicsuffix.org/list/public_suffix_list.dat"


def fetch(url: str = SOURCE) -> str:
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8")


def reduce_list(text: str) -> list:
    """The multi-label ICANN suffixes, sorted, with the wildcard and exception rules left out."""
    out, section = [], None
    for line in text.splitlines():
        if line.startswith("// ===BEGIN ICANN"):
            section = "icann"
            continue
        if line.startswith("// ===END ICANN"):
            section = None
            continue
        if line.startswith("// ===BEGIN PRIVATE"):
            section = "private"
            continue
        if line.startswith("// ===END PRIVATE"):
            section = None
            continue
        rule = line.strip()
        if not rule or rule.startswith("//"):
            continue
        if section == "icann" and "." in rule and not rule.startswith("*") and not rule.startswith("!"):
            out.append(rule)
    return sorted(set(out))


def render(entries: list, fetched: str) -> str:
    header = (
        "# Public suffixes with more than one label, from the Public Suffix List.\n"
        "#\n"
        "# Source: https://publicsuffix.org/list/public_suffix_list.dat (ICANN section)\n"
        "# Fetched: %s. %d entries. Regenerate with scripts/fetch_public_suffixes.py.\n"
        "#\n"
        "# Only the multi-label ICANN suffixes are kept: every single-label TLD is treated as a\n"
        "# suffix in code, and the private section is a registry of delegated subdomains, not the\n"
        "# boundary this file is used for. A redirect may leave the host it was asked about only\n"
        "# for a name under the same registrable name, and the registrable name is the last label\n"
        "# plus the longest suffix here - which is why 'co.uk' has to be in this file and 'com'\n"
        "# does not.\n" % (fetched, len(entries))
    )
    return header + "\n".join(entries) + "\n"


def current_entries() -> list:
    with open(TARGET, encoding="utf-8") as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="exit 0 when the snapshot matches the list, 1 when it does not, 3 when the list cannot be read")
    parser.add_argument("--fetched", default=None, help="the date to record, YYYY-MM-DD (default: today, UTC)")
    args = parser.parse_args(argv)

    try:
        text = fetch()
    except Exception as exc:  # noqa: BLE001
        # Cannot decide is not the same as out of date, and a caller retries it.
        print("cannot decide: %s could not be read (%s)" % (SOURCE, exc))
        return 3

    entries = reduce_list(text)
    if not entries:
        print("cannot decide: %s parsed to no suffixes" % SOURCE)
        return 3

    if args.check:
        try:
            have = current_entries()
        except OSError as exc:
            print("cannot decide: the snapshot could not be read (%s)" % exc)
            return 3
        added = sorted(set(entries) - set(have))
        removed = sorted(set(have) - set(entries))
        if added or removed:
            print("the snapshot is out of date: %d added, %d removed (first added: %s, first removed: %s)"
                  % (len(added), len(removed), added[0] if added else "-", removed[0] if removed else "-"))
            return 1
        print("the snapshot matches the list: %d suffixes" % len(entries))
        return 0

    from datetime import datetime, timezone
    fetched = args.fetched or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with open(TARGET, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(render(entries, fetched))
    print("wrote %s: %d suffixes, fetched %s" % (os.path.relpath(TARGET, ROOT), len(entries), fetched))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
