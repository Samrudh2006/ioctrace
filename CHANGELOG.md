# Changelog

## 1.1.0 - 2026-12-27

**The page takes a file**
- A visitor can drop or choose a log excerpt, a CSV export, a ticket or any text file, or paste a list, and the page extracts every IP address, domain, `http(s)` URL and 32/40/64-character hash in it.
- Defanged indicators (`example[.]com`, `hxxp://host`) are refanged before classification; file names, version strings, MAC addresses and timestamps are rejected rather than looked up.
- Private, loopback, link-local, multicast and CIDR entries are listed with the reason they were not queried instead of being dropped, and each row names the line in the visitor's file it came from.
- The run queries at most ten indicators per press, sequentially, and reports how many more the input contained. The batch result downloads as JSON with every evidence bundle in it.

**Tests**
- The extractor's cases run under `unittest` through `tests/test_extract.py` (23 tests now). `tests/browser/batch.html` drives the page's own modules in a real browser for an end-to-end check.

## 1.0.0 - 2026-12-24

First release.

**Evidence model**
- Every field carries a source name, the exact URL fetched and a UTC fetch timestamp. The model refuses to create a field without them, so an unattributed value has no representation.
- Time-dependent facts (domain age, certificates issued in the last 30 days) are computed by the collector and stored as fields, which is what keeps replay honest.

**Collectors (twelve, none keyed)**
- DNS over HTTPS (Google Public DNS), RDAP via rdap.org, Team Cymru ASN and prefix, ipwho.is geolocation, Cert Spotter certificate transparency, direct TLS handshake, direct HTTP response, and the Spamhaus DROP, OpenPhish, Phishing Army, Tor exit and Feodo Tracker lists.
- Each collector runs in its own buffer under a hard deadline. An overrun is discarded rather than scored, and the timeout is written as a sourced field.

**Verdict**
- Thirteen weighted signals across five bands. The score is a pure function of the evidence, so the same case file always produces the same verdict.
- `--replay` recomputes a saved case offline and exits non-zero if the stored verdict no longer follows from the stored fields.

**Interfaces**
- `ioctrace <indicator>` with `--json`, `--save`, `--md`, `--replay`, `--no-lists`, `--refresh-lists`, `--timeout`.
- A static web page that runs the same collectors and scorer in the browser and labels its own run partial, because a browser cannot read the blocklists or cross-origin TLS and HTTP headers.

**Measured on 2026-12-24** (method and sample in `bench/results/summary.json`, regenerated into the README and FACTS.md):
- provenance 1,490 of 1,490 fields; replay 75 of 75 cases identical; 50 of 50 listed indicators flagged; 0 of 25 popular domains flagged; median 0.93s, p95 9.06s.
- Windows, macOS, Linux and a Termux userland in CI, each running the tests, a live enrich, a replay and the installed console script. The Termux job installs Python with `pkg` in the official Termux container.
