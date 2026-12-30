#!/usr/bin/env python3
"""The landing page's evidence table is the case file it says it is, cell for cell.

On 30 December the table called itself `cases/example-com.json` verbatim and was not: every
fetch time had lost its date, one TLS issuer ended at "..", and the blocklist value stopped at
"'T". A reader who opened the file to check the table - the one thing the table exists for -
found three disagreements and no way to tell which side was wrong.

The table is generated from the file now, and this guard rebuilds it from the file on its own,
without the renderer, and compares every cell. A renderer that shortens a value, drops a date
or loses a row fails here, and the failure names what a reader would have got wrong.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGE = os.path.join(ROOT, "index.html")
CASE = os.path.join(ROOT, "cases", "example-com.json")

ROW = re.compile(
    r'<tr><td data-l="field"><span class="mono">(.*?)</span></td>'
    r'<td data-l="value">(.*?)</td>'
    r'<td data-l="source that returned it">(.*?)</td>'
    r'<td data-l="fetched \(utc\)"><span class="mono">(.*?)</span></td></tr>', re.S)


def unescape(text: str) -> str:
    return html.unescape(text.strip())


def shown(value) -> str:
    """The value as the page renders it: a list joined, anything else as text."""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) if value else "(none)"
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if value is None:
        return "(none)"
    return str(value)


def main() -> int:
    with open(CASE, encoding="utf-8") as fh:
        case = json.load(fh)
    evidence = case["evidence"]
    fields = evidence["fields"]

    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    start = "<!-- FIG:evidence:START -->"
    end = "<!-- FIG:evidence:END -->"
    if start not in page or end not in page:
        print("evidence table: index.html has no generated evidence region, so nothing here "
              "could be compared with cases/example-com.json", file=sys.stderr)
        return 1
    block = page.split(start, 1)[1].split(end, 1)[0]

    rows = ROW.findall(block)
    problems = []

    if len(rows) != len(fields):
        problems.append(
            "the table shows %d rows and cases/example-com.json holds %d fields, so a reader "
            "cannot tell whether the table is the whole case" % (len(rows), len(fields)))

    for index, (row, field) in enumerate(zip(rows, fields)):
        key, value, source, fetched = (unescape(cell) for cell in row)
        if key != field["key"]:
            problems.append("row %d is %r where the file has %r" % (index + 1, key, field["key"]))
            continue
        if value != shown(field["value"]):
            problems.append(
                "%s shows %r and the file holds %r, so a reader checking the page against the "
                "file finds two different values and no way to tell which is the record"
                % (key, value[:80], shown(field["value"])[:80]))
        if source != field["source"]:
            problems.append("%s credits %r where the file names %r"
                            % (key, source, field["source"]))
        if fetched != field["fetched_at"]:
            problems.append(
                "%s is stamped %r and the file says %r, so a reader cannot tell when that field "
                "was fetched or whether the row is even from the same run"
                % (key, fetched, field["fetched_at"]))

    heading = re.search(r"<h2>(\d+) fields, and every one of them names its source\.</h2>", block)
    if not heading:
        problems.append("the heading no longer states how many fields the table holds, so a "
                        "reader has no count to check the rows against")
    elif int(heading.group(1)) != len(fields):
        problems.append("the heading says %s fields and the file holds %d"
                        % (heading.group(1), len(fields)))

    collected = datetime.strptime(evidence["collected_at"], "%Y-%m-%dT%H:%M:%SZ")
    wanted_date = collected.strftime("%Y-%m-%d %H:%M:%S")
    if wanted_date not in block:
        problems.append("the paragraph no longer says the case was fetched %s, so the date a "
                        "reader needs to know how old the table is has gone" % wanted_date)

    if "a list is joined with commas" not in block:
        problems.append("the table no longer says that a list value is joined with commas, so a "
                        "reader comparing it with the file's JSON array sees a difference the "
                        "page does not explain")

    if problems:
        for problem in problems:
            print("evidence table: " + problem, file=sys.stderr)
        print("evidence table: %d rows compared with cases/example-com.json, %d problem(s)"
              % (len(rows), len(problems)), file=sys.stderr)
        return 1

    print("evidence table: %d rows and %d fields, every value, source and UTC fetch time "
          "matches cases/example-com.json" % (len(rows), len(fields)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
