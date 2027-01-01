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
# Derived, not typed. A document that cites a results file is checked because it cites one, not
# because somebody remembered to add it here: on 2027-01-01 two new documents in one evening each
# failed this guard for the same reason - they were not in the list - and a list that has to be
# appended to twice in an evening is a list that will be forgotten a third time. HISTORY below is
# the exception list, and an exception needs a reason.
DOCUMENT_SUFFIXES = (".md", ".html")

# Documents that cite results files and must NOT be judged on freshness, each with the reason.
# A document that cites results and is in neither list fails the coverage check below: a guard in
# no list is checked by nothing, and a document in no list is a citation nobody is watching.
HISTORY = {
    "CHANGELOG.md": "a changelog states what a number was at that release - it is a historical "
                    "statement, not a claim about now, so freshness is the wrong question for it",
    "docs/composite-comparison.md": "a dated comparison of one evening's capture against urlscan and "
                                    "VirusTotal; its numbers describe that capture, and re-running the "
                                    "bench does not change what those services answered then",
    "docs/fresh-sample-check.md": "a dated measurement note on one evening's live feed, kept as the "
                                  "record of that measurement - the numbers in it are the ones the feed "
                                  "gave then, not a claim about today's bench sample",
}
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


def documents() -> list:
    """Every document that cites a results file, except the ones listed as historical."""
    found = []
    for root, folders, names in os.walk(ROOT):
        folders[:] = [f for f in folders if f not in (".git", "results", "node_modules", "__pycache__")]
        for name in names:
            if not name.endswith(DOCUMENT_SUFFIXES):
                continue
            rel = os.path.relpath(os.path.join(root, name), ROOT).replace(os.sep, "/")
            if rel in HISTORY or rel.startswith(("tests/", "bench/")):
                continue
            try:
                with open(os.path.join(root, name), encoding="utf-8") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError):
                continue
            if CITATION.search(text):
                found.append(rel)
    return sorted(found)


def uncovered() -> list:
    """Nothing, by construction: documents() IS the coverage rule.

    This used to be the check that a citing document had been added to a list. That list had to be
    appended to by hand, and on 2027-01-01 two new documents in one evening each failed it for the
    same reason. Now a document is checked because it cites a results file, so there is no way to
    cite one and be unwatched - and the function stays as the place a future coverage rule goes,
    returning nothing because there is nothing left for it to find.
    """
    return []


def citations() -> list:
    """Every (document, cited path) pair the documents state."""
    found = []
    for name in documents():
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


# A number in a citing sentence, and the same number in the file it is attributed to.
#
# The first version of this compared substrings and reported five findings in nine citations,
# every one false: "1.00" against a file holding 1.0 is the same number written differently, and
# "1.1" was read out of the version string "1.1.91". So the comparison parses. A decimal counts
# only when it is a whole token - not part of a longer dotted version like 1.1.91 - and it matches
# when the cited file holds that VALUE, however the file happens to print it.
NUMBER = re.compile(r"\d+\.\d+")
VERSION_SHAPE = re.compile(r"\d+(?:\.\d+){2,}")


def numbers_in(text: str) -> set:
    """Every numeric value in a text, as floats, ignoring version-shaped tokens."""
    cleaned = VERSION_SHAPE.sub(" ", text)
    return {float(token) for token in NUMBER.findall(cleaned)}


def measured_numbers(path: str) -> set:
    """The numbers a cited file MEASURES, not the numbers its prose mentions.

    A results file that describes its own history - "the first run recorded 0.18-7.96 s" - holds
    that number as text, and a substring check against the raw file then passes any sentence that
    quotes the old value. That is exactly the fault this guard exists for, so the values are read
    from the structured body: numbers in the JSON, not numbers in a string.
    """
    with open(path, encoding="utf-8") as handle:
        body = json.load(handle)
    held = set()

    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, bool) or node is None:
            return
        elif isinstance(node, (int, float)):
            held.add(float(node))
        # A string is prose, even inside a results file: a file that describes its own history
        # ("the first run recorded 0.18-7.96 s") would otherwise hold the very number a stale
        # sentence quotes, and the check would pass on the fault it exists for. So strings are
        # not read for values.

    walk(body)
    return held


def decimals_in_sentence(sentence: str) -> list:
    """The decimals a sentence states, in order, with version-shaped tokens removed first."""
    cleaned = VERSION_SHAPE.sub(" ", sentence)
    return NUMBER.findall(cleaned)


BLOCK_TAGS = ("<li", "<div", "<p ", "<p>", "<tr", "<figure", "<td", "<h3", "<h2")


def _citing_sentence(text: str, at: int, window: int, name: str = "") -> str:
    """The clause that carries this citation, not the numbers of its neighbours.

    A fixed window either misses the sentence (the page's speed claim sits 539 characters before
    its citation) or sweeps in the figures of the next claim - a 700-character window attributed
    the page's own weight numbers to the benchmark file. The clause is bounded by the markup it
    sits in: the last tag for HTML, the last blank line or full stop for prose.
    """
    start = max(0, at - window)
    window_text = text[start:at]
    boundaries = BLOCK_TAGS if name.endswith(".html") else ("\n\n", ". ")
    cut = max(window_text.rfind(boundary) for boundary in boundaries)
    return window_text[cut + 1:] if cut >= 0 else window_text


def _states_a_held_value(token: str, held: set) -> bool:
    """True when the file holds this value, exactly or rounded to the token's own precision.

    "0.98" in a table against 0.981 in the file is the same number, honestly rounded: the table
    says two decimal places and the file carries three. A different number does not round to it,
    so this keeps the check sharp - 0.97 against 0.981 is still a finding.
    """
    value = float(token)
    if value in held:
        return True
    places = len(token.split(".")[1])
    return any(round(candidate, places) == value for candidate in held)


def value_findings(window: int = 700) -> list:
    """Decimals in the sentence before a citation that the cited file does not hold as a value.

    This is the check the dates cannot make. On 31 December the page quoted "0.18-7.96 s" while
    the file it cited said "0.35-4.92 s", and the page had been written after the file, so the
    dates agreed while the numbers did not.
    """
    findings = []
    for name in documents():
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
            held = measured_numbers(cited)
            sentence = _citing_sentence(text, match.start(), window, name)
            for token in decimals_in_sentence(sentence):
                if _states_a_held_value(token, held):
                    continue
                findings.append((name, rel, token))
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
    for rel in uncovered():
        problems.append("%s cites a results file and is in neither the checked documents nor the "
                        "history list, so nothing is watching its citations" % rel)
    for problem in problems:
        print(problem)
    # The values, not only the dates: a number in the sentence has to be a number the cited file
    # holds. Enforced only because it now passes both directions - nine clean citations and a
    # planted wrong number - which is the condition the report was waiting on.
    for document, rel, token in value_findings():
        problems.append("%s cites %s and states %s, which that file does not hold"
                        % (document, rel, token))
    if problems:
        print("%d problem(s) across %d citation(s)" % (len(problems), len(rows)))
        return 1
    print("cited freshness: %d citation(s) in %d document(s), every one younger than the file it "
          "cites, and every document that cites results is either checked or listed as history"
          % (len(rows), len({row[0] for row in rows})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
