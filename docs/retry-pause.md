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

## Is the pause length the lever? No.

Two sweeps against the live API on 2027-01-02:

| pause before the second ask | refusals retried | retries that answered |
| ---: | ---: | ---: |
| 0.1 s | 1 | 0 |
| 0.5 s | 1 | 0 |
| 1.5 s | 16 | 0 |

Eighteen first asks across the two sweeps answered 200 four times (about 0.1 s each) and refused fourteen; with
the earlier four retries, **0 of 18 retries answered at any pause length tried**. The limit is a per-window quota,
not a per-second one, so a shorter pause buys nothing and a longer one buys nothing either. What bought the 1.44 s
was stopping the pause where the source refuses steadily, not shortening it.

## What this cannot decide

A quota that frees up during a pause would recover without this experiment seeing it: it resets on its own clock,
not on ours. With 0 recoveries in 18 attempts the one-sided 95% upper bound on a recovery rate is about 15%, so the
honest statement is "no recovery was observed in 18 attempts", not "a retry never recovers". Removing the 429 retry
outright would need a larger sample and a look at what CT's evidence is worth when it does answer - it flagged four
of fifty blocklisted indicators in the 31 December capture, which is why the ask itself is never skipped.
