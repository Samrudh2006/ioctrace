# Bounds

Every limit in this tool either says when it is reached, or is proved not to cut
anything. This page is that list, generated from `bounds.json`; `scripts/check_bounds.py`
fails the build when a bound-shaped line in the code has no entry here, so a limit
cannot ship without someone writing down what happens when it is hit.

The reason it exists: a bound nobody wrote down is how input goes missing. On
2026-12-27 the console cut every uploaded file to 20,000 characters before the
extractor saw it and said nothing, so a 305 KB proxy log was read as its first
20 KB and the page reported no indicators found.

**36 bounds: 26 named when hit, 3 display only, 7 nothing cut.**

## The page

| Bound | Value | Where | What happens when it is reached |
| --- | --- | --- | --- |
| characters of an uploaded file that are read | 2,000,000 | app.js `READ_LIMIT`, `readFile()`; extract.js `wholeText()`; batch.js `cutPhrase()` | the note names the characters read and the line it stopped at, and tells the visitor to split the file or paste the part they need. A read below a kilobyte is named in characters, not rounded up to "1 KB"; the CSV `input` token carries the exact numbers as cut-chars-N-of-M. The cut lands on a line break, or the last space, never inside a token; a file with neither is not read at all and says so. |
| characters shown in the batch text box | 20,000 | app.js `SHOW_LIMIT` | the box is a display, not the input: the file label says the box shows the first 20 KB and the page reads the whole file. Nothing is extracted from the box. |
| lines of an input that are scanned for indicators | 20,000 | extract.js `fromText()` `maxScanLines` | the batch note says the input has more lines than were read, how many were read, and to split the file and load the rest as another file. |
| indicators queried by one press | 10 | app.js `runBatch()`; extract.js `fromText()` `limit` | the note says how many indicators are still unqueried and that a press queries at most ten, and the "Query the next N" button continues where the press stopped. A replay reports limit 0 because it queries nothing. |
| one HTTP request | 8 s | collect.js `REQUEST_TIMEOUT_MS` | an aborted request is recorded as a source error carrying its URL and the time, never as a quiet empty answer, and the row's Failed column counts it. |
| all sources for one indicator | 25 s | collect.js `INDICATOR_BUDGET_MS`, `newBudget()`, `budgetSkip()` | whatever did not run inside the budget is written into the evidence as not queried, with the source, its URL and the reason; the row then shows fewer fields and the failure is counted. |
| pause before retrying a throttled source | 1.5 s | collect.js `THROTTLE_PAUSE_MS` | the status line names the host, the HTTP status and a live countdown, so a throttle reads as waiting rather than as a hang. |
| gap between two indicators in a batch | 700 ms | batch.js `DEFAULT_PAUSE_MS` | nothing is dropped by the gap itself; it spends the batch budget, and a batch that runs out of budget reports the remaining indicators as not attempted with the reason. |
| one batch press, wall clock | 90 s | batch.js `DEFAULT_BUDGET_MS`; app.js `runBatch()` | every indicator after the budget is written as `not_attempted` with the reason and the line number, and the summary counts them, so a short batch is never mistaken for a small one. |
| certificate-transparency names kept per indicator | 25 of N | collect.js `ct.dns_names_sample`; ioctrace/sources/ct.py the same field | the field is a sample and the total is recorded beside it as `ct.distinct_names`, so a reader can see the sample is not the whole set. |
| missing control ids named in the stale-copy banner | 3 | app.js `checkMarkup()` | the banner names the first three and says how many more, so a page running an older script is identified instead of failing silently. |
| characters of the collection time in a download file name | 14 | app.js `downloadCsv()`, `downloadBatch()` | nothing is cut from the data: the name is a timestamp prefix and the file content is the whole batch. |
| length of a permalink | no bound of its own | extract.js `hashFor()`, `listFromHash()`; app.js `permalinkFor()` | the whole list goes into the fragment and the page does not truncate it; the browser's own URL limits apply. The link carries the line count it was made with (`&n=`), so a link cut where it was shared - including a cut that still decodes - leaves the box empty and names both counts rather than loading part of a list. A fragment that is not a list, and a fragment that cannot be decoded, are named too. |
| the `www.` prefix | 4 characters | extract.js `classifyToken()`; collect.js `classify()`; ioctrace/indicator.py `classify()` | a transform, not a bound: all three classifiers drop a leading `www.` so `www.example.com` and `example.com` are one indicator and one query, and the rest of the name is untouched. Each keeps what was typed, and each surface says it - the list "N indicators were queried without a leading \"www.\": www.example.com -> example.com", the single box and the command line "the input was www.example.com; queried as example.com" - so a report never gives back a different name from the one the file carried without a word. |
| the square brackets around an IPv6 address | 2 characters | collect.js `classify()` | a transform, not a bound: a pair of brackets at both ends is dropped so `[2001:db8::1]`, the way an address appears inside a URL, is read as the address it is. A bracket at only one end is left alone and the input is named as not an address, a domain, a URL or a hash. |
| characters of one set-aside token shown back to the reader, and how many are shown | 60 characters, 3 examples | extract.js `ASIDE_EXAMPLE_CHARS`; batch.js `setAsidePhrase()` | up to three examples per kind, each no longer than 60 characters, are shown back after the count; when every token of a kind was longer than that, the sentence says "no example shown: each was longer than 60 characters" rather than leaving a count with nothing to check it against. The number is read from the extractor's own bound and a check pins the two together. |
| hex digits in one group of an IPv6 address when building the ASN query name | 4 hex digits | collect.js `cymruQuery()` | a transform, not a bound: a group is padded on the left to four digits and the last four are kept, so `::1` becomes `0001` and the reversed nibbles match the name Team Cymru answers for. An address whose group is longer than four digits is not a valid address and classify() refuses it before this runs. |
| length of a token that can be an indicator | 2,048 characters | extract.js `classifyToken()` | a longer token cannot be an IP, domain, URL or hash, so it is not queried; it is counted in the input's set-aside total instead of vanishing, and the note says how many tokens were set aside. |
| a domain name the sources are asked about | 253 characters, 63 per label | extract.js and collect.js `validDomain()` | these are the DNS limits, used to decide what is a domain at all; nothing is truncated, and a name that exceeds them is not treated as an indicator. |
| characters of a list the page will keep on this device when the visitor ticks Remember | 100,000 | batch.js `REMEMBER_LIMIT`, `rememberSave()` | the list is refused with the reason and both numbers, and nothing is written. A stored copy that is quietly shorter than the list it claims to be is the silent loss this bound exists to prevent, so the cap refuses rather than truncates. The visitor is told in the note beside the box, and the count comes back with the list when it is restored. |
| characters of a source's own error message kept in the case file | 300 | collect.js `capError()`, applied once by `capErrors()` before `enrich` returns | the text is cut at 300 characters and the cut is named with the original length: '... [cut from N characters]'. The command line cuts at the same 300 in `Evidence.fail`, with the same suffix, so a page case file and a command-line case file describe the same refusal in the same words. A cut that did not say so would read as the source's whole message. |

## The command line

| Bound | Value | Where | What happens when it is reached |
| --- | --- | --- | --- |
| certificate SAN names kept per indicator | 10 of N | ioctrace/sources/webtls.py `tls.san_sample` | the total is recorded beside the sample as `tls.san_count`. |
| one HTTP or socket request | 6 s (--timeout) | ioctrace/cli.py `REQUEST_TIMEOUT` | the failure is recorded as a source error with its URL and time in the case file, and the CLI prints it under source errors. |
| one collector | 8 s | ioctrace/cli.py `COLLECTOR_DEADLINE` | an overrunning collector is abandoned, its partial result is discarded rather than scored, and the case records `collector.<name>.timed_out` plus a not-checked line saying so. |
| the per-request timeout handed to each collector | min(--timeout, 6) | ioctrace/cli.py `enrich()` | the collector's socket timeout cannot exceed the request timeout, so a collector cannot outlive its own deadline; both are the flag the user set. |
| the default timeout on each collector function | 20 s, 30 s for the blocklists | ioctrace/sources/*.py `collect()` signatures | these defaults are replaced by the caller's budget for every collector the CLI runs, so they are reached only by calling a collector directly. |
| timeouts passed down to the socket | the caller's value | ioctrace/sources/*.py, `base.get()` | these pass the bound down rather than setting one; the value that matters is the flag above, and it is recorded when it fires. |
| bytes read from any response | 4,000,000 | ioctrace/sources/base.py `get()` `max_bytes` | a body larger than the bound comes back marked `truncated`, and a caller that parses a list refuses it; nothing is silently parsed from a partial body. |
| bytes read from a blocklist | 32,000,000 | ioctrace/sources/blocklists.py `_fetch_list()` | a truncated list raises, so the source is recorded as failed and the row shows a failed request instead of reporting every entry past the cut as not listed. |
| bytes read from a host's own page | 200,000 | ioctrace/sources/webtls.py `_http()` | a truncated page is recorded as `web.body_truncated`, so a missing tech or title reads as "not in the part that was read" rather than "not there". |
| characters of a page title kept | 200 | ioctrace/sources/webtls.py `_http()` | a longer title is cut and marked with an ellipsis rather than ending mid-word with no sign that it was cut. |
| characters of an error message kept | 300 | ioctrace/evidence.py `Evidence.fail()` | a longer message is cut and the cut is written into the text as `... [cut from N characters]`. |
| characters of a field value printed in the terminal table | 72, 60 for errors, 120 in the markdown table | ioctrace/render.py `_short()` and `_was_shortened()` | the value is cut with a visible ellipsis, and the output says how many values were cut and that the case file keeps the whole one (--save PATH); the table is a view of the JSON, not a replacement for it. |
| redirects one request may follow | 5 | ioctrace/sources/base.py `MAX_REDIRECTS`, `_PolicyRedirect` | the request is refused with `more than 5 redirects; the chain reads as a loop`, and the hops are recorded on the error so the collector writes the chain into the case file. Every hop that is followed is recorded as its own field, and a hop that leaves the origin, or lands on a non-public address, or is not http(s), is refused before it is made. |
| characters of a downloaded blocklist body inspected for an HTML marker before it is parsed or cached | 2,048 | ioctrace/sources/blocklists.py `HTML_SNIFF_CHARS`, `_list_problem()` | the body is refused as a failed source with the reason, and it is refused before it is cached, so a block page cannot be reused for six hours. A body that parses to zero entries is refused the same way: a zero-entry list would report every indicator as absent. |

## What this page does not claim

It does not claim every bound is generous, or that a named bound makes the answer complete. It claims that none of them is quiet: when one is reached, the page or the case file says which one and what was left undone.
