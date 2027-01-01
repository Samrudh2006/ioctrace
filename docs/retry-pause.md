# The retry pause, and when a second ask is not worth 1.5 seconds

A throttled source (429 or 503) is asked once more after a 1.5 s pause, sized to fit inside the caller's
timeout. That is the right thing for a source that hiccups. It is the wrong thing for a source that is refusing
steadily, and on 2027-01-01 that was Cert Spotter's CT API: ten calls, one answered in 0.13 s, nine refused with
429, and each refusal cost **1.56 s** - the pause plus a second request that also refused. The retry succeeded
**0 of 9 times**, and CT was **74% of a median run** (2.11 s of which 1.56 s was this).

## The rule

Before sleeping, the retry is judged against what this machine has recorded about that source: how many asks it
has answered and how many it has refused in a row. The record is the source breaker's own, and it is written on
every run now, whether or not the breaker's skip is enabled - the skip stays off, because skipping the ask cost
four detections in fifty when it was measured.

A second ask is skipped when the source has been asked at least eight times and either has refused three in a row
or has answered fewer than a quarter of them. Either signal alone is enough, and that is a measurement rather than
a preference: a rule requiring the streak left Cert Spotter retrying on nine runs out of ten, because the rare
success reset the streak. The rate is what describes that source.

The first ask is never skipped. The source is still asked on every run, still answers when it is not limited, and
its refusal is still recorded by its collector in the same place the other sources state what happened - so a run
without CT evidence says CT refused, rather than looking like CT found nothing.

## Measured on the same ten hosts

| | median wall | ct time on a refusing host |
| --- | ---: | ---: |
| before | 2.11 s | 1.56 s |
| after | **0.67 s** | 0.02-0.11 s |

Verdicts unchanged on that sample: five live-feed hosts still flagged, five popular hosts still `no_signal`.

## What this cannot decide

Whether the source would have answered on the second ask this particular time. Nothing can, from one machine; the
rule is a statement about a rate, and a source that recovers will cross the quarter threshold and get its retries
back on the strength of its own answers. It also says nothing about a source whose first ask is slow rather than
refused - that is the next measurement, and the concurrency change that follows it.
