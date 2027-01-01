# Collectors that run together, and the order their evidence keeps

A lookup used to cost the **sum** of its collectors: measured on 2027-01-02, the per-collector medians summed to
2.16 s against a median wall time of 2.11 s, so nothing overlapped. Nothing in the work required that - dns, rdap,
certificate transparency and the blocklists need nothing from each other, and asn, geolocation and the TLS/HTTP
check need only the dns answer.

## What changed

Two groups. dns, rdap, ct (for names) and the blocklists start together; asn, geo and tls_http start once dns has
answered. Each collector still writes into its own buffer under its own deadline, and the buffers merge in the order
the evidence has always had - dns, rdap, ct, asn, geo, tls_http, blocklists - so a case file looks exactly as it did
before. The blocklists collector starts with the first group and merges last, because it is the least dependent on
anything else and the last field group in every case.

## Measured

| | median (sum of collector times / wall time) |
| --- | ---: |
| one after another | **1.00** |
| two groups | **3.10** |

1.00 means nothing overlapped; 3.10 means the collectors' work is genuinely shared. The ratio is the honest measure
of this change, because end-to-end wall time on ten hosts did not separate the two arms: 0.66 s before against
0.82 s after, inside a spread where one source decides the run.

That source is certificate transparency, and it is the next measurement rather than a footnote. It refuses with 429
and answers the retry about 1.5 s later when it answers at all, so a run where it answers costs about 1.5 s and a run
where it refuses costs 0.03 s. Until that is understood, an end-to-end median on ten hosts measures CT's rate limiter
more than it measures the tool.

## What this cannot decide

Whether the network answers in the same order twice. The merge order is fixed and tested; the arrival order is not,
and it never was - the collectors were sequential, not deterministic. It also cannot say that two groups are the
best split: with CT as the long pole, a third group or a shorter CT deadline would change the shape, and that is a
measurement for the next pass.
