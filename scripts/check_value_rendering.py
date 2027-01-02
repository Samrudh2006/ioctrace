#!/usr/bin/env python3
"""One field value is spelled the same way on every surface a reader takes away.

On 30 December the terminal for github.com printed `dns.a  ['140.82.114.4']` and `dns.mx
['0 github-com.mail.protection.outlook.com.']` - the Python repr of a list, brackets and quotes
included - while the landing page and the console printed `140.82.114.4`. The same field had two
spellings, and the surface an analyst pastes into a ticket was the one carrying the brackets.

The rule kept is the page's: a list is its items joined with commas. The JSON export keeps the
array, which is the machine-readable copy and is not this guard's business. This compares the
terminal, the Markdown report and the landing page's table on one real committed case, so a surface
that drifts fails here rather than in a reader's ticket.

    python3 scripts/check_value_rendering.py
"""

from __future__ import annotations

ANSWERS = (
    ("how a list field is rendered for a reader", "ioctrace/render.py:_as_text",
     "value_text.js:valueText", "compared on its own"),
)


import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence          # noqa: E402
from ioctrace.render import markdown, terminal  # noqa: E402

CASE = os.path.join(ROOT, "cases", "example-com.json")
EMPTY_CASE = os.path.join(ROOT, "bench", "results", "cases", "malicious-rbxawards.info.json")
PAGE = os.path.join(ROOT, "index.html")
ROW = re.compile(r'<tr><td data-l="field"><span class="mono">(.*?)</span></td>'
                 r'<td data-l="value">(.*?)</td>', re.S)


def joined(value) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)
    return str(value)


def main() -> int:
    with open(CASE, encoding="utf-8") as fh:
        case = json.load(fh)
    evidence = Evidence.from_dict(case["evidence"])
    verdict = case["verdict"]
    lists = [(f["key"], f["value"]) for f in case["evidence"]["fields"] if isinstance(f["value"], list)]

    shown = terminal(evidence, verdict)
    report = markdown(evidence, verdict)
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    start = page.find("<!-- FIG:evidence:START -->")
    end = page.find("<!-- FIG:evidence:END -->", start)
    cells = {}
    if start >= 0 and end > start:
        for key, value in ROW.findall(page[start:end]):
            cells[html.unescape(key.strip())] = html.unescape(value.strip())

    problems = []
    for surface, text in (("the terminal", shown), ("the Markdown report", report)):
        # Brackets and single quotes are the tell of a Python repr. A JSON object's separators are
        # the same characters as a Python tuple's, so the markers are the ones only a repr produces:
        # a list opening "['" or closing "']", and an object opening "{'".
        for marker in ("['", "']", "{'"):
            if marker in text:
                problems.append(
                    "%s prints a Python list repr (%r), so a reader copying a value out of it "
                    "carries brackets and quotes that are not part of the value" % (surface, marker))

    objects = [(f["key"], f["value"]) for f in case["evidence"]["fields"] if isinstance(f["value"], dict)]
    for key, value in objects:
        wanted = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for surface, text in (("the terminal", shown), ("the Markdown report", report)):
            rows = [line for line in text.splitlines() if key in line]
            if not rows:
                problems.append("%s has no row for %s, so an object value was never shown" % (surface, key))
            elif wanted[:40] not in text:
                problems.append(
                    "%s does not show %s as JSON (%r), so a reader copying the value out of it "
                    "carries a spelling the case file does not use" % (surface, key, wanted[:60]))
        if key in cells and cells[key] != wanted:
            problems.append("the landing page shows %s as %r and the case file holds %r"
                            % (key, cells[key][:60], wanted[:60]))
    if not objects:
        problems.append("the case file holds no object-valued field, so the JSON rule for an object "
                        "was not compared and a pass would mean nothing")

    for key, value in lists:
        wanted = joined(value)
        head = wanted[:40]
        if head not in shown:
            problems.append("the terminal does not show %s as %r, so the surface a ticket is "
                            "written from disagrees with the case file" % (key, head))
        if head not in report:
            problems.append("the Markdown report does not show %s as %r, so the artefact a reader "
                            "keeps disagrees with the case file" % (key, head))
        if key not in cells:
            problems.append("the landing page's evidence table has no row for %s, so the reader "
                            "cannot compare the page with the other surfaces" % key)
        elif cells[key] != wanted:
            problems.append("the landing page shows %s as %r and the case file holds %r"
                            % (key, cells[key][:60], wanted[:60]))

    # A field whose value is an empty list or a null is the other half of this rule: it used to
    # render as a blank cell, which a reader cannot tell from a value that failed to render, and a
    # null reached the terminal as the Python word "None".
    with open(EMPTY_CASE, encoding="utf-8") as fh:
        empty_case = json.load(fh)
    empty = [(f["key"], f["value"]) for f in empty_case["evidence"]["fields"]
             if f["value"] is None or (isinstance(f["value"], list) and not f["value"])]
    empty_ev = Evidence.from_dict(empty_case["evidence"])
    empty_shown = terminal(empty_ev, empty_case["verdict"])
    empty_report = markdown(empty_ev, empty_case["verdict"])
    # The rule is about the field's own row, not about the whole document: a stored value can hold
    # the word None inside text a collector wrote (the blocklist fields still hold a Python dict
    # repr, which is a separate fault with its own fix), and a guard that fails on the word anywhere
    # would be checking a document rather than the rule.
    for surface, text in (("the terminal", empty_shown), ("the Markdown report", empty_report)):
        for key, _value in empty:
            rows = [line for line in text.splitlines() if key in line]
            if not rows:
                problems.append("%s has no row for %s, so an empty value was never shown" % (surface, key))
                continue
            if not any("(none)" in line for line in rows):
                problems.append(
                    "%s shows %s without saying the value is empty, so a reader cannot tell an "
                    "empty value from one that failed to render: %r"
                    % (surface, key, rows[0].strip()[:80]))
            if any(" None" in line or "| None" in line for line in rows):
                problems.append("%s prints the Python word None in %s's row where the case file "
                                "holds null" % (surface, key))
    if not empty:
        problems.append("the case with an empty list or a null holds neither, so the rule for an "
                        "empty value was not compared and a pass would mean nothing")

    if not lists:
        problems.append("the case file holds no list-valued field, so nothing here was compared "
                        "and a pass would mean nothing")
    if problems:
        for problem in problems:
            print("value rendering: " + problem, file=sys.stderr)
        print("value rendering: %d list-valued field(s) compared across the terminal, the report "
              "and the page, %d problem(s)" % (len(lists), len(problems)), file=sys.stderr)
        return 1

    print("value rendering: %d list-valued and %d object-valued field(s) in %s read the same on "
          "the terminal, in the Markdown report and on the landing page, and %d empty-or-null "
          "field(s) in %s say (none) instead of a blank cell or the word None"
          % (len(lists), len(objects), os.path.relpath(CASE, ROOT), len(empty),
             os.path.relpath(EMPTY_CASE, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
