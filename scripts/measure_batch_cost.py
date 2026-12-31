#!/usr/bin/env python3
"""What a batch costs in wall clock, measured against the same rows run one process each.

The batch exists because a SOC analyst triages a file of indicators, and the honest question about it is
whether one process is faster than a shell loop. It is not much faster, and the page says so: this measures
both ways over the same rows and writes what it saw, so the sentence on the page is a measurement with a date
rather than a claim about architecture.

    python3 scripts/measure_batch_cost.py --write    # run both ways and record it
    python3 scripts/measure_batch_cost.py            # run both ways, print, record nothing

Both arms run the real command line against real sources, so each run makes real requests: three rows, twice.
The rows come from the committed batch sample, so the two arms score the same indicators in the same order.
A wall-clock number measured twice can move, so the artefact carries the time it was taken and both arms'
raw seconds, and the page states what was measured rather than a speed claim.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

import atomic_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "bench", "batches", "2027-01-01", "inds.txt")
OUT = os.path.join(ROOT, "results", "batch-cost.json")


def indicators() -> list:
    with open(SAMPLE, encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip()]


def one_process_each(rows: list, work: str) -> float:
    """Three indicators, three CLI processes, each writing its own case file."""
    started = time.monotonic()
    for index, indicator in enumerate(rows, 1):
        done = subprocess.run([sys.executable, "-m", "ioctrace", indicator,
                               "--save", os.path.join(work, "one-%02d.json" % index)],
                              cwd=ROOT, capture_output=True, text=True)
        if done.returncode != 0:
            raise SystemExit("single-row run failed on %s (exit %d): %s"
                             % (indicator, done.returncode, done.stderr.strip()[:300]))
    return time.monotonic() - started


def one_process_for_the_file(rows: list, work: str) -> float:
    """The same indicators in one process, one case file per row."""
    started = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "ioctrace", "--file", SAMPLE,
                           "--save-dir", os.path.join(work, "rows")],
                          cwd=ROOT, capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit("batch run failed (exit %d): %s" % (done.returncode, done.stderr.strip()[:300]))
    return time.monotonic() - started


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="record the measurement in results/batch-cost.json")
    parser.add_argument("--rounds", type=int, default=2,
                        help="how many times to run both arms; one round of a wall-clock number is a coin toss")
    args = parser.parse_args(argv)

    rows = indicators()
    rounds = []
    for index in range(args.rounds):
        with tempfile.TemporaryDirectory() as work:
            separate = one_process_each(rows, work)
            together = one_process_for_the_file(rows, work)
        rounds.append({"separate_processes_seconds": round(separate, 3),
                       "one_process_seconds": round(together, 3),
                       "saving_percent": round((separate - together) / separate * 100 if separate else 0.0, 1),
                       "taken_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        print("round %d: %d rows as %d processes %.3f s against one process %.3f s (%.1f%% saved)"
              % (index + 1, len(rows), len(rows), separate, together, rounds[-1]["saving_percent"]))

    # The spread is the finding, so the artefact carries every round rather than one arm's number: on
    # 1 January two rounds of the same three rows minutes apart put the batch 41% ahead and then 112%
    # behind, because the sources' own latency, not the process count, decides the number.
    savings = [r["saving_percent"] for r in rounds]
    result = {
        "_comment": "Written by scripts/measure_batch_cost.py. The same rows, run two ways, several times. "
                    "A wall-clock number measured once is a coin toss, so every round is here with its time: "
                    "the spread across rounds is what the page may state, not one arm's figure.",
        "tool": "ioctrace",
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "rows": len(rows),
        "indicators": rows,
        "rounds": rounds,
        "saving_percent_low": min(savings),
        "saving_percent_high": max(savings),
        "sign_flipped": min(savings) < 0 < max(savings),
    }
    text = json.dumps(result, indent=1) + "\n"
    if args.write:
        atomic_io.write_text(OUT, text)
    print("spread: %.1f%% to %.1f%% saved%s" % (min(savings), max(savings),
                                                ", the sign flipped between rounds" if result["sign_flipped"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
