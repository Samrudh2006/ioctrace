# The claim re-measured on today's feed, and what the first ten hosts hid

`docs/composite-comparison.md` says ioctrace's claim is time to a reproducible answer, keyless, and it rests on
`bench/results/summary.json` - a fixed sample with fixed seeds. A fixed sample goes stale without anyone noticing, so
the measurement was repeated on fresh indicators on 2027-01-01. This note records both passes, including the one that
made the first pass look better than it was.

## The first pass, and why it was not enough

The first ten hosts at the head of the live OpenPhish feed were flagged **10 of 10**, median 2.760 s. That is the number
this note carried when it first landed. It was a lucky draw: those ten were `*.workers.dev`, `*.pages.dev` and
`*.vercel.app` names whose shape matches the tool's free-hosting signals.

Twenty-five hosts from the same feed, taken in feed order a few minutes later, tell a different story.

## Malicious, 25 hosts from the live OpenPhish feed

Feed head at 17:43 IST: 300 URLs in 252 unique hosts; the first 25 hosts in feed order, one `ioctrace <host> --json`
run each.

| host | seconds | band | score |
| --- | --- | --- | --- |
| opts.trave-ling.com | 0.902 | low | 4 |
| ayushkeshari07.github.io | 0.730 | low | 4 |
| wwwl-roblox.com | 1.254 | low | 15 |
| velzari-ruldoro-dazmari.pages.dev | 6.922 | no signal | 0 |
| doc-trzzr-en-us-cdn.gitbook.io | 6.750 | low | 4 |
| fake-facebook.blogspot.com | 2.235 | low | 4 |
| www.fake-facebook.blogspot.com | 2.118 | low | 4 |
| gemini-balance.475500.xyz | 2.958 | low | 4 |
| allegrolokalnie.pl-oferta91330672.icu | 2.831 | suspicious | 39 |
| www.intu-qba.website | 4.126 | low | 15 |
| www.roblox.com.gr | 2.844 | suspicious | 39 |
| shwta.com | 2.318 | low | 6 |
| js-1-2.cc | 2.165 | low | 21 |
| imtokens.site | 2.397 | low | 15 |
| netflix-2.vercel.app | 2.246 | high | 70 |
| metamask-docs-git-feat-branding-consensys-ddffed67.vercel.app | 2.333 | no signal | 0 |
| uphold-cdn-eng.pages.dev | 2.410 | no signal | 0 |
| check-multi-99345.pages.dev | 2.403 | high | 70 |
| choose-dufreneclay.pages.dev | 2.304 | no signal | 0 |
| putulmahato8210-stack.github.io | 2.219 | low | 4 |
| s.team-bo.com | 2.518 | low | 4 |
| aayushchapagai700-dotcom.github.io | 2.361 | low | 4 |
| www.whstapp-my.com | 4.357 | low | 27 |
| www.whstsapp.my | 3.092 | low | 16 |
| www.1086sss.com | 2.919 | no signal | 0 |

**Flagged (suspicious or worse): 4 of 25.** Median **2.397 s**, max 6.922 s. Bands: 16 low, 5 no signal, 2 suspicious,
2 high.

The four that flagged: `allegrolokalnie.pl-oferta91330672.icu` (suspicious, 39), `www.roblox.com.gr` (suspicious, 39),
`netflix-2.vercel.app` (high, 70), `check-multi-99345.pages.dev` (high, 70). The five that scored nothing at all are
`*.pages.dev` and `*.vercel.app` names too, which is the interesting part: being on a free host is not what decides it.

## Benign, ten popular names

| host | seconds | band | score |
| --- | --- | --- | --- |
| google.com | 2.778 | no signal | 0 |
| amazon.in | 3.562 | no signal | 0 |
| wikipedia.org | 2.299 | no signal | 0 |
| bbc.co.uk | 2.370 | no signal | 0 |
| nytimes.com | 2.105 | no signal | 0 |
| flipkart.com | 3.468 | no signal | 0 |
| irctc.co.in | 15.752 | no signal | 0 |
| github.com | 2.276 | no signal | 0 |
| stackoverflow.com | 2.873 | no signal | 0 |
| paypal.com | 2.181 | no signal | 0 |

**Flagged: 0 of 10.** Median **2.574 s**; the slowest run in the whole sample is here, `irctc.co.in` at 15.752 s.

## Why the five scored nothing, and the fix

Asked and answered on the same evening, because a number nobody can explain is a number to distrust.

- **The page is alive.** `velzari-ruldoro-dazmari.pages.dev` answers HTTP 200 with the title "Meta for Business | Page
  Appeal". Not a dead page.
- **The host is on the feed.** Both `https://openphish.com/feed.txt` and the copy this tool downloads
  (`raw.githubusercontent.com/openphish/public_feed`) held 252 hosts with full overlap, and all five of the zero-score
  hosts are in them.
- **The tool's own field said otherwise.** `lists.openphish` was `{listed: false, entries: 253}` - because the cache
  holding that copy was fetched at 07:45:42Z, 4.59 hours before the run, and OpenPhish rotates hourly. Of the live
  feed's 252 hosts, **159 were in that copy and 93 were newer than it.**
- **The proof:** the same five hosts with the cache ignored (`--refresh-lists`) report `listed: true` and score 35,
  suspicious, four of the five.

So the cause was a **six-hour TTL on a feed that rotates hourly**, and the measurement of the defect is the same 25
hosts twice:

| | flagged | median |
| --- | --- | --- |
| stale cache (up to 6 h old) | **4 of 25** | 2.397 s |
| lists refreshed | **21 of 25** | 2.241 s |

The fix, in 1.1.459: **the TTL belongs to the list** - OpenPhish is revalidated every 15 minutes, the slow lists keep
six hours - and a stale copy is **revalidated with `If-Modified-Since`** where the source sends a validator, so a list
whose cadence changes under us is not stale for a fixed period and not downloaded on every lookup. OpenPhish sends no
`Last-Modified`, so its copy is refetched when the TTL expires: one small download per fifteen minutes, which is the
honest cost of a feed that changes hourly.

With the fix in place and no flags, the same 25 hosts flag **21 of 25** at a median of **2.241 s**.

One row was left unexplained that evening rather than closed with a guess: `www.1086sss.com` was on the live feed
and still reported `listed: false` after a refresh. The cause, found the next pass, was in this tool and not in the
feed: the name is canonicalised to its apex (`1086sss.com`) before the lists are asked, the feed carries the `www.`
form, and the matcher only ever walked *up* a name, so the entry it had stripped could never be found again. Fixed in
1.1.463 by trying the `www.` form back, at the apex and at every parent. The row now reports
`openphish: {listed: true, matched: "www.1086sss.com"}` and scores 70 (high), the OpenPhish entry plus Phishing Army,
which has since listed the apex as well.

## The case a reader actually cares about: a host in no feed

Everything above measures hosts that are already listed somewhere. The question a person asks is the other one: if
nobody has listed this yet, does the tool tell me anything useful?

Ten hosts in neither OpenPhish nor Phishing Army - ordinary, well-known sites, run the same way on 2027-01-01:

| host | score | band | signals fired |
| --- | --- | --- | --- |
| example.org | 0 | no signal | - |
| iana.org | 6 | low | ct_burst |
| w3.org | 0 | no signal | - |
| debian.org | 0 | no signal | - |
| kernel.org | 0 | no signal | - |
| python.org | 6 | low | ct_burst |
| rust-lang.org | 6 | low | ct_burst |
| gnu.org | 6 | low | ct_burst |
| apache.org | 0 | no signal | - |
| mozilla.org | 0 | no signal | - |

**Nothing was flagged: six scored nothing at all and four scored 6 (low), all four from the same single signal,
`ct_burst`** - a certificate-transparency issuance burst. The four are iana.org, python.org, rust-lang.org and gnu.org,
which is the useful part of this table: the one signal that fires on unlisted hosts also fires on large legitimate
sites that renew and reissue certificates in bursts.

So the honest answer, and it is the claim the page now makes: **on a host nobody has listed, this tool is enrichment,
not detection.** It tells you who hosts it, when the domain was registered, who issued the certificate, what the page
title says and when every one of those answers arrived - in about two seconds, with no key - and it does not tell you
whether the site is phishing. The verdict's own sentence says so: "nothing matched in the sources that were consulted -
this is not a clean bill of health".

What would make that better is not more signals of the same kind. It is either a keyed reputation source (the
VirusTotal ask in `composite-comparison.md`) or signals that read the page's content rather than its metadata - and
`ct_burst` firing on four legitimate sites is the warning that the second kind is easy to get wrong.

## What this changes about the comparison document

The comparison document's ioctrace column - 50 of 50 malicious flagged, from `bench/results/summary.json` - is a real
measurement of that bench sample. **It is not a detection rate for fresh phishing.** On today's feed head the same tool
flagged 4 of 25, and the median time held (2.397 s against 2.657 s).

So the claim that survives contact with a fresh sample is the **time** claim, not a detection claim: a keyless run
answers in about two and a half seconds and replays identically. Detection on fresh entries is **4 of 25 here**, and
that number belongs in the comparison document rather than the bench's 50 of 50 standing in for it.

Two things this does not settle, and they are the next measurements rather than conclusions:

- **Why the difference.** The bench sample was drawn in December from the same feeds; the cached blocklists and the
  free-hosting signals were current for it. A host that entered the feed minutes ago is not in a cached blocklist yet,
  and the signals that do fire - a free host, a lookalike name - are not enough on their own to reach the flag
  threshold. That is a hypothesis, and it is testable by running the same 25 hosts with the blocklists refreshed.
- **What a person should do with a "low" score on a host that is on a phishing feed.** A score of 4 on a name OpenPhish
  listed today is the most important thing in this table, and the page does not currently say what it means.

## Reproducing it

    curl -sL https://openphish.com/feed.txt -o /tmp/feed.txt
    python3 -m ioctrace <host> --json

The feeds rotate hourly, so a repeat will get different hosts. The two medians and the flag count are the parts that
should hold.
