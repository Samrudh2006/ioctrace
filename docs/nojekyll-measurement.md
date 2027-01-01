# `.nojekyll` and underscored paths: what was measured, and where it does not hold

A note for the fleet, because this rule was stated confidently and wrongly four times on 2027-01-01 and one
measurement settles most of it. Everything below was observed, not reasoned.

## The rule, as measured

GitHub Pages does not serve a path with a segment starting with `_` while Jekyll processes the site. A `.nojekyll`
file at the repository root stops that. A page that fetches such a path gets 404 for a file that is committed,
present and hashed in its build record.

## The measurement

Repository: `Samrudh2006/ioctrace`, a **legacy branch build** (Pages built from a branch, not the Actions publishing
workflow). Same host, same request set, two minutes apart, every request cache-busted, with `app.js` as a
known-good control (200 on both passes).

| path | before `.nojekyll` | after |
| --- | --- | --- |
| `.nojekyll` | 404 | **200** |
| `ioctrace/__init__.py` | 404 | **200** |
| `ioctrace/__main__.py` | 404 | **200** |
| `ioctrace/sources/__init__.py` | 404 | **200** |
| `app.js` (control) | 200 | 200 |

So it is not a dotfile-exclusion story: `.nojekyll` itself is served, and the three paths it unlocked are ordinary
files that only the leading underscore was holding back.

## The caveat that matters more than the rule

ioctrace's page fetches none of those four paths at runtime - they are the Python package, not assets. **Nothing a
reader did was broken before the fix.** The case where a reader was actually affected is gumpu's, whose page fetched
`data/index/_techniques.json`: committed, in the build record, 404 on the served site, with the shard fetches beside
it succeeding, which is why it looked half-working rather than dead.

A rule stated with its counterexample is worth more than a rule stated confidently. This one has both.

## The deploy types, and why one repository looked like an exception

`PhishScope` served an underscored path without anything changing today, and it is not an exception to the rule - it
is an instance of it. Read from GitHub rather than inferred:

```
gh api repos/Samrudh2006/PhishScope/pages
  build_type: legacy      source: main /docs      status: built
```

and the repository carries `docs/.nojekyll`, committed. A legacy build reads the marker from the published root, which
for that repository is `docs/`, so the marker was already in place and the path was already served. Nothing about the
underscore rule was different there; the file was.

The other deploy type is where this note stops being measured and starts being careful. Read from GitHub:

```
gh api repos/Samrudh2006/soc-suite/pages
  build_type: workflow     status: built
```

soc-suite is the only workflow build in the fleet, and it **carries a `.nojekyll` at its root too** - its
`socsuite/__init__.py` and `.nojekyll` both answer 200. So it cannot tell us what a workflow build does without the
marker, because it has never been without one.

**The claim that a workflow build does not run Jekyll and serves an underscored path either way is an INFERENCE, not a
measurement.** Nothing in this fleet tests it: the only workflow build already carries the marker, so adding one there
proves nothing, and removing it to prove something would be breaking a working site to answer a question nobody is
blocked on. The honest line, and the one this note stands behind: **a legacy build needs the marker at its published
root - measured twice, on two repositories - and whether a workflow build needs it is unmeasured.**

So the rule is not "add `.nojekyll` because Pages is broken". It is: **a legacy build needs the marker at its
published root; a workflow build does not; and a page that fetches an underscored path has to be measured either way**,
because the cost of the marker is nothing and the cost of guessing the deploy type wrong is a 404 nobody notices.

## What to do about it in a repository

1. Add `.nojekyll` at the repository root. It costs nothing and it is served.
2. Do not trust the page working as evidence that the file is served. Fetch the path over HTTP:
   `curl -s -o /dev/null -w "%{http_code}" https://<host>/<repo>/<path>`.
3. `scripts/check_served_files.py` does that for every path the page fetches at runtime, names the build it checked,
   and exits 3 when the site cannot be reached.
