#!/usr/bin/env python3
"""Rewrite FACTS.md from bench/results/summary.json so the claims stay in step with the data."""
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


def _ci_claim() -> str:
    """What the workflow actually runs, read from the workflow."""
    path = os.path.join(ROOT, ".github", "workflows", "cross-platform.yml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    after_jobs = text.split("\njobs:", 1)[1]
    jobs = re.findall(r"^  ([a-z0-9_-]+):", after_jobs, re.M)
    legs = len(re.findall(r"^\s+- os:", after_jobs, re.M))
    total = (legs or 1) + (len(jobs) - 1)
    if legs:
        claim = "%d matrix legs on the %s job" % (legs, jobs[0])
        rest = jobs[1:]
        if rest:
            claim += ", plus " + ", ".join(rest)
    else:
        claim = ", ".join(jobs)
    return "%d CI job%s: %s" % (total, "" if total == 1 else "s", claim)


def _platforms() -> str:
    """The platforms and Python versions CI runs, read from the workflow matrix.

    This sentence said "Windows (Python 3.12), macOS (3.12), Linux (3.10 and 3.13)" while
    the "6 CI jobs" beside it was counted from the same file. Change a matrix leg and the
    count followed while the versions did not: one number in a sentence derived, the other
    typed, which is the shape this project keeps finding in its own prose.
    """
    path = os.path.join(ROOT, ".github", "workflows", "cross-platform.yml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    after_jobs = text.split("\njobs:", 1)[1]
    names = {"ubuntu": "Linux", "windows": "Windows", "macos": "macOS"}
    order = ["Linux", "macOS", "Windows"]
    found = {}
    for os_name, python in re.findall(r"^\s+- os: (\S+)\s*\n\s+python: \"?([0-9.]+)\"?", after_jobs, re.M):
        platform = None
        for prefix, label in names.items():
            if os_name.startswith(prefix):
                platform = label
        if platform is None:
            continue
        found.setdefault(platform, [])
        if python not in found[platform]:
            found[platform].append(python)
    if not found:
        return "no platform matrix in the workflow"
    parts = []
    for platform in order + [p for p in found if p not in order]:
        if platform not in found:
            continue
        versions = found[platform]
        joined = versions[0] if len(versions) == 1 else " and ".join(versions)
        parts.append("%s (Python %s)" % (platform, joined))
    return ", ".join(parts)


def _source_count() -> int:
    """How many third-party sources the package reads, counted from the sources themselves.

    Read from `render_figures.source_counts`, which is the one place the inventory is counted: it was
    imported from `check_source_count.counts` until 1.1.384 moved that guard's subject onto
    `results/figures.json`, and an import that names a function nobody has any more is a generator
    that fails with ImportError rather than a sentence that is wrong.
    """
    import sys as _sys
    _sys.path.insert(0, os.path.join(ROOT, "scripts"))
    from render_figures import source_counts as _counts
    collectors, sources = _counts()
    return sources


def main() -> int:
    with open(os.path.join(HERE, "results", "summary.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    p, r, d, l = s["provenance"], s["replay"], s["detection"], s["latency_seconds"]
    split, avail, cap = s["latency_by_source_state"], s["source_availability"], s["capture"]
    health = source_health.sentence(s) + source_health.difference_note(s)
    clean, failed = split["every_source_answered"], split["a_source_failed_or_refused"]
    # A median over zero indicators is 0, and "median 0s (0 indicators)" reads as a measurement.
    clean_text = ("median **%ss** where every source answered (%d indicators)"
                  % (clean["median"], clean["indicators"])) if clean["indicators"] \
        else "no indicator in this run had every source answer"
    rel = s["source_reliability"]
    _worst = sorted(rel["sources"], key=lambda item: item["answer_rate"])[:2]
    weak = "; ".join("%s answered %d of the %d cases it was asked (%.0f%%)"
                     % (item["source"], item["answered"], item["asked"], item["answer_rate"] * 100)
                     for item in _worst)
    _minutes = cap.get("minutes_since_previous_attempt")
    attempt_note = (" and %s min after the previous attempt from this machine" % _minutes
                    if _minutes is not None else "")
    if cap.get("plan_chunks"):
        attempt_note += (", taken in %d budgeted chunks (the sources were asked once per "
                         "chunk)" % cap["plan_chunks"])
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from case_builds import sentence as _build_sentence
    build_note = _build_sentence()
    # "five jobs" was a number a reader could not resolve: the file has three job keys,
    # four matrix legs on the first one, and six runs in total. The counts are read from
    # the workflow now, and the sentence says which is which.
    ci_claim = _ci_claim()
    platforms = _platforms()
    sources = _source_count()
    # The test count on this page was typed once as "20 offline tests" and stayed there
    # while the suite grew to 227: a facts page with a wrong number on it is the one
    # place that cannot afford one. It is read from the README sentence that
    # scripts/check_test_count.py holds against the suite, and the guard reads this page
    # too now.
    import re as _re
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as _fh:
        _readme = _fh.read()
    _stated = _re.search(r"# (\d+) tests, no network", _readme)
    if not _stated:
        raise SystemExit("README has no guarded test-count sentence for FACTS.md to copy")
    tests = _stated.group(1)
    text = f"""# Facts

Every claim IOCTrace makes, how it was checked, and where the evidence is. If a claim here is wrong, the file next to it shows why.

Measured {s['generated_at']} by `bench/measure.py`. Raw output: `bench/results/summary.json`, per-indicator rows in `bench/results/rows.csv`, every case file in `bench/results/cases/`.

| Claim | How it was checked | Evidence |
| --- | --- | --- |
| {sources} sources, none of them keyed | Each collector is a plain HTTPS or DNS request with no credential of any kind. Read `ioctrace/sources/` - there is no API-key parameter anywhere in the codebase. | `ioctrace/sources/*.py` |
| Every field carries its source, the fetched URL and a UTC fetch time | The evidence model raises `ProvenanceError` when a field is created without any of the four required values, so an unattributed value cannot be stored at all. Measured coverage: **{p['fields_with_provenance']} of {p['fields']} fields** ({p['coverage'] * 100:.0f}%). | `ioctrace/evidence.py`, `bench/results/summary.json` |
| The verdict is reproducible from the saved evidence | **{r['matched']} of {r['cases']}** saved cases replay to the identical score, band and ordered signal list, recomputed with no network. A tampered case is detected (`tests/test_replay.py`). {build_note} | `bench/results/summary.json`, `tests/test_replay.py` |
| The matching path works on real listed indicators | **{d['malicious_flagged']} of {s['sample']['malicious_total']}** indicators drawn from the OpenPhish feed and the Phishing Army blocklist came back suspicious or worse ({d['malicious_rate'] * 100:.1f}%). A miss is a parsing or matching bug, so this is a regression guard, not a discovery claim. | `bench/results/rows.csv` |
| Real popular domains are not flagged | **{d['benign_flagged']} of {s['sample']['benign_total']}** domains sampled from the Tranco top-100k came back suspicious or worse ({d['benign_rate'] * 100:.1f}%). This is the false-positive rate of the whole verdict. | `bench/results/rows.csv` |
| Runs in about two seconds | Median **{l['median']}s** per indicator with the blocklists cached, p95 {l['p95']}s. The tail is dead hosts waiting on connect timeouts. | `bench/results/summary.json` |
| A slow indicator is a failing source, not a slow collector | The same capture split by source state: {clean_text}, **{failed['median']}s** where at least one failed, timed out or refused ({failed['indicators']}). A refusal (429/503) is asked once more before its field is reported missing, which is where part of the second figure comes from. Both are counted from `bench/results/rows.csv`, not asserted. | `bench/results/rows.csv`, `bench/results/summary.json` |
| A capture states its own source health and its interval | {health} Captured {cap['captured_at']}, {cap.get('hours_since_previous', 'n/a')} h after the previous capture ({cap.get('previous_capture_at') or 'none on record'}){attempt_note}. Free sources throttle, so a capture taken soon after another from the same machine reads worse and can be discounted. | `bench/results/summary.json` |
| The weakest free source is named, not averaged away | Counted from the case files of the committed capture: {weak}. Every source's rate is in the README table and can be recounted from `bench/results/cases/` - a source is counted where it was asked, so the blocklists are not charged for domains they do not cover. | `bench/results/cases/`, `bench/results/summary.json` |
| No mock, demo or placeholder data | Every case in `bench/results/cases/` is a captured live run with real timestamps; the README examples are copied from real runs. There is no fixture file anywhere in the repository. | `bench/results/cases/`, `cases/` |
| crt.sh and the abuse.ch file exports are not used | crt.sh returned HTTP 502 during development and `urlhaus.abuse.ch/downloads/hostfile/` returned HTTP 410 with a notice that legacy exports were retired on 21 October 2026. Cert Spotter is used for CT instead. | observed 2026-12-24; `ioctrace/sources/ct.py` |
| No paid service is required at any point | The only network calls are to the twelve keyless sources listed in the README. No code path reads a key, a token or an account. | `ioctrace/sources/` |

## Limits stated plainly

- **Hashes**: no keyless reputation source covers file hashes today. A hash gets a case file and a verdict of `no_signal` with the reason written next to it, never a guess.
- **Discovery**: this tool does not find indicators that are absent from the public lists, and no measurement here claims it does.
- **Platforms**: {platforms} and a Termux userland all run in CI - {ci_claim}, counted from `.github/workflows/cross-platform.yml` rather than typed here. The Termux job uses the official `termux/termux-docker:x86_64` image through its own entrypoint, which drops root, so `pkg` runs as the unprivileged user it expects; it installs Python with `pkg install -y python`, copies the checkout into `$HOME` because Termux userlands have no `/tmp`, then runs the CLI, a live enrich and an offline replay.
- **Web UI**: a browser cannot read the blocklists or another site's TLS and HTTP headers, so the page labels its run partial and names what it skipped instead of showing a full-looking score it did not earn.

## Reproducing any number here

```bash
python3 bench/measure.py --sample 25     # rebuilds summary.json, rows.csv and every case file
python3 bench/render_readme.py           # rewrites the measured section of the README
python3 bench/render_facts.py            # rewrites this page from the same numbers
python3 -m unittest discover -s tests -v # {tests} tests, no network
```
"""
    target = os.path.join(ROOT, "FACTS.md")
    if "--check" in sys.argv:
        # A document a generator rewrites whole has to be checked against that
        # generator, or a hand edit silently becomes the thing that is published
        # while the next regeneration deletes it.
        current = open(target, encoding="utf-8").read() if os.path.exists(target) else ""
        if current != text:
            print("FACTS.md is out of date; run python3 bench/render_facts.py")
            return 1
        print("FACTS.md matches bench/results/summary.json")
        return 0
    atomic_io.write_text(target, text)
    print("FACTS.md updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
