# How often each list changes, and the TTL that follows from it

A cached blocklist is a claim about now made from a copy taken then. The TTL is the size of that
gap, and a TTL chosen without knowing how often the list changes is a guess with a number in front
of it. This note records the measurement behind each list's TTL, and says plainly which lists have
not been measured.

## Method

Every 50 seconds for 31.5 minutes (75 samples, 22:39-23:11 IST on 2027-01-01), each of the five list
URLs was fetched and its `Last-Modified` header and body hash recorded. Then each header was read
again at 23:28 IST, after the minute-and-second marks the earlier values had pointed at.

## What was measured

| list | Last-Modified at 22:45 | at 23:28 | rotation | TTL |
| --- | --- | --- | --- | --- |
| OpenPhish | not sent | not sent | hourly (measured 2027-01-01 by content: 93 of 252 hosts changed in 4.59 h) | 15 min |
| Tor exit list | Fri 01 Jan 16:51:52Z | Fri 01 Jan 17:51:47Z | **hourly, on the :51 mark** (13:51:49Z -> 16:51:52Z -> 17:51:47Z) | 15 min |
| Phishing Army | Fri 01 Jan 17:01:52Z | unchanged (held 1 h 18 m) | **shortest interval observed 2 h 58 m 24 s**, not a scheduled cadence | 40 min (a quarter of that interval) |
| Spamhaus DROP | Sun 27 Dec 13:18:09Z | unchanged | **not established** - the entries have not changed in 5 days | 6 h (default, unmeasured) |
| Feodo Tracker C2 | Tue 30 Jun 04:53:05Z | unchanged | **not established** - the entries have not changed in 6 months | 6 h (default, unmeasured) |

The rule: the TTL is a quarter of the shortest interval observed between two changes. For an hourly
job that is 15 minutes, which is what OpenPhish and the Tor exit list use. For Phishing Army the only
interval ever observed is 2 h 58 m 24 s (14:03:28Z -> 17:01:52Z), after which it held for 1 h 18 m;
a quarter of that interval is 40 minutes. That is a bound, not a cadence - the list may well change
faster than the one interval seen - and it is written down as one.

## One false alarm, recorded because it looks exactly like the real thing

Spamhaus DROP's body hash changed inside the sampling window while its `Last-Modified` did not, and
a conditional GET with that `If-Modified-Since` answered **304**. That is the shape of a stale-copy
bug. Checked before calling it one: the only difference was the `; Expires:` comment line inside
the body, which moves hourly (16:56:44Z -> 18:26:44Z). The 1,768 netblock entries were identical,
as sets, with no additions and no removals. So the 304 was right, and the body hash was the wrong
signal - which is why the entry set, not the byte count, is what this note compares.

## What this cannot decide

A 31.5-minute window bounds only what is faster than the window; it says nothing about a cadence of
hours or days, and every "hourly" above rests on two or three header values at the same minute and
second, not on watching the list change. A list that changes weekly is invisible to this method. The
two remaining unmeasured lists keep the six-hour default and are named as unmeasured in
`tests/test_blocklists.py`, so the state is visible rather than implied.
