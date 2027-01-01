# Every entry in every list, and whether the matcher can reach it

The blocklist path answers one question - "is this indicator on a list" - and its failure mode is silent. An entry
that the matcher cannot reach does not look like an error: the field says `listed: false`, which reads as an answer
about the feed rather than a bug in the tool. That happened on 2027-01-01: `www.1086sss.com` was line 26 of the live
OpenPhish feed and the field said `listed: false`, because a name is canonicalised to its apex before the lists are
asked and the walk from there only went up through shorter parents. An entry one label *longer* than the name could
never match. Fixed in 1.1.463.

This note records the measurement that says the class is closed, and what it cannot decide.

## Method

Each of the five lists was downloaded from the URL the tool itself uses, parsed with the tool's own parser
(`blocklists._entries`), and then every entry was handed back to the matcher as an indicator:

- **Reachability.** For every entry, the entry's own spelling is classified and matched. An entry that cannot match
  itself is an entry the tool can never report.
- **Parser drops.** Every non-comment line was checked against its list's parser; a line the parser refuses is an
  entry that never exists.
- **Spellings.** For the two host-shaped lists, the first entries were re-presented six ways a person can hand the
  same site to the tool: as typed, with a `www.` prefix, with a trailing dot, in upper case, as a URL, and as a URL
  with a port.

## Result, 2027-01-01 after 1.1.463

| list | kind | entries | lines dropped by the parser | entries unreachable from their own spelling |
| --- | --- | ---: | ---: | ---: |
| Spamhaus DROP | cidr | 1,766 | 0 | 0 |
| OpenPhish | url | 252 | 0 | 0 |
| Phishing Army | host | 146,674 | 0 | 0 |
| Tor exit list | ip | 1,345 | 0 | 0 |
| Feodo Tracker C2 | ip | 5 | 0 | 0 |

**148,042 entries, none dropped, none unreachable.** Spellings, on all 252 OpenPhish entries and the first 4,000
Phishing Army entries: **0 misses out of 25,512 matches**.

The CIDR list is probed from both ends of every netblock - the network address and the last address inside it -
so a mask that a matcher reads as a single address shows up here: **3,532 probes, 0 misses**.

## What this cannot decide

It measures the copies read on that day. A feed that changes its spelling tomorrow, or a new list whose parser is
written to a different shape, is not covered by a past measurement - which is why the same matrix also lives as a
test over fixtures (`tests/test_blocklists.py::EveryEntryIsReachableTests`) that runs on every commit, with the www
row as its stated counterexample. The test cannot decide whether a *live* feed is reachable; the measurement above
cannot decide what the next feed will look like. Both are needed, and neither substitutes for the other.
