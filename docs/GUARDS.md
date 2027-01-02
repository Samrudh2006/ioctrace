# The guards in this repository

> Fleet-wide rules - the ones that are about how a guard, a landing or an edit goes wrong in any repository - live in the canonical set at https://github.com/Samrudh2006/soc-suite/blob/main/docs/FLEET-NOTES.md. This file carries only the rules specific to this project.

What this file is for: the one place that says how this repository's gate is measured and read - what a
run costs, what each of the three outcomes means, and which rules bind a landing here. It is a pointer
file, not a second copy of the fleet's reference; the canonical document is soc-suite's.

FLEET-GATE-REFERENCE: docs/check-all-timings.md - the fleet reference for what a gate costs, what a green is worth, and the three outcomes (red, cannot-decide, green). Canonical copy: https://github.com/Samrudh2006/soc-suite/blob/main/docs/check-all-timings.md. This repository carries a pointer, not a copy.

## The three outcomes

- **0, green**: every guard looked and found nothing wrong.
- **1, red**: a guard looked and found the fault. This is the only outcome that means the tree is wrong.
- **3, cannot-decide**: a guard could not look - an instrument is missing, a browser would not start, a
  source did not answer, or the guard could not say why it failed. An unattributed failure is also 3.

A guard that fails because its instrument is missing returns 3, not 1. A run that returned 3 may push,
with the undecided guards named in the report, and the word green never appears for it. The matrix at the
pushed sha is still the verdict.

## What this repository's gate costs

Measured on the fleet box on 2027-01-02: `python3 scripts/check_all.py` did not finish inside the
108-second call cap. The measured table in the fleet reference carries that line, and it is a statement
about the call window rather than about the work.

On the sandbox this lane works in, the full suite alone does not finish inside the 115-second command
window either, and a detached background process does not survive the call. So the local claim this lane
makes is the list of guards it actually ran, with their exit codes, and never "local green"; the matrix
at the pushed sha is what decides a landing.

`scripts/regenerate.py` is the one chain that has to finish inside a single command window, because a
landing that stops between a change and its record is a landing whose record is stale. It takes 3 s since
1.1.484, of which `check_test_count.py` is under half a second: the count is recorded beside a hash of
what decides collection and the suite is skipped only when that hash matches. CI runs the suite
regardless of the record, which is what makes the skip safe.

## The harness that proves the guards can fail

`scripts/check_guards_fail.py` plants a fault in a copy of the tree and requires the owning guard to
refuse it. A guard with no case is named with the reason it cannot have one, and the ratchet is the count
of cases that must exist. Its own rule, from the fleet reference: no change may reduce the number of
cases in this repository, and a case the new format cannot express is a gap in the format rather than a
case to drop.

It does not finish inside one command window here. A run that stops is reported as what it is - the cases
it decided for this tree, and the ones it did not - and the exhaustive CI job is what runs the whole list.

## A test that depends on the clock is testing the clock

Two rules, both learned by a red leg rather than by a reading.

**A guard or a harness that stops on a budget is a lane's tool, not CI's.** `scripts/check_guards_fail.py`
takes `--budget` so a slice fits the command window, and a run that stops exits 3 rather than reading as a
pass. Its default is no budget, because the exhaustive job runs the whole harness in about seven minutes:
on 1.1.486 the default was 85 seconds and the exhaustive job went red with exit 3, the harness correctly
saying it had decided 24 of its cases. A full run in CI must finish because it finished, not because it ran
out of time in the right order. Raising the number would have moved the same failure further out.

**Mock the clock rather than budgeting a fraction of a second.** A test here gave a run a budget of a
millionth of a second and expected the first case to be skipped. That holds on Linux and not on Windows,
whose monotonic clock is coarse enough to read as zero elapsed: the case ran and the test asserted the
opposite. It mocks `time.monotonic` now. A test that depends on the resolution of the clock is testing the
clock, and only the Windows leg could say so.


## A local green reads the worktree, CI reads the commit

The check before a push is the blob, not the file.

On 2 January 1.1.491 was pushed with a `build.json` of 2671 zero bytes while the working tree held the real
record of exactly the same length. git's stat cache called the file unchanged, `git add -A` kept the empty
blob, every local guard passed because a local guard reads the file on disk, and eight of fifteen CI legs
went red on one `JSONDecodeError`. Nothing in the tree looked wrong: the name was right, the length was
right, the mtime was right.

`scripts/check_committed_bytes.py` is the check. It reads `git ls-files -s` and hashes each path with
`git hash-object`, so it compares the blob a commit would carry with the bytes on disk, for every tracked
file, rather than asking `git status` - which was the instrument that was wrong.

Two findings are kept apart on purpose. A file of zero bytes is a write that never landed: the bytes have
to be regenerated. A file that differs from the index is an edit that never got committed: the bytes have
to be staged. They are both "the blob is not the bytes" and they are not the same fault, and a report that
merges them sends the reader after an edit nobody made.

The same rule, pointed at the server, is already here: verify the served page by hashing the served bytes
against the record, because a deploy that reported success is not a deploy that landed. This is that rule
one step earlier in the chain.


## A number discovery knows does not need the suite run

check_test_count published how many tests this repository has by running every one of them and reading
"Ran N" from the runner. The loader imports the same modules, applies the same `test*.py` rule and returns
the same number without executing a test: on 2 January the runner did not finish inside a 100-second
window and the loader answered 744 in 0 to 33 seconds. The gate had been paying the whole suite to
re-learn a number, and CI then paid the same suite again on every leg.

The guard counts with the loader now, on a cache miss as well as a hit. Two things keep that honest:

`--ran` runs the whole suite and requires the runner's number to equal the loader's. It is not in the
gate, because it costs what the suite costs; the nightly job runs it, which is the only place the two are
compared on the suite that keeps changing. `tests/test_test_count_loader.py` makes the same comparison on
a two-test suite in a tenth of a second, which is the failure a lane meets before the push rather than
after it.

The words matter, and they are the honest limit. The loader's number is a property of discovery, not of
execution: a file discovery stops seeing takes both numbers quiet together, so the guard says "744
collected" and never "744 ran". A number that cannot say a test executed must not be worded as though it
can.


## One writer per page, and what to do when a read comes back as zeros

The pages carry two kinds of stamp in the same bytes: the asset tokens, and the build meta with the build
line. They had two writers. `stamp_assets` wrote the tokens, `stamp_build` rewrote the page after it, and
the committed file carried stale tokens - on 1.1.492 and again on 1.1.493, both found by
`check_asset_versions` after CI was already reading the artefact. Order is a convention; one writer cannot
get the order wrong. `stamp_build` now applies both transforms to one string and writes the page once, in
a fixed point because a page's token is a hash of another page. `tests/test_stamp_order.py` holds the case
that would have failed before: after the build stamp writes a page, stamping its assets again must change
nothing.

## A file whose bytes are correct on disk can still be committed as zeros

Seen three times on this box on 2 January: `build.json` (2671 bytes), then `FACTS.md` (6096), `README.md`
(46021) and `tests/browser/console_drive.html` (2811) in one landing. The worktree held the real bytes. The
blob the commit would carry was zeros of exactly the right length. Nothing was interrupted, no process was
killed - the reads returned zeros and the rest of git believed them.

The procedure, because the obvious habit does not work:

- Run `python3 scripts/check_committed_bytes.py` before every commit. It compares `git ls-files -s` with
  `git hash-object` of each path, so it reads the index - which is what CI reads - rather than the file.
- Do not rely on `touch` then `git add`. `git ls-files -m` consults the same stat cache that is wrong, so
  it reports the file unchanged and nothing gets touched.
- Naming the files and adding them again (`git add -- FACTS.md README.md ...`) fixed the first three
  occurrences and did not fix the fourth: on 1.1.494 it left four pages still stale after a re-add.
- The route that has always worked is to write the object yourself and point the index at it:

      sha=$(git hash-object -w index.html)
      git update-index --cacheinfo 100644,$sha,index.html

  That is `git add` with the stat cache taken out of the decision, which is the only part of `git add`
  that is going wrong.
- A version of this check that opens the file and looks for NUL bytes would have passed all three times.
  The subject is the blob, not the file.
