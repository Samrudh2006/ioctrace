# The claim re-measured on today's feed, not the bench sample

`docs/composite-comparison.md` says ioctrace's claim is time to a reproducible answer, keyless. That claim rests on
`bench/results/summary.json`, which was measured on a fixed sample (seeds 20261224/20261225). A fixed sample can go
stale without anyone noticing: the sources change, the feeds rotate, and a number measured in December is not evidence
about January.

So the same two measurements were taken again on fresh indicators, on 2027-01-01, from this checkout.

## Malicious, from the live OpenPhish feed

The head of `https://openphish.com/feed.txt` at 17:08 IST: 300 URLs, 253 unique hosts. The first ten hosts in feed
order, one `ioctrace <host> --json` run each, wall clock and verdict recorded:

| host | seconds | band | score |
| --- | --- | --- | --- |
| abcde29y-10.shanipolk544309gwmvmno8.workers.dev | 4.850 | high | 70 |
| sup-robertgaulin359.pages.dev | 6.842 | high | 70 |
| airbnb-buupu.vercel.app | 2.556 | high | 70 |
| jus-sup-21399932.pages.dev | 5.270 | high | 70 |
| customer-sp-bikashdaoust.pages.dev | 4.865 | high | 70 |
| customer-sp-cosenzatequila.pages.dev | 1.055 | high | 70 |
| www.snap-plus-offre.fr | 1.450 | suspicious | 35 |
| www.roblox.com.pt | 1.472 | high | 74 |
| belnor-vantix-biz-horvex-dralik-fdp1912.pages.dev | 1.211 | high | 70 |
| free-fire.h-u.web.id | 2.963 | high | 74 |

**10 of 10 flagged** (band suspicious or worse: nine high, one suspicious). Median **2.760 s**, max 6.842 s.

## Benign, popular names

Five names a person would recognise, same method:

| host | seconds | band | score |
| --- | --- | --- | --- |
| wikipedia.org | 2.223 | no signal | 0 |
| bbc.co.uk | 2.436 | no signal | 0 |
| nytimes.com | 2.059 | no signal | 0 |
| flipkart.com | 3.501 | no signal | 0 |
| irctc.co.in | 10.318 | no signal | 0 |

**0 of 5 flagged.** Median **2.436 s**.

## What this does and does not show

It shows the claim holds on indicators the bench never saw: the matching path still works end to end on entries
published today, the median is 2.760 s against the bench's 2.657 s, and no popular name was flagged.

**It does not show independent detection.** Every malicious host above was drawn from OpenPhish, which is one of the
tool's own sources. A 10 of 10 here measures that the tool's feed reading and scoring work on fresh entries, not that
it would find a phishing site no feed had listed. The bench sample has the same property and says so in its own
description; this note says it again because a fresh sample makes the same mistake easier to make.

It also does not measure the composite. That needs the VirusTotal key the comparison document names.

## Reproducing it

    curl -sL https://openphish.com/feed.txt -o /tmp/feed.txt
    python3 -m ioctrace <host> --json

The feeds rotate hourly, so a repeat will get different hosts; the method and the two medians are the parts that should
hold.
