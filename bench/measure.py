#!/usr/bin/env python3
"""Measurement harness for IOCTrace.

Produces the numbers the README quotes, all from live data, with the sample and
the method written next to them:

  * provenance coverage      - share of emitted fields carrying source URL + fetch time
  * replay determinism       - the saved verdict recomputed from the saved fields
  * path completeness        - share of indicators taken from a public blocklist
                               that the matching path actually flags
  * false positives          - share of real, popular domains the verdict flags
  * latency                  - wall-clock seconds per indicator

Run:  python3 bench/measure.py --sample 25
Out:  bench/results/summary.json, bench/results/rows.csv, bench/results/cases/*.json
"""

from __future__ import annotations

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "scripts"))
import atomic_io  # noqa: E402
import argparse
import csv
import io
import json
import os
import random
import statistics
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from ioctrace.cli import enrich, save_case  # noqa: E402
from ioctrace.score import evaluate  # noqa: E402
from ioctrace.sources import blocklists  # noqa: E402

RESULTS = os.path.join(HERE, "results")
CASES = os.path.join(RESULTS, "cases")
TRANC0_URL = "https://tranco-list.eu/top-1m.csv.zip"
FLAG_BANDS = {"suspicious", "high", "critical"}


def _cached_list(spec_key: str, url: str, name: str) -> str:
    spec = next(s for s in blocklists.LISTS if s.key == spec_key)
    payload = blocklists._fetch_list(spec, timeout=60, refresh=False)
    return payload["text"]


def positive_sample(count: int) -> list[tuple[str, str]]:
    """(indicator, label_source) drawn from two public hostile lists."""
    picks: list[tuple[str, str]] = []
    seen: set[str] = set()

    openphish = _cached_list("openphish", "https://openphish.com/feed.txt", "OpenPhish")
    hosts = []
    for line in openphish.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        host = line.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
        if host and host not in seen:
            hosts.append(host)
            # the feed lists one host under several paths; without this the same
            # indicator is drawn twice and the sample of 25 covers 24 names
            seen.add(host)
    random.Random(20261224).shuffle(hosts)
    for host in hosts[: count]:
        seen.add(host)
        picks.append((host, "openphish"))

    army = _cached_list("phishing_army", "https://phishing.army/download/phishing_army_blocklist_extended.txt",
                        "Phishing Army")
    army_hosts = []
    for line in army.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        host = line.split()[0].lower().lstrip("*.")
        if host and "." in host and host not in seen:
            army_hosts.append(host)
    random.Random(20261225).shuffle(army_hosts)
    for host in army_hosts[: count]:
        seen.add(host)
        picks.append((host, "phishing_army"))
    return picks


def benign_sample(count: int) -> list[str]:
    """Real popular domains from the Tranco top-1M list."""
    cache = os.path.join(blocklists.cache_dir(), "tranco-top-1m.csv")
    if not os.path.exists(cache):
        zip_path = cache + ".zip"
        if not os.path.exists(zip_path):
            print("downloading Tranco top-1M ...", file=sys.stderr)
            urllib.request.urlretrieve(TRANC0_URL, zip_path)
        with zipfile.ZipFile(zip_path) as archive:
            name = archive.namelist()[0]
            with archive.open(name) as fh, open(cache, "wb") as out:
                out.write(fh.read())
    rows = []
    with open(cache, encoding="utf-8") as fh:
        for line in fh:
            parts = line.strip().split(",")
            if len(parts) == 2 and parts[0].isdigit():
                rows.append(parts[1])
                if len(rows) >= 100_000:
                    break
    rng = random.Random(20261224)
    return rng.sample(rows, count)


def run_one(indicator: str, label: str, source: str, timeout: int) -> dict:
    started = time.time()
    ev, verdict = enrich(indicator, timeout=timeout, lists=True)
    elapsed = time.time() - started
    slug = "".join(ch if ch.isalnum() or ch in ".-" else "_" for ch in indicator)[:80]
    case_path = os.path.join(CASES, f"{label}-{slug}.json")
    save_case(case_path, ev, verdict)
    coverage = ev.coverage()
    return {
        "indicator": indicator,
        "label": label,
        "label_source": source,
        "kind": ev.kind,
        "score": verdict["score"],
        "band": verdict["band"],
        "flagged": verdict["band"] in FLAG_BANDS,
        "signals": ",".join(hit["id"] for hit in verdict["signals"]),
        "fields": coverage["fields"],
        "fields_with_provenance": coverage["with_provenance"],
        "source_errors": len(ev.errors),
        # A source the breaker cooled leaves no field and no error, so without this the row cannot
        # tell "every source answered" from "one was never asked".
        "skipped": sum(1 for field in ev.fields if str(field.key).endswith(".skipped")),
        "seconds": round(elapsed, 3),
        "case": os.path.relpath(case_path, ROOT),
    }


def usable_progress(progress: dict, root: str = ROOT) -> dict:
    """The progress entries whose case file is still on disk.

    A resumed run reads each saved case back to replay it, so an entry pointing at a case
    that is gone is not progress - it is a crash waiting at the replay step. Found by
    running a budgeted run after the cases directory had been cleaned: the harness died
    with FileNotFoundError instead of re-evaluating the indicator. An entry with no case
    path at all (an indicator that errored) is kept, because there is nothing to replay.
    """
    kept = {}
    for indicator, row in (progress or {}).items():
        case = (row or {}).get("case") or ""
        if case and not os.path.exists(os.path.join(root, case)):
            continue
        kept[indicator] = row
    return kept


def clear_progress(results: str = RESULTS) -> list:
    """A finished plan leaves nothing to resume.

    Found on 2026-12-29: progress.json survived a completed plan, so the next run found
    all 75 indicators already done, replayed them without making a single request, and
    wrote a "capture" with a fresh timestamp - a measurement that measured nothing, which
    the README would have quoted as a new one. A completed run removes it, along with the
    partial files a stopped chunk left beside it.
    """
    removed = []
    for name in ("progress.json", "plan.json", "summary.partial.json", "rows.partial.csv"):
        path = os.path.join(results, name)
        if os.path.exists(path):
            os.remove(path)
            removed.append(name)
    return removed


def output_paths(complete: bool) -> tuple:
    """Where this run's summary and rows go.

    A run that stopped at its time budget is not a measurement, and writing it to
    `summary.json` makes it look like one: the README, FACTS.md and every renderer read
    that file, so a partial run would quietly replace a 75-indicator measurement with
    whatever it reached before the budget ran out. A partial run writes beside it instead,
    and the next run resumes from `progress.json` and writes the real files when the plan
    is complete.
    """
    if complete:
        return os.path.join(RESULTS, "summary.json"), os.path.join(RESULTS, "rows.csv")
    return (os.path.join(RESULTS, "summary.partial.json"),
            os.path.join(RESULTS, "rows.partial.csv"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=25,
                        help="indicators per class (positives from each list, and benign)")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--budget", type=int, default=100,
                        help="stop starting new indicators after this many seconds (the run resumes)")
    args = parser.parse_args()

    os.makedirs(CASES, exist_ok=True)
    rows: list[dict] = []

    positives = positive_sample(args.sample)
    benign = benign_sample(args.sample)
    plan = [(ind, "malicious", src) for ind, src in positives] + \
           [(ind, "benign", "tranco-top-1m") for ind in benign]

    progress_path = os.path.join(RESULTS, "progress.json")
    plan_path = os.path.join(RESULTS, "plan.json")
    progress: dict = {}
    if os.path.exists(progress_path):
        with open(progress_path, encoding="utf-8") as fh:
            progress = json.load(fh)

    before = len(progress)
    progress = usable_progress(progress)
    # Every invocation asks the free sources again, so every invocation is logged: an
    # aborted attempt still throttles the next one, and the committed capture states how
    # soon it followed the last attempt on this machine (bench/derive.py).
    from derive import mark_capture, now_stamp, record_attempt  # noqa: PLC0415
    attempt_at = now_stamp()
    record_attempt(attempt_at, RESULTS)
    # When this plan started, so a plan run in chunks can be marked as one capture rather
    # than as several attempts that each look like a separate run from this machine.
    plan_start = ""
    if os.path.exists(plan_path):
        with open(plan_path, encoding="utf-8") as fh:
            plan_start = json.load(fh).get("started_at", "")
    else:
        plan_start = attempt_at
        atomic_io.write_text(plan_path, json.dumps({"started_at": plan_start}, indent=1) + "\n")
    dropped = before - len(progress)
    print(f"evaluating {len(plan)} indicators ({len(positives)} listed, {len(benign)} benign), "
          f"{len(progress)} already done"
          + (f", {dropped} dropped because their case file is gone and they will be re-evaluated" if dropped else ""),
          file=sys.stderr)
    started_at = time.time()
    for index, (indicator, label, source) in enumerate(plan, 1):
        if indicator in progress:
            continue
        if time.time() - started_at > args.budget:
            print(f"budget reached, {len(progress)} of {len(plan)} done - run again to resume", file=sys.stderr)
            break
        try:
            row = run_one(indicator, label, source, args.timeout)
        except Exception as exc:  # noqa: BLE001
            row = {"indicator": indicator, "label": label, "label_source": source,
                   "kind": "error", "score": 0, "band": "error", "flagged": False,
                   "signals": "", "fields": 0, "fields_with_provenance": 0,
                   "source_errors": 1, "skipped": 0, "seconds": 0, "case": "",
                   "error": str(exc)[:200]}
        progress[indicator] = row
        atomic_io.write_text(progress_path, json.dumps(progress, indent=1))
        print(f"  [{index}/{len(plan)}] {label:<9} {row['band']:<11} {row['score']:>3}  {indicator}",
              file=sys.stderr)

    rows = [progress[ind] for ind, _, _ in plan if ind in progress]

    # Replay every saved case offline and confirm the verdict follows from the fields.
    replay_matches = 0
    replay_checked = 0
    for row in rows:
        if not row["case"]:
            continue
        path = os.path.join(ROOT, row["case"])
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        from ioctrace.evidence import Evidence

        again = evaluate(Evidence.from_dict(payload["evidence"]))
        stored = payload["verdict"]
        replay_checked += 1
        if again["score"] == stored["score"] and again["band"] == stored["band"] and \
                [s["id"] for s in again["signals"]] == [s["id"] for s in stored["signals"]]:
            replay_matches += 1

    total_fields = sum(r["fields"] for r in rows)
    prov_fields = sum(r["fields_with_provenance"] for r in rows)
    malicious = [r for r in rows if r["label"] == "malicious"]
    benign_rows = [r for r in rows if r["label"] == "benign"]
    durations = [r["seconds"] for r in rows if r["seconds"]]

    def rate(part: int, whole: int) -> float:
        return round(part / whole, 4) if whole else 0.0

    summary = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "sample": {
            "malicious_total": len(malicious),
            "malicious_by_source": {
                src: sum(1 for r in malicious if r["label_source"] == src)
                for src in sorted({r["label_source"] for r in malicious})
            },
            "benign_total": len(benign_rows),
            "benign_source": "Tranco top-100k of the top-1M list, uniform random sample, seed 20261224",
            "positive_selection": "hosts drawn from the OpenPhish feed and the Phishing Army blocklist, "
                                  "uniform random sample, seeds 20261224/20261225",
        },
        "provenance": {
            "fields": total_fields,
            "fields_with_provenance": prov_fields,
            "coverage": rate(prov_fields, total_fields),
            "method": "a field counts as covered when it has a non-empty key, source name, source URL "
                      "and UTC fetch timestamp; the evidence model refuses to create a field without them",
        },
        "replay": {
            "cases": replay_checked,
            "matched": replay_matches,
            "rate": rate(replay_matches, replay_checked),
            "method": "each saved case is reloaded from disk and re-scored from its fields alone "
                      "(no network); score, band and the ordered signal list must match the stored verdict",
        },
        "detection": {
            "malicious_flagged": sum(1 for r in malicious if r["flagged"]),
            "malicious_rate": rate(sum(1 for r in malicious if r["flagged"]), len(malicious)),
            "benign_flagged": sum(1 for r in benign_rows if r["flagged"]),
            "benign_rate": rate(sum(1 for r in benign_rows if r["flagged"]), len(benign_rows)),
            "method": "an indicator counts as flagged when the band is suspicious, high or critical; "
                      "the malicious set measures whether the matching path works end to end, the benign "
                      "set measures how often a real popular domain is flagged",
        },
        "latency_seconds": {
            "median": round(statistics.median(durations), 3) if durations else 0,
            "p95": round(sorted(durations)[int(len(durations) * 0.95) - 1], 3) if durations else 0,
            "max": round(max(durations), 3) if durations else 0,
            "method": "wall clock for one full run of every keyless collector on one indicator, "
                      "with the blocklists already cached locally",
        },
        "source_errors": sum(r["source_errors"] for r in rows),
    }

    # The split, the source health and the capture interval are derived from the same rows
    # the table is built from, so a capture can be read for what moved it (bench/derive.py).
    from derive import apply as derive_apply, archive_capture, mark_capture  # noqa: PLC0415
    complete = len(rows) == len(plan)
    if complete:
        clear_progress(RESULTS)
        archive_capture(RESULTS)
        mark_capture(attempt_at, summary["generated_at"], RESULTS, plan_start=plan_start)
    derive_apply(summary, rows, RESULTS)

    summary_path, rows_path = output_paths(complete)
    if not complete:
        summary["partial"] = {
            "indicators_done": len(rows),
            "indicators_planned": len(plan),
            "note": "this run stopped at its --budget before every indicator was evaluated; it is not a "
                    "measurement and it did not replace summary.json. Run again to resume.",
        }
    atomic_io.write_text(summary_path, json.dumps(summary, indent=2) + "\n")
    columns = ["indicator", "label", "label_source", "kind", "score", "band", "flagged",
               "signals", "fields", "fields_with_provenance", "source_errors", "skipped", "seconds",
               "case", "error"]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    # Not newline="": that argument replaces every newline in the text, and an empty one deletes them
    # all, which is how 1.1.368 committed a rows.csv that was one 12 KB line with the header's last
    # column glued to the first indicator.
    atomic_io.write_text(rows_path, buffer.getvalue())

    print(json.dumps(summary, indent=2))
    if not complete:
        print(f"partial run: {len(rows)} of {len(plan)} indicators, written to {os.path.basename(summary_path)}; "
              f"summary.json was left alone. Run again to resume.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
