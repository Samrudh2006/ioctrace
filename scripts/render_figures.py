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
BATCHES = "bench/batches"
BATCH_SAMPLE = "bench/batches/2027-01-01/batch.json"
REFUSAL_SAMPLE = "bench/batches/2027-01-01-refusal/batch.json"
CAP_SAMPLE = "bench/batches/2027-01-01-cap/big.txt"
CLI = "ioctrace/cli.py"
BATCH_COST = "results/batch-cost.json"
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


def source_counts() -> tuple:
    """(collectors, sources) read from the source modules, not typed here.

    Public because it is the one place the inventory is counted: scripts/check_source_count.py
    imports this rather than repeating the two regular expressions, so a change to what counts as a
    source changes the number the artefact records and the number the guard compares with it.
    """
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


def batch_payload() -> tuple:
    """(payload, path) for the committed batch sample the page's batch claims are about.

    Named, not guessed. The first version took the newest directory, which was right until a second sample
    existed: the refusal sample then became "the batch sample" and the page's 3 of 3 rows silently became 2 of 2.
    A figure that moves because a directory was added is a figure nobody chose.
    """
    if not os.path.exists(os.path.join(ROOT, BATCH_SAMPLE)):
        return None, ""
    return _load(BATCH_SAMPLE), BATCH_SAMPLE


def batch_sample() -> tuple:
    """(counts, path) for the newest committed batch sample, replayed with the tool's own scorer.

    Public because the page's batch claim and the figure behind it have to come from one replay: the
    rows are recomputed by ioctrace.cli.replay_counts - the same function the CLI prints its replay line
    from - and nothing here is typed.
    """
    payload, rel = batch_payload()
    if payload is None:
        return None, ""
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from ioctrace import cli
    return cli.replay_counts(payload), rel


def batch_sources_asked() -> tuple:
    """(asked, path) - how many sources one indicator of the sample was asked, when every row agrees.

    The number the limits section states. It is read from the row's own basis, not counted here, and a
    sample whose rows disagreed would give None rather than one row's answer standing in for the rest.
    """
    payload, rel = batch_payload()
    if payload is None:
        return None, ""
    asked = set()
    for row in payload.get("rows") or []:
        basis = ((row or {}).get("verdict") or {}).get("basis") or {}
        if "sources_asked" in basis:
            asked.add(int(basis["sources_asked"]))
    if len(asked) != 1:
        return None, rel
    return asked.pop(), rel


def batch_lookups() -> tuple:
    """(lookups, asked, path) - how many of the sources a row asked cost it a request.

    A blocklist's source name ends in "(public download)" because it is a download, not a query, and the
    tool fetches it once for a whole file. Every other source answers per indicator, so a row's request
    cost is its sources minus the lists. Read from the rows' own fields, published only when the rows
    agree.
    """
    payload, rel = batch_payload()
    if payload is None:
        return None, None, ""
    seen = set()
    for row in payload.get("rows") or []:
        fields = ((row or {}).get("evidence") or {}).get("fields") or []
        sources = {f.get("source") for f in fields if isinstance(f, dict) and f.get("source")}
        if sources:
            seen.add((len([x for x in sources if not str(x).endswith("(public download)")]), len(sources)))
    if len(seen) != 1:
        return None, None, rel
    lookups, asked = seen.pop()
    return lookups, asked, rel


def refusal_sample() -> tuple:
    """(decided, total, refused, path) for the committed refusal sample, counted from its rows.

    The per-row honesty claim - a row that could not be decided is kept, not dropped - is a claim about what the
    tool writes when one line of a file is not an indicator at all. This is that run, and the counts come from the
    file rather than from the sentence: a row is decided when its status says so and refused when it does not.
    """
    if not os.path.exists(os.path.join(ROOT, REFUSAL_SAMPLE)):
        return None, None, None, ""
    payload = _load(REFUSAL_SAMPLE)
    rows = payload.get("rows") or []
    decided = [r for r in rows if (r or {}).get("status") == "done"]
    refused = [r for r in rows if (r or {}).get("status") not in ("done", None)]
    return len(decided), len(rows), len(refused), REFUSAL_SAMPLE


def batch_cap() -> tuple:
    """(cap, rows_in_the_refused_file, path) - the row cap read from the code, and the file that hit it.

    The cap is a bound the page states, so it is read from the constant that enforces it rather than typed, and
    the file it refused is committed beside it. Published only when the file really is one row over: a pair that
    does not demonstrate the boundary is not evidence of a boundary.
    """
    if not os.path.exists(os.path.join(ROOT, CAP_SAMPLE)):
        return None, None, ""
    with open(os.path.join(ROOT, CLI), encoding="utf-8") as fh:
        found = re.search(r"^BATCH_LIMIT = (\d+)$", fh.read(), re.M)
    if found is None:
        return None, None, ""
    cap = int(found.group(1))
    with open(os.path.join(ROOT, CAP_SAMPLE), encoding="utf-8") as fh:
        rows = len([line for line in fh if line.strip()])
    if rows != cap + 1:
        return None, None, ""
    return cap, rows, CAP_SAMPLE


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
    # No figure for a bucket with nothing in it: a median over zero indicators is 0, and a page
    # that prints "0.000 s where every source answered" is claiming a measurement it does not
    # have. On 31 December every one of the 75 indicators hit a failing source, so this figure
    # was absent rather than zero.
    if summary["latency_by_source_state"]["every_source_answered"]["indicators"] > 0:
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
    counts, batch_rel = batch_sample()
    if counts and counts["decided"]:
        add_raw("Batch rows replayed to the identical verdict", counts["matched"], batch_rel, ["rows"],
                "of %d decided rows in the committed batch sample, recomputed row by row with no network"
                % counts["decided"])
        add_raw("Batch rows in the sample", counts["decided"], batch_rel, ["rows"],
                "the denominator; a row the batch never decided is counted apart, not here")
    asked, asked_rel = batch_sources_asked()
    if asked:
        add_raw("Sources asked for one indicator in the batch sample", asked, asked_rel, ["rows"],
                "of the sources the tool knows; the rest cover other kinds of indicator, and the case file "
                "names each one it did not read")
    try:
        cost = _load(BATCH_COST)
    except (OSError, ValueError):
        cost = {}
    if cost.get("rounds"):
        # A wall-clock comparison of the same rows run two ways, taken several times because one round of
        # it is a coin toss: the extremes are what the page may state, never one arm's number.
        add_raw("Batch cost, worst round, percent behind", abs(min(r["saving_percent"] for r in cost["rounds"])),
                BATCH_COST, ["rounds"], "the batch was this far behind three processes in its worst round")
        add_raw("Batch cost, best round, percent ahead", max(r["saving_percent"] for r in cost["rounds"]),
                BATCH_COST, ["rounds"], "and this far ahead in its best, on the same rows minutes apart")
        add_raw("Rounds in the batch cost measurement", len(cost["rounds"]), BATCH_COST, ["rounds"],
                "each a full pair of arms; the spread across them is the finding")
    cap_rows, cap_file_rows, cap_rel = batch_cap()
    if cap_rows:
        add_raw("Rows a batch file may hold", cap_rows, CLI, ["BATCH_LIMIT"],
                "read from the constant that enforces it; a file over it is refused before the first request")
        add_raw("Rows in the file the cap refused", cap_file_rows, cap_rel, ["lines"],
                "one row over the cap, refused with both numbers named and no case file written")
    decided_rows, all_rows, refused_rows, refusal_rel = refusal_sample()
    if all_rows:
        add_raw("Rows decided in the refusal sample", decided_rows, refusal_rel, ["rows"],
                "of %d; the row that was not an indicator is kept with its reason rather than dropped"
                % all_rows)
        add_raw("Rows in the refusal sample", all_rows, refusal_rel, ["rows"], "the whole file, one row per line")
        add_raw("Rows refused in the refusal sample", refused_rows, refusal_rel, ["rows"],
                "a refused row still gets its own case file, and the file exits 1")
    lookups, asked_for_row, lookups_rel = batch_lookups()
    if lookups:
        add_raw("Lookups one address costs", lookups, lookups_rel, ["rows"],
                "of the %d sources that row asked; the rest were blocklists downloaded once for the whole file"
                % asked_for_row)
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
    collectors, sources = source_counts()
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
    """The stamp a MEASUREMENT artefact carries: the measurement's own time, from its input.

    This file's numbers describe a capture taken at a moment, so the only honest date on it is that
    moment - `summary["generated_at"]`. `SOURCE_DATE_EPOCH` is deliberately not consulted here: it
    dates a BUILD, and a build variable cannot know when a measurement was taken.

    That is a correction, and it is written down because the first version of this function got it
    backwards. It honoured the epoch "for reproducibility", and this sandbox exports
    `SOURCE_DATE_EPOCH=1641013200` (2022-01-01), so two commits - 1.1.321 and 1.1.322 - carried a
    December 2026 capture dated 2022-01-01. A stamp that is wrong is worse than one that is merely
    unreproducible, and the reproducibility it bought was the ability to be wrong the same way twice.
    """
    return summary["generated_at"]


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
        print("results/figures.json: %d figures, every one with an owning file and key, dated %s "
              "(the measurement's own capture, not this build)"
              % (len(wanted["figures"]), wanted["measurement_generated"]))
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
