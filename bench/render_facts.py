#!/usr/bin/env python3
"""Rewrite FACTS.md from bench/results/summary.json so the claims stay in step with the data."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main() -> int:
    with open(os.path.join(HERE, "results", "summary.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    p, r, d, l = s["provenance"], s["replay"], s["detection"], s["latency_seconds"]
    text = f"""# Facts

Every claim IOCTrace makes, how it was checked, and where the evidence is. If a claim here is wrong, the file next to it shows why.

Measured {s['generated_at']} by `bench/measure.py`. Raw output: `bench/results/summary.json`, per-indicator rows in `bench/results/rows.csv`, every case file in `bench/results/cases/`.

| Claim | How it was checked | Evidence |
| --- | --- | --- |
| Twelve sources, none of them keyed | Each collector is a plain HTTPS or DNS request with no credential of any kind. Read `ioctrace/sources/` - there is no API-key parameter anywhere in the codebase. | `ioctrace/sources/*.py` |
| Every field carries its source, the fetched URL and a UTC fetch time | The evidence model raises `ProvenanceError` when a field is created without any of the four required values, so an unattributed value cannot be stored at all. Measured coverage: **{p['fields_with_provenance']} of {p['fields']} fields** ({p['coverage'] * 100:.0f}%). | `ioctrace/evidence.py`, `bench/results/summary.json` |
| The verdict is reproducible from the saved evidence | **{r['matched']} of {r['cases']}** saved cases replay to the identical score, band and ordered signal list, recomputed with no network. A tampered case is detected (`tests/test_replay.py`). | `bench/results/summary.json`, `tests/test_replay.py` |
| The matching path works on real listed indicators | **{d['malicious_flagged']} of {s['sample']['malicious_total']}** indicators drawn from the OpenPhish feed and the Phishing Army blocklist came back suspicious or worse ({d['malicious_rate'] * 100:.1f}%). A miss is a parsing or matching bug, so this is a regression guard, not a discovery claim. | `bench/results/rows.csv` |
| Real popular domains are not flagged | **{d['benign_flagged']} of {s['sample']['benign_total']}** domains sampled from the Tranco top-100k came back suspicious or worse ({d['benign_rate'] * 100:.1f}%). This is the false-positive rate of the whole verdict. | `bench/results/rows.csv` |
| Runs in about two seconds | Median **{l['median']}s** per indicator with the blocklists cached, p95 {l['p95']}s. The tail is dead hosts waiting on connect timeouts. | `bench/results/summary.json` |
| No mock, demo or placeholder data | Every case in `bench/results/cases/` is a captured live run with real timestamps; the README examples are copied from real runs. There is no fixture file anywhere in the repository. | `bench/results/cases/`, `cases/` |
| crt.sh and the abuse.ch file exports are not used | crt.sh returned HTTP 502 during development and `urlhaus.abuse.ch/downloads/hostfile/` returned HTTP 410 with a notice that legacy exports were retired on 21 October 2026. Cert Spotter is used for CT instead. | observed 2026-12-24; `ioctrace/sources/ct.py` |
| No paid service is required at any point | The only network calls are to the twelve keyless sources listed in the README. No code path reads a key, a token or an account. | `ioctrace/sources/` |

## Limits stated plainly

- **Hashes**: no keyless reputation source covers file hashes today. A hash gets a case file and a verdict of `no_signal` with the reason written next to it, never a guess.
- **Discovery**: this tool does not find indicators that are absent from the public lists, and no measurement here claims it does.
- **Platforms**: the code is standard library only, so it has no platform-specific dependency, but the recorded runs are Linux with Python 3.10. Windows and Termux runs are still to be recorded.
- **Web UI**: a browser cannot read the blocklists or another site's TLS and HTTP headers, so the page labels its run partial and names what it skipped instead of showing a full-looking score it did not earn.

## Reproducing any number here

```bash
python3 bench/measure.py --sample 25     # rebuilds summary.json, rows.csv and every case file
python3 bench/render_readme.py           # rewrites the measured section of the README
python3 bench/render_facts.py            # rewrites this page from the same numbers
python3 -m unittest discover -s tests -v # 20 offline tests
```
"""
    with open(os.path.join(ROOT, "FACTS.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print("FACTS.md updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
