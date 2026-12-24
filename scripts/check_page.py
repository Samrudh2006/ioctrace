#!/usr/bin/env python3
"""The page's figures must be the ones the committed bench produces.

ioctrace's page states how many malicious indicators it flagged, how many benign
ones it left alone and how much of the evidence model carries provenance. Those
come from bench/results/summary.json; this check compares them so the page cannot
drift from the file it reports.

Usage:
    python scripts/check_page.py
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
RESULTS = os.path.join(ROOT, "bench", "results", "summary.json")


def main() -> int:
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    with open(RESULTS) as fh:
        s = json.load(fh)

    detection = s["detection"]
    provenance = s["provenance"]
    replay = s["replay"]

    wanted = [
        ("malicious flagged", "%d of %d" % (detection["malicious_flagged"], s["sample"]["malicious_total"])),
        ("benign flagged", "%d of %d" % (detection["benign_flagged"], s["sample"]["benign_total"])),
        ("fields with provenance", "%d of %d" % (provenance["fields_with_provenance"], provenance["fields"])),
    ]
    problems = [name + ": the bench produces %r and the page does not show it" % rendered
                for name, rendered in wanted if rendered not in page]

    if problems:
        for problem in problems:
            print("page check: " + problem, file=sys.stderr)
        return 1
    print("page numbers match the committed bench (%d checks)" % len(wanted))
    return 0


if __name__ == "__main__":
    sys.exit(main())
