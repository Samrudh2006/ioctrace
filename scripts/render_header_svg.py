#!/usr/bin/env python3
"""Draw the header SVG's three figures from the capture, so the picture cannot state an older number.

The header is a picture that states measured numbers: "50 of 50 listed indicators flagged", "0 of 25 Tranco domains
flagged", "6.605 s p95 latency per indicator". Nothing regenerated it, and on 2027-01-02 a fresh capture moved the p95
while the SVG still drew the old one - check_svg_claims.py caught it in CI as WRONG LABEL plus UNCLAIMED, because a
number inside an SVG's text nodes is read by neither the page guards nor the pixel comparison.

This rewrites those three text nodes from bench/results/summary.json and leaves every other byte of the drawing alone.

Run:  python3 scripts/render_header_svg.py --write
      python3 scripts/render_header_svg.py --check

cannot decide: when summary.json carries no detection or latency block, this exits 3 and says which figure is absent,
rather than drawing a placeholder that a reader would take for a measurement.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import atomic_io  # noqa: E402

SVG = os.path.join(ROOT, "docs", "img", "ioctrace-header.svg")
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def figures(summary: dict) -> dict:
    """The three numbers the header draws, in the order it draws them."""
    missing = [key for key in ("detection", "sample", "latency_seconds") if key not in summary]
    if missing:
        print("cannot decide the header figures: summary.json has no %s block, so there is no figure to draw"
              % ", ".join(missing))
        raise SystemExit(3)
    det, sample, lat = summary["detection"], summary["sample"], summary["latency_seconds"]
    if "malicious_flagged" not in det or "benign_flagged" not in det or "p95" not in lat:
        print("cannot decide the header figures: summary.json carries no malicious_flagged, benign_flagged or p95")
        raise SystemExit(3)
    return {
        "listed": "%d of %d" % (det["malicious_flagged"], sample["malicious_total"]),
        "benign": "%d of %d" % (det["benign_flagged"], sample["benign_total"]),
        "p95": "%s s" % lat["p95"],
    }


def render(text: str, drawn: dict) -> str:
    """Rewrite the three figure nodes by their y coordinate, which is what makes each one that figure."""
    # Only the three number nodes move; every label, rule and animation is left as drawn.
    nodes = [
        (r'(<text x="60" y="152"[^>]*>)([^<]*)(</text>)', drawn["listed"]),
        (r'(<text x="352" y="152"[^>]*>)([^<]*)(</text>)', drawn["benign"]),
        (r'(<text x="644" y="152"[^>]*>)([^<]*)(</text>)', drawn["p95"]),
    ]
    out = text
    for pattern, value in nodes:
        out, count = re.subn(pattern, lambda m: m.group(1) + value + m.group(3), out)
        if count != 1:
            print("cannot decide the header figures: %d node(s) matched %r, expected 1"
                  % (count, pattern))
            raise SystemExit(3)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    drawn = figures(_load(SUMMARY))
    with open(SVG, encoding="utf-8") as fh:
        text = fh.read()
    updated = render(text, drawn)
    if args.check:
        if updated != text:
            print("docs/img/ioctrace-header.svg draws %s / %s / %s and the capture says %s / %s / %s; "
                  "run python3 scripts/render_header_svg.py --write"
                  % (re.search(r'x="60" y="152"[^>]*>([^<]*)', text).group(1),
                     re.search(r'x="352" y="152"[^>]*>([^<]*)', text).group(1),
                     re.search(r'x="644" y="152"[^>]*>([^<]*)', text).group(1),
                     drawn["listed"], drawn["benign"], drawn["p95"]))
            return 1
        print("docs/img/ioctrace-header.svg draws this capture's figures: %s listed, %s benign, %s p95"
              % (drawn["listed"], drawn["benign"], drawn["p95"]))
        return 0
    if not args.write:
        parser.error("one of --write or --check is required")
    if updated == text:
        print("docs/img/ioctrace-header.svg already draws this capture's figures")
        return 0
    atomic_io.write_text(SVG, updated)
    print("docs/img/ioctrace-header.svg: figures drawn from the capture - %s listed, %s benign, %s p95"
          % (drawn["listed"], drawn["benign"], drawn["p95"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
