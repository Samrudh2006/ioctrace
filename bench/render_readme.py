#!/usr/bin/env python3
"""Rewrite the measured section of README.md from bench/results/summary.json."""
import json
import os
import re
import sys
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "scripts"))
import atomic_io  # noqa: E402
import source_health  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
START = "<!-- MEASURED:START -->"
END = "<!-- MEASURED:END -->"


def main() -> int:
    with open(os.path.join(HERE, "results", "summary.json"), encoding="utf-8") as fh:
        s = json.load(fh)
        health = source_health.sentence(s) + source_health.difference_note(s)
    sample, prov, rep, det, lat = s["sample"], s["provenance"], s["replay"], s["detection"], s["latency_seconds"]
    split = s["latency_by_source_state"]
    clean, failed = split["every_source_answered"], split["a_source_failed_or_refused"]
    # A median over zero indicators is 0, and "median 0s ... the 0 indicators" is not a sentence
    # about a measurement. On 31 December every indicator hit a failing source.
    if clean["indicators"]:
        clean_text = "median **%ss**, p95 %ss" % (clean["median"], clean["p95"])
        clean_where = "the %d indicators in the run where no source failed, timed out or refused" % clean["indicators"]
    else:
        clean_text = "not measured"
        clean_where = "no indicator in this run had every source answer"
    avail, cap = s["source_availability"], s["capture"]
    rel = s["source_reliability"]
    # Every row names the file and the node its own numbers come from, so a reader - and
    # scripts/check_readme_numbers.py - can check that row against that node rather than
    # against the whole file. A row of numbers with no source is a row nothing can check.
    source_rows = "\n".join(
        "| %s | %d | %d | %d | %.2f | `bench/results/summary.json` -> `source_reliability.sources[%d]` |"
        % (item["source"], item["asked"], item["answered"], item["failed"],
           item["answer_rate"], index)
        for index, item in enumerate(rel["sources"]))
    minutes = cap.get("minutes_since_previous_attempt")
    attempt_note = (", %s min after the previous attempt from this machine" % minutes
                    if minutes is not None else "")
    if cap.get("plan_chunks"):
        attempt_note += (", taken in %d budgeted chunks (the sources were asked once per "
                         "chunk)" % cap["plan_chunks"])
    by_source = ", ".join(f"{k}: {v}" for k, v in sample["malicious_by_source"].items())
    sys.path.insert(0, HERE)
    from case_builds import sentence as build_sentence
    build_note = build_sentence()
    block = f"""Generated {s['generated_at']} by `bench/measure.py` (sample seeds and selection are in `bench/results/summary.json`).

| Measurement | Result | Sample | Method |
| --- | --- | --- | --- |
| Provenance coverage | **{prov['fields_with_provenance']} of {prov['fields']} fields** ({prov['coverage'] * 100:.0f}%) carry a source URL and a UTC fetch time | {len(sample) and prov['fields']} fields across the whole run | A field counts as covered only when it has a key, a source name, a source URL and a UTC timestamp. The evidence model refuses to create a field without them, so a missing source is a crash, not a silent gap. |
| Replay determinism | **{rep['matched']} of {rep['cases']} cases** ({rep['rate'] * 100:.0f}%) replay to the identical verdict | {rep['cases']} saved case files | Each case is reloaded from disk and re-scored from its fields alone, with no network. Score, band and the ordered signal list must match the stored verdict. {build_note} |
| Path completeness on listed malicious indicators | **{det['malicious_flagged']} of {sample['malicious_total']}** flagged ({det['malicious_rate'] * 100:.1f}%) | {sample['malicious_total']} indicators ({by_source}) | Indicators drawn from two public hostile lists and run through the whole pipeline. This measures that the matching path works end to end; a miss would be a parsing or matching bug. |
| False positives on real popular domains | **{det['benign_flagged']} of {sample['benign_total']}** flagged ({det['benign_rate'] * 100:.1f}%) | {sample['benign_total']} domains | {sample['benign_source']}. This is the number that matters for trust: a benign domain should not come back suspicious. |
| Latency, every indicator | median **{lat['median']}s**, p95 {lat['p95']}s, max {lat['max']}s | every indicator in the run | Wall clock for one full pass of every keyless collector, blocklists already cached. The tail is dead hosts waiting on connect timeouts. |
| Latency where every source answered | {clean_text} | {clean_where} | The same pass, split by source state. This is what the collectors cost when the free sources cooperate. |
| Latency where a source failed or refused | median **{failed['median']}s**, p95 {failed['p95']}s | the {failed['indicators']} indicators where at least one source did | A source that answers 429 or 503 is asked once more before its field is reported missing, so a throttled indicator pays the pause and the second attempt - except where the source has been refusing steadily, in which case the pause is skipped and the refusal is reported at once (see `docs/retry-pause.md`). That is deliberate either way: a refusal is not an answer. |
| Source health in this capture | {health} | captured {cap['captured_at']}, {cap.get('hours_since_previous', 'n/a')} h after the previous capture ({cap.get('previous_capture_at') or 'none on record'}){attempt_note} | Free keyless sources throttle, and a capture taken soon after another from the same machine sees more of it. The interval is here so a reader can discount one. |

Which source failed, in this capture. Each case file lists the fields it collected with the source that produced each one, and the errors it hit, so this is a recount of the {rel['cases']} case files in `bench/results/cases/`, not a second measurement. A source this capture never asked is not in the table: the IP-only lists were not consulted, because the sample is domains. {rel['own_fields']} fields record ioctrace's own collector deadline rather than a source answering, and are not counted as a source.

| Feed | Cases asked | Answered | Failed | Answer rate (answered / asked) | Read from |
| --- | --- | --- | --- | --- |
{source_rows}

What these numbers do **not** claim: that IOCTrace discovers indicators that are absent from the public lists. Nothing keyless can measure that, so it is not claimed. The honest statement is: the listed-positive set proves the path works, and the benign set measures how often a real domain is flagged."""
    path = os.path.join(ROOT, "README.md")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if START not in text or END not in text:
        raise SystemExit("README is missing the measured-section markers")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    # The header image's alt text quotes the same three figures, and it was hand-maintained: a fresh
    # capture left it stating a p95 the page below no longer said. It is rewritten from the same
    # summary now, so the two cannot disagree.
    alt = ("IOCTrace: %d of %d listed indicators flagged, %d of %d popular domains flagged, "
           "p95 %s s per indicator"
           % (det["malicious_flagged"], sample["malicious_total"],
              det["benign_flagged"], sample["benign_total"], lat["p95"]))
    head = re.sub(r'(<img src="[^"]*ioctrace-header\.svg" alt=")[^"]*(")', lambda m: m.group(1) + alt + m.group(2), head)
    updated = head + START + "\n" + block + "\n" + END + tail
    if "--check" in sys.argv:
        if updated != text:
            print("the README measured section is out of date; run python3 bench/render_readme.py")
            return 1
        print("README measured section matches bench/results/summary.json")
        return 0
    atomic_io.write_text(path, updated)
    print("README measured section updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
