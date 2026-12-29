#!/usr/bin/env python3
"""Every number drawn into the header SVG is a number a result file holds.

The header is the first thing a reader sees, and it is not a page and not an image: its
figures live in SVG text nodes, so `scripts/check_page.py` (which reads the HTML pages),
`scripts/render_page.py` (which fills the landing page's marked regions) and
`scripts/render_figures.py` (which checks the published figures file) all read past it.
On 2026-12-29 it drew "8.978 s p95 LATENCY" beside `results/figures.json`'s 10.371, and no
guard anywhere read either number.

So this reads the drawn text nodes, pairs each figure with the caption under it, and
compares it with the figure of the same name in `results/figures.json`. A drawn number it
cannot match to a known figure fails, which is the point: a number nothing checks is the
one that goes stale.

    python3 scripts/check_header_svg.py
    python3 scripts/check_header_svg.py --svg some-copy.svg
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(ROOT, "docs", "img", "ioctrace-header.svg")
FIGURES = os.path.join(ROOT, "results", "figures.json")

# The caption drawn under each figure, and the figures.json names whose values it may
# show. A pair is a fraction ("50 of 50"): the first name is the numerator, the second
# the denominator. A single figure is a number with an optional unit.
CAPTIONS = {
    "LISTED INDICATORS FLAGGED": ("of", "Listed malicious indicators flagged",
                                  "Listed malicious indicators in the sample"),
    "TRANCO DOMAINS FLAGGED": ("of", "Popular domains flagged",
                               "Popular domains in the sample"),
    "P95 LATENCY PER INDICATOR": ("single", "p95 latency"),
    "MEDIAN LATENCY PER INDICATOR": ("single", "Median latency, every indicator"),
    "SLOWEST INDICATOR": ("single", "Slowest indicator"),
    "SAVED CASES REPLAYED IDENTICALLY": ("of", "Saved cases replaying to the identical verdict",
                                         "Saved cases replayed"),
}

TEXT_NODE = re.compile(r">([^<>]+)<")
FRACTION = re.compile(r"^\s*(\d+) of (\d+)\s*$")
FIGURE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(s|ms|%)?\s*$")


def figures() -> dict:
    with open(FIGURES, encoding="utf-8") as fh:
        payload = json.load(fh)
    return {item["name"]: item["value"] for item in payload["figures"]}


def drawn(path: str) -> list:
    """(figure text, caption text) for every numeric text node in the drawing."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    nodes = [node.strip() for node in TEXT_NODE.findall(text)]
    out = []
    for index, node in enumerate(nodes):
        if not (FRACTION.match(node) or FIGURE.match(node)):
            continue
        caption = ""
        for later in nodes[index + 1:]:
            if later:
                caption = later
                break
        out.append((node, caption))
    return out


def check(path: str = SVG) -> list:
    known = figures()
    problems = []
    for node, caption in drawn(path):
        # The drawing uses lower case for a unit ("p95 LATENCY PER INDICATOR"), so the
        # caption is compared case-insensitively rather than typed twice.
        caption = caption.upper()
        if caption not in CAPTIONS:
            problems.append("the header draws %r under the caption %r, which this check does "
                            "not know: add the caption to CAPTIONS with the figures.json name it "
                            "should show" % (node, caption))
            continue
        shape, *names = CAPTIONS[caption]
        expected = [known.get(name) for name in names]
        if any(value is None for value in expected):
            problems.append("the caption %r names a figure figures.json does not hold (%s)"
                            % (caption, ", ".join(repr(n) for n in names)))
            continue
        if shape == "of":
            match = FRACTION.match(node)
            if not match:
                problems.append("the header draws %r under %r, and that caption is a fraction"
                                % (node, caption))
                continue
            shown = [int(match.group(1)), int(match.group(2))]
            for name, value, number in zip(names, expected, shown):
                if int(float(value)) != number:
                    problems.append("the header draws %d under %r; figures.json says %s is %s"
                                    % (number, caption, name, value))
        else:
            match = FIGURE.match(node)
            if not match:
                problems.append("the header draws %r under %r, and that caption is one number"
                                % (node, caption))
                continue
            number = float(match.group(1))
            value = float(expected[0])
            if abs(number - round(value, 3)) > 0.0005:
                problems.append("the header draws %s under %r; figures.json says %s is %s"
                                % (match.group(1), caption, names[0], expected[0]))
    if not drawn(path):
        problems.append("no figure is drawn in %s any more, so this check is reading nothing"
                        % os.path.basename(path))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--svg", default=SVG, help="check this drawing instead of the committed one")
    args = parser.parse_args(argv)
    problems = check(args.svg)
    if problems:
        for problem in problems:
            print("header svg: " + problem, file=sys.stderr)
        return 1
    print("header svg: %d drawn figure(s) match results/figures.json, and every drawn number "
          "is one this check knows" % len(drawn(args.svg)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
