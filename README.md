# IOCTrace

<p align="center"><img src="https://raw.githubusercontent.com/Samrudh2006/ioctrace/main/docs/img/ioctrace-header.svg" alt="IOCTrace: 50 of 50 listed indicators flagged, 0 of 25 popular domains flagged, p95 10.798 s per indicator" width="940"></p>

<p align="center">
  <a href="https://samrudh2006.github.io/ioctrace/"><img alt="Live page" src="https://img.shields.io/badge/live-page-1d4ed8?style=flat-square"></a>
  <a href="https://github.com/Samrudh2006/ioctrace/actions"><img alt="CI" src="https://github.com/Samrudh2006/ioctrace/actions/workflows/cross-platform.yml/badge.svg"></a>
  <img alt="tests: 678" src="https://img.shields.io/badge/tests-678-1d4ed8?style=flat-square">
  <img alt="python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-1d4ed8?style=flat-square">
  <a href="LICENSE"><img alt="licence: MIT" src="https://img.shields.io/badge/licence-MIT-1d4ed8?style=flat-square"></a>
  <img alt="dependencies: none" src="https://img.shields.io/badge/dependencies-none-1d4ed8?style=flat-square">
</p>

**[Live page: samrudh2006.github.io/ioctrace](https://samrudh2006.github.io/ioctrace/)** &nbsp;·&nbsp; runs in the browser, no install, no account, no key

Measured: **1,379 of 1,379** provenance fields traceable to the exact URL that produced them, re-checkable from the committed result files.


**IOC enrichment with an audit trail.** Paste an IP, a domain, a URL or a file hash and get one scored verdict in which **every field carries the source it came from, the exact URL that was fetched and the UTC time of the fetch** - so the verdict can be replayed from the saved case file with no network at all.

Most indicator tools hand you a number. A number is not something an analyst can put in a report. This one hands you the number *and* the receipts, and it can prove the number still follows from the receipts.

**Live page:** https://samrudh2006.github.io/ioctrace/ - the same collectors and the same scorer in your browser. It runs without the blocklists and without cross-origin TLS and HTTP headers, so it labels its own verdict *partial* and names what it skipped. The command line tool does the full run. Both surfaces retry a throttled source once after a 1.5 s pause. The page has no collector deadline to fit into; on the command line the retry is sized rather than added - it happens only when the refusal arrived within the first half of the request's own timeout, and the second attempt gets what is left after the pause, so the 8 s collector deadline still holds. A refusal that comes back too late is recorded as the source's answer, with the reason kept on the response. The page also remembers a host that refused for the rest of a batch; the command line runs one indicator per invocation, so it has no batch to remember.

### Try it now

**<https://samrudh2006.github.io/ioctrace/>** - paste an indicator, or drop in the file you already have, and read the verdict with the receipts beside it. The page runs the same collectors and the same scorer, without the blocklists and without cross-origin TLS and HTTP headers, so it labels its own answer *partial* and names what it skipped. No install, no account, no key.

### A file of indicators, not just one string

An incident gives an analyst a file: a log excerpt, a CSV export from the SIEM, a mail header, a ticket with a list of addresses in it. The second box on the page takes that file - dropped or chosen - or a pasted list, and runs the same collectors and the same scorer over every indicator in it - without the blocklists and without cross-origin TLS and HTTP headers, as above.

- It reads IP addresses, domains, `http(s)` URLs and 32/40/64-character file hashes out of arbitrary text, and refangs defanged indicators (`example[.]com`, `hxxp://host`) before classifying them.
- What it will not query, it lists with the reason instead of dropping: private, loopback, link-local, multicast, documentation and CIDR entries are shown as skipped, so the reader sees the page's judgement and can disagree with it. An IPv4 address written in IPv6 form (`::ffff:8.8.8.8`, `::ffff:808:808`) is read as the IPv4 address inside and queried as that, and `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` and `192.0.0.0/24` are named as documentation or reserved rather than queried for a 404.
- A destination written with its port (`dst=host.example:8080`) is read as the host, the way an address with a port already was; before that the whole token failed every branch and the indicator disappeared from a file that plainly contained it.
- File names that look like domains (`app.log`, `bundle.js`), version strings (`1.2.3`), MAC addresses and timestamps are not treated as indicators.
- Every row names the line in the visitor's own file it came from.
- The whole file is read, not its first screenful: the box below is a display of the input and holds the first 20 KB, while the extractor gets the file up to 2,000,000 characters cut on a line boundary. When a bound is reached the note names it with numbers rather than letting a cut file look like a short one - a 2.4 MB log reports "the page read the first 1.9 MB (up to line 33333) and did not read the rest".
- What it does not query at all is still counted, not dropped in silence: a file of mailboxes reads "Set aside and not queried: 200 email addresses (mailboxes are not enriched by this tool), 19,004 other tokens" instead of "no indicator found".
- A run queries at most ten indicators and says how many more it found, so a free keyless source is not asked for hundreds of lookups by one visitor.
- The batch result downloads as JSON with every per-indicator evidence bundle inside it, which replays one indicator at a time in the CLI, and the file records the build that produced it. The CSV carries the same two facts a reader needs away from the page: the collection time and the build, per row, because the file name is the first thing a spreadsheet loses.
- The CSV export names the sources that failed, not only how many (`failed_sources`, deduplicated, beside `sources_failed`), because a count cannot tell a shared quota from a broken row: a six-indicator batch on the live page had one failure on every row and it was Cert Spotter answering HTTP 429 in all six. It also carries an `input` column on every row saying whether the rows came from the whole input or part of it, and how the bytes were read (`read-as-utf-16le`, `undecodable-5000`, `nul-7`): `whole`, or the cuts it hit, such as `cut-lines-20000-of-25000 not-queried-12`. A CSV is opened away from the page, where a file cut at 20,000 lines, a file read only to its first 1.9 MB and a list with 12 indicators still unqueried would otherwise export rows identical to a complete one. A press of **Analyse list** after a big file has been chosen reads the box, which holds the first 20 KB of that file, and it exports as `cut-chars-20000-of-126396` for the same reason: the note beside the file name says it on the page, and the note does not travel with the download. A `coverage` column says the same about the tool rather than the input: `sources-5-of-12` for a run in the browser, which reads five of the twelve sources, `replay-no-collector-run` for a replayed file, which queried nothing, and `unrecorded` for a file that does not say. Without it a row from the page looks like a row from the command line, and the seven of them a browser cannot read are invisible in the one file that leaves the page.
- The CSV export neutralises a cell that begins with `=`, `+`, `-`, `@`, a tab or a carriage return by prefixing a single quote, because a spreadsheet runs those as formulas. The paste path cannot produce one - no indicator kind the extractor emits begins with those characters - but a replayed batch file that came from somewhere else can, and the export is the file an analyst opens in a spreadsheet. The number of rows changed is reported when the file is downloaded, the last column (`neutralised`) marks them, and the JSON download keeps the value exactly as it came in.

### Every bound says when it is hit

- A file is decoded by its own byte-order mark: UTF-8, UTF-16LE and UTF-16BE are read as what they are, and a file whose bytes do not decode is reported with the number of characters that could not be read instead of looking clean and empty. A UTF-16 file saved without a byte-order mark is named too - the page counts its NUL characters and says the file is probably UTF-16, because "no indicator found" about a file full of them is a wrong answer, not an empty one.
- Replay reads a saved file the same way: by its own byte-order mark, with a diagnosis when it is not JSON. An empty file says it is empty, a file that ends mid-structure says it may have been cut short, a UTF-16 file saved without a byte-order mark is named as that, and a file handed to the wrong replay says which control replays it. A flat "Unexpected token" used to be the only answer whatever the cause.

- A permalink that cannot be read says so. A fragment that is not a list, or a link cut short by the chat app or terminal that carried it, used to leave an empty box with no explanation, which looks exactly like a page opened without a link. The link carries the line count it was made with (`&n=`), so a cut that still decodes - the case a length check cannot see - is caught too: the box stays empty and the message names both counts.

- Remembering a list is opt-in and removable: tick **Remember this list on this device** and the list's text is kept in this browser's own storage, so a reload does not lose it. Nothing is written until the box is ticked, the list is never sent anywhere, and unticking the box or pressing Clear deletes it. A list over 100,000 characters is refused with both numbers rather than stored shortened, because a stored copy that is quietly shorter than the list it claims to be is exactly the loss this tool is built to avoid. A list remembered after a big file is the first 20,000 characters the box held, and both the save and the restore say which file it came from and how much of it is missing. The privacy page says the same thing.

The same rule inside a source: a DNS `Status` of 2 or 5 is a resolver failure, not a name without records, and a body is decoded with the charset it declares rather than as UTF-8 with the damage counted and recorded (`web.body_charset`, `web.body_undecodable`).

A source that answers HTTP 200 with a body it cannot be is a failed source, not an empty one: a Cert Spotter body that is not a list, an RDAP 200 carrying an `errorCode`, an ipwho.is body with none of the fields it exists for, and a DNS `Status` of 2 or 5 are each recorded as that source failing, with the reason, because silence in an evidence model reads as "this source had nothing to say".

That refusal has been watched firing on real bodies from real sites, not only on mocked ones: `bench/probe_blocklist_refusal.py` fetches an HTML page and a markdown file over HTTPS through the same code the five lists go through, and the tool refuses both - "the body is an HTML page, not a blocklist" and "the body parsed to 0 entries, so it cannot say an indicator is absent". It is a probe rather than a test because it needs the network. What is still unproven is narrower: that one of the five list URLs itself misbehaves has not been observed.

A downloaded blocklist is refused unless it can be a list: a URL that answers HTTP 200 with an HTML block page, a captcha wall or a "this feed has moved" notice parses to zero entries, and a zero-entry list would report every indicator as absent. That refusal happens before the body is cached, so a block page cannot be reused for six hours, and a cached body that cannot be a list is refetched instead of trusted.

Every limit in this tool - the characters read from a file, the lines scanned, the ten indicators one press queries, the eight-second request timeout, the twenty-five-second budget per indicator, the ninety-second batch budget, the byte bound on a blocklist body - either says when it is reached or is proved not to cut anything. [`BOUNDS.md`](BOUNDS.md) is that list: **49 bounds, 39 named when hit, 3 display only, 7 that cut nothing**.

It is generated from `bounds.json`, and `scripts/check_bounds.py` fails the build when a bound-shaped line in the code - a slice, a limit, a max, a timeout, a budget constant - has no entry in that list. That is the point: a bound nobody wrote down is how input goes missing. It is how the console came to read a 305 KB log as its first 20 KB and report no indicators found.

The page cannot read every source the command line can, and it says which. `scripts/check_page_sources.py` reads the twelve sources out of `ioctrace/sources/` and the five the page names, and fails the build when a source is neither read by the page nor named in its not-checked list - or when the page still apologises for a source it does read. The first time that check ran it counted eleven, because the pattern that finds the blocklist feeds had no digits in it and `feodo_c2` is not all letters: the same silent undercount it exists to catch, one level up.

A hostile indicator does not choose where the tool fetches. Every request is http(s) to a public address, checked on the address the name actually resolves to, so a public name pointing at `127.0.0.1` or at the cloud metadata range is refused; and a redirect may not leave the host and port it was asked about. RDAP is the one caller allowed to leave, because forwarding a query to the registry that answers for the name is its entire job. When a hop is followed it is recorded as its own field (`rdap.redirect_chain`), and a chain that loops is refused and named rather than walked. Measured on the live run above: `https://rdap.org/domain/example.com -> https://rdap.verisign.com/com/...` appears in the case file as a field, not as a silent `final_url`.

One guard reads the site rather than the disk: `scripts/check_live.py` asks GitHub which commit Pages last deployed and, only when that is this checkout, compares nine served files byte for byte with the committed ones. A deploy that is behind, or a fetch that does not answer, prints `unverified: ...` and passes - being behind is normal for a minute after a push, and a guard that goes red for it teaches people to ignore it. A commit that matches while the bytes differ is a real contradiction and fails, naming the files and both hashes.

The checks are themselves checked against broken input. `scripts/check_generators_fail.py` breaks one number in each generated artefact - `FACTS.md`, the README's measured section, `BOUNDS.md`, the test count in the README and on the landing page, the source counts in the README, the pages and the facts page, the platforms and Python versions the facts page says CI runs, the asset hashes, the figures on the landing page, the bench summary's derived split, the shipped pages' network calls, the published figures file, the landing page's generated figures, a credential read in the package, a case file with its collection time removed, the console's stated press limits, the input bounds the README and the console state, the page's claim to run the command line's collectors, the coverage token every downloaded row carries and the sentence under the batch table that repeats it, the numbers the README quotes from a committed browser capture, every figure drawn into the header image, the numbers the landing page cites from a committed file, the commit the README's screenshots record, the hover state the hero buttons carry, the test named beside a limit in the honest-limits table, the numbers in the sentence that refuses a list over the remembering cap, the list a permalink carries when it is longer than a hand-typed one, the list-item rule a list on the landing page has to keep, the date and build beside a published score, the code's own word for a stage in the caption that claims to use them, a temporary path written as a literal, a --write flag offered by a script that writes nothing, the words a replay uses when the file carries no band, the reason a batch row with no stored verdict was not compared, the words the command line uses for a missing band against the page's, the capture time on the console card's bar, a zero-width space inside a rendered hash, a guard that says it could not decide and then exits 0, the last generator case dropped from the workflow's slices, the page's own weight beside a number its files hold, a layout change the hero pictures do not show - runs the owning check, and requires it to fail: **43 of 43**. One case runs the other way: it adds a gitignored build artefact and requires the run to stay clean: **1 of 1**, because a guard whose whole purpose is not to fire cannot be held by a case that only proves firing. The count in that sentence is compared with the cases the guard runs, so it cannot drift from the list beside it. It found one on its first run: the landing-page check asked whether a figure appeared somewhere on the page, so changing one of the four copies of "50 of 50" to "51 of 50" passed. Every copy is now compared to the bench. `check_all.py` also fails when fewer guards run than its floor, so a deleted guard cannot quietly stop running.

### What the asset hash does and does not promise

The URL a page asks for carries the file's own SHA-256, so a changed script has a URL no browser has cached and an unchanged one keeps the URL it already had. `scripts/check_asset_versions.py` fails the build when a page and the file it names disagree.

Two limits, both measured rather than assumed:

- **The document itself is still cached.** GitHub Pages serves `console.html` and `index.html` with `max-age=600` and no header control, so a returning reader can hold one whole previous page for up to ten minutes. That page references its own generation's assets, so the worst case is an old page, never a new page running old code.
- **Edges converge after a deploy, not at the instant of it.** While verifying the first stamped deploy, one fetch of `style.css?v=<new>` returned the new bytes and matched its hash, and a plain fetch of the same file forty seconds later from another edge returned the previous copy; a minute after that both agreed. Pages ignores the query string when serving, so the failure inside that window is old bytes rather than a 404, and it self-corrects.

- **Pushed and live can be minutes apart with nothing wrong.** GitHub Pages builds queue behind each other. On 2026-12-27 two builds sat `in_progress` and `pending` while the site still served the generation before them, and the site was three minutes behind `main` with no failure anywhere. The Actions API is the way to tell this apart from the other two causes - a queued build, a slow edge, and a browser holding a cached document all look identical from the outside, and none of them is worth pushing again for.

An old page with a new script is a third case the hash cannot prevent, and it is handled in `app.js`: every control binds through a lookup that skips a missing element, and a page missing the controls the script expects says it is an older cached copy and offers a reload that bypasses the cache.

### The replay claim, checked rather than asserted

The page says the verdict replays from the saved evidence. That is now a control, not a sentence.

A downloaded batch can be given back to the page - "Replay a saved batch" - and every scored row is recomputed from the evidence inside the file, with a line saying how many rows came back identical and naming any that did not. The replay path calls no collector, reads no clock and touches no network. A replay proves the saved fields still score the same; it does not prove a fresh run would collect the same fields, so a case file whose `tool.version` is not the build replaying it says both versions out loud - on the command line under the indicator, on the page in the replay line - and a file that names no build says that too.

Verified with the network cut: a saved three-indicator batch was replayed in a browser where every host except `127.0.0.1` was unresolvable. Result: **2 of 2 scored rows recomputed to the identical score, band and signal list**, the evidence table rendered from the file with its original fetch time (`2026-12-27T19:17:34Z`, the capture time, not the replay time), and no request left the page.

The command line names the same file problems the page does, in one line and with exit code 2 rather than a Python traceback: an empty file says it is empty, a file that ends mid-structure says it may have been cut short, a UTF-16 file saved without a byte-order mark is named as that (the command line counts the NUL characters that betray it - a shared list, `bench/case-file-cases.json`, fails when either surface stops naming one of the cases both must recognise), and a file with no evidence object says there is nothing to replay. A batch file is replayed too - row by row, from the evidence inside each row, with a line naming how many rows came back identical and any that did not, and the rows that were never decided counted apart rather than folded into the total.

Replay reports three outcomes, not two, because signals are listed by weight and an order is part of the verdict. A file whose score, band and signal list reproduce is a match; a file that reproduces its score and band but presents the same signals in a different order is reported as exactly that, with both orders named; anything else is a mismatch. The command line gives each its own exit code - 0 reproduced, 4 reproduced with the signals in a different order, 3 did not reproduce - so a script can tell them apart, and a future scorer that reorders its signals produces a legible note on every historical file instead of a wall of mismatches that teaches a reader to ignore the check.

The same check runs without a browser, in `bench/replay_batch.js` over the committed `cases/batch-example.json`, and `tests/test_batch_replay.py` runs it in the suite. A tampered copy of the file fails it by name: `stored 99/low, recomputed 10/low`.

**What replay does not prove.** It shows the verdict follows from the evidence in the file. It does not show the file came from a real fetch: a file whose source URL, fetch time and score were edited consistently would replay identically. Closing that needs a seal over the evidence, which this tool does not have; the limit is stated here and in the page rather than left for a reader to find.

### Sharing the input, not the result

"Copy a permalink" puts the pasted list in the URL fragment. A colleague opening it finds the same input in the box and presses Analyse list themselves; nothing about a verdict travels. The fragment is the one part of a URL a browser never sends to a server, this page loads nothing from a third party before that button is pressed, and the page says all of that next to the button - along with the part that matters more: anyone you send the link to can read the list, and it will sit in your chat history, browser history and clipboard.

### A measured batch, not a claim

Ten indicators through the page's own path - five popular domains, three public addresses, one private address and one file hash - captured in `bench/results/batch-web-2026-12-27.json`: **143 fields, all 143 carrying their source URL and fetch time**, 23 source answers, 9 indicators queried and 1 skipped as private, and **13 source requests refused or throttled** by the free services, each named in its row's Failed column instead of the row looking clean. The capture records no wall-clock duration, so none is quoted here; a run this page reports the numbers of is the file, and a number the file does not hold is not one a reader could check.

The refusals are what makes a batch slow rather than the collectors: a request the free services throttle (HTTP 429 or 503) is retried once after a 1.5 s pause, so thirteen refusals is about twenty seconds of deliberate waiting, and a refusal that is not a throttle - a 403, a timeout, a body that is not JSON - is not retried, because waiting again would not change it. A batch number from this tool is a sample of the free tier's mood, not a constant, and it is reported as the sample it is.

What the DNS phase costs is measured on its own with `bench/measure_dns.js`, and the run is committed as `bench/results/dns-timing-2026-12-29.json`: fifteen samples over five domains, the DNS phase **mean 32 ms, median 27 ms**, and the whole indicator beside it **mean 1750 ms, median 1728 ms**. The resolver is not the cost; a third-party API is, and the page can only bound that with its timeout.

This run is a browser run against the live sources, so CI does not regenerate it and it is not part of the bench numbers above. `tests/browser/batch.html` is the harness that produced the batch, and `node bench/measure_dns.js 3` produced the DNS timings.

A file with more than ten indicators is read in presses of ten: "Query the next 10" continues where the last press stopped and the table accumulates, so the pacing that keeps the free sources answering is never traded for speed.

The extraction cases run under the same `python3 -m unittest discover -s tests` as the rest of the suite (`tests/extract_test.js` via `tests/test_extract.py`); `tests/browser/batch.html` runs the page's own modules in a real browser against the live sources for an end-to-end check.

### Screenshots

These three images are of the landing page at the commit recorded in `docs/img/screenshots.json`, which also records the figures that commit's `results/figures.json` held; `scripts/check_screenshots.py` fails when the committed results move past them or the record stops matching the commit it names. That is a check on provenance, not on content: nothing reads the pixels, so an image here is a picture of a named commit and not evidence of a number.

| The page, with the five numbers and their files | What the code does, and the finding each step produces |
| --- | --- |
| <img src="https://raw.githubusercontent.com/Samrudh2006/ioctrace/main/docs/img/ioctrace-numbers-1440.png" alt="The measured strip: five numbers, each naming the file it comes from" width="640"> | <img src="https://raw.githubusercontent.com/Samrudh2006/ioctrace/main/docs/img/ioctrace-mech-1440.png" alt="The six steps, each with the finding it produces" width="640"> |
| Five numbers and two files: provenance coverage, replay determinism, listed positives, benign false positives and latency, each with the committed result file behind it - three of the five come from summary.json and two from rows.csv. | The six things the code does, in order, with the artefact each one produces. Captured from <https://samrudh2006.github.io/ioctrace/>, not from a local build. |

### Architecture

```mermaid
flowchart LR
  A[indicator] --> B[sources/<br/>keyless collectors]
  B --> C[evidence.py<br/>every field carries source, URL, UTC time]
  C --> D[score.py<br/>a pure function of the fields]
  D --> E[render.py<br/>verdict, signals, receipts]
  C --> F[case file<br/>replay with no network]
  F --> D
```

| Module | What it does | Where |
| --- | --- | --- |
| `indicator.py` | classifies the input: IP, domain, URL or hash | `ioctrace/indicator.py` |
| `sources/` | the keyless collectors, one per public source | `ioctrace/sources/` |
| `evidence.py` | the field model: a field without a source URL and a UTC time cannot be created | `ioctrace/evidence.py` |
| `score.py` | the verdict, computed from the fields alone, never from the network or the clock | `ioctrace/score.py` |
| `render.py` | the human and JSON output, with the receipts | `ioctrace/render.py` |
| `extract.js` | reads indicators out of a file or a pasted list, refangs them, and names what it will not query | `extract.js` |
| `batch.js` | runs the collectors and scorer over that list, one at a time, and totals the result | `batch.js` |
| `bench/measure.py` | produces the measured table below, and regenerates it into this README | `bench/measure.py` |
| `bench/measure_dns.js` | times the DNS phase and the whole indicator, so a saving and the thing that dominates are both visible | `bench/measure_dns.js` |

![IOCTrace running a live lookup in the browser](docs/live-page.png)

One real run, trimmed after the first signal. The 7 keyless collectors read 12 keyless sources between them, and this run asked seven of the twelve because the rest do not cover an address; the whole output is in `docs/sample-output.txt`, and `tests/test_readme_sample_is_real.py` checks that the lines below are the head of it and that the build named here is the build this tree is.

```text captured with ioctrace 1.1.453 on 2027-01-01; lines 1-10 of docs/sample-output.txt
$ ioctrace 1.10.16.1
indicator  1.10.16.1  (ipv4)
collected  2027-01-01T09:42:32Z

VERDICT  40/100  band: SUSPICIOUS
         weak signals only; corroborate before acting on it
         1 corroborating signal from 6 of 7 keyless sources asked; 16 of 16 fields carry their source URL and fetch time, so the verdict replays from the saved evidence. 1 source did not answer (ipwho.is) and was left out of the score. This verdict is drawn from a partial answer.

SIGNALS
   40  IP sits inside a Spamhaus DROP netblock (matched 1.10.16.0/20)
       evidence field: lists.spamhaus_drop
```

## Install and run

```bash
# not on PyPI yet: install from the repo
git clone https://github.com/Samrudh2006/ioctrace
cd ioctrace && pip install .
ioctrace 8.8.8.8
```

No package index needed - the tool is standard library only, so a clone runs as-is:

```bash
git clone https://github.com/Samrudh2006/ioctrace && cd ioctrace
python3 -m ioctrace example.com --save case.json
python3 -m ioctrace --replay case.json
```

| Platform | Command | Status |
| --- | --- | --- |
| Linux | `python3 -m ioctrace <indicator>` | CI, Python 3.10 and 3.13 |
| macOS | `python3 -m ioctrace <indicator>` | CI, Python 3.12 |
| Windows cmd / PowerShell | `py -m ioctrace <indicator>` | CI, Python 3.12 |
| Termux (Android) | `pkg install python && python -m ioctrace <indicator>` | CI, inside the official Termux userland container (x86_64): `pkg install python`, then the CLI, a live enrich and a replay |

Each CI job runs the offline tests, a live enrich, an offline replay of the saved case and the `pip install`-ed console script. The workflow is `.github/workflows/cross-platform.yml`; the run history is on the repository's Actions tab. Nothing in that table is a claim about a machine that never ran it.

The tool needs Python 3.8 or newer and nothing else: no pip packages, no compiler, no API keys, no account.

## What it collects, and from where

12 keyless sources across 7 collectors. Nothing here needs a key, a signup, a paid tier or a quota you can exhaust.

| Source | What it gives | Key needed |
| --- | --- | --- |
| Google Public DNS (DoH) | A, AAAA, NS, MX, TXT, CNAME, PTR, status | no |
| RDAP via rdap.org | registrar, creation/expiry dates, status, nameservers, network range | no |
| Team Cymru (DNS) | ASN, prefix, registry, allocation date, AS name | no |
| ipwho.is | country, city, organisation, ASN, IP type | no |
| Cert Spotter CT API | certificate count, first/last issuance, issuers, subdomain sample | no |
| Direct TLS handshake | verification result, issuer, validity window, SANs | no |
| Direct HTTP request | status, server, powered-by, security headers, tech hints, title | no |
| Spamhaus DROP | IP netblocks hijacked or leased by cybercriminals | no |
| OpenPhish community feed | live phishing URLs (matched on host) | no |
| Phishing Army | aggregated phishing domain blocklist | no |
| Tor exit list | exit-node IPs | no |
| Feodo Tracker | botnet command-and-control IPs | no |

crt.sh and the abuse.ch file exports are deliberately not used: crt.sh returned HTTP 502 during development and abuse.ch retired its keyless file exports on 21 October 2026.

## Measured results

Every number below is produced by `bench/measure.py` against live sources and regenerated into this section from `bench/results/summary.json`. The sample and the method sit next to each number; nothing here is an estimate.

<!-- MEASURED:START -->
Generated 2026-12-31T11:13:55Z by `bench/measure.py` (sample seeds and selection are in `bench/results/summary.json`).

| Measurement | Result | Sample | Method |
| --- | --- | --- | --- |
| Provenance coverage | **1511 of 1511 fields** (100%) carry a source URL and a UTC fetch time | 1511 fields across the whole run | A field counts as covered only when it has a key, a source name, a source URL and a UTC timestamp. The evidence model refuses to create a field without them, so a missing source is a crash, not a silent gap. |
| Replay determinism | **75 of 75 cases** (100%) replay to the identical verdict | 75 saved case files | Each case is reloaded from disk and re-scored from its fields alone, with no network. Score, band and the ordered signal list must match the stored verdict. The 389 committed case files were saved by 191 by 1.0.0, 75 by 1.1.367, 50 by 1.1.91, 47 by 1.1.380, 25 by 1.1.76, 1 by 1.1.194, so a match is a statement about the scorer and the fields those files carry, not about what today's collectors would collect. |
| Path completeness on listed malicious indicators | **50 of 50** flagged (100.0%) | 50 indicators (openphish: 25, phishing_army: 25) | Indicators drawn from two public hostile lists and run through the whole pipeline. This measures that the matching path works end to end; a miss would be a parsing or matching bug. |
| False positives on real popular domains | **0 of 25** flagged (0.0%) | 25 domains | Tranco top-100k of the top-1M list, uniform random sample, seed 20261224. This is the number that matters for trust: a benign domain should not come back suspicious. |
| Latency, every indicator | median **2.657s**, p95 10.798s, max 16.011s | every indicator in the run | Wall clock for one full pass of every keyless collector, blocklists already cached. The tail is dead hosts waiting on connect timeouts. |
| Latency where every source answered | not measured | no indicator in this run had every source answer | The same pass, split by source state. This is what the collectors cost when the free sources cooperate. |
| Latency where a source failed or refused | median **2.657s**, p95 10.798s | the 75 indicators where at least one source did | A source that answers 429 or 503 is asked once more before its field is reported missing, so a throttled indicator pays the pause and the second attempt. That is deliberate: a refusal is not an answer. |
| Source health in this capture | **129 collector error events across 75 indicators**; 75 hit at least one; 119 of 488 source requests failed (24.4%) The two counts are not the same number and that is expected: 129 events against 119 failed requests, because the per-row column counts a retry attempt as its own event and the per-source table counts one failure per source per indicator. | captured 2026-12-31T11:13:55Z, 56.4 h after the previous capture (2026-12-29T02:51:09Z), 3382.9 min after the previous attempt from this machine, taken in 4 budgeted chunks (the sources were asked once per chunk) | Free keyless sources throttle, and a capture taken soon after another from the same machine sees more of it. The interval is here so a reader can discount one. |

Which source failed, in this capture. Each case file lists the fields it collected with the source that produced each one, and the errors it hit, so this is a recount of the 75 case files in `bench/results/cases/`, not a second measurement. A source this capture never asked is not in the table: the IP-only lists were not consulted, because the sample is domains. 5 fields record ioctrace's own collector deadline rather than a source answering, and are not counted as a source.

| Feed | Cases asked | Answered | Failed | Answer rate (answered / asked) | Read from |
| --- | --- | --- | --- | --- |
| Cert Spotter (SSLMate) CT API | 75 | 1 | 75 | 0.01 | `bench/results/summary.json` -> `source_reliability.sources[0]` |
| RDAP (rdap.org bootstrap) | 75 | 61 | 27 | 0.81 | `bench/results/summary.json` -> `source_reliability.sources[1]` |
| OpenPhish community feed (public download) | 75 | 75 | 0 | 1.00 | `bench/results/summary.json` -> `source_reliability.sources[2]` |
| Phishing Army blocklist (public download) | 75 | 75 | 0 | 1.00 | `bench/results/summary.json` -> `source_reliability.sources[3]` |
| Google Public DNS (DoH) | 74 | 72 | 2 | 0.97 | `bench/results/summary.json` -> `source_reliability.sources[4]` |
| Direct HTTP request (socket) | 57 | 45 | 12 | 0.79 | `bench/results/summary.json` -> `source_reliability.sources[5]` |
| Direct TLS handshake (socket) | 57 | 54 | 3 | 0.95 | `bench/results/summary.json` -> `source_reliability.sources[6]` |

What these numbers do **not** claim: that IOCTrace discovers indicators that are absent from the public lists. Nothing keyless can measure that, so it is not claimed. The honest statement is: the listed-positive set proves the path works, and the benign set measures how often a real domain is flagged.
<!-- MEASURED:END -->

## How the verdict is computed

The verdict is a pure function of the evidence fields. No signal reads the network, the clock or anything outside the case file, which is what makes replay meaningful: time-dependent facts (domain age, certificates in the last 30 days) are computed once by the collector and stored as fields.

| Weight | Signal |
| ---: | --- |
| 40 | IP sits inside a Spamhaus DROP netblock |
| 40 | IP is a known Feodo Tracker botnet command-and-control |
| 35 | Host appears in the OpenPhish community feed |
| 35 | Host appears in the Phishing Army blocklist |
| 15 | Domain was registered less than 90 days ago |
| 12 | TLS certificate did not verify |
| 12 | IP is a Tor exit node (a privacy tool, not proof of malice) |
| 6 | Domain was registered less than a year ago |
| 6 | More than 20 certificates issued in the last 30 days |
| 6 | Domain does not resolve in DNS (dead, or taken down) |
| 5 | Host answers with a 5xx status |
| 4 | No registration record exists for the name |

Bands: `80+ critical`, `60-79 high`, `30-59 suspicious`, `1-29 low`, `0 no_signal`.

**`no_signal` is not a clean bill of health.** It means none of the checks that ran matched. The report always lists what was *not* checked, so the absence of a signal cannot be mistaken for a verdict of safety.

## What it deliberately does not check

- **Paid reputation services** (VirusTotal, AbuseIPDB, GreyNoise). They need a key, so their opinion is not part of this verdict. If you have keys, run them beside this tool; do not let a keyed score masquerade as reproducible evidence.
- **File-hash reputation.** abuse.ch retired its keyless file exports and MalwareBazaar now requires an Auth-Key, so no keyless feed covers hashes. A hash still gets a case file, but the verdict says `no_signal` and says why instead of pretending.
- **Sandbox detonation** of a file or a URL.
- **Passive DNS history.** No keyless source returns per-indicator history.
- **A browser page cannot read the blocklists or another site's TLS/HTTP headers**, so the web UI labels its run *partial* and names what it skipped. The CLI does the full run.

## Honest limits

Each of these is a claim about this build that a reader could argue with. None of them is a promise about
the world.

- Every field carries the source that returned it, its URL and a UTC fetch time; a field without them raises instead of being stored.
- A replay that disagrees with the stored verdict says `MISMATCH` and exits non-zero.
- A browser run cannot read the public blocklists or another site's TLS and HTTP headers, and it says its run was partial instead of scoring as if it had them.
- Every bound the code applies is listed in `BOUNDS.md`, and a bound-shaped line with no entry fails the build.
- No source this tool reads needs an account, a key or a signup.
- The landing page's numbers are the numbers in the committed files, not typed beside them.
- Every commit carries his name and address as both author and committer.
- Replay shows the verdict follows from the evidence in the file. It does not show the file came from a real fetch.

**How each of these is checked.** A limit that nothing tests is a sentence, so each one names the thing that
makes it true. `scripts/check_limits_backed.py` fails if a test or script named here stops existing, and
counts the rows that are still untested.

| Limit | Held by |
|---|---|
| Every field carries its source, URL and UTC fetch time | `test_field_requires_source`, `test_field_requires_url`, `test_field_requires_utc_timestamp` |
| A replay that disagrees says MISMATCH and exits non-zero | `test_a_wrong_score_is_a_mismatch`, `test_a_different_signal_with_the_same_score_is_a_mismatch` |
| A browser run cannot read the blocklists or another site's headers, and says so | `scripts/check_console_partial.py` |
| Every bound the code applies is listed | `scripts/check_bounds.py` |
| No source needs an account, a key or a signup | `scripts/check_no_credentials.py` |
| The landing page's numbers are the committed files' numbers | `scripts/check_page.py` |
| Every commit carries his name and address | `scripts/check_commit_identity.py` |
| Replay does not prove the file came from a real fetch | untested - it needs a seal over the evidence, which this build does not have; the limit is stated on the page and here rather than left for a reader to find |

## The case file, and replay

`--save case.json` writes one file: the evidence (every field with source, URL and fetch time) plus the verdict. `--replay case.json` reloads it and recomputes the verdict from the fields alone.

```text captured with ioctrace 1.1.453 on 2027-01-01; lines 1-5 of docs/sample-replay.txt
$ ioctrace --replay case.json
replay    case.json
indicator 1.10.16.1 (ipv4), evidence collected 2027-01-01T09:42:32Z
stored    40/100 band suspicious
replayed  40/100 band suspicious
MATCH - the verdict is reproducible from the saved fields
```

If someone edits the evidence, replay says `MISMATCH` and exits non-zero. That is the point: the number is checkable by whoever reads the report, months later, with no network.

## Command line

```
ioctrace <indicator>              enrich and print a report
ioctrace --file list.txt          enrich a file of indicators, one row at a time
ioctrace <indicator> --json       print the full case as JSON
ioctrace <indicator> --save PATH  write the case file
ioctrace <indicator> --md PATH    write a Markdown report with the provenance table
ioctrace --replay PATH            recompute a saved case offline and compare
ioctrace <indicator> --no-lists   skip the public blocklists
ioctrace <indicator> --refresh-lists  ignore the local blocklist cache
ioctrace <indicator> --timeout N  per-request timeout (default 20s)
```

Exit codes: `0` success, `2` bad indicator, `3` replay mismatch.

## Where the named tools stop and this one starts

The comparison that matters is not feature count, it is whether the output can be defended.

| Tool | What it does well | What its users hit | Where IOCTrace differs |
| --- | --- | --- | --- |
| **IntelOwl** | Deep analysis: sandboxing, YARA, many analyzers, Django UI | Almost every interesting analyzer needs an API key, so a full verdict is a paid-account verdict; a score is not traceable field by field | Zero keys; every field carries source + fetch time; the verdict replays from a file |
| **SpiderFoot** | 234 modules, wide surface, correlation rules | Module sprawl, many modules keyed or dead; results are hard to audit per-field | Small set of sources that all work keyless, each field attributable |
| **theHarvester** | Fast email/subdomain harvesting from search engines | Search-engine scraping breaks and rate-limits; not an IOC verdict tool | Different job; no search-engine scraping, no keys |
| **MISP** | Sharing platform with feeds and taxonomies | A platform to run, not a one-command lookup | One command, one case file, no server |
| **ThreatFox / URLhaus CLI** | Fast lookups in abuse.ch data | Both moved to Auth-Key requirements; file exports retired | Uses only feeds that are still keyless today |
| **urlscan CLI, AbuseIPDB clients** | Rich scan and report data | Both require a personal API key | No key; the missing opinion is stated, not faked |

None of those tools is bad. The gap this fills is the audit trail: *what did you actually observe, from where, when, and does the verdict still follow from it.*

## Development

```bash
python3 -m unittest discover -s tests -v     # 678 tests, no network
python3 bench/measure.py --sample 25         # rebuild the measured section
python3 bench/render_readme.py               # regenerate the numbers in this README
node bench/parity.js                         # Python and JavaScript scorers on the same bundles
```

## Roadmap

- PyPI release so `pip install ioctrace` works from the index, not just from a clone.
- A recorded Termux run on a real device. The container job proves the CLI works in a Termux userland; a phone would prove the same on ARM.
- Optional keyed analyzers behind an explicit flag, so the keyless verdict stays reproducible.
- SARIF output for CI use.

## Licence

MIT. Built by [Venkata Satya Samrudh Dwivedula](https://github.com/Samrudh2006). No paid services, no API keys, no mock data anywhere in this repository: every example in this README is a real run.


## Before you commit

Every commit in this repository must be authored and committed by
Venkata Satya Samrudh Dwivedula <samrudhdwivedula12@gmail.com>, with no agent, bot or
tool name in either field. A fresh clone resolves whatever identity the environment
gives it, so set it once per clone:

    git config user.name "Venkata Satya Samrudh Dwivedula"
    git config user.email "samrudhdwivedula12@gmail.com"

`scripts/check_commit_identity.py` reads the last fifty commits, the identity the next
commit would use, and the pre-commit hook, and fails on anything that is not his. CI
runs it on every push.
