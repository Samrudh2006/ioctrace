# ioctrace against a free VirusTotal + urlscan + whois composite

**One column of this comparison is unmeasured.** Read it as what it is: a measured column, a partly measured column,
and a statement of what would be needed to measure the rest. It is not a head-to-head.

## The question

The claim a tool like this has to survive is not "it has features". It is: what does it do that a free composite of
the obvious services cannot, and what is the number?

## The ioctrace column - measured

From `bench/results/summary.json`, which is generated from `bench/results/rows.csv` by `bench/derive.py`:

| measure | value |
| --- | --- |
| malicious indicators flagged | **50 of 50** |
| benign indicators flagged | **0 of 25** |
| median wall clock, one indicator | **2.657 s** |
| p95 | 10.798 s |
| max | 16.011 s |
| key, account or quota needed | **none** |
| committed cases that replay to the identical verdict | **75 of 75** |

The sample: positives drawn from the OpenPhish feed and the Phishing Army blocklist (uniform random, seeds
20261224/20261225); negatives from the Tranco top-100k of the top-1M list (uniform random, seed 20261224). An
indicator counts as flagged when its band is suspicious, high or critical. The latency is a full run of every keyless
collector on one indicator with the blocklists already cached.

**50 of 50 is a measurement of that bench sample, not a detection rate for fresh phishing.** Re-measured on 25 hosts
from the live OpenPhish feed head on 2027-01-01, the same tool flagged **4 of 25** - median 2.397 s against this
table's 2.657 s, so the time held and the detection did not. The detail is in
[fresh-sample-check.md](fresh-sample-check.md), including the first pass of ten hosts that flagged 10 of 10 and was a
lucky draw. The claim this document stands behind on fresh indicators is the time and the replay, not a detection
rate.

## The composite column - what three requests showed

Every response below was made without an account, without a key, and is quoted rather than summarised.

| request | response |
| --- | --- |
| `POST https://urlscan.io/api/v1/scan/` | **401** - "No API key supplied. Please supply a valid API key in the \"api-key\" HTTP header." |
| `GET https://urlscan.io/api/v1/search/?q=domain:example.com` | **200**, with results |
| `GET https://www.virustotal.com/api/v3/domains/example.com` | **401** - "X-Apikey header is missing" |

So a composite built without keys can **search urlscan for scans other people already submitted**. It cannot ask
urlscan to scan anything, and it cannot read VirusTotal at all. urlscan's own documentation says unauthenticated
callers get "minor quotas for API calls" (https://urlscan.io/docs/api/); what that turns out to mean is the search
endpoint, not the submission one.

**A composite that can only search other people's submissions is not a scanner. It is a lookup into a crowd's
history.**

## The measurable sliver: crowd coverage, not detection

Ten indicators from `bench/results/rows.csv` - six malicious, four benign - one unauthenticated search each, 1.2 s
apart, every response 200, no 429. What was compared is the **task URL of the returned scan against the indicator**,
not the number of results:

| | exact scan of the indicator | returned a different site | verdict field present |
| --- | --- | --- | --- |
| malicious (6) | **6** | 0 | 0 |
| benign (4) | 2 | 2 (`rpgsite.net` returned `ismsalo.weebly.com`; `allelcoelec.com` returned `sgkdigital.com.ar`) | 0 |
| all 10 | 8 | 2 | **0** |

Lead with the second row, because it is the one a reader would not have thought to look for.

**The search is loose on names it does not know.** Two of the four benign indicators returned a scan of a *different*
site - `rpgsite.net` came back with `ismsalo.weebly.com`, `allelcoelec.com` with `sgkdigital.com.ar` - and a reader
counting results would have logged both as "it is in urlscan". That false-positive shape only appears because the
returned URL was compared with the indicator instead of the hit count being read.

Then the other two:

1. The crowd had already scanned all six fresh phishing names. Coverage of well-known names measures **how well known
   the names are**, not whether anything was found - a number that goes up when the sample gets famous is a number
   about fame.
2. **Not one result carried a verdict.** `verdicts`, `score` and `malicious` were null on every one. Without a key the
   composite answers "has anyone looked at this?", which is not the question a reader asks.

## Where ioctrace is ahead, and where it is not

Ahead, and measured: **time to a reproducible answer**. 2.657 s median, keyless, and the same indicator re-runs to the
same verdict from saved fields - 75 of 75 committed cases replay to the identical score, band and signal order, and
each case file carries its build and per-field fetch times. A free-tier composite cannot be re-run identically even
with keys, because what it returns depends on other people's submissions.

Not ahead, or not known:

- **VirusTotal's detection.** Unmeasured. It needs a free account and a key, which this project does not hold.
- **A fresh urlscan scan.** Unmeasured for the same reason; the submission endpoint refuses unauthenticated callers.
- **Whether the composite would detect more on the same 50 malicious indicators.** Unknown, and it cannot be guessed
  from the six names above.

If the composite turns out to detect more on the same sample, that is the finding and it belongs here. What this
document can already say is that the two are not the same instrument: one answers "is this malicious, now, the same
way every time", and the other answers "what has the crowd seen".

## What would close the gap

A free VirusTotal key, read for two fields only - `domains/{indicator}` and `urls/{id}`, `last_analysis_stats` in each
- would make the detection column measurable on the same 50 indicators. Nothing else would be sent.
