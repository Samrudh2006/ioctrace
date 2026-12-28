"""The latency split, the source health and the capture interval are derived, not typed.

`bench/derive.py` computes three blocks in `bench/results/summary.json` from
`bench/results/rows.csv`: latency split by whether a source failed, how many sources
failed in the capture, and how long after the previous capture it was taken. The README
table and FACTS.md quote them, and both are regenerated from the summary - so the one
remaining way for those numbers to be wrong is for the summary itself to disagree with
the rows it claims to summarise. This recomputes every block and fails when it does.

    python3 scripts/check_bench_split.py
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bench"))

import derive  # noqa: E402

KEYS = ("latency_by_source_state", "source_availability", "source_reliability", "capture")


def main() -> int:
    path = os.path.join(ROOT, "bench", "results", "summary.json")
    with open(path, encoding="utf-8") as fh:
        summary = json.load(fh)
    rows = derive.read_rows(os.path.join(ROOT, "bench", "results", "rows.csv"))
    recomputed = derive.apply(json.loads(json.dumps(summary)), rows,
                              os.path.join(ROOT, "bench", "results"))
    problems = []
    for key in KEYS:
        if summary.get(key) != recomputed[key]:
            problems.append("%s: summary.json says %s, rows.csv gives %s"
                            % (key, json.dumps(summary.get(key))[:200],
                               json.dumps(recomputed[key])[:200]))
    if problems:
        for line in problems:
            print(line, file=sys.stderr)
        print("run python3 bench/derive.py --write, then re-render the README and FACTS.md",
              file=sys.stderr)
        return 1
    split = summary["latency_by_source_state"]
    avail = summary["source_availability"]
    print("latency split, source health and capture interval match rows.csv: %d indicators, "
          "%d with a failing source, median %.3fs where every source answered and %.3fs where "
          "one failed"
          % (avail["indicators_total"], avail["indicators_with_an_error"],
             split["every_source_answered"]["median"],
             split["a_source_failed_or_refused"]["median"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
