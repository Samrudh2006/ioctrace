# Changelog

## 1.1.1 - 2026-12-27

**Every asset URL carries its file's hash**
- GitHub Pages serves these files with `cache-control: max-age=600` and no purge, so a page asking for `extract.js` could run whatever copy the browser kept for up to ten minutes after a deploy. On this day that produced a wrong answer: the live console ran the pre-fix extractor and reported two indicators for a paste that had three in it, while the site was already serving the fix.
- `scripts/stamp_assets.py` writes each local script, stylesheet and framed page's own SHA-256 (first eight hex characters) into the URL that `console.html`, `index.html` and the two `tests/browser/` harness pages ask for. Nothing is hand-kept; the pass repeats until stable, because `console.html`'s hash feeds the iframe URL in `index.html`.
- `scripts/check_asset_versions.py` recomputes every hash on each `check_all.py` run and fails when a page still names an older one.
- Verified in a browser with a warm cache and Pages' own headers: after the file changed, the old URL made no request and served the old code; the hashed URL fetched and ran the new code.
- Still true, and stated rather than hidden: an HTML entry point is itself cached for up to ten minutes, so a returning browser can hold one whole previous page. It now references content-addressed assets, so the worst case is an old page, never a new page running old code.

**An old page with a new script**
- The hash in the URL stops a new page running an old script. It cannot stop the reverse: a returning reader holding yesterday's markup and today's script. Every control in `app.js` is now bound through a lookup that gives up when the element is absent, so one missing button cannot take the other eleven listeners with it, and when the markup it expects is missing the page says it is an older cached copy and offers a reload that bypasses the cache.
- Tested against the previous `console.html` and the previous `index.html` with the current scripts: zero console errors on both, the notice shown on the old console, and the Enrich button on that old page still ran a real collection ("querying Google Public DNS..."). The iframe needs no separate guard: its URL carries `console.html`'s hash, so the frame is always one consistent generation.

**Files bigger than one press**
- A file with more than ten indicators is read in presses of ten. "Query the next 10" continues where the last press stopped, the table accumulates, and the summary is recomputed over everything read so far. Skipped entries are reported once, on the first press, rather than repeated on every page.

**Measured**
- Ten indicators through the page on 2026-12-27: 18.4 s, 152 fields all with provenance, 25 source answers, 9 queried, 1 skipped as private, 11 source requests refused or throttled and named per row. Captured in `bench/results/batch-web-2026-12-27.json` from `tests/browser/batch.html`; a browser run against live sources, so CI does not regenerate it.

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
