#!/usr/bin/env python3
"""Write results/figures.json: every figure this tool publishes, with its owner.

A citation reads this file at HEAD. A commit is provenance, not the gate, so a
figure names the file it lives in and the key inside that file, and nothing else.

    python3 scripts/render_figures.py --write    # regenerate from the owning files
    python3 scripts/render_figures.py --check    # fail when the published file disagrees

Every entry is {name, value, file, keys, computed, note, derivable}:
  value       what the documents print
  file, keys  where the number lives, as a path inside that file
  computed    the same number read from the owner now - the guard compares this to
              value, so a published figure that has drifted from its file is a red
              check rather than a sentence nobody re-read
  derivable   false when the number has no single field to read (a directory count,
              a count of code), and the note says what it is counted from instead

`--check` regenerates the whole file in memory and compares it to the committed
one, so it fails on a stale value, a missing figure and a hand-edited one alike.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import atomic_io

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "figures.json")
SUMMARY = "bench/results/summary.json"
BOUNDS = "bounds.json"
CASES = "bench/results/cases"
SOURCES = "ioctrace/sources"

COMMENT = ("Every figure this tool publishes, with the file it lives in and the key inside it. "
           "A citation reads this file at HEAD; a commit is provenance, not the gate.")


def _load(rel: str):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def _walk(data, path: str):
    node = data
    for part in path.split("."):
        if isinstance(node, list):
            node = node[int(part)]
        else:
            node = node[part]
    return node


def _source_counts() -> tuple:
    """(collectors, sources) read from the source modules, not typed here."""
    collectors, sources = 0, set()
    for name in sorted(os.listdir(os.path.join(ROOT, SOURCES))):
        if not name.endswith(".py") or name in ("__init__.py", "base.py"):
            continue
        collectors += 1
        with open(os.path.join(ROOT, SOURCES, name), encoding="utf-8") as fh:
            text = fh.read()
        sources.update(re.findall(r'^[A-Z_]*SOURCE = "([^"]+)"', text, re.M))
        sources.update(re.findall(r'"((?:OpenPhish|Phishing Army|Spamhaus|Feodo|Tor exit)[^"]*)"', text))
    return collectors, len(sources)


def figures() -> list:
    summary = _load(SUMMARY)
    out = []

    def add(name, file, keys, note, derivable=True, hub=""):
        if derivable:
            computed = _walk(_load(file), keys[0])
        else:
            computed = None
        entry = {"name": name, "value": _display(computed), "file": file, "keys": list(keys),
                 "computed": computed, "note": note, "derivable": derivable}
        if hub:
            # The hub's own label for this figure, where it has one. Only figures the hub
            # already names carry it, and it is never invented to fill a gap.
            entry["hub_name"] = hub
        out.append(entry)

    def add_raw(name, value, file, keys, note, derivable=False):
        out.append({"name": name, "value": _display(value), "file": file, "keys": list(keys),
                    "computed": value, "note": note, "derivable": derivable})

    add("Listed malicious indicators flagged", SUMMARY, ["detection.malicious_flagged"],
        "of %d indicators drawn from OpenPhish and the Phishing Army blocklist"
        % summary["sample"]["malicious_total"], hub="Malicious flagged")
    add("Listed malicious indicators in the sample", SUMMARY, ["sample.malicious_total"],
        "the denominator the figure above is measured against")
    add("Popular domains flagged", SUMMARY, ["detection.benign_flagged"],
        "of %d Tranco top-100k domains; this is the false-positive rate" % summary["sample"]["benign_total"],
        hub="Benign flagged")
    add("Popular domains in the sample", SUMMARY, ["sample.benign_total"], "the false-positive denominator")
    add("Saved cases replaying to the identical verdict", SUMMARY, ["replay.matched"],
        "of %d saved case files, recomputed from their fields with no network" % summary["replay"]["cases"],
        hub="Saved cases re-scored identically")
    add("Saved cases replayed", SUMMARY, ["replay.cases"], "every case in the committed capture")
    add("Fields carrying provenance", SUMMARY, ["provenance.fields_with_provenance"],
        "of %d fields; a field without a source, URL and UTC fetch time cannot be created"
        % summary["provenance"]["fields"])
    add("Fields in the capture", SUMMARY, ["provenance.fields"], "every field collected")
    add("Median latency, every indicator", SUMMARY, ["latency_seconds.median"],
        "seconds for one full pass of every keyless collector, blocklists cached")
    add("p95 latency", SUMMARY, ["latency_seconds.p95"], "seconds; the tail is dead hosts and refusals")
    add("Slowest indicator", SUMMARY, ["latency_seconds.max"], "seconds")
    add("Median latency where every source answered", SUMMARY,
        ["latency_by_source_state.every_source_answered.median"],
        "seconds, over the %d indicators where no source failed, timed out or refused"
        % summary["latency_by_source_state"]["every_source_answered"]["indicators"])
    add("Median latency where a source failed or refused", SUMMARY,
        ["latency_by_source_state.a_source_failed_or_refused.median"],
        "seconds, over the %d indicators where at least one did"
        % summary["latency_by_source_state"]["a_source_failed_or_refused"]["indicators"])
    add("Source errors in the capture", SUMMARY, ["source_availability.source_errors"],
        "failures, timeouts and refusals, counted per attempt; a collector that is abandoned "
        "at its deadline counts once, and a refusal is asked once more before it is counted",
        hub="Collector errors in the run")
    add("Indicators that hit a failing source", SUMMARY, ["source_availability.indicators_with_an_error"],
        "of %d indicators" % summary["source_availability"]["indicators_total"])
    add("Indicators in the capture", SUMMARY, ["source_availability.indicators_total"], "the sample size")
    add("Capture taken at", SUMMARY, ["capture.captured_at"], "UTC, the committed measurement")
    add("Hours since the previous capture", SUMMARY, ["capture.hours_since_previous"],
        "a capture taken soon after another sees more throttling")
    for item in summary["source_reliability"]["sources"]:
        index = summary["source_reliability"]["sources"].index(item)
        add("Answer rate: %s" % item["source"], SUMMARY,
            ["source_reliability.sources.%d.answer_rate" % index],
            "of the %d cases it was asked; %d answered, %d failed"
            % (item["asked"], item["answered"], item["failed"]))

    bounds = _load(BOUNDS)
    add_raw("Bounds stated", len(bounds if isinstance(bounds, list) else bounds.get("bounds", bounds)),
            BOUNDS, ["len"], "each with what happens when it is hit, in BOUNDS.md")
    add_raw("Saved case files on disk",
            len([n for n in os.listdir(os.path.join(ROOT, CASES)) if n.endswith(".json")]),
            CASES, ["count"], "every one a captured live run, not a fixture")
    collectors, sources = _source_counts()
    add_raw("Collectors", collectors, SOURCES, ["count"],
            "collector modules, each a plain HTTPS or DNS request with no credential")
    add_raw("Sources", sources, SOURCES, ["count"],
            "distinct third-party sources those collectors read; counted from the modules")
    return out


def _display(value) -> str:
    if isinstance(value, float):
        return ("%.3f" % value).rstrip("0").rstrip(".")
    return "" if value is None else str(value)


def measurement_stamp(summary: dict) -> str:
    """The stamp this file carries, and where it comes from.

    It is the capture time of the measurement the figures describe, which is what a reader needs: the
    figures are that capture's numbers, so the file is dated by the capture rather than by the minute
    the renderer ran. Nothing here reads the wall clock, so two renders of one tree are byte-identical
    - a property this repository needs, because every build stamps it and a clock would make the stamp
    differ from itself on every run.

    `SOURCE_DATE_EPOCH` is honoured when it is set, which is the standard way to ask a build for a
    reproducible stamp. A malformed value is refused rather than ignored: a build that says "be
    reproducible" and is silently stamped from somewhere else is worse than one that never offered.
    """
    raw = os.environ.get("SOURCE_DATE_EPOCH")
    if raw is None or raw == "":
        return summary["generated_at"]
    if not raw.strip().isdigit():
        raise SystemExit("render_figures: SOURCE_DATE_EPOCH is %r, which is not a whole number of "
                         "seconds since the epoch. Refusing to ignore it and stamp this file from "
                         "somewhere else - unset it, or give it a number." % raw)
    from datetime import datetime, timezone
    return datetime.fromtimestamp(int(raw), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build() -> dict:
    with open(os.path.join(ROOT, "ioctrace", "__init__.py"), encoding="utf-8") as fh:
        version = re.search(r'__version__ = "([^"]+)"', fh.read()).group(1)
    summary = _load(SUMMARY)
    return {"_comment": COMMENT, "tool": "ioctrace", "version": version,
            "measurement_generated": measurement_stamp(summary), "figures": figures()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate results/figures.json")
    parser.add_argument("--check", action="store_true", help="fail when it disagrees with the owners")
    args = parser.parse_args()
    wanted = build()
    text = json.dumps(wanted, indent=1) + "\n"
    if args.write:
        atomic_io.write_text(OUT, text)
        print("results/figures.json: %d figures, every one with an owning file and key"
              % len(wanted["figures"]))
        return 0
    if args.check:
        if not os.path.exists(OUT):
            print("results/figures.json is missing; run python3 scripts/render_figures.py --write",
                  file=sys.stderr)
            return 1
        with open(OUT, encoding="utf-8") as fh:
            published = json.load(fh)
        if published == wanted:
            print("results/figures.json: %d figures agree with the files that own them"
                  % len(wanted["figures"]))
            return 0
        by_name = {entry["name"]: entry for entry in published.get("figures", [])}
        problems = []
        for entry in wanted["figures"]:
            old = by_name.get(entry["name"])
            if old is None:
                problems.append("%r is published nowhere" % entry["name"])
            elif old.get("value") != entry["value"] or old.get("computed") != entry["computed"]:
                problems.append("%r publishes %s; %s says %s"
                                % (entry["name"], old.get("value"), entry["file"], entry["value"]))
        for name in sorted(set(by_name) - {entry["name"] for entry in wanted["figures"]}):
            problems.append("%r is published and no owner produces it" % name)
        for key in ("tool", "version", "measurement_generated"):
            if published.get(key) != wanted.get(key):
                problems.append("%s is %r; the repository says %r"
                                % (key, published.get(key), wanted.get(key)))
        for problem in problems[:20]:
            print("figures: " + problem, file=sys.stderr)
        return 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
