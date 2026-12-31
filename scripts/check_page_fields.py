#!/usr/bin/env python3
"""Every field count the pages state must be a count the committed captures hold.

On 31 December the landing page's comparison table - the section that says what this adds over a free
lookup - read "Every field carries the source that returned it, its URL and the UTC fetch time - 1458 of
1458 fields in this capture". The capture in the repository held 1511. Three other copies of the same
number on the same page said 1511, because those three were generated regions and this one was typed
prose. Nothing read it: `check_readme_figures.py` reads the README, `check_svg_claims.py` reads the
drawn numbers, and the page's prose was nobody's subject.

So this reads every "N of M fields" on the two pages and requires the pair to be the CURRENT capture,
unless the same line names the archived capture it is quoting - `bench/results/summary-2026-12-24.json`,
say. A page may quote an older run, and it has to say which one it is quoting; it may not quote an old
number as if it were this capture's.

The first version of this guard accepted any pair the repository held, and 1458 of 1458 is one of them:
an archived capture really did report it. That version passed the exact sentence that was wrong -
"1458 of 1458 fields in this capture" - because a stale number is usually a real number from an older
run. The rule has to be about which run the sentence claims, not about whether the number ever existed.

    python3 scripts/check_page_fields.py

Exit: 0 every stated pair is a committed capture's; 1 one is not; 3 no claim was found, or a capture
cannot be read, so nothing was checked.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")
ARCHIVE = os.path.join(ROOT, "bench", "results", "summary-*.json")
PAGES = ("index.html", "console.html")
# The number and the word may be separated by a generated region's markers and newlines: the
# comparison row reads "<!-- FIG:compare_fields:START -->\n1511 of 1511\n<!-- FIG:...END --> fields",
# which a browser shows as one sentence and a plain regex over the file does not see as one claim.
CLAIM = re.compile(r"\b(\d+) of (\d+)\s*(?:<!--.*?-->\s*)*fields\b", re.S)
# The archived capture a line names, so a quoted older run can be checked against that run.
ARCHIVED = re.compile(r"(summary-\d{4}-\d{2}-\d{2}\.json)")


def captures() -> tuple:
    """(pairs the repository holds, why it could not read them)."""
    pairs, problem = set(), ""
    paths = [SUMMARY] + sorted(glob.glob(ARCHIVE))
    read = 0
    for path in paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            provenance = data["provenance"]
            pairs.add((int(provenance["fields_with_provenance"]), int(provenance["fields"])))
            read += 1
        except (ValueError, KeyError, TypeError) as problem_seen:
            problem = "%s could not be read (%s)" % (os.path.relpath(path, ROOT), problem_seen)
    if not os.path.exists(SUMMARY):
        return pairs, "bench/results/summary.json is not in this tree"
    if not read:
        return pairs, problem or "no capture could be read"
    return pairs, ""


def main() -> int:
    pairs, problem = captures()
    if problem:
        print("page fields: cannot decide - %s, so no field count could be checked and this is not a "
              "pass" % problem, file=sys.stderr)
        return 3
    if not os.path.exists(SUMMARY):
        return 3
    with open(SUMMARY, encoding="utf-8") as handle:
        current = json.load(handle)["provenance"]
    now = (int(current["fields_with_provenance"]), int(current["fields"]))
    claims, problems = 0, []
    for name in PAGES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for match in CLAIM.finditer(text):
            claims += 1
            stated = (int(match.group(1)), int(match.group(2)))
            if stated == now:
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            line = text[line_start:line_end if line_end != -1 else len(text)]
            named = ARCHIVED.search(line)
            if named:
                # A quoted older run has to be the run the line names, not merely a real pair.
                archived = os.path.join(ROOT, "bench", "results", named.group(1))
                if os.path.exists(archived):
                    with open(archived, encoding="utf-8") as handle:
                        held = json.load(handle)["provenance"]
                    if (int(held["fields_with_provenance"]), int(held["fields"])) == stated:
                        continue
            line_no = text.count("\n", 0, match.start()) + 1
            problems.append("%s line %d says %r; this capture has %d of %d, and the line names no "
                            "archived capture that reported that pair"
                            % (name, line_no, match.group(0), now[0], now[1]))
    if problems:
        for entry in problems:
            print("PAGE FIELDS: %s" % entry, file=sys.stderr)
        print("PAGE FIELDS: %d problem(s) across %d claim(s)" % (len(problems), claims), file=sys.stderr)
        # The number has an owner: every copy is a generated region now, so the remedy is the generator
        # rather than an edit - unless the sentence itself moved out of its region, in which case the
        # message above names the line to fix.
        print("run `python3 scripts/render_page.py --write` to fill the generated copies from the "
              "capture; a claim outside a generated region is a sentence to edit by hand", file=sys.stderr)
        return 1
    if not claims:
        print("page fields: cannot decide - neither page states a field count, so nothing was checked "
              "and this is not a pass", file=sys.stderr)
        return 3
    print("page fields: %d claim(s) across %d page(s); each is this capture's %d of %d, or a pair its own "
          "line attributes to the archived capture it names" % (claims, len(PAGES), now[0], now[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
