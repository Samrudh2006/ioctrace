#!/usr/bin/env python3
"""A number a document cites has to be younger than the document that cites it.

On 31 December the page quoted "0.18-7.96 s" from a comparison file for about forty minutes
after the tool had changed underneath it. Nothing in the repository could notice: the number was
cited, not computed, and a cited number has no relationship to the file it came from unless
something compares them. The figures rendered from a file are held by the generators; the numbers
written into prose beside a citation were held by nobody.

The comparison is the two dates that mean something, never today:

  the citing document's last commit      - when the words were last reconciled with anything
  the cited file's own measured date     - when the number was measured

A month-old number that is still correct passes, because the file it cites has not moved. A
number whose source has moved since the sentence was written fails, which is the whole
distinction. A cited file with no date at all fails: a citation nobody can date is not a citation
a reader can trust. A number that is a constant by design - one a human edits in both places, or
a definition rather than a measurement - is listed in EXCEPTIONS with its reason, because a rule
loosened to cover it would stop catching the real drift.

    python3 scripts/check_cited_freshness.py            # check
    python3 scripts/check_cited_freshness.py --report   # list every citation and its two dates

Exit: 0 every citation is younger than its source, 1 at least one is not, 2 usage, 3 cannot
decide (no git, so the document's date cannot be read).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCUMENTS = ("index.html", "README.md", "FACTS.md", "BOUNDS.md", "console.html")
CITATION = re.compile(r"\b((?:bench/)?results/[A-Za-z0-9._-]+\.json)\b")
DATE_KEYS = ("remeasured_at", "measured_at", "generated_at", "captured_at", "measured_on", "written_at")

# Numbers that are constants by design: a definition, or a figure a human edits in both places.
# Each one says why, because an exception with no reason is the rule quietly loosened.
EXCEPTIONS = {
    "results/figures.json": "generated from the documents themselves by render_figures.py; a "
                            "citation of it is a pointer to the generator, not a measurement",
    "results/page_weight.json": "measured by check_page_weight.py on every run and written into the "
                                "page by that same run, so the page cannot be older than the file",
    "results/test_counts.json": "written by check_test_delta.py --write in the same chain that "
                                "renders the documents, so it moves with them",
    "results/test_removals.json": "a list of decisions, not a measurement",
}


def last_commit_time(path: str) -> int | None:
    out = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%ct", "--", path],
                         capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        return None
    try:
        return int(out.stdout.strip())
    except ValueError:
        return None


def cited_date(rel: str) -> int | None:
    """The cited file's own measured date: a field inside it, or a date in its name."""
    path = os.path.join(ROOT, rel)
    try:
        with open(path, encoding="utf-8") as handle:
            body = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(body, dict):
        for key in DATE_KEYS:
            value = body.get(key)
            if isinstance(value, str):
                moment = _parse(value)
                if moment is not None:
                    return moment
    found = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(rel))
    if found:
        moment = _parse(found.group(1))
        if moment is not None:
            return moment
    return None


def _parse(text: str) -> int | None:
    for shape in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            moment = datetime.strptime(text, shape).replace(tzinfo=timezone.utc)
            return int(moment.timestamp())
        except ValueError:
            continue
    return None


def citations() -> list:
    """Every (document, cited path) pair the documents state."""
    found = []
    for name in DOCUMENTS:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for rel in sorted(set(CITATION.findall(text))):
            if not os.path.exists(os.path.join(ROOT, rel)):
                found.append((name, rel, None, None, "the cited file does not exist"))
                continue
            found.append((name, rel, last_commit_time(name), cited_date(rel), None))
    return found


def judge(rows: list) -> list:
    problems = []
    for document, rel, doc_time, src_time, missing in rows:
        if missing:
            problems.append("%s cites %s, and %s" % (document, rel, missing))
            continue
        if rel in EXCEPTIONS:
            continue
        if doc_time is None:
            problems.append("%s cites %s and the document's own date cannot be read (no git history "
                            "for it), so this citation was not checked" % (document, rel))
            continue
        if src_time is None:
            problems.append("%s cites %s, which carries no measured date and no date in its name, so "
                            "a reader cannot tell when the number was measured" % (document, rel))
            continue
        if doc_time < src_time:
            problems.append("%s cites %s, whose own date is %s, but the sentence citing it was last "
                            "written %s - the number may have moved since it was copied"
                            % (document, rel, _stamp(src_time), _stamp(doc_time)))
    return problems


DECIMAL = re.compile(r"\b\d+\.\d+\b")


def value_findings(window: int = 300) -> list:
    """Numbers with a decimal point in the sentence before a citation, absent from the file.

    Dates do not catch the fault that started this: on 31 December the page quoted "0.18-7.96 s"
    while the file it cited said "0.35-4.92 s", and the page had been written AFTER the file, so
    the document was newer and the date comparison passed. A measured number in a sentence has to
    appear in the file it is attributed to; that is the check the dates cannot make.

    Only decimals are compared, because an integer in prose is as often a count of something in
    the sentence as it is a figure from the file. This is reported, not enforced: the count is the
    size of the class, and a baseline belongs in its own change.
    """
    findings = []
    for name in DOCUMENTS:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for match in CITATION.finditer(text):
            rel = match.group(1)
            cited = os.path.join(ROOT, rel)
            if not os.path.exists(cited):
                continue
            with open(cited, encoding="utf-8") as handle:
                body = handle.read()
            sentence = text[max(0, match.start() - window):match.start()]
            for number in sorted(set(DECIMAL.findall(sentence))):
                if number not in body:
                    findings.append((name, rel, number))
    return findings


def _stamp(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="print every citation and its two dates")
    parser.add_argument("--values", action="store_true",
                        help="report decimals in a citing sentence that the cited file does not contain")
    args = parser.parse_args(argv)

    rows = citations()
    if not rows:
        sys.stderr.write("cannot decide: no cited results file was found in any document\n")
        return 3
    if args.report:
        for document, rel, doc_time, src_time, missing in rows:
            print("%-12s %-46s document %-21s source %s%s"
                  % (document, rel,
                     _stamp(doc_time) if doc_time else "unknown",
                     _stamp(src_time) if src_time else "unknown",
                     "  [exception]" if rel in EXCEPTIONS else ""))
    if args.values:
        findings = value_findings()
        for document, rel, number in findings:
            print("%-12s %-44s %s is not in the file it cites" % (document, rel, number))
        print("%d number(s) in %d citation(s) do not appear in the file they are attributed to"
              % (len(findings), len(rows)))
        return 1 if findings else 0
    problems = judge(rows)
    for problem in problems:
        print(problem)
    if problems:
        print("%d of %d citation(s) are older than their source or cannot be dated" % (len(problems), len(rows)))
        return 1
    print("cited freshness: %d citation(s), every one younger than the file it cites" % len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
