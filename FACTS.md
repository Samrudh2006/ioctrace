# Facts

Every claim IOCTrace makes, how it was checked, and where the evidence is. If a claim here is wrong, the file next to it shows why.

Measured 2026-12-31T11:13:55Z by `bench/measure.py`. Raw output: `bench/results/summary.json`, per-indicator rows in `bench/results/rows.csv`, every case file in `bench/results/cases/`.

| Claim | How it was checked | Evidence |
| --- | --- | --- |
| 12 sources, none of them keyed | Each collector is a plain HTTPS or DNS request with no credential of any kind. Read `ioctrace/sources/` - there is no API-key parameter anywhere in the codebase. | `ioctrace/sources/*.py` |
| Every field carries its source, the fetched URL and a UTC fetch time | The evidence model raises `ProvenanceError` when a field is created without any of the four required values, so an unattributed value cannot be stored at all. Measured coverage: **1511 of 1511 fields** (100%). | `ioctrace/evidence.py`, `bench/results/summary.json` |
| The verdict is reproducible from the saved evidence | **75 of 75** saved cases replay to the identical score, band and ordered signal list, recomputed with no network. A tampered case is detected (`tests/test_replay.py`). The 389 committed case files were saved by 191 by 1.0.0, 75 by 1.1.367, 50 by 1.1.91, 47 by 1.1.380, 25 by 1.1.76, 1 by 1.1.194, so a match is a statement about the scorer and the fields those files carry, not about what today's collectors would collect. | `bench/results/summary.json`, `tests/test_replay.py` |
| The matching path works on real listed indicators | **50 of 50** indicators drawn from the OpenPhish feed and the Phishing Army blocklist came back suspicious or worse (100.0%). A miss is a parsing or matching bug, so this is a regression guard, not a discovery claim. | `bench/results/rows.csv` |
| Real popular domains are not flagged | **0 of 25** domains sampled from the Tranco top-100k came back suspicious or worse (0.0%). This is the false-positive rate of the whole verdict. | `bench/results/rows.csv` |
| Runs in about two seconds | Median **2.657s** per indicator with the blocklists cached, p95 10.798s. The tail is dead hosts waiting on connect timeouts. | `bench/results/summary.json` |
| A slow indicator is a failing source, not a slow collector | The same capture split by source state: no indicator in this run had every source answer, **2.657s** where at least one failed, timed out or refused (75). A refusal (429/503) is asked once more before its field is reported missing, which is where part of the second figure comes from. Both are counted from `bench/results/rows.csv`, not asserted. | `bench/results/rows.csv`, `bench/results/summary.json` |
| A capture states its own source health and its interval | **129 collector error events across 75 indicators**; 75 hit at least one; 119 of 488 source requests failed (24.4%) The two counts are not the same number and that is expected: 129 events against 119 failed requests, because the per-row column counts a retry attempt as its own event and the per-source table counts one failure per source per indicator. Captured 2026-12-31T11:13:55Z, 56.4 h after the previous capture (2026-12-29T02:51:09Z) and 3382.9 min after the previous attempt from this machine, taken in 4 budgeted chunks (the sources were asked once per chunk). Free sources throttle, so a capture taken soon after another from the same machine reads worse and can be discounted. | `bench/results/summary.json` |
| The weakest free source is named, not averaged away | Counted from the case files of the committed capture: Cert Spotter (SSLMate) CT API answered 1 of the 75 cases it was asked (1%); Direct HTTP request (socket) answered 45 of the 57 cases it was asked (79%). Every source's rate is in the README table and can be recounted from `bench/results/cases/` - a source is counted where it was asked, so the blocklists are not charged for domains they do not cover. | `bench/results/cases/`, `bench/results/summary.json` |
| No mock, demo or placeholder data | Every case in `bench/results/cases/` is a captured live run with real timestamps; the README examples are copied from real runs. There is no fixture file anywhere in the repository. | `bench/results/cases/`, `cases/` |
| crt.sh and the abuse.ch file exports are not used | crt.sh returned HTTP 502 during development and `urlhaus.abuse.ch/downloads/hostfile/` returned HTTP 410 with a notice that legacy exports were retired on 21 October 2026. Cert Spotter is used for CT instead. | observed 2026-12-24; `ioctrace/sources/ct.py` |
| No paid service is required at any point | The only network calls are to the twelve keyless sources listed in the README. No code path reads a key, a token or an account. | `ioctrace/sources/` |

## Limits stated plainly

- **Hashes**: no keyless reputation source covers file hashes today. A hash gets a case file and a verdict of `no_signal` with the reason written next to it, never a guess.
- **Discovery**: this tool does not find indicators that are absent from the public lists, and no measurement here claims it does.
- **Platforms**: Linux (Python 3.10 and 3.13), macOS (Python 3.12), Windows (Python 3.12) and a Termux userland all run in CI - 9 CI jobs: 4 matrix legs on the cli job, plus termux, guards, exhaustive, land-selftest, generators, counted from `.github/workflows/cross-platform.yml` rather than typed here. The Termux job uses the official `termux/termux-docker:x86_64` image through its own entrypoint, which drops root, so `pkg` runs as the unprivileged user it expects; it installs Python with `pkg install -y python`, copies the checkout into `$HOME` because Termux userlands have no `/tmp`, then runs the CLI, a live enrich and an offline replay.
- **Web UI**: a browser cannot read the blocklists or another site's TLS and HTTP headers, so the page labels its run partial and names what it skipped instead of showing a full-looking score it did not earn.

## Reproducing any number here

```bash
python3 bench/measure.py --sample 25     # rebuilds summary.json, rows.csv and every case file
python3 bench/render_readme.py           # rewrites the measured section of the README
python3 bench/render_facts.py            # rewrites this page from the same numbers
python3 -m unittest discover -s tests -v # 657 tests, no network
```
