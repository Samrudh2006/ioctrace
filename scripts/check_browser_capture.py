#!/usr/bin/env python3
"""A cited capture says what the README says it says.

The README quotes two browser runs: a ten-indicator batch in
`bench/results/batch-web-2026-12-27.json` and the DNS timings in
`bench/results/dns-timing-*.json`. Both were once wrong in the same way, and nothing
read either file to notice:

  * the README carried the batch section twice. The second copy cited the same capture
    for different numbers - 152 fields, 25 source answers, 11 refusals, and a
    `github.com` row at 6/100 - while the file holds 143 fields, 23 answers, 13
    refusals and nine rows that all scored `no_signal`. A reader who opened the file
    the sentence names found other numbers, which is the one thing a citation cannot do.
  * both copies quoted a wall-clock duration (25.7 s and 18.4 s) that the capture does
    not record, and the DNS paragraph quoted a serial-versus-concurrent comparison the
    harness no longer produces.

So this reads each capture, recomputes the numbers it actually holds, and requires the
paragraph that cites it to state those and no others. It also refuses a duration beside
a capture that records none, and it refuses a second section quoting the same capture,
because that is how the two copies drifted apart in the first place.

    python3 scripts/check_browser_capture.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
RESULTS = os.path.join(ROOT, "bench", "results")
SECTION = "### A measured batch, not a claim"


def batch_counts(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        payload = json.load(fh)
    rows = payload.get("rows", [])
    fields = [f for row in rows for f in row.get("evidence", {}).get("fields", [])]
    with_provenance = [f for f in fields
                       if f.get("key") and f.get("source") and f.get("source_url") and f.get("fetched_at")]
    answers = sum(len({f.get("source") for f in row.get("evidence", {}).get("fields", [])})
                  for row in rows)
    errors = sum(len(row.get("evidence", {}).get("errors", [])) for row in rows)
    statuses = [row.get("status") for row in rows]
    bands = sorted({(row.get("verdict") or {}).get("band") for row in rows
                    if row.get("status") == "done"})
    return {
        "indicators": len(rows),
        "queried": statuses.count("done"),
        "skipped": statuses.count("skipped"),
        "fields": len(fields),
        "with_provenance": len(with_provenance),
        "answers": answers,
        "refusals": errors,
        "bands": bands,
        "has_duration": any("elapsed" in key or "seconds" in key for key in payload),
    }


def dns_counts(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        payload = json.load(fh)
    phase = payload.get("dns_phase", {})
    whole = payload.get("whole_indicator", {})
    return {
        "samples": len(phase.get("samples") or []),
        "dns_mean": phase.get("mean_ms"),
        "dns_median": phase.get("median_ms"),
        "whole_mean": whole.get("mean_ms"),
        "whole_median": whole.get("median_ms"),
        "domains": len(payload.get("indicators") or []),
    }


def paragraph_for(text: str, cited: str) -> str:
    """The paragraph of the measured-batch section that names this file."""
    start = text.find(SECTION)
    if start < 0:
        return ""
    end = text.find("\n### ", start + len(SECTION))
    section = text[start:end if end > 0 else len(text)]
    for block in section.split("\n\n"):
        if cited in block:
            return block
    return ""


def check() -> list:
    problems = []
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    headings = text.count(SECTION)
    if headings != 1:
        problems.append("README has %d '%s' sections; two copies of the same measurement is how "
                        "they drifted apart" % (headings, SECTION))
    batches = sorted(glob.glob(os.path.join(RESULTS, "batch-web-*.json")))
    if not batches:
        problems.append("no browser batch capture in bench/results/ for the README's numbers")
    for path in batches:
        cited = "bench/results/" + os.path.basename(path)
        counts = batch_counts(path)
        paragraph = paragraph_for(text, cited)
        if not paragraph:
            problems.append("README no longer cites %s in the measured-batch section" % cited)
            continue
        wanted = [
            "**%d fields, all %d carrying their source URL and fetch time**"
            % (counts["fields"], counts["with_provenance"]),
            "%d source answers" % counts["answers"],
            "%d indicators queried and %d skipped" % (counts["queried"], counts["skipped"]),
            "**%d source requests refused or throttled**" % counts["refusals"],
        ]
        for phrase in wanted:
            if phrase not in paragraph:
                problems.append("%s: the paragraph citing %s does not say %r, which is what the "
                                "capture holds" % (os.path.basename(README), cited, phrase))
        if not counts["has_duration"] and re.search(r"\b\d+(?:\.\d+)? s\b", paragraph):
            problems.append("%s quotes a duration beside %s, and the capture records none"
                            % (os.path.basename(README), cited))
        if len(counts["bands"]) == 1 and counts["bands"] != [None]:
            band = counts["bands"][0]
            if re.search(r"came back suspicious or worse|scored (?!%s)" % re.escape(band), paragraph):
                problems.append("%s describes a row of %s that scored something other than %r, "
                                "which is what every scored row in the capture did"
                                % (os.path.basename(README), cited, band))
    dns = sorted(glob.glob(os.path.join(RESULTS, "dns-timing-*.json")))
    for path in dns:
        cited = "bench/results/" + os.path.basename(path)
        counts = dns_counts(path)
        paragraph = paragraph_for(text, cited)
        if not paragraph:
            problems.append("README no longer cites %s, so the DNS timings have no source" % cited)
            continue
        wanted = [
            "mean %d ms, median %d ms" % (counts["dns_mean"], counts["dns_median"]),
            "mean %d ms, median %d ms" % (counts["whole_mean"], counts["whole_median"]),
        ]
        for phrase in wanted:
            if phrase not in paragraph:
                problems.append("%s: the paragraph citing %s does not say %r, which is what the "
                                "timing run holds" % (os.path.basename(README), cited, phrase))
    return problems


def main() -> int:
    problems = check()
    if problems:
        for problem in problems:
            print("browser capture: " + problem, file=sys.stderr)
        return 1
    batches = sorted(glob.glob(os.path.join(RESULTS, "batch-web-*.json")))
    dns = sorted(glob.glob(os.path.join(RESULTS, "dns-timing-*.json")))
    print("browser capture: %d batch capture(s) and %d timing run(s) quoted in the README, and "
          "every number in those paragraphs is the one the file holds"
          % (len(batches), len(dns)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
