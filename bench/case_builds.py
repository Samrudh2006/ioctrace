"""Which build collected the committed case files.

A replay proves that the scorer still turns a saved set of fields into the verdict that
was stored beside them. It does not prove that a fresh run of today's collectors would
collect those fields - a source added since would answer and one dropped since would not
be there. Every case file records the build that collected it, so the sentence beside the
replay number says which build that is, read from the files rather than written by hand.

    python3 -c "from bench.case_builds import sentence; print(sentence())"
"""

from __future__ import annotations

import collections
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = os.path.join(ROOT, "bench", "results", "cases")


def distribution() -> dict:
    """{build version or "none": number of case files}, newest count first."""
    counts = collections.Counter()
    for path in sorted(glob.glob(os.path.join(CASES, "*.json"))):
        try:
            with open(path, encoding="utf-8") as fh:
                payload = json.load(fh)
        except (OSError, ValueError):
            counts["unreadable"] += 1
            continue
        tool = payload.get("tool") or {}
        counts[str(tool.get("version") or "none")] += 1
    return dict(counts.most_common())


def sentence(counts: dict | None = None) -> str:
    """What the replay number does and does not prove, in one sentence."""
    counts = distribution() if counts is None else counts
    total = sum(counts.values())
    if not total:
        return "No committed case files, so there is nothing to replay."
    parts = ", ".join(f"{n} by {build}" for build, n in counts.items())
    builds = list(counts)
    if len(builds) == 1 and builds[0] not in ("none", "unreadable"):
        return (f"All {total} committed case files were saved by build {builds[0]}, so a match is a "
                f"statement about the scorer and the fields those files carry, not about what "
                f"today's collectors would collect.")
    return (f"The {total} committed case files were saved by {parts}, so a match is a statement "
            f"about the scorer and the fields those files carry, not about what today's "
            f"collectors would collect.")
