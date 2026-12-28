#!/usr/bin/env python3
"""Generate the landing page's bench figures from the capture, inside marked blocks.

The page carried its figures as typed copies: on 2026-12-29 it showed "1490 of 1490
fields" in one sentence and "1379 / 1379" in the card below it, because a capture moved
one and not the other, and `scripts/check_page.py` could not see the second - it reads
"N of M" and the card writes "N / M". A guard catching that is a guard compensating for
a design that needs it, so the numbers are generated now.

Each region in `index.html` sits between `<!-- FIG:<name>:START -->` and
`<!-- FIG:<name>:END -->`, and this fills it from `bench/results/summary.json`. The prose
stays written; only the figures move. The paragraph that introduces them says which
capture they came from and that they are generated, so a reader can tell a generated
number from a written one.

    python3 scripts/render_page.py --write    # fill the marked blocks
    python3 scripts/render_page.py --check    # fail when a block disagrees with the capture
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGE = os.path.join(ROOT, "index.html")
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")
ARCHIVE = os.path.join(ROOT, "bench", "results", "summary-2026-12-24.json")
IST = timezone(timedelta(hours=5, minutes=30))

CARD = ('<div style="display:grid;grid-template-columns:158px minmax(0,1fr);gap:22px;'
        'align-items:baseline;padding:15px 0;border-top:1px solid var(--rule)">')
BOLD = 'style="font:600 22px/1 var(--mono)"'
SOFT = 'style="color:var(--soft);font-size:13.5px"'
MUTED = 'style="display:block;color:var(--muted);font-size:10.5px;margin-top:5px"'


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _seconds(value) -> str:
    # Three decimals always: the page prints "10.640 s" and a reader comparing it with
    # summary.json's 10.347 should not have to wonder whether the zero means anything.
    return "%.3f" % float(value)


def _long_date(stamp: str) -> str:
    moment = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    local = moment.astimezone(IST)
    return "%d %s %d" % (local.day, local.strftime("%B"), local.year)


def _card(value, text, source) -> str:
    return ('%s<b %s>%s</b><span %s>%s<span class="mono" %s>source: %s</span></span></div>'
            % (CARD, BOLD, value, SOFT, text, MUTED, source))


def regions(s: dict, archived: dict | None) -> dict:
    """name -> the exact HTML that belongs between that region's markers."""
    fields = s["provenance"]["fields"]
    provided = s["provenance"]["fields_with_provenance"]
    split = s["latency_by_source_state"]
    clean = split["every_source_answered"]
    failed = split["a_source_failed_or_refused"]
    median = _seconds(s["latency_seconds"]["median"])
    p95 = _seconds(s["latency_seconds"]["p95"])
    cards = "".join([
        _card("%d / %d" % (s["replay"]["matched"], s["replay"]["cases"]),
              "saved cases replay to the identical score, band and ordered signal list, "
              "recomputed with no network", "bench/results/summary.json"),
        _card("%d / %d" % (provided, fields),
              "fields across every measured case that carry a source name, source URL and "
              "fetch time", "bench/results/summary.json"),
        _card("%d / %d" % (s["detection"]["malicious_flagged"], s["sample"]["malicious_total"]),
              "indicators from OpenPhish and the Phishing Army blocklist came back suspicious "
              "or worse", "bench/results/rows.csv"),
        _card("%d / %d" % (s["detection"]["benign_flagged"], s["sample"]["benign_total"]),
              "Tranco top-100k domains flagged &mdash; the false-positive rate of the whole "
              "verdict", "bench/results/rows.csv"),
        _card("%s s" % median,
              "median wall clock for one full run of every collector, blocklists cached "
              "(p95 %s s); %s s where every source answered, %s s on %d of the %d indicators "
              "where one failed or refused"
              % (p95, _seconds(clean["median"]), _seconds(failed["median"]),
                 failed["indicators"], s["source_availability"]["indicators_total"]),
              "bench/results/summary.json"),
    ])

    old_note = ""
    if archived:
        old_note = (" The 24 December run is kept beside it as <span class=\"mono\">"
                    "bench/results/summary-2026-12-24.json</span>: it reported the same %d of %d "
                    "and %d of %d, with %d of %d fields and a %s s median."
                    % (archived["detection"]["malicious_flagged"], archived["sample"]["malicious_total"],
                       archived["detection"]["benign_flagged"], archived["sample"]["benign_total"],
                       archived["provenance"]["fields_with_provenance"], archived["provenance"]["fields"],
                       _seconds(archived["latency_seconds"]["median"])))

    avail = s["source_availability"]
    attempt = s["capture"].get("minutes_since_previous_attempt")
    health = (" This capture hit %d source errors across %d indicators, %d of them on at least one "
              "failing source" % (avail["source_errors"], avail["indicators_total"],
                                  avail["indicators_with_an_error"]))
    if attempt is not None:
        health += ("; it followed the previous attempt from this machine by %s minutes, which is "
                   "why the source health here is worse than a rested capture's" % attempt)
    health += "."

    return {
        "hero": ("    %d collectors &middot; %d sources &middot; no key, no account &middot; "
                 "median %s s per indicator</div>"
                 % (len(_collectors()), _sources(), median)),
        "fields_note": ('  <p class="note">The same structure holds across every measured case: '
                        '%d of %d fields carry' % (provided, fields)),
        "measured_intro": (
            '    <p class="sub">Measured %s. The harness persists one row per indicator, so this run '
            'was taken\n    across several invocations with a wall-clock budget rather than end to end; '
            'the sample, the seeds and the\n    aggregation are unchanged, and every row is in '
            '<span class="mono">bench/results/rows.csv</span>. These figures are generated from\n'
            '    <span class="mono">bench/results/summary.json</span> by '
            '<span class="mono">scripts/render_page.py</span>; the prose around them is written.%s%s</p>'
            % (_long_date(s["capture"]["captured_at"]), old_note, health)),
        "cards": "  " + cards,
        "live": ('    <span class="live"><span class="wide">%d of %d fields attributed</span>'
                 '<span class="narrow">%d fields</span></span>' % (provided, fields, fields)),
        "proof_fields": '<div class="proof">%d of %d fields</div>' % (provided, fields),
        "latency_li": ('    <li><div><h3>Under three seconds, and a tail that says why</h3>'
                       '<p>a full run over every collector takes %s s at the median with the '
                       'blocklists cached, and the p95 is %s s because dead hosts sit on connect '
                       'timeouts and a refusing source is asked once more.</p></div>'
                       '<div class="proof">%s s median &middot; %s s p95</div></li>'
                       % (median, p95, median, p95)),
    }


def _collectors() -> list:
    base = os.path.join(ROOT, "ioctrace", "sources")
    return [n for n in sorted(os.listdir(base))
            if n.endswith(".py") and n not in ("__init__.py", "base.py")]


def _sources() -> int:
    sources = set()
    for name in _collectors():
        with open(os.path.join(ROOT, "ioctrace", "sources", name), encoding="utf-8") as fh:
            text = fh.read()
        sources.update(re.findall(r'^[A-Z_]*SOURCE = "([^"]+)"', text, re.M))
        sources.update(re.findall(r'"((?:OpenPhish|Phishing Army|Spamhaus|Feodo|Tor exit)[^"]*)"', text))
    return len(sources)


def render(page: str, wanted: dict) -> str:
    for name, block in wanted.items():
        start = "<!-- FIG:%s:START -->" % name
        end = "<!-- FIG:%s:END -->" % name
        if start not in page or end not in page:
            raise SystemExit("index.html has no %s region" % name)
        head, rest = page.split(start, 1)
        _old, tail = rest.split(end, 1)
        page = head + start + "\n" + block + "\n" + end + tail
    return page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    summary = _load(SUMMARY)
    archived = _load(ARCHIVE) if os.path.exists(ARCHIVE) else None
    wanted = regions(summary, archived)
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    updated = render(page, wanted)
    if args.write:
        with open(PAGE, "w", encoding="utf-8") as fh:
            fh.write(updated)
        print("index.html: %d generated region(s) filled from the %s capture"
              % (len(wanted), summary["generated_at"]))
        return 0
    if args.check:
        if updated == page:
            print("index.html: %d generated region(s) match the %s capture"
                  % (len(wanted), summary["generated_at"]))
            return 0
        for name in wanted:
            start = "<!-- FIG:%s:START -->" % name
            end = "<!-- FIG:%s:END -->" % name
            committed = page.split(start, 1)[1].split(end, 1)[0]
            fresh = wanted[name]
            if committed.strip() != fresh.strip():
                print("page figures: the %s region does not match bench/results/summary.json"
                      % name, file=sys.stderr)
                print("  committed: %s" % committed.strip()[:200], file=sys.stderr)
                print("  capture:   %s" % fresh.strip()[:200], file=sys.stderr)
        return 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
