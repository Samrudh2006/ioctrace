#!/usr/bin/env python3
"""The latency a capture can be read with, split by whether the sources cooperated.

A single median hides what moved it. The committed capture of 2026-12-27 and the one
taken the next night differ by 2.1 s at the median, and almost all of that is the free
sources' state rather than the collectors: the indicators where every source answered
moved by about 0.2 s, and the ones where a source failed moved by about 1.7 s. Both
numbers can be checked against `rows.csv`, which is why they belong in the summary and
in the README table rather than in a sentence.

A capture also states its own source health and how soon it followed the previous one.
Free keyless sources throttle, and three full captures from one machine in a night is a
plausible cause of its own bad numbers, so a reader needs the interval to discount one.

    python3 bench/derive.py --write     # recompute these blocks in summary.json from rows.csv
    python3 bench/derive.py --check     # fail when summary.json disagrees with rows.csv
"""

from __future__ import annotations

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "scripts"))
import atomic_io  # noqa: E402
import argparse
import csv
import glob
import json
import math
import os
import shutil
import statistics
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")

METHOD_SPLIT = ("same pass, split by whether any source in it failed, timed out or refused; "
                "read against the per-indicator rows in rows.csv")
METHOD_AVAILABILITY = ("counted from rows.csv; a source that refused (429/503), timed out or "
                       "errored counts once per attempt, and a refusal is asked once more before "
                       "its field is reported missing. This counts events, so it is larger than the "
                       "per-source table's failures: the per-row column counts a retry attempt as its "
                       "own event, while the per-source table counts one failure per source per "
                       "indicator - 115 against 100 in this capture. The denominator for the failed "
                       "requests is the 479 requests the per-source table records as asked")


def p95(values: list) -> float:
    """The 95th percentile by nearest rank, which is the definition that cannot invert itself.

    The old expression was `ordered[int(len(ordered) * 0.95) - 1]`, and at two values that is
    index 0 - the *smallest* - so the page published a median of 3.920 s above a p95 of 2.577 s
    for the same two indicators. A percentile below the median it sits beside is not a small
    sample being honest, it is a figure a reader cannot use. Nearest rank takes the ceil of
    0.95 n as the rank, so p95 is never below the median and never below the largest value's
    own position for small n.
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(0.95 * len(ordered)))
    return round(ordered[min(rank, len(ordered)) - 1], 3)


def median(values: list) -> float:
    return round(statistics.median(values), 3)


def skipped(r: dict) -> int:
    """How many sources this indicator was not asked, because the breaker had cooled them."""
    return int(r.get("skipped") or 0)


def latency_by_source_state(rows: list) -> dict:
    # A source that was never asked is not a source that answered. Counting a skipped source as a
    # clean run made 33 indicators read as "every source answered" in the 31 December breaker run,
    # when Cert Spotter had been silenced on 67 of the 75 - the same defect as a denominator that
    # never says what it is a denominator of, one layer down.
    clean = [float(r["seconds"]) for r in rows
             if not int(r["source_errors"] or 0) and not skipped(r)]
    failed = [float(r["seconds"]) for r in rows
              if int(r["source_errors"] or 0) or skipped(r)]

    def block(values):
        return {"indicators": len(values),
                "median": median(values) if values else 0,
                "p95": p95(values) if values else 0}

    return {"every_source_answered": block(clean),
            "a_source_failed_or_refused": block(failed),
            "method": METHOD_SPLIT}


def source_availability(rows: list) -> dict:
    return {"indicators_total": len(rows),
            "indicators_with_an_error": sum(1 for r in rows if int(r["source_errors"] or 0)),
            "source_errors": sum(int(r["source_errors"] or 0) for r in rows),
            # Not asked is not answered: a source the breaker cooled leaves no field and no error,
            # so without this count an indicator with a silenced source is indistinguishable from one
            # where every source cooperated.
            "indicators_with_a_source_not_asked": sum(1 for r in rows if skipped(r)),
            "sources_not_asked": sum(skipped(r) for r in rows),
            "method": METHOD_AVAILABILITY}


def now_stamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def attempts_path(results: str = RESULTS) -> str:
    return os.path.join(results, "attempts.json")


def read_attempts(results: str = RESULTS) -> list:
    path = attempts_path(results)
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def record_attempt(at: str, results: str = RESULTS) -> list:
    """Log that this machine started asking the sources at `at`.

    The interval between committed captures is not the whole story: an aborted attempt
    still hits every free source, and three attempts in one night throttle the third
    without leaving a trace in summary.json. Every invocation logs here, including the
    chunks of one plan, because each chunk queries the sources again.
    """
    entries = read_attempts(results)
    if not any(entry.get("at") == at for entry in entries):
        entries.append({"at": at})
        atomic_io.write_text(attempts_path(results), json.dumps(entries, indent=1) + "\n")
    return entries


def mark_capture(at: str, generated_at: str, results: str = RESULTS,
                 plan_start: str = "") -> list:
    """Say which attempts produced the committed capture, so it is not its own predecessor.

    A plan run in budgeted chunks logs one attempt per chunk, and every chunk queries the
    sources. Marking only the last one left the earlier chunks looking like separate runs:
    the capture of 2026-12-29T02:51:09Z said "1.5 min after the previous attempt from this
    machine" about its own third chunk, which reads as a warning about another run and
    invites a reader to discount a capture that was in fact one plan. With the plan's
    start time, every chunk of it carries this capture's timestamp.
    """
    entries = read_attempts(results)
    for entry in entries:
        if entry.get("at") == at:
            entry["capture"] = generated_at
        elif plan_start and entry.get("at") and entry["at"] >= plan_start \
                and not entry.get("capture"):
            entry["capture"] = generated_at
    atomic_io.write_text(attempts_path(results), json.dumps(entries, indent=1) + "\n")
    return entries


ROOT = os.path.dirname(HERE)


def case_paths(rows: list, root: str = ROOT) -> list:
    """The case files this capture saved, in row order."""
    out = []
    for row in rows:
        rel = (row.get("case") or "").strip()
        if not rel:
            continue
        path = rel if os.path.isabs(rel) else os.path.join(root, rel)
        if os.path.exists(path):
            out.append(path)
    return out


def cited_sources(cases: list) -> dict:
    """Which sources the verdicts in this capture actually rest on.

    A source can answer and never matter, and a source that answered once in seventy-five asks looks
    worthless until a draw contains the four indicators where it was the only evidence - which is what
    the 31 December breaker run showed, at a cost of four detections in fifty. So the page says which
    sources the verdicts here cite, and which answered without being cited, rather than leaving a reader
    to infer that a quiet source is a useless one.
    """
    cited = {}
    answered = set()
    indicators = 0
    for case in cases:
        evidence = case.get("evidence") or {}
        verdict = case.get("verdict") or {}
        indicators += 1
        owners = {field.get("key"): field.get("source") for field in evidence.get("fields") or []}
        answered.update(name for name in owners.values()
                        if name and not str(name).startswith("ioctrace itself"))
        for hit in verdict.get("signals") or []:
            source = owners.get(hit.get("evidence"))
            if source:
                cited[source] = cited.get(source, 0) + 1
    return {"indicators": indicators,
            "sources": [{"source": name, "verdicts": count}
                        for name, count in sorted(cited.items(), key=lambda kv: (-kv[1], kv[0]))],
            "answered_but_never_cited": sorted(answered - set(cited)),
            "method": "each case lists the fields it collected with the source that produced each one, "
                      "and the signals its verdict fired with the field each cites; a source is cited "
                      "when a signal rests on a field it produced"}


def source_reliability(cases: list) -> dict:
    """How often each source answered, per source, from the case files themselves.

    A case file lists every field it collected with the source that produced it, and
    every error it hit. A source counts as answering a case when it produced at least
    one field there, and as failing when the case records an error from it. `asked` is
    the sum, so the rate is over the cases where the source was actually consulted -
    the blocklists are not asked about domains at all, and counting those as misses
    would invent a failure rate.
    """
    tally = {}
    own = 0
    for index, case in enumerate(cases):
        evidence = case.get("evidence") or {}
        fields = evidence.get("fields") or []
        # A field whose key starts with "collector." is ioctrace recording its own
        # deadline, not a source answering. Counting it made the tool look like a
        # thirteenth source beside the twelve named ones.
        own += sum(1 for field in fields if str(field.get("key", "")).startswith("collector."))
        answered = {field.get("source") for field in fields
                    if not str(field.get("key", "")).startswith("collector.")}
        failed = {error.get("source") for error in evidence.get("errors") or []}
        for source in answered | failed:
            if not source:
                continue
            entry = tally.setdefault(source, {"answered": 0, "failed": 0, "asked": set()})
            entry["asked"].add(index)
            if source in answered:
                entry["answered"] += 1
            if source in failed:
                entry["failed"] += 1
    out = []
    for source, entry in tally.items():
        # asked counts cases, not attempts: a source that answered and then refused in the
        # same case was asked once there, and dividing by attempts would understate it
        asked = len(entry["asked"])
        out.append({"source": source, "answered": entry["answered"], "failed": entry["failed"],
                    "asked": asked, "answer_rate": round(entry["answered"] / asked, 3) if asked else 0})
    out.sort(key=lambda item: (-item["asked"], -item["failed"], item["source"]))
    return {"cases": len(cases), "sources": out, "own_fields": own,
            "method": "each case file lists the fields it collected with the source that produced "
                      "each one, and the errors it hit; a source answered a case when it produced a "
                      "field there, failed it when the case records an error from it, and is only "
                      "counted where it was asked"}


def read_cases(paths: list) -> list:
    out = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                out.append(json.load(fh))
        except (OSError, ValueError):
            continue
    return out


def archive_capture(results: str = RESULTS) -> str:
    """Keep the capture that is about to be replaced, so the next one can name it.

    `summary.json` is overwritten by every completed capture, and the interval since the
    previous capture is read from the files on disk. Without this the previous capture
    disappears at the moment the new one needs to name it - the first capture taken
    after this file existed reported 109.3 h against a 38.5 h reality.
    """
    path = os.path.join(results, "summary.json")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as fh:
        stamp = json.load(fh).get("generated_at")
    if not stamp:
        return ""
    target = os.path.join(results, "summary-%s.json" % stamp[:10])
    if os.path.exists(target):
        # One file per day, holding that day's newest capture. It used to hold the day's
        # first: a second capture in one day was never archived, so the capture after it
        # named the morning's run as its predecessor. On 2026-12-29 that read 6.0 h since
        # the previous capture against a 3.4 h reality, because the 23:24 capture of the
        # 28th had been dropped in favour of the 20:49 one.
        try:
            with open(target, encoding="utf-8") as fh:
                archived = json.load(fh).get("generated_at") or ""
        except (OSError, ValueError):
            archived = ""
        if archived >= stamp:
            return target
    shutil.copyfile(path, target)
    return target


def plan_attempts(generated_at: str, results: str = RESULTS) -> list:
    """Every attempt that produced this capture: one, or one per chunk of a plan."""
    return [entry["at"] for entry in read_attempts(results) if entry.get("capture") == generated_at]


def previous_attempt(generated_at: str, results: str = RESULTS) -> str:
    older = [entry["at"] for entry in read_attempts(results)
             if entry.get("at") and entry["at"] < generated_at and entry.get("capture") != generated_at]
    return max(older) if older else ""


def _when(stamp: str):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def previous_capture(generated_at: str, results: str = RESULTS) -> str:
    """The newest capture older than this one, from the summary files on disk."""
    newest = None
    paths = [os.path.join(results, "summary.json")] + sorted(
        glob.glob(os.path.join(results, "summary-*.json")))
    for path in paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                stamp = json.load(fh).get("generated_at")
        except (OSError, ValueError):
            continue
        if not stamp or stamp >= generated_at:
            continue
        if newest is None or stamp > newest:
            newest = stamp
    return newest or ""


def capture(generated_at: str, previous: str, attempt: str = "") -> dict:
    out = {"captured_at": generated_at, "previous_capture_at": previous}
    if previous:
        gap = (_when(generated_at) - _when(previous)).total_seconds() / 3600.0
        out["hours_since_previous"] = round(gap, 1)
    if attempt:
        out["previous_attempt_at"] = attempt
        out["minutes_since_previous_attempt"] = round(
            (_when(generated_at) - _when(attempt)).total_seconds() / 60.0, 1)
    return out


def apply(summary: dict, rows: list, results: str = RESULTS) -> dict:
    """Add the derived blocks to a summary. Nothing here is typed by hand."""
    summary["latency_by_source_state"] = latency_by_source_state(rows)
    summary["source_availability"] = source_availability(rows)
    cases_read = read_cases(case_paths(rows, results and ROOT))
    summary["source_reliability"] = source_reliability(cases_read)
    summary["cited_sources"] = cited_sources(cases_read)
    summary["capture"] = capture(summary["generated_at"],
                                 previous_capture(summary["generated_at"], results),
                                 previous_attempt(summary["generated_at"], results))
    # How the capture was taken: one run, or a plan in budgeted chunks. A chunked capture
    # queried the sources once per chunk, which a reader deserves to see beside the
    # interval from the last capture.
    chunks = plan_attempts(summary["generated_at"], results)
    if len(chunks) > 1:
        summary["capture"]["plan_chunks"] = len(chunks)
        summary["capture"]["last_chunk_at"] = max(chunks)
    return summary


def read_rows(path: str = os.path.join(RESULTS, "rows.csv")) -> list:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update summary.json from rows.csv")
    parser.add_argument("--check", action="store_true", help="fail when they disagree")
    args = parser.parse_args()
    summary_path = os.path.join(RESULTS, "summary.json")
    with open(summary_path, encoding="utf-8") as fh:
        summary = json.load(fh)
    rows = read_rows()
    before = {k: summary.get(k) for k in
              ("latency_by_source_state", "source_availability", "source_reliability",
               "cited_sources", "capture")}
    updated = apply(json.loads(json.dumps(summary)), rows)
    after = {k: updated[k] for k in before}
    if args.check:
        if before != after:
            print("summary.json's latency split, source availability or capture interval "
                  "disagree with rows.csv; run python3 bench/derive.py --write")
            return 1
        print("summary.json agrees with rows.csv: %d indicators, %d with a failing source, "
              "%d source errors, capture %s after %s"
              % (after["source_availability"]["indicators_total"],
                 after["source_availability"]["indicators_with_an_error"],
                 after["source_availability"]["source_errors"],
                 after["capture"]["captured_at"], after["capture"].get("previous_capture_at") or "none"))
        return 0
    if args.write:
        changed = before != after
        summary.update(after)
        atomic_io.write_text(summary_path, json.dumps(summary, indent=2) + "\n")
        print("summary.json %s" % ("updated" if changed else "already current"))
        return 0
    print(json.dumps(after, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
