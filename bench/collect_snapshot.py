#!/usr/bin/env python3
"""One snapshot of the command line collectors, with every request answered from a
scenario file instead of the network.

The page carries its own copies of these collectors in collect.js. Two copies of
the same logic drift - it has happened twice in one night in this repository - and
the only way to see it is to run both over the same answers and compare what they
recorded. This produces the command line's half of that comparison.

    python3 bench/collect_snapshot.py scenario.json > python.json
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.indicator import classify  # noqa: E402
from ioctrace.sources import asn, ct, dns, geo, rdap  # noqa: E402
from ioctrace.sources.base import Response  # noqa: E402

# The collectors the page also implements. The blocklists, TLS and HTTP collectors
# are command-line only, so they are not part of the comparison.
SHARED = (dns, rdap, ct, geo, asn)


def answer(routes):
    def get(url, timeout=30, headers=None, method="GET", max_bytes=4_000_000, **_):
        for route in routes:
            if route["match"] in url:
                body = json.dumps(route.get("body", {})).encode()
                return Response(url=url, final_url=url, status=route.get("status", 200),
                                headers={"content-type": "application/json"}, body=body,
                                fetched_at="2026-12-28T00:00:00Z", truncated=False)
        raise RuntimeError("this scenario has no answer for %s" % url)
    return get


def snapshot(case: dict) -> dict:
    ind = classify(case["indicator"])
    ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host)
    fake = answer(case.get("routes", []))
    for module in SHARED:
        original = module.get
        module.get = fake
        try:
            module.collect(ev, ind, timeout=5)
        finally:
            module.get = original
    return {
        "indicator": case["indicator"],
        "fields": {f.key: f.value for f in ev.fields},
        "errors": sorted({e["source"] for e in ev.errors}),
        # What the source said, not only which source failed. Two copies that fail the
        # same source for different stated reasons have drifted just as surely as two
        # copies that record different fields.
        "error_text": {e["source"]: e["error"] for e in ev.errors},
    }


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as fh:
        scenario = json.load(fh)
    print(json.dumps([snapshot(case) for case in scenario["cases"]], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
