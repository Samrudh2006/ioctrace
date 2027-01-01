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
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
import atomic_io

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGE = os.path.join(ROOT, "index.html")
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")
CASE = os.path.join(ROOT, "cases", "example-com.json")
ARCHIVE = os.path.join(ROOT, "bench", "results", "summary-2026-12-24.json")
IST = timezone(timedelta(hours=5, minutes=30))

CARD = ('<div style="display:grid;grid-template-columns:158px minmax(0,1fr);gap:22px;'
        'align-items:baseline;padding:15px 0;border-top:1px solid var(--rule)">')
BOLD = 'style="font:600 20px/1 var(--mono)"'
SOFT = 'style="color:var(--soft);font-size:14px"'
MUTED = 'style="display:block;color:var(--muted);font-size:13px;margin-top:5px"'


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



def _esc(text) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _chart_sources(s: dict) -> str:
    """One bar per source: how often it answered, out of how often it was asked."""
    rows = sorted(s.get("source_reliability", {}).get("sources", []),
                  key=lambda r: (-float(r.get("answer_rate", 0)), r.get("source", "")))
    if not rows:
        return ""
    rowh, top, left, barw = 34, 30, 296, 340
    width, height = 720, top + rowh * len(rows) + 18
    name = "Answered / asked, per source"
    desc = ("Bar chart of how often each source answered, across the %d indicators in "
            "this capture: %s." % (s["replay"]["cases"],
                                   "; ".join("%s %d of %d" % (r["source"], r["answered"], r["asked"])
                                             for r in rows)))
    parts = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (width, height, _esc(desc)),
             "<title>%s</title><desc>%s</desc>" % (_esc(name), _esc(desc)),
             '<line class="axis" x1="%d" y1="%d" x2="%d" y2="%d"></line>'
             % (left + barw, top - 8, left + barw, height - 12),
             '<text class="tick" x="%d" y="%d">100%%</text>' % (left + barw - 26, top - 12)]
    for i, row in enumerate(rows):
        y = top + i * rowh
        rate = float(row.get("answer_rate", 0))
        label = _esc(row["source"])
        if len(label) > 34:
            label = label[:33] + "\u2026"
        parts.append('<text class="lbl" x="0" y="%d">%s</text>' % (y + 15, label))
        parts.append('<rect class="bar" x="%d" y="%d" width="%d" height="15" rx="3"></rect>'
                     % (left, y + 3, max(2, round(barw * rate))))
        parts.append('<text class="num" x="%d" y="%d">%d / %d</text>'
                     % (left + barw + 14, y + 16, row["answered"], row["asked"]))
    parts.append("</svg>")
    fallback = ('<ul class="chart-fallback">%s</ul>'
                % "".join("<li><b>%s</b> answered %d of %d</li>"
                          % (_esc(r["source"]), r["answered"], r["asked"]) for r in rows))
    return ('<figure class="chart">%s%s<figcaption><b>Every source, and how often it answered.</b> '
            'Bars are drawn from <span class="mono">summary.json</span> '
            '<span class="mono">source_reliability.sources[n].answer_rate</span>; the count on each '
            'row is <span class="mono">answered / asked</span>. The capture ran over %d indicators, '
            'so a source that answered %d of %d is a source whose absence shaped those verdicts. '
            '%s</figcaption></figure>'
            % ("".join(parts), fallback, s["replay"]["cases"],
               rows[-1]["answered"], rows[-1]["asked"], _cited_note(s)))


def _cited_note(s: dict) -> str:
    """Which sources this capture's verdicts rest on, and which answered without being cited.

    Derived, never written: the 31 December breaker run showed that a source with no cited field can
    still be the only evidence for four indicators in a different draw, so the page states what the
    verdicts here rest on rather than inviting a reader to conclude that a quiet source is useless.
    """
    block = s.get("cited_sources") or {}
    if not block.get("sources"):
        return ""
    cited = ", ".join("%s (%d)" % (_esc(row["source"]), row["verdicts"]) for row in block["sources"])
    quiet = list(block.get("answered_but_never_cited") or [])
    note = ("The verdicts in this capture cite %d source%s: %s." %
            (len(block["sources"]), "" if len(block["sources"]) == 1 else "s", cited))
    if quiet:
        note += (" %s answered here without being cited by a verdict, which is not the same as being "
                 "useless: a different draw can need any of them - a run on 31 December lost four "
                 "detections in fifty when one of these was silenced." % ", ".join(_esc(n) for n in quiet))
    return note


def _comparison(groups: list) -> str:
    """The sentence about the two buckets, written for the ones that exist.

    With both buckets present it says what a failing source costs. With only one - on 31 December
    every indicator hit a failing source, so the clean bucket was empty - it says that instead of
    comparing against a bucket with no indicators in it.
    """
    labels = [label for label, _ in groups]
    if "every source answered" in labels and "a source failed or refused" in labels:
        clean = [g for label, g in groups if label == "every source answered"][0]
        failed = [g for label, g in groups if label == "a source failed or refused"][0]
        return ("A run where a source fails takes %s s instead of %s s: the tail is the dead hosts, "
                "not the work." % (_seconds(failed["median"]), _seconds(clean["median"])))
    only = [g for _, g in groups]
    if only:
        return ("No indicator in this run had every source answer, so there is one bar: the run "
                "with at least one failing source, %d of them." % only[0]["indicators"])
    return "No indicator was timed in this run."


def _chart_latency(s: dict) -> str:
    """Where the wall clock goes: a full run split by whether a source failed."""
    split = s["latency_by_source_state"]
    # A bucket with no indicators is not drawn: a bar of zero length would read as "instant",
    # and the aria text would state 0.000 s as a measurement. On 31 December the clean bucket was
    # empty and the chart carried one bar.
    groups = [(label, group) for label, group in
              (("every source answered", split["every_source_answered"]),
               ("a source failed or refused", split["a_source_failed_or_refused"]))
              if group.get("indicators")]
    overall = s["latency_seconds"]
    top_scale = max(float(overall["p95"]), max(float(g[1]["p95"]) for g in groups)) * 1.08
    left, barw, rowh, top = 210, 430, 56, 46
    width, height = 720, top + rowh * len(groups) + 40
    name = "Wall clock for one full run, split by source health"
    # The description names the buckets that exist. A bucket with no indicators is left out of the
    # sentence as well as out of the chart, so no text on the page states a median over nothing.
    desc = ("Bar chart of the median wall clock for one full run over every collector, split by "
            "whether any source in that run failed. %s. Overall p95 %s s, max %s s."
            % ("; ".join("%s: median %s s, p95 %s s, over %d indicators"
                         % (label, _seconds(g["median"]), _seconds(g["p95"]), g["indicators"])
                         for label, g in groups),
               _seconds(overall["p95"]), _seconds(overall["max"])))
    parts = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (width, height, _esc(desc)),
             "<title>%s</title><desc>%s</desc>" % (_esc(name), _esc(desc))]
    for tick in range(0, int(top_scale) + 1, 2):
        x = left + round(barw * (tick / top_scale))
        parts.append('<line class="axis" x1="%d" y1="%d" x2="%d" y2="%d"></line>'
                     % (x, top - 18, x, height - 26))
        parts.append('<text class="tick" x="%d" y="%d">%ds</text>' % (x - 6, height - 8, tick))
    for i, (label, group) in enumerate(groups):
        y = top + i * rowh
        median = float(group["median"])
        p95 = float(group["p95"])
        parts.append('<text class="lbl" x="0" y="%d">%s</text>' % (y + 4, _esc(label)))
        parts.append('<text class="tick" x="0" y="%d">%d indicators</text>' % (y + 22, group["indicators"]))
        parts.append('<rect class="bar" x="%d" y="%d" width="%d" height="16" rx="3"></rect>'
                     % (left, y - 10, max(2, round(barw * median / top_scale))))
        xp = left + round(barw * p95 / top_scale)
        parts.append('<line class="whisk" x1="%d" y1="%d" x2="%d" y2="%d"></line>'
                     % (xp, y - 16, xp, y + 12))
        # The bar is the median and the caption says so; the label carries the p95, which is
        # the number the bar cannot show. It used to read "median 0.836 s . p95 1.710 s",
        # which overflowed the 720-unit canvas by 52 units on the slow row, so the p95 was
        # clipped off the right edge at every width (found by measuring the text's bbox, not
        # by looking at a screenshot: the drawing still "rendered").
        parts.append('<text class="num" x="%d" y="%d">p95 %s s</text>'
                     % (xp + 8, y + 4, _seconds(p95)))
    parts.append("</svg>")
    fallback = ('<ul class="chart-fallback">%s</ul>'
                % "".join("<li><b>%s</b>: median %s s, p95 %s s, over %d indicators</li>"
                          % (_esc(label), _seconds(g["median"]), _seconds(g["p95"]), g["indicators"])
                          for label, g in groups))
    return ('<figure class="chart">%s%s<figcaption><b>Where the wall clock goes.</b> One full run of '
            'every keyless collector on one indicator, blocklists cached, from '
            '<span class="mono">summary.json</span> '
            '<span class="mono">latency_by_source_state</span>. The bar is the median, the tick is '
            'the p95. %s Overall p95 %s s, max %s s.</figcaption></figure>'
            % ("".join(parts), fallback, _comparison(groups),
               _seconds(overall["p95"]), _seconds(overall["max"])))


def _chart_replay(s: dict) -> str:
    """One cell per saved case: did it replay to the same verdict?"""
    replay = s["replay"]
    cases, matched = int(replay["cases"]), int(replay["matched"])
    cols = 25
    size, gap = 12, 4
    width = cols * (size + gap) - gap + 2
    rows = (cases + cols - 1) // cols
    height = rows * (size + gap) - gap + 2
    name = "Each saved case replayed with no network"
    desc = ("%d cells, one per saved case: %d of %d replayed to the identical score, band and "
            "ordered signal list with no network." % (cases, matched, cases))
    parts = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (width, height, _esc(desc)),
             "<title>%s</title><desc>%s</desc>" % (_esc(name), _esc(desc))]
    for i in range(cases):
        col, row = i % cols, i // cols
        cls = "cell" if i < matched else "cell off"
        parts.append('<rect class="%s" x="%d" y="%d" width="%d" height="%d" rx="2"></rect>'
                     % (cls, col * (size + gap), row * (size + gap), size, size))
    parts.append("</svg>")
    fallback = ('<ul class="chart-fallback"><li><b>%d of %d</b> saved cases replayed to the identical '
                'score, band and ordered signal list with the network cut</li></ul>' % (matched, cases))
    # The figure sits inside an ordered list of stages, and an <ol> may only contain <li>. It was a
    # bare <figure> until 30 Dec, which Lighthouse scored as "Lists do not contain only <li> elements"
    # and cost the landing page its 100 for accessibility (96 on build 1.1.162). The wrapper is the
    # fix; the figure itself is unchanged.
    return ('<li class="chart-item"><figure class="chart"><b class="num">%d of %d saved cases</b>%s%s'
            '<figcaption><b>One cell per saved case.</b> Each is reloaded from its own file and '
            're-scored from its fields alone with the network cut; the score, the band and the '
            'order of the signals have to match what was stored. A cell that did not match would '
            'be drawn hollow, and the count in <span class="mono">summary.json</span> '
            '<span class="mono">replay.matched</span> would move with it.</figcaption></figure></li>'
            % (matched, cases, "".join(parts), fallback))


def _clean_latency(clean: dict) -> str:
    """The bucket where every source answered, or the fact that there were none.

    A median over zero indicators is 0, and a page that prints "0.000 s where every source
    answered" is claiming a measurement it does not have. On 31 December every indicator hit a
    failing source, so the honest sentence is that none was in that state.
    """
    if not clean.get("indicators"):
        return "no indicator in this run had every source answer"
    return "%s s where every source answered" % _seconds(clean["median"])


def _durability_sentence() -> str:
    """The re-derivation claim, from results/durability.json rather than typed here."""
    path = os.path.join(ROOT, "results", "durability.json")
    if not os.path.exists(path):
        return ("Every source URL this capture cites is re-fetchable; the re-derivation has not been run "
                "on this build yet, so this sentence claims nothing")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    counts = data["counts"]
    same = sum(value for key, value in counts.items() if key.endswith("/same"))
    rotated = sum(value for key, value in counts.items() if key.endswith("/rotated"))
    gone = sum(value for key, value in counts.items() if key.endswith("/gone"))
    # "Did not answer" is its own number, not folded into "gone" or into "not comparable": a source that
    # timed out may be up again in an hour, and a source the bench has no comparator for is a different
    # fact again. Folding them would put three different things under one word.
    silent = sum(value for key, value in counts.items() if key.endswith("/no_answer"))
    undecided = sum(value for key, value in counts.items() if key.endswith(("/not_comparable", "/other")))
    date = data["measured_at"][:10]
    return ("Re-derived on %s: %d comparisons over %d committed cases were fetched again - %d unchanged, "
            "%d rotated since (a source behaving normally, not a failure), %d gone, %d did not answer, "
            "%d the bench has no comparator for. "
            "The TLS handshakes are "
            "re-opened and checked against the certificate the case recorded, the blocklists by "
            "membership rather than by diffing a file that changes hourly, and every comparison is in "
            "<span class=\"mono\">results/durability.json</span>"
            % (date, data["comparisons"], len(data["cases"]), same, rotated, gone, silent, undecided))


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
              "(p95 %s s); %s, and %s s on %d of the %d indicators where one failed or refused"
              % (p95, _clean_latency(clean), _seconds(failed["median"]),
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
        "evidence": _evidence_block(),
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
        # The comparison table's audit-trail row states the same field count in a sentence, and it was
        # the one copy nothing generated: it said "1458 of 1458 fields in this capture" while the
        # capture in the repository held 1511, and no guard read it. It is a region now, so the number
        # has an owner like the other three copies.
        "compare_fields": "%d of %d" % (provided, fields),
        # The claim the page's argument rests on: the evidence can be checked again. Its numbers come
        # from results/durability.json, written by bench/durability.py, and the sentence states the
        # sample and the date so a reader knows what it was measured over. Three verdicts, not two:
        # rotation is a source behaving normally, and folding it into either "same" or "gone" would be
        # wrong in opposite directions.
        "compare_durability": _durability_sentence(),
        "chart_sources": _chart_sources(s),
        "chart_latency": _chart_latency(s),
        "chart_replay": _chart_replay(s),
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


def _evidence_block() -> str:
    """The evidence table, rebuilt from the case file it says it is.

    The table was typed HTML that called itself the case verbatim and was not: it dropped the
    date from every fetch time, cut one TLS issuer off at ".." and joined list values the file
    stores as JSON arrays. A reader comparing the page with the file it cites found three
    disagreements, so the table is generated from the file now.
    """
    case = _load(CASE)
    ev = case["evidence"]
    rows = []
    for field in ev["fields"]:
        value = field["value"]
        if isinstance(value, list):
            # One rule with ioctrace/render.py: a list is its items joined, and an empty one says
            # so rather than leaving a cell a reader cannot tell from a failed render.
            shown = ", ".join(str(v) for v in value) if value else "(none)"
        elif isinstance(value, dict):
            shown = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        elif value is None:
            shown = "(none)"
        else:
            shown = str(value)
        rows.append(
            '<tr><td data-l="field"><span class="mono">%s</span></td>'
            '<td data-l="value">%s</td>'
            '<td data-l="source that returned it">%s</td>'
            '<td data-l="fetched (utc)"><span class="mono">%s</span></td></tr>'
            % (html.escape(field["key"]), html.escape(shown),
               html.escape(field["source"]), html.escape(field["fetched_at"])))
    collected = datetime.strptime(ev["collected_at"], "%Y-%m-%dT%H:%M:%SZ")
    verdict = case["verdict"]
    return ('  <div class="shead"><p class="k">the evidence</p>\n'
            '    <div><h2>%d fields, and every one of them names its source.</h2>\n'
            '    <p>This is one captured case, <span class="mono">cases/example-com.json</span>, '
            'field for\n    field: the indicator <span class="mono">%s</span>, fetched %s, band\n'
            '    <span class="mono">%s</span>, score %s. Every value, source and fetch time below '
            'is\n    that file\'s, rendered: a list is joined with commas.</p></div></div>\n'
            '  <div class="tscroll fit"><table><thead><tr><th>field</th><th>value</th>'
            '<th>source that returned it</th><th>fetched (utc)</th></tr></thead><tbody>%s'
            '</tbody></table></div>'
            % (len(ev["fields"]), html.escape(ev["indicator"]),
               collected.strftime("%Y-%m-%d %H:%M:%S"), html.escape(verdict["band"]),
               verdict["score"], "".join(rows)))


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
    # The hero's lede states the same field count in its own sentence, outside every generated
    # region: a fresh capture left it saying "1511 of 1511" while the card below it said 1403,
    # and two guards caught the disagreement in CI rather than on the page. It is rewritten from
    # the same summary now, so the sentence and the card cannot drift apart again.
    prov = summary["provenance"]
    updated = re.sub(
        r"\d+\s+of\s+\d+\s+fields in the committed capture",
        "%d of %d fields in the committed capture" % (prov["fields_with_provenance"], prov["fields"]),
        updated)
    if args.write:
        atomic_io.write_text(PAGE, updated)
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
