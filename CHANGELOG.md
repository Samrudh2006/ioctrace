# Changelog

## 1.1.499 - 2027-01-02

**The last row compared only through the sentence now has a comparison of its own**

`docs/TWO-SURFACES.md` had one row left in the weaker category: the lower bound a case reports, compared
only `through the sentence`. The sentence carries the clause, so a branch no committed case reached was
invisible to the comparison. `scripts/check_field_parity.py` compares `_lower_bound` with `lowerBound`
directly now, over the branches that matter: a failed source that owns a signal, one that owns none, two
that own the same one, a name that matches only by case, a failure with no source at all, and no failure.
29 values, all agreeing. Every row in the table is now compared on its own except none.

The record also gains the answer to a question left open by the previous landing: when the two surfaces
disagreed on 70.5 seconds, which one was wrong? Python was. `round()` is banker's rounding, a numerics
convention inherited from the language rather than chosen for the sentence, and the number is prose an
analyst reads - a reader who sees 70.5 expects 71. The page's `Math.round` is half-up, which is the reading
the sentence wants, so Python moved. That is a reconciliation with a reason, not an agreement with
whichever side happened to get edited; had the product wanted banker's rounding the page would have moved
instead and this entry would say that.

## 1.1.498 - 2027-01-02

**The three uncompared questions were uncompared because the page kept the answers private**

`docs/TWO-SURFACES.md` carried three rows marked `none yet`: the age of a source in words, the phrase for a
condition that lowered the score, and whether a source is listed. They were not uncompared because they
agreed - `score.js` kept `ageText`, `conditionPhrase` and `listed` private, so nothing outside the module
could ask the page the question at all. The row was honest about the gap and the reason for it was better
than the gap.

Those three are exported now, with the reason in the source, and `scripts/check_field_parity.py` compares
each field with its Python counterpart directly: 23 values over 11 ages, 6 condition phrases and 6 listed
cases. Every one agrees today. The cases are the branches no committed case reaches, which is the rule in
the document - both sides of each age threshold, the halves that used to round apart (70.5 seconds was "70
minutes" in Python and "71 minutes" on the page until the Python side stopped using banker's rounding), one
failed source against many, and a cached answer named for the first time against one already named.

The table's remainder is empty: twelve rows, every one declared by one of six guards, and
`render_two_surfaces.py` prints how many it read so a shrinking list is visible.

## 1.1.497 - 2027-01-02

**The two-surface table is rendered from the guards that compare the two surfaces**

The table shipped hand-written and was wrong within the hour: five rows said `none yet` when
check_statement_parity.py had been comparing two of them directly all along. A record written beside the
thing it describes drifts from it, and this repository has spent the day removing records like that.

Each parity guard now declares the questions it compares and the two places it reads, as `ANSWERS`, and
`scripts/render_two_surfaces.py` renders `docs/TWO-SURFACES.md` from those declarations. A guard without a
declaration stops the renderer rather than being invisible in the table. The only hand-written rows left
are the three questions nothing compares yet - the age in words, the condition phrase, the listed check -
and the document says so, and says that the day one of them gets a guard its row moves into that guard's
`ANSWERS` and out of the renderer.

The renderer is in the regeneration chain and in its checks, so a guard whose declaration changes without
the table being re-rendered is caught the same way a stale figure is. `tests/test_two_surfaces.py` runs
both the renderer's check and the guard that reads the table.

The document also carries the two rules about what its last column means: a comparison that passes through
a rendered artefact tests the renderer as well as the field and cannot say which surface moved, and a branch
no committed case reaches is invisible to both - so the case that matters for a sentence-only row is the
one for a branch nothing currently exercises.

## 1.1.496 - 2027-01-02

**The table said five questions had no guard; the guard's own pass line said otherwise**

`docs/TWO-SURFACES.md` shipped an hour earlier with five rows marked `none yet`. That was written from
memory, and it was wrong. `scripts/check_statement_parity.py` already compares the score, the band and the
sentence for every committed case and for the synthetic cases it builds; its pass line says "every one
scoring to the same number, the same band and the same sentence". Two of the five were compared directly.
The other three - the age in words, the condition phrase, the listed check - are compared through the
sentence that contains them, which is a weaker claim: a difference in a branch no committed case reaches
would not be seen.

The table now records that difference, because "compared" and "compared where a case reaches the branch"
are not the same claim: a bare guard path means compared on its own, and a path with `(through the
sentence)` means the sentence is the instrument. The document also carries the correction and what it
costs - a table written from memory understates what is guarded, which reads to the next person as nothing
being guarded at all.

`check_two_surfaces.py` accepts a qualifier after a guard's path and still requires the path to exist.

## 1.1.495 - 2027-01-02

**The table of every question two surfaces both answer, and a guard that reads it**

The expensive defects here were the ones where the command line and the page answered the same question
differently: 378 of 440 saved cases carried a verdict sentence the page worded another way, and five
tokens were read as two kinds. Each was found one at a time, by a guard, after it had shipped.
`docs/TWO-SURFACES.md` is the whole surface at once - twelve questions, the Python place that answers each,
the JavaScript place that answers it, and the guard that compares the two.

`scripts/check_two_surfaces.py` holds the table to its own claims: every named file must exist, every
named symbol must appear in it, and every guard in the last column must be there. Five rows say
`none yet`, and the guard prints them, because a question nothing compares is honest as long as it is
named rather than hidden.

The table is hand-written today and the document says so, along with what replaces it: the rows should be
derived from the guards' own declarations of the question they compare and the two surfaces they read, the
way the figures are rendered from their data, so the only hand-written part left is a question nothing
compares. Until then the rows are a claim, and the guard checks the claim against the files.

## 1.1.494 - 2027-01-02

**One writer per page, because the second one was erasing the first**

The pages carry two kinds of stamp in the same bytes: the asset tokens (`?v=<hash>` on every script,
stylesheet and iframe page) and the build meta with the build line. They had two writers. `stamp_assets`
wrote the tokens, `stamp_build` rewrote the page after it, and the committed file carried stale tokens -
on 1.1.492 and again on 1.1.493, both caught by `check_asset_versions` after CI was already reading the
artefact. Ordering the two correctly is a convention that has now cost two landings.

`stamp_build` applies both transforms to one string and writes each page once, in a fixed point because a
page's token is a hash of another page that moves when that page is stamped. `stamp_assets.stamp_page`
is a thin wrapper over a pure `stamp_text` so there is one transform and not two copies of it.
`tests/test_stamp_order.py` holds the case that would have failed before: after the build stamp writes a
page, stamping its assets again must change nothing, the page must still carry its build meta, and a
second run must move no bytes.

The record also gains the procedure for the zero-filled blobs, beside `check_committed_bytes` in
`docs/GUARDS.md`: run the guard before every commit, do not rely on `touch` then `git add` because
`git ls-files -m` consults the same stat cache that is wrong, and name the files and re-add them. Three
occurrences on 2 January - `build.json`, then `FACTS.md`, `README.md` and
`tests/browser/console_drive.html` in one landing - all with the real bytes on disk.

## 1.1.493 - 2027-01-02

**The gate counted 744 tests by running all of them, and the loader knew the number without running one**

check_test_count learned how many tests this repository has by running the suite and reading "Ran N". The
loader imports the same modules, applies the same `test*.py` rule and returns the same number without
executing a test. Measured on 2 January: the runner did not finish inside a 100-second window, the loader
answered 744 in 0 to 33 seconds depending on the page cache, and the record the guard itself had written
from a full run said 744 too. So the gate was paying over a hundred seconds per landing to re-learn a
number, and CI then paid the same suite again on every leg.

The count now comes from the loader, on a cache miss as well as a hit. Two things keep it honest. `--ran`
runs the whole suite and requires the runner's number to equal the loader's, and the nightly job runs it -
the only place the two are compared on the suite that keeps changing. `tests/test_test_count_loader.py`
makes the same comparison on a two-test suite in a tenth of a second, so a lane meets the disagreement
before the push rather than after it.

The words are the honest limit: the loader's number is a property of discovery, not of execution. A file
discovery stops seeing takes both numbers quiet together, so the guard says "744 collected" and never
"744 ran", and a test holds that limit as a case rather than leaving it as a sentence.

build.json also carries `generated_from_note` now. `generated_from` names the newest commit that changed a
published file other than the stamp's own three, which reads as wrong to anyone who hashes the page
against the commit it names - a page cannot name the commit that contains its own meta tag. The
explanation belongs in the record a stranger reads, not only in the guard's source.

## 1.1.492 - 2027-01-02

**A local green reads the worktree, CI reads the commit, so the check before a push is the blob**

1.1.491 was pushed with a `build.json` that was 2671 zero bytes: the right length, the right name, in the
right place, holding no JSON at all. The working tree held the real record, of exactly the same length -
the stamp writes the same keys and the same shape - so git's stat cache called the file unchanged and
`git add -A` kept the empty blob. Every local check passed, because a local check reads the file on disk.
CI read the commit: eight of fifteen legs went red on one exception, `JSONDecodeError: Expecting value:
line 1 column 1`, in the guards leg, in `tests/test_build_stamp.py` twelve times, in `test_build_line.py`,
and on land-selftest and exhaustive. The legs that stayed green were the ones that never open the record.

`scripts/check_committed_bytes.py` compares `git ls-files -s` - the blob a commit would carry - with
`git hash-object` of each path, for every tracked file, so it reads the index instead of trusting
`git status`, which was the thing that was wrong. A sweep of this tree found one stale file of 883, which
is how the patch became a diagnosis.

It names two faults apart, because the next step differs. A file of zero bytes is **a write that never
landed**: the writer allocated the file and died before the data reached it, and the bytes have to be
regenerated. A file that differs from the index is **an edit that never got committed**: it has to be
staged. Reporting both as "differs from the index" would send a reader looking for an edit nobody made.
It says it cannot decide - exit 3 - where git is absent, because a guard that cannot read the index has
not found the tree clean.

`tests/test_committed_bytes.py` holds the five shapes in a throwaway repository: clean, zero bytes on
disk, an edit never staged, a zero-byte blob behind a clean-looking worktree (the 1.1.491 state exactly,
where `git status` says nothing is wrong), and a deletion never staged. `scripts/check_guards_fail.py`
plants the zero-byte fault in a worktree copy and requires the guard to refuse it, so the case that makes
it fail lands with it.

## 1.1.491 - 2027-01-02

**A test that bound a fixed port went red about one run in three, and said nothing but a socket**

`tests/test_case_link_replay.py` bound port 9481 for its local server and 9482 for the browser's debugger.
Two runs of the suite, or a browser left behind by the previous one, collided on the same number, and the
failure arrived as "Address already in use" with two unclosed-socket warnings beside it - which is what
`land-selftest` reported as "the fast gate is not green on the committed tree" on about one run in three
across the matrix on 2 January, naming no test at all.

Both ports are 0 now: the kernel assigns the server's, and the debugger's is read from the profile's
`DevToolsActivePort` file. The connection to the browser is closed in the `finally` beside the server's
`server_close()`, because that socket - fd=4 with a peer address, one per run - was the one the warning
named after the listening socket was already being closed. Three runs with `-W error::ResourceWarning`
are clean, where every run before left a socket open.

The cause was a fixed number, not a slow machine: the same suite on the same box passed and failed without
any change to it, and the thing that differed was what else had the port.
## 1.1.490 - 2027-01-02

**The new guard is run by the suite, which is the thing the census exists to require**

1.1.489 added `scripts/check_token_parity.py` and left it to CI's exhaustive job. The census in
`tests/test_guard_census.py` says a guard nothing in the suite runs is a red build, and four cli legs,
land-selftest and exhaustive all said so in one line: "these guards are run by neither the suite nor a
named route: check_token_parity.py".

`tests/test_token_parity.py` runs the guard and requires it to pass. It runs the guard rather than
re-testing the comparison, because a copy of the comparison in the test would be a second implementation of
the thing being compared - which is the fault the guard exists to catch. On a box with no node it skips
with a sentence naming the instrument and the job that does run it, because a guard that could not look is
cannot-decide rather than a pass.

## 1.1.489 - 2027-01-02

**The page and the command line read a token the same way**

The extractor answers one question twice: `extract.js` in the browser, `ioctrace/indicator.py` on a
machine. Fifty-nine awkward tokens through both found five disagreements, and two of them were the README
being wrong about the tool rather than the code being wrong about itself.

`app.log` and `bundle.js` were set aside by the page as file names and called domains by the command line,
which would have queried them; the README says such names are not treated as indicators. The command line
now carries the same file-extension rule, and the two lists are compared by a guard rather than trusted to
stay in step. An IPv4 address written in IPv6 form - `::ffff:8.8.8.8`, `::ffff:808:808` - was read as the
IPv4 inside by the page and kept as IPv6 by the command line, which asked RDAP for `::ffff:808:808`; both
read the address inside now, and both compress an IPv6 address to its canonical spelling, the page through
the URL parser's own normaliser rather than a second implementation.

`scripts/check_token_parity.py` is the guard: 41 tokens, each compared as a kind and a normalised value,
plus the two extension lists compared entry for entry. A case in `check_guards_fail` adds an extension to
the page's list and requires the guard to refuse, so the guard is proved able to fail on the surface that
had the rule first.

Still open, and named rather than fixed: a token written with a port (`example.com:8080`) is read as the
host by the page and refused by the command line, and `127.0.0.1:99999` is read by the page through a port
that is not a port. One rule about what a port may be belongs in the next landing.

## 1.1.488 - 2027-01-02

**The two timing rules are in docs/GUARDS.md, where a lane meets them before writing the next timing test**

A rule that lives in a message is gone in a week, so both of 1.1.486's red legs are written where the next
person looks: a harness that stops on a budget is a lane's tool and its default in CI is no budget, because
a full run must finish because it finished; and a test mocks the clock rather than budgeting a fraction of
a second, because Windows' monotonic clock is coarse enough to read as zero elapsed and only that leg could
say so.

## 1.1.487 - 2027-01-02

**A budget belongs to the lane that asked for a slice, not to every run**

1.1.486 gave `scripts/check_guards_fail.py` a default budget of 85 seconds, so a run that stopped at its
budget would exit 3 rather than read as a pass. The exhaustive job in CI runs the whole harness and takes
about seven minutes, so the default stopped it at 85 seconds and the job went red with exit 3 - the harness
reporting, correctly, that it had not decided 55 of its cases. The default was the fault: a full run in CI
must never stop at a clock.

The budget now defaults to 0, which means no budget. Only a lane that asks for a slice gets one, and the
shard and budget path keeps its meaning: stop, say how many were decided, exit 3, and continue next time.

One test was depending on the resolution of the clock: it gave the run a budget of a millionth of a second
and expected the first case to be skipped, which holds on Linux and does not on Windows, whose monotonic
clock is coarse enough to read as zero elapsed. It mocks the clock now. A test that depends on the
resolution of the clock is testing the clock, and the Windows leg said so at 1.1.486.

## 1.1.486 - 2027-01-02

**A shard cache hides its own gap, so the union of the shards is checked**

1.1.485 let `scripts/check_guards_fail.py` run in slices and remember what each slice decided for the tree.
That makes the failure mode silent: two shards can each believe a case belongs to the other, neither runs
it, and every shard still says it decided what it was given. A set of shards that covers 57 of 59 cases
reads exactly like one that covers all of them.

Every run now prints the union - how many of the cases it applies to are decided for this tree, by this
run and by earlier ones, and names the first few that no shard has decided. `--require-complete` turns a
gap into a red rather than a partial run: the last shard of a set can ask whether the set is complete, and
a case no shard decided is a failure naming that case rather than a pass that counted its own slice.

Two tests hold it: a gap is a red (a run given a budget of a millionth of a second decides nothing and
`--require-complete` refuses), and a single case that was decided passes it.

## 1.1.485 - 2027-01-02

**The harness that proves the guards can fail can now be run in slices, and a slice says what it decided**

`scripts/check_guards_fail.py` copies the tree once per case and runs each guard twice, so 59 cases do not
fit the command window on the fleet box: rc=124 at 110 s, and again at 95 s with `--only fast`. CI's
exhaustive job covers it, but a guard a lane cannot run before pushing is a guard it meets after.

A decided case is now remembered for the tree it was decided on - the key is HEAD, the status and every
changed file's bytes, the same key `scripts/land_gate.py` uses for the sweep, so a verdict from another
tree is never reused. `--shard N/M` gives each slice its own window, and `--budget` stops starting cases
when the window is spent. A run that stops prints how many of its cases it decided and exits 3:
cannot-decide, because the cases it never started are cases nothing is claimed about. The ratchet is
printed only by a run that has every case - a ratchet printed from a partial run is the same lie as a
green from a run that did not look.

`docs/GUARDS.md` is new: the one place in this repository that says what the gate costs and what each of
the three outcomes means, carrying the fleet's pointer line to soc-suite's canonical document rather than
a second copy of it. The rules it states are the ones this landing had to follow: a guard whose instrument
is missing returns 3 rather than 1, an unattributed failure is also 3, and rc=3 permits a push with the
undecided guards named while the word green never appears for it.

## 1.1.484 - 2027-01-02

**The test count is measured once per change to the tests, not once per landing**

`scripts/check_test_count.py` reads one number by running the whole suite. On this box that is 66
seconds, and the other fourteen steps of the regeneration chain together take 1.7 - so 97% of every
landing's record step was spent re-measuring a number that moves only when the tests do, and a chain
that could not finish inside one command window was a chain a lane met after pushing instead of before.

The guard now records the count beside a hash of everything that decides which tests are collected, and
skips the run when that hash still matches. The hash covers every `.py` file under `tests/` by path and
bytes rather than a list of known files - a list is exactly what misses the file a lane adds - the files
that change discovery, and the interpreter's major.minor, because a test defined inside a version check
collects on one leg of the matrix and not another. It leaves out `tests/browser/*.html`, which the asset
stamp rewrites on every landing: those are fixtures the guards load, not modules discovery collects, and
hashing them made the record miss every time - the fault this change removes, wearing the fix's clothes. The docstring says what it covers and what would make
it wrong, so the next person can tell whether it still holds.

`results/test_counts.json` carries the record, and `check_test_delta.py` now reads that file before
writing it: a writer that replaced it would drop the record and the next landing would pay the suite
again for a number that had not moved. Seven tests hold the hash: a new file, an edited file, a deleted
file, a changed discovery config, a different interpreter, a record from another tree reading as absent,
and recording the same count twice leaving the file byte-identical.

## 1.1.483 - 2027-01-02

**A clone that has never run a landing gets the backstop instead of failing a test**

`quiet_git` exists because a detached repack started by a git command nobody was thinking about made a
sound object store read "not a GIT packfile" on every land. The override lives in the environment, and
its docstring says the repository config carries it as a backstop for a clone nobody configured by hand.
Nothing wrote that backstop. `tests/test_quiet_git.py` asserted it on whatever clone it was running in,
so CI's checkout passed and a hand clone went red - a red that named the tree while describing the
checkout, which is the kind that costs a lane time on every landing.

`quiet_git.configure(root)` now writes both keys into a repository's own config, idempotently, and
`scripts/land.py` calls it for the clone it is landing in. The test's subject is the mechanism rather
than the clone it happens to be in: it makes a throwaway clone, has the repository configure it, and
reads the file back with the environment override removed - because with the override in force every
read returns the value the module injects, and a backstop that was never written would look present.

## 1.1.482 - 2027-01-02

**The page and the command line say the same sentence about a lower bound**

1.1.481 gave a partial verdict a direction: a failed source that owns a signal makes the score a lower
bound. It wrote that clause twice, once in `ioctrace/score.py` and once in `score.js`, and the two did
not say the same thing. The command line said "The score is therefore a lower bound: the signal that
source owns could only have raised it." The page said "The score is a lower bound: a signal from that
source could only have raised it." Measured over the committed bench, 378 of 440 cases produced two
different sentences for the same evidence, and every one of them was this clause.

Both surfaces were also wrong in the same way whenever more than one source failed: a failed source
owns every signal whose field it supplies - RDAP alone owns three - so "the signal that source owns"
described one signal at stake while three sources and several signals were. The clause now says what
is at stake at each arity: "every signal that source owns" for one, "every signal those sources own"
for several, and, for a verdict that reaches the sentence without having named its culprits, the names
themselves.

`scripts/check_statement_parity.py` is the guard: it runs both scorers over all 440 committed cases and
nine synthetic ones the bench does not hold - no failure, one culprit, three, a culprit that owns no
signal, a hash no source covers, a cached answer, a cooled source, a repeated field - and requires the
same number, the same band and the same sentence from each. A case in `check_guards_fail` moves one word
in the page's clause and requires the guard to refuse. 165 of the committed cases have more than one
failed source, so the plural is the common path rather than an edge.

Page weight: console raised from 216000 to 217000 for the and-list and the arity in `score.js`, measured
at 211.2 KB before the raise.

## 1.1.481 - 2027-01-02

**A score is a lower bound when a source that owns a signal did not answer**

1.1.480 stopped a bootstrap 404 from firing a signal. It did not settle the other half: a source that
fails can still move the score, because removing a signal it would have raised lowers the total. The
verdict was marked "drawn from a partial answer", but the number itself was presented as complete, and
a reader had no way to know which way it could move.

A band called "cannot decide" was the obvious fix and the wrong one: certificate transparency refuses
often, so it would fire on most runs, and a tool that cannot decide most of the time is one nobody
reads. Instead the band stays and the case states the direction: a failed source that owns a signal
makes the score a **lower bound**, names the source, and the band line carries the qualifier - "6/100
band: LOW (a lower bound: RDAP (rdap.org bootstrap) did not answer, and the signal that source owns
could only have raised it)". A source that owns no signal - geolocation raises none - gets no label,
because a qualifier on every run is a qualifier nobody reads. The page carries the same map and the
same words.

The tests prove it where it matters: a domain whose RDAP would have called it young, with RDAP forced
to fail, scores lower than the answered run and says it is a lower bound naming RDAP; a failed
geolocation run says nothing; and the label names every source that could have moved the number, not
just the first.

## 1.1.480 - 2027-01-02

**A verdict that does not replay is not a verdict**

`2001:db8::1` scored 4/100 "low" with `rdap_missing` on one run and 0/100 "no_signal" on the next
three, a minute apart, on the same input. Nothing in the case said which of the two a reader was
looking at, and the tool's promise is that a verdict replays.

The cause was one absence standing for two different things. rdap.org is a bootstrap: it forwards a
query to the registry that answers for the object. A 404 that never left the bootstrap means the
bootstrap could not name a registry - an answer about our run, not about the indicator - and both it
and a registry's own 404 were recorded as `rdap.found=false`, which fires "No registration record
exists for the name". So whether a signal joined the verdict depended on which of the two came back.
The page carried the same conflation in `collect.js`, and was fixed with it.

Now a 404, or a 200 carrying an RDAP error 404, whose final URL is still rdap.org is recorded as a
named non-answer: "the rdap.org bootstrap answered 404 without naming a registry for this object, so
no registry was asked". It contributes no signal, the run's sentence already says the verdict was
drawn from a partial answer, and a registry's own 404 still fires the signal because that one is
evidence about the indicator.

The tests are the property rather than the branch: five runs of the same input, five with the
bootstrap answering 404 and five with RDAP failing outright, must produce one score, one band and one
set of signals, and every forced-failure run must say "partial answer" and name RDAP. Two more hold
the two sides apart - a bootstrap 404 records no `rdap.found` and fires no signal, a registry 404
records not-found and does fire it - on both surfaces.

## 1.1.479 - 2027-01-02

**A test whose subject is history skips on a shallow clone instead of failing**

1.1.478 made a shallow clone unable to decide the first commit date, and the next CI run went red on
the other half of the same pair: `test_an_epoch_earlier_than_the_first_commit_is_refused` asserted that
the first commit date was read, so a clone that cannot know it turned the clone's depth into a red
build. The assertion was right when the only clones were full ones; it is the test's precondition that
has to follow the rule the guard now states.

The test skips with that reason on a shallow clone, naming what cannot be built there, and keeps
asserting the refusal where history is available - the same shape as the deployed-commit case in
tests/test_check_live_fallback.py, which skips rather than passing when it has no HEAD~1.

## 1.1.478 - 2027-01-02

**A shallow clone does not decide which epoch is sane**

The ubuntu, windows and macos legs went red at 1.1.477 on one test: a sane `SOURCE_DATE_EPOCH` was
refused as "earlier than this repository's first commit". The checkout on those legs is one commit
deep, so `first_commit_date()` answered with HEAD's own date - 2027-01-02 - and every epoch before it
looked like an environment leak. The consequence was bigger than the red: the same tree was stamped
with the epoch here and with the commit time there, so a build's date depended on how deep the clone
was, and the guard that exists to catch a leaked epoch was refusing a real one.

`first_commit_date()` now asks whether the clone is shallow and, when it is, says on stderr that the
oldest commit it holds is not the repository's first, returns nothing, and refuses no epoch against a
date it cannot know. The full-clone path is unchanged, so a genuine leak - this sandbox exports
1641013200 - is still refused against the real first commit.

The test that caught it is kept and a shallow-clone case is added beside it, because the fault only
appears in a clone that is not the one the suite usually runs in.

## 1.1.477 - 2027-01-02

**The served site decides when the deployment list is behind, instead of the clone's depth**

The post-deploy job went red at 1bde363, the commit this repository had just pushed: every one of its
fifteen attempts said "GitHub Pages last deployed d424685, this checkout is 1bde363, and that commit is
not in this clone, so its files cannot be compared", and the job then died on the guard's exit 3. The
site was already serving the push. The job checks out at the default depth of one, so the deployed
commit was never in the clone, and the guard had made itself unable to answer in the normal shape of a
CI checkout - the "a check that cannot run is worse than none" case, on the one guard whose subject is
the live site.

`check_live.py` now decides from what it can fetch when the deployed commit is absent: the served bytes
against this checkout's bytes, and `build.json` - which the site itself serves, carrying its version and
the sha256 of every served file - as the site's own statement of which release a visitor is loading.
Identical bytes and a matching release is a verdict, not a guess, and it says what the deployment list
still claims. Differing bytes stay unverified and name the files, because that is what a deploy that is
behind looks like; a site naming another release is unverified too, and names both releases.

The test that asserted the old rule - a commit absent from the clone must stay unverified - was the
thing to rewrite, not to route around: it encoded the depth of a checkout as a property of the site. It
now asserts the decided answer, and two new cases hold the other sides, a served page that is not this
checkout's and a site naming another release.

## 1.1.476 - 2027-01-02

**A url whose host is an address is enriched as an address, not as a name**

`ioctrace http://1.1.1.1/` scored 6/100 "low" with two signals: "domain does not resolve in DNS (dead,
or taken down)" and "no registration record exists for the name". Both were about a resolver that is
up. The command line asked `rdap.org/domain/1.1.1.1` and `dns.google/resolve?name=1.1.1.1&type=A`,
because it branched on the indicator's kind - `url` - while the page has branched on the host since it
was written (`collect.js`: `isIp(ind.host) ? "/ip/" : "/domain/"`). One input, two answers, and the
command line's was the wrong one: the same address pasted on its own scored 0 and showed its registry
record.

`Indicator` now carries `host_kind` (ipv4, ipv6 or domain) beside the indicator's kind, and a
`host_is_ip` that is true for a bare address and for a url whose host is one. Every collector that asks
a registry, a resolver or an ASN service branches on that: RDAP asks `/ip/`, DNS asks for the reverse
name rather than an A record, ASN and geolocation look up the address itself, TLS and HTTP connect to
it, and certificate transparency - a query about names - is not asked at all, with a `not_checked` line
saying so. A bracketed IPv6 host also loses its brackets now, so `http://[2001:db8::1]/x` queries
`2001:db8::1`.

The tests are about the subject of each question rather than a verdict, because a verdict can be right
for the wrong reason: which RDAP path was asked, which record type DNS asked for, that certificate
transparency was not asked, and that a live address carries neither missing-name signal. The fault was
found by pasting `http://user:pass@8.8.8.8/x` and reading the source URLs in the case file, which is
where the `/domain/` in the path was.

## 1.1.475 - 2027-01-02

**The generator slices are planned from the cases, not typed beside them**

1.1.474 added a mutation case and went red on `generator cases 33-44`: `check_ci_parity.py` read the
workflow's hand-typed matrix, saw it end at case 44, and named case 45 as one CI would never run. The
guard was right and the artefact was wrong - a typed list beside a counted one, which is the same fault
the whole generator-class work exists for, in the workflow that runs the proof.

`scripts/check_generators_fail.py --plan` now prints the slices that cover its own case list, and the
workflow's matrix is `fromJson(needs.plan-generators.outputs.slices)`: a job plans, the matrix is the
plan, and the run line takes `--from` and `--count` from `matrix.slice`. A case added to `CASES` is in a
slice before any run of CI, and the job name and the coverage sentence in the step read the planned
total rather than the number 44.

`check_ci_parity.py` reads both shapes: a typed matrix, as before, and a planned one, where it computes
the plan from the guard's own cases and compares that with the cases. It also reports the two ways the
derived shape can rot - a workflow that plans and whose matrix does not take the plan, and one that
plans and then runs a range of its own, which covers the first slice on every job and leaves the rest
green. The mutation case that used to drop the last case from the typed matrix now types a range over
the plan, and both `check_generators_fail.py` and `check_guards_fail.py` break it that way.

The plan cannot decide in the same commit: `--plan` over a tree with no cases prints
"cannot decide the generator slices: this tree lists no generator cases, so a plan would cover nothing
and every CI job would be green over no case at all" and exits 3.

## 1.1.474 - 2027-01-02

**The header picture is generated now, like every other surface that states a number**

`docs/img/ioctrace-header.svg` draws three measured figures - "50 of 50 listed indicators flagged", "0 of 25 Tranco
domains flagged", "6.605 s p95 latency per indicator" - and nothing regenerated it. In 1.1.472 a fresh capture moved
the p95 and the picture kept drawing the old one; `check_svg_claims.py` caught it in CI, because a number inside an
SVG's text nodes is read by neither the page guards nor the pixel comparison.

`scripts/render_header_svg.py` now draws those three nodes from `bench/results/summary.json` and leaves every other
byte of the drawing alone, and it runs inside `regenerate.py` beside the page, the figures and the README, so the
generator-class rule - if a file is generated, the landing path runs the generator - covers the picture too.

It cannot decide in the same commit as its success case: a summary without a detection or latency block exits 3 and
names the missing figure rather than drawing a placeholder a reader would take for a measurement, and the mutation
case in `check_generators_fail.py` moves the drawn p95 off the capture to prove the check fails when it should.

With this, no surface in the repository states a measured number without a generator behind it: the page's blocks,
the hero sentence, the README's measured section and alt line, the screenshots' sidecar, and now the header picture.

## 1.1.473 - 2027-01-02

**p95 cannot sit below the median printed beside it**

The page published "median 3.920 s, p95 2.577 s" for the two indicators where every source answered. Both figures came
from the same two values and both were wrong together: the percentile was `sorted(v)[int(len(v) * 0.95) - 1]`, and at
two values that index is 0 - the smallest. A p95 below its own median is not a small sample being honest, it is a
number a reader cannot use, and the test that covered it asserted the wrong value, so nothing caught it.

p95 is nearest rank now - `ceil(0.95 n)` - defined once in `bench/derive.py`, with `bench/measure.py` importing it
instead of carrying its own copy of the same expression. At n=1, 2 and 3 it cannot fall below the median; at n=75 the
headline figure is unchanged at 6.605 s, so nothing a reader has seen moved except the row that was wrong.

| row | before | after |
| --- | ---: | ---: |
| every source answered, p95 | 2.577 s | **5.263 s** |
| a source failed or refused, p95 | 6.605 s | **7.420 s** |

Both are recomputed from `rows.csv` by `bench/derive.py --write`, not re-measured. The test that asserted the old
value now asserts the new one and names the old rule it was written under, plus a case that a percentile can never sit
below the median beside it for any sample size from one to four.

## 1.1.472 - 2027-01-02

**The published latency is re-measured, not carried forward**

The README and the page quoted median **2.657 s** from the 31 December capture. Tonight's releases changed what a
lookup costs - the retry pause is no longer paid to a source that refuses steadily (1.1.468), and the collectors
overlap (1.1.469) - so the number a reader meets was describing a tool that no longer existed.

`bench/measure.py` was re-run on the same 75-indicator plan, in three budgeted chunks, and every figure in the
MEASURED block is the one it wrote:

| | 31 December | this capture |
| --- | ---: | ---: |
| median, every indicator | 2.657 s | **1.580 s** |
| p95 | 10.798 s | **6.605 s** |
| max | 16.011 s | **8.635 s** |
| median where every source answered | not measured (0 indicators) | **3.920 s** (2 indicators) |
| median where a source failed or refused | 2.657 s | **1.496 s** (73 indicators) |
| malicious flagged | 50 of 50 | 50 of 50 |
| benign flagged | 0 of 25 | 0 of 25 |
| replay | 75 of 75 | 75 of 75 |
| provenance | 1511 of 1511 | 1403 of 1403 |

The source-health table moved with it: Cert Spotter answered 6 of 75 asks (0.08) against 1 of 75 in December, and RDAP
42 of 75 (0.56) against 61 of 75 - the free sources throttle differently on different evenings, which is why the
capture interval sits beside the number. This capture followed the previous one by 30 minutes, because the first pass
was taken to produce a case carrying a cache marker and the second is the one published; the interval is stated on the
page so a reader can discount it.

The first pass measured median 1.329 s and p95 7.816 s, and it is not the published figure: the numbers above are the
capture whose case files and rows.csv the page's table is recounted from, and mixing two passes in one table is how a
figure stops being checkable.

Two sentences were corrected rather than left standing: the latency row said a throttled source always pays the
pause and a second attempt, which 1.1.468 made untrue, and the freshness guard's exception list gained reasons for
the two dated measurement notes it cites, so they are history on purpose rather than by omission.

## 1.1.471 - 2027-01-02

**The retry pause is not the lever, measured rather than assumed**

Two sweeps against the live Cert Spotter API: eighteen first asks, four answered in about 0.1 s, fourteen refused
with 429, and the retry after 0.1 s, 0.5 s or 1.5 s **answered 0 of 18 times**. With the earlier nine, that is no
recovery observed in eighteen retries. The limit is a per-window quota, not a per-second one, so shortening the pause
would have bought nothing - which is why 1.1.468 stopped paying it where the source refuses steadily rather than
tuning it.

The honest bound is stated with the number: with zero recoveries in eighteen attempts the one-sided 95% upper bound
on a recovery rate is about 15%, so this says "no recovery was observed", not "a retry never recovers". Removing the
429 retry outright would need a larger sample and a decision about what CT's evidence is worth when it answers - it
flagged four of fifty blocklisted indicators in the 31 December capture, which is why the ask itself is never skipped.

No behaviour change; `docs/retry-pause.md` carries the table and the limit.

## 1.1.470 - 2027-01-02

**The deadline claim follows the code that enforces it**

1.1.469 split the collector runner into `_start_collector` and `_finish_collector`, and left `bounds.json` pointing at
the call shape and the message text that had just moved. CI caught it in `check_bounds.py`: two claims pointed at code
that was gone, and `check_guards_fail.py` could not decide about that guard, so the gate failed rather than passing
quietly - which is the guard working, and the release being wrong.

The claims now point at the functions that enforce the 8 s collector deadline and at the line that records an
abandoned collector, so the bound and the code that keeps it are in the same place again. No behaviour change.

## 1.1.469 - 2027-01-02

**The collectors run in two groups, and the evidence keeps its order**

A lookup cost the sum of its collectors: the per-collector medians summed to 2.16 s against a median wall time of
2.11 s, so nothing overlapped, though dns, rdap, certificate transparency and the blocklists need nothing from each
other. They now start together, and asn, geolocation and the TLS/HTTP check start once dns has answered.

The buffers still merge in the order the evidence has always had - dns, rdap, ct, asn, geo, tls_http, blocklists - so
a case file looks the same as before, and that order is now asserted rather than assumed: a test starts collectors
slowest-first and fixes that the merge follows the merge order, not the completion order. Two more fix that collectors
started together actually overlap, and that an overrunning collector is still recorded and its late writes discarded.

| | median (sum of collector times / wall) |
| --- | ---: |
| one after another | 1.00 |
| two groups | **3.10** |

End-to-end wall time on ten hosts did not separate the arms - 0.66 s before, 0.82 s after - because one source
decides the run: certificate transparency refuses with 429 and answers the retry about 1.5 s later when it answers at
all, so its rate limiter moves the median more than the overlap does. `docs/collector-concurrency.md` records that,
and it is the next measurement rather than a footnote.

## 1.1.468 - 2027-01-01

**A refusal is not worth a 1.5 s pause when the source has been refusing all along**

A throttled source is asked again after a 1.5 s pause. Measured on 2027-01-02: Cert Spotter's CT API answered 1 of
10 asks, each of the nine refusals cost 1.56 s, the retry succeeded **0 of 9 times**, and CT was **74% of a median
run**. The source rate limits per hour; a second ask 1.5 s later cannot recover from that.

The retry is now judged against the breaker's per-source record - asks, answers, refusals in a row - and skipped
when a source has been asked at least eight times and has either refused three in a row or answered fewer than a
quarter. Either signal alone is enough: requiring the streak left Cert Spotter retrying on nine runs in ten, because
the rare success reset it. The record is now written on every run whether or not the breaker's skip is enabled; the
skip itself stays off, because skipping the ask cost four detections in fifty when it was measured.

The first ask is never skipped, so the source is still asked every run and still answers when it is not limited. The
refusal is still recorded by the collector in the same place as every other source state, with a test that plants a
429 and asserts the case says so - a source that refused must not read as a source that found nothing.

| | median wall, same ten hosts | ct time on a refusing host |
| --- | ---: | ---: |
| before | 2.11 s | 1.56 s |
| after | **0.67 s** | 0.02-0.11 s |

Verdicts unchanged on that sample: five live-feed hosts flagged, five popular hosts `no_signal`. `docs/retry-pause.md`
carries the method and what it cannot decide.

## 1.1.467 - 2027-01-01

**A revalidated copy is as current as its revalidation, and the field said otherwise**

The blocklist path revalidates a stale copy instead of refetching it (1.1.459), and a 304 confirms the copy is current
as of that moment. The field kept reporting the original download time, so a copy the server had just confirmed read
as hours old. Measured on 2027-01-02 with the Tor list: a copy fetched at 18:00:01Z and revalidated at 18:41:52Z
reported **18:00:01Z** as its time, 42 minutes of apparent staleness on an answer that was current.

The field now reports the revalidation time as its fetch time and carries `revalidated_at` in the value beside the
list's own `list_last_modified`, so both facts survive: the bytes are from the fetch, and the answer's age is the
revalidation. The new test seeds a cache past its TTL, answers 304, and fixes that the bytes are kept and the
revalidation is recorded.

## 1.1.466 - 2027-01-01

**Phishing Army changed twice inside three hours and was cached for six**

The same rule as 1.1.465, applied to the one list left that plausibly rotates fast. Phishing Army's `Last-Modified`
read 14:03:28Z, then 17:01:52Z - **2 h 58 m 24 s** apart, the only interval ever observed - and it then held for
1 h 18 m. A six-hour TTL against that is up to two rotations of staleness on a list that carries 146,674 entries.

Its TTL is now **40 minutes**, a quarter of the shortest interval observed. That is stated as a bound rather than a
cadence: one interval is not a schedule, the list may change faster than the one interval seen, and the doc says so.
Spamhaus DROP and Feodo remain unmeasured - their entries have not changed in 5 days and 6 months - and are the two
names the test checks against, so the state cannot drift silently.

## 1.1.465 - 2027-01-01

**The Tor exit list rotates hourly against a six-hour TTL**

1.1.459 gave OpenPhish its own TTL because a six-hour cache on an hourly feed made a listed host read as unlisted.
The other four lists kept the six-hour default, and nothing said whether that default was chosen or assumed.

Measured tonight, 75 samples over 31.5 minutes plus a read after the marks the headers pointed at: the Tor exit
list's `Last-Modified` moved **13:51:49Z -> 16:51:52Z -> 17:51:47Z** - a scheduled job on the :51 mark, hourly. Against
a six-hour TTL that is six rotations of staleness on the list that decides whether an address is a Tor exit node. It
now revalidates every 15 minutes, the same quarter-of-the-interval rule OpenPhish uses.

Phishing Army, Spamhaus DROP and Feodo are **not established** and keep the default with that stated: Phishing Army
changed twice 2 h 58 m apart and then not for an hour; Spamhaus's entries have not changed in 5 days; Feodo's in 6
months. `ListSpec` now carries `rotation_seconds` beside `ttl_seconds`, so a TTL sits next to the interval it was
chosen against, and a list without a measured interval says so instead of looking deliberate. Two tests hold it: a
measured list must revalidate within a quarter of its rotation, and the unmeasured three are named.

One false alarm is recorded in `docs/feed-rotation.md` rather than quietly dropped: Spamhaus's body hash changed while
its `Last-Modified` did not and a conditional GET answered 304. The only difference was the `; Expires:` comment line
moving hourly; the 1,768 netblock entries were identical. The 304 was right and the body hash was the wrong signal.

## 1.1.464 - 2027-01-01

**The reachability question, asked of every entry in every list**

1.1.463 fixed one spelling and left the class open: an entry the matcher cannot reach is a silent miss, because the
field says `listed: false` and that reads as an answer about the feed. This asks the question of the whole surface
instead of the one row that was caught.

Measured on the five live lists after 1.1.463: **148,042 entries, none dropped by the parser, none unreachable from
their own spelling**, and 4,252 entries re-presented six ways a person can hand the same site to the tool (as typed,
`www.` prefix, trailing dot, upper case, URL, URL with a port) - **0 misses out of 25,512**. The numbers and the
method are in `docs/feed-reachability.md`, including what it cannot decide: it measures today's copies, not what a
feed will look like tomorrow.

That gap is why the matrix also lands as a test over fixtures rather than as a one-off pass, with the www row as its
stated counterexample, so a change to the matcher that breaks a spelling fails on every commit.

## 1.1.463 - 2027-01-01

**The open row closes: a www entry in a feed was unreachable by construction**

1.1.459 left one row unexplained on purpose rather than closing it with a guess. `www.1086sss.com` was line 26 of
the live OpenPhish feed, reported `listed: false` after a refresh, and scored no signal.

The feed was right and the tool was wrong. A name is canonicalised to its apex before the lists are asked -
`www.1086sss.com` becomes `1086sss.com`, which is what RDAP, DNS and the certificate lookup need - and the matcher
then walked only upward from that apex, through shorter and shorter parents. The feed's entry, `www.1086sss.com`, was
one label *longer* than the name being matched, so no walk could ever reach it. Any list that carries only the `www.`
form was unreachable, which is a whole class of misses rather than one host.

The fix tries the `www.` form back, at the apex and at every parent, and reports the spelling the list actually used
in `matched` so the detail shows why it fired.

| | before | after |
| --- | --- | --- |
| `www.1086sss.com`, OpenPhish field | `listed: false`, 252 entries | `listed: true`, matched `www.1086sss.com` |
| `www.1086sss.com`, verdict | no signal, 0 | high, 70 (OpenPhish + Phishing Army) |

Phishing Army has listed the apex since that measurement, so part of the movement is the feed's, not this change's;
the OpenPhish field moving from `false` to `true` on the same 252-entry copy is the part this commit is responsible
for. Four new cases in `tests/test_blocklists.py` fix the behaviour in both directions: the www form matches the name
as typed, the apex, and a deeper subdomain, and it does not match an unrelated name.

## 1.1.462 - 2027-01-01

**A certificate burst is a signal only on a name that is new**

1.1.461 measured the case a reader cares about and reported the honest answer: of ten hosts in no feed, four carried a
signal - 6, low - and all four came from `ct_burst`. The four were iana.org, python.org, rust-lang.org and gnu.org. A
signal that fires on gnu.org is a threshold that is wrong, and raising its weight would only make it wrong more often.

The fact it was missing was age. iana.org and python.org were registered in 1994 and 1993, and a large site reissuing
certificates in a burst is ordinary; the same burst on a name a few weeks old is how phishing infrastructure comes up.
`ct_burst` now requires the domain to be under a year old, read from the RDAP record the run already holds. An unknown
age does not fire it: a failed RDAP lookup must not turn a renewal into a signal, which is the same rule the other age
signals follow.

Both arms below were run against the same live sources, minutes apart, one per sample:

| sample | before | after |
| --- | --- | --- |
| ten hosts in no feed, carrying any signal | **4 of 10** (all `ct_burst`, 6, low) | **0 of 10** |
| 25 hosts from the live OpenPhish feed, flagged | **21 of 25** | **21 of 25** |

No host on the fresh list lost its verdict, and `ct_burst` fires nowhere on that list in either arm - so the sample
that carries detection is untouched by the change. The ten unlisted hosts now report `no_signal`, which is the honest
reading of what the tool knows about a name nobody has listed.

Two smaller changes in the same commit: the signal's label now states its condition ("More than 20 certificates in 30
days on a domain under a year old"), and the test that every signal is reachable names the one dependency instead of
loosening the assertion - `ct_burst` cannot fire without an age signal beside it, so its case declares that companion,
and a case that fires anything beyond its own signal and its declared companions still fails.

## 1.1.461 - 2026-01-01

**The case a reader cares about: a host in no feed, and what the tool says about it**

Every earlier number in `docs/fresh-sample-check.md` measures hosts that are already listed somewhere. Ten hosts in
neither OpenPhish nor Phishing Army - ordinary well-known sites - were run the same way: six scored nothing, four
scored 6 (low), and all four of those came from one signal, `ct_burst`. The four are iana.org, python.org,
rust-lang.org and gnu.org, so the one signal that fires on unlisted hosts also fires on large legitimate sites that
reissue certificates in bursts.

The honest answer, and the one the page now makes: on a host nobody has listed, this is enrichment, not detection - who
hosts it, when the domain was registered, who issued the certificate, what the title says, and when each answer
arrived, in about two seconds and with no key. What would improve it is not more signals of the same kind: either a
keyed reputation source, or signals that read page content rather than metadata, and `ct_burst` on four legitimate
sites is the warning that the second is easy to get wrong.

## 1.1.460 - 2026-01-01

**The page says what the tool is not, in the hero**

The honest claim belongs next to the headline number, not in a note: a reader who takes the tool for a detector will be
wrong about it in a way that costs them.

The hero's lede now ends with a second paragraph: "What it is not: a way to find phishing nobody has listed. It tells
you fast whether an indicator is already known bad, why, and whether that answer is stable - and when it says nothing
matched, that is a statement about the twelve sources it asked, not a clean bill of health."

No new figure is stated, so no figure guard has to carry it; the page guards (claims, phrases, theme, page weight at
132.4 KB of its 136.7 KB) are green.

## 1.1.459 - 2026-01-01

**The blocklist TTL belongs to the list, and a stale copy is revalidated rather than trusted**

The five hosts that scored nothing on the live OpenPhish feed were not dead pages and were not missing from the feed:
the tool's cache was. A copy fetched at 07:45:42Z was still answering at 17:44Z, 4.59 hours later, and of the live
feed's 252 hosts only 159 were in it - 93 had been added since. The field said `listed: false` for a host that was on
the feed at the time of the run.

Every list shared one six-hour TTL, which is a TTL chosen for the slowest list: OpenPhish rotates hourly, so the fast
one is always wrong. `ListSpec` now carries `ttl_seconds`, OpenPhish is revalidated every 15 minutes and the slow lists
keep six hours, and a stale copy with a validator is revalidated with `If-Modified-Since` rather than refetched - so a
list whose cadence changes under us is neither stale for a fixed period nor downloaded on every lookup. OpenPhish sends
no `Last-Modified`, so its copy is refetched when the TTL expires: one small download per fifteen minutes.

Measured on the same 25 hosts from the live feed, with no flags: **4 of 25 flagged before, 21 of 25 after**, median
2.397 s before and 2.241 s after. `docs/fresh-sample-check.md` carries the evidence and the before/after table.
`www.1086sss.com` is still unexplained - on the feed, still not listed after a refresh - and is left open rather than
guessed at.

## 1.1.458 - 2026-01-01

**The fresh-sample note corrected: 4 of 25, not 10 of 10, and the comparison document stops implying a detection rate**

The note landed in 1.1.457 reported the first ten hosts at the head of the live OpenPhish feed: 10 of 10 flagged. Twenty-
five hosts from the same feed a few minutes later flag **4 of 25** - 16 low, 5 no signal, 2 suspicious, 2 high - with
the median time unchanged (2.397 s against 2.657 s on the bench). The first ten were `*.workers.dev`, `*.pages.dev` and
`*.vercel.app` names whose shape matches the tool's free-hosting signals; they were a lucky draw, and the note now says
so instead of carrying the better number.

`docs/composite-comparison.md` gains the same correction: its 50 of 50 is a measurement of the bench sample, not a
detection rate for fresh phishing. The claim it stands behind on fresh indicators is the time and the replay.

Two open questions are named rather than answered: why a host listed on a phishing feed today scores 4, and what a
reader should do with that - the page does not currently say, and that is the next thing to fix rather than another
document.

## 1.1.457 - 2026-01-01

**The comparison's claim re-measured on today's feed, not the bench sample**

`docs/composite-comparison.md` rests its claim on `bench/results/summary.json`, which was measured on a fixed sample
with fixed seeds. A fixed sample goes stale without anyone noticing. So the same two measurements were taken again on
fresh indicators from this checkout, and the result is in `docs/fresh-sample-check.md`.

The head of the live OpenPhish feed at 17:08 IST held 300 URLs in 253 unique hosts; the first ten hosts were run one at
a time. **10 of 10 flagged** - nine high, one suspicious - median **2.760 s**, max 6.842 s, against the bench's 2.657 s
median. Five popular names run the same way: **0 of 5 flagged**, median 2.436 s.

The note says plainly what that does not show: every malicious host came from OpenPhish, one of the tool's own sources,
so 10 of 10 measures that feed reading and scoring work on fresh entries, not that the tool would find a phishing site
no feed had listed. A fresh sample makes that mistake easier to make than a bench one does, which is why it is written
down rather than left to the reader.

## 1.1.456 - 2026-01-01

**ioctrace measured against a free VirusTotal + urlscan + whois composite, with the unmeasured half named**

`docs/composite-comparison.md` answers the question the lane is actually held to: what does this do that the obvious
free composite cannot, as a number.

Measured, from `bench/results/summary.json`: 50 of 50 malicious indicators flagged, 0 of 25 benign, median 2.657 s per
indicator, p95 10.798 s, no key or account, and 75 of 75 committed cases replaying to the identical verdict.

Measured, from three unauthenticated requests: urlscan's submission endpoint answers 401 without a key, its search
endpoint answers 200, and VirusTotal answers 401. So a keyless composite can search what other people submitted and
nothing else - a lookup into a crowd's history, not a scanner.

Measured, on ten indicators with the returned URL compared against the indicator rather than counted: malicious 6 of 6
exact, benign 2 of 4 exact with two returning an unrelated site, and **verdict fields present on 0 of 10** - without a
key the composite answers "has anyone looked at this?", which is not the question a reader asks.

Unmeasured and named as such: VirusTotal's detection, a fresh urlscan scan, and whether the composite would detect more
on the same sample. A free VirusTotal key read for `last_analysis_stats` on two endpoints would close the first.

## 1.1.455 - 2026-01-01

**Every path the page fetches is a path the page names**

`check_served_files.py` read fetch calls, helper calls, `path:` literals and the tags the browser resolves at load. It
did not read a path named in a `data-` attribute and fetched from a click handler, and ioctrace's console has two:
`data-case="cases/spamhaus-drop-ip.json"` and `data-case="cases/example-com.json"`. Both files answer 200 today;
neither was checked, so a 404 on either would have been a green run. The extraction reads `data-` attributes now, and
the count in its first line names that source, so a fourth source going invisible is visible.

The `EXTRA_PATHS` entry that stood in for the case the hero picture opens is gone: the console names that case itself,
as a third captured-case chip, so the picture's case is reachable by a reader and visible to the guard. The list is
empty, and its comment says what it is for - a path whose name is computed at runtime, because a path in that list is
a path the extraction cannot see.

## 1.1.454 - 2026-01-01

**The .nojekyll note loses its open case, gains the other deploy type, and labels the half it cannot measure**

PhishScope was recorded as the case that did not fit the underscore rule. It fits, and the evidence is its
configuration: `gh api repos/Samrudh2006/PhishScope/pages` reports `build_type: legacy, source: main /docs`, and the
repository carries a committed `docs/.nojekyll`, the file a legacy build reads from its published root.

The other deploy type is where the note stops being measured. soc-suite is the only workflow build in the fleet
(`build_type: workflow`) and it carries a `.nojekyll` at its root too - its `socsuite/__init__.py` and `.nojekyll` both
answer 200 - so it cannot say what a workflow build does without the marker, because it has never been without one. The
claim that a workflow build serves an underscored path either way is an INFERENCE, and the note now says so: a legacy
build needs the marker at its published root, measured on two repositories; whether a workflow build needs it is
unmeasured.

A note that names an open case which is closed is worse than one that names none, and a mechanism claim sitting between
two measured facts without a label costs the note the thing that makes it worth reading.

## 1.1.453 - 2026-01-01

**The cannot-decide convention is written where the next guard meets it, and .nojekyll is measured**

Two guards caught two faults in 1.1.452 before it landed, both the same shape: a guard that cannot decide must say
so, and it must say so where the thing checking it reads. `check_no_silent_skips.py` reads `result.stdout` and nothing
else, so a cannot-decide sentence on stderr is a sentence nothing reads - worse than none, because the author believes
it is there. Its docstring now carries the convention: stdout, open with "cannot decide", name the absent thing in that
guard's vocabulary ("headless Chrome", "websocket-client"), with 2027-01-01's case as the reason it is written down.

The `.nojekyll` question is answered by measurement rather than by argument. On this repo - a legacy branch build -
`.nojekyll`, `ioctrace/__init__.py`, `ioctrace/__main__.py` and `ioctrace/sources/__init__.py` all answered 404 before
the file existed and all answer 200 with it, on the same host, with a cache-buster and a known-good control, two
minutes apart. The underscore rule holds for files on a legacy deploy. Nothing a reader does was broken before it:
the page fetches none of those paths; they are the Python package, not assets.

## 1.1.452 - 2026-01-01

**The grid row is measured from computed styles, and the property is not a track count**

The design standard's grid row was being scored as "twelve resolved tracks at 1440 collapsing to one at 390". That is
an implementation, and ioctrace failed it while passing the property it exists to protect: 25 grid containers, more
than one track in every one of them at 1440 (five at most), all 25 resolving to a single track at 390 with the spans
in force, and the content sections occupying 1116 px of a 1440 viewport - 77.5%, with the container at 82% and the
header at 99%. No centred document column, no phantom tracks.

`scripts/check_standard.py` measures that from the served page through the browser and asks three questions: is there
a grid at all (exit 3 when not, rather than passing on an empty page); does every container with more than one track
at 1440 resolve to one at 390; and is there a container whose children all span its whole track count - a one-column
layout wearing a grid. The second question catches the phantom-track trap, the third the decorative-grid case that
no track count can see. It names the build it measured on its first line.

It needs a browser and the network, so it is named in suite_skips.json with that reason and runs after each push
rather than in the gate.

## 1.1.451 - 2026-01-01

**The sample fences are written by the capture, and the served paths are fetched, not assumed**

Two records that were true only by agreement.

The README's sample fences named their build by hand, so a version bump left them describing a build the tree is
not - the red run at 8dcc99e. `scripts/capture_samples.py` now runs the tool, writes both transcripts and both
fence labels from `ioctrace.__version__`, and its `--check` form (in the chain) reads the three without the network:
a bump that leaves the fence stale fails locally instead of on a CI leg. `test_no_transcript_is_a_failed_capture`
adds what the prefix test could not see: a transcript carrying a traceback, or not opening with a run's first line,
is a failed capture and not a sample.

`scripts/check_served_files.py` is the fleet guard, adopted with ioctrace's own base and pages. It reads the paths
the page fetches at runtime and GETs each from the deployed site: 17 static paths, all 200, checked against build
e6566a8. A check that reads the repository cannot see a hosting rule, and ioctrace has none of the underscored
paths GitHub Pages refuses - `.nojekyll` is added anyway, because the next generated index could.

## 1.1.450 - 2026-01-01

**A case link replays what it loads, and the version catches up with its own tags**

Two things, both about a record that named something the tree did not carry.

The console's `?case=<path>` path, added so the hero pictures could be made from the repository rather than by
hand, rendered the verdict and stopped. The sentence that carries the page's argument - the replay - was missing,
so the picture showed a verdict with no replay under it. The comparison now lives in `replayPayload(payload,
result)`, called by both the file input and the case link. `tests/test_case_link_replay.py` drives the real page
over http, opens the committed 8.8.8.8 case by link, and requires the replay sentence and the stored score in it.

The version had not moved since 1.1.436, while thirteen landings were tagged 1.1.437 to 1.1.449: the tag named a
release the product did not claim to be, and every case file exported from the live page recorded 1.1.436 as its
producer. The version is now 1.1.450 in all four places `scripts/check_version.py` reads, and that script also
refuses a tree whose version is older than the newest `land-*` tag - the check that would have caught this on the
first landing after 1.1.436 instead of the fourteenth.

## 1.1.436 - 2026-01-01

**The figure mapper cannot die on a file it does not understand**

The exhaustive job at 2d1a002 went red with `IndexError: pop from empty list` in scripts/figure_lines.py: the
mapper that brackets each figure's computing line assumed its owner file was JSON-shaped, and 1.1.434 gave a
figure an owner that is Python - `ioctrace/cli.py`, where `BATCH_LIMIT` lives. The first f-string brace took the
stack under.

A closing brace with nothing open now steps over instead of popping. What the mapper cannot place gets no line;
the guard reports what it examined and what it could not, which is a verdict, rather than dying, which is nothing.

The bigger fault this exposed is not in the mapper: check_figures_stale is not in the unittest suite, so
regenerate.py, the suite and the shallow-clone suite were all green on a tree where that guard was broken. A check
that runs in only one place is a check that is not running where you think it is, and this is the second time
tonight the exhaustive job found what the suite could not. The census fix is next.
## 1.1.435 - 2026-01-01

**The page prints the command that replays one row, and a test runs it**

"Each row can be replayed alone" is a claim about a command nobody had been shown. The batch mechanism now prints
it - `ioctrace --replay row-003-8.8.8.8.json` - and `tests/test_cli_batch.py` takes that string out of index.html,
finds the row file it names among the committed samples, runs it, and requires the verdict the page promises: the
row replays on its own and reports whether its saved fields still score the same.

That command's own output is the replay-versus-freshness distinction, in the tool rather than on the page: "a
match says these saved fields still score the same, not that a fresh run would collect the same fields".
## 1.1.434 - 2026-01-01

**The row cap is a stated bound, with the file that hit it**

The batch's cap was enforced, tested and never stated: a reader of the page could not tell that a file of 51 rows
is refused, or that the refusal costs nothing. It is the tenth limit now, with both numbers: capped at 50, and a
file of 51 is refused before the first network call, exits 1, names both numbers, says the cap can be raised with
--limit, and writes no case file.

The numbers are not typed. The cap figure is read from `BATCH_LIMIT` in `ioctrace/cli.py` - the constant that
enforces it - and the refused file is committed at `bench/batches/2027-01-01-cap/` with its own stderr. The writer
publishes the pair only when the file really is one row over the cap, because a pair that does not demonstrate the
boundary is not evidence of one. `bounds.json` carries the entry (`cli-batch-rows`, 49 entries now), and
`check_page_replay_claim.py` reads "capped at 50 rows: a file of 51 is refused" off the page and requires both
figures - nine claims.
## 1.1.433 - 2026-01-01

**The count is the last line, because the last line is the one that survives**

1.1.430 printed the retry count before every verdict branch, which was right for a red run and useless for a
green one: the runner shows the LAST line of stdout, and on a pass that was the "guards fail when broken: 58 of
76 ..." summary. The 1.1.430 exhaustive job finished green and its log carried no count at all - the number was
there, one line too early, in a log nobody reads when the job passes.

It prints twice now: once before the verdict branches, so a red run carries it, and once after the pass summary,
so the line a runner keeps is "guards fail: 0 guard(s) needed a second attempt". A test requires the second
placement, because the first version of this line looked correct in a terminal and never reached a summary.
## 1.1.432 - 2026-01-01

**The refused row is on the page, with the sample behind it**

The batch's per-row honesty was stated and never shown: a row that is not an indicator at all is kept, with its
reason, its own case file, and an exit code that says the file had a row it could not decide. The committed
refusal sample - three lines, the middle one "not-an-indicator" - is that run: 2 of 3 rows decided, the third
kept as skipped with "not an IP address, domain, http(s) URL or 32/40/64 character file hash", its own
row-002-not-an-indicator.json, and exit 1 for the file.

Three figures come from the sample's own rows, and check_page_replay_claim.py reads the sentence back against
them; tests/test_cli_batch.py requires the figures to be the rows, and requires the refused row to carry a reason,
so a sample of refusals with no reasons cannot pass as evidence.

One fault fixed on the way, and it is the kind a second sample exposes: render_figures took the NEWEST batch
directory as "the batch sample". Adding the refusal sample made it the newest, so the page's "3 of 3 rows replayed"
silently became "2 of 2" - a figure that moved because a directory was added, not because anything was measured.
The sample is named by constant now.
## 1.1.431 - 2026-01-01

**More than two retries in one sweep is a red**

The retry added in 1.1.429 and counted in 1.1.430 had no limit, so a box where half the guards could not decide
on their first pass would report "0 guard(s) needed a second attempt" ... and pass, as long as each second attempt
succeeded. A retry that is allowed to happen to anything is a way for a bad machine - or a guard that has started
to flake - to hide behind the harness's own tolerance.

The limit is two per sweep, on that run's evidence and nothing stored. Two is a busy box; a third is a pattern,
and the sweep reports it as a problem naming the guards, which makes the run red. No history artefact: the count
belongs to a machine and a run, and a recorded past would be a number nothing re-measures - the fault this
repository spent a night removing - and a quiet box legitimately produces zero while a loaded one produces
several, so a climb across commits could be the machine rather than the guard.
## 1.1.430 - 2026-01-01

**The retry is counted, and the count is printed**

1.1.429 gave a guard that cannot decide one more try. A retry that is not counted makes the harness's own summary
mean something other than what it says: "58 of 76 guard(s) have a case, each passes the unmodified copy" would
include guards that only passed on their second try, and a reader could not tell which. So every second attempt is
counted, and the line prints on every path - pass, undecided, or problems:

    guards fail: 0 guard(s) needed a second attempt

One or two is a busy box. A number that climbs is a guard becoming flaky, and it should be visible in the sweep
before it is a red on a release day. The count is printed before any verdict branch, so a run that ends 3 or 1
still carries it.
## 1.1.429 - 2026-01-01

**A guard that cannot decide gets one more try, and only that**

The red at a113b4c was transient: the same exhaustive job at c6803e4 finished green with all 58 cases passing,
so one guard exited 3 inside its copy on one run and decided on another. A caller retries on 3 and only on 3,
which is the fleet rule, and the harness is a caller: it now runs a guard's clean pass once more when that pass
says "cannot decide", and only reports the guard as undecided if the second attempt says the same.

Two attempts is deliberate. A guard that cannot decide twice is not a busy box, and reporting it as undecided -
named, on stdout, with the guard's own last line - is what 1.1.428 put in place.
## 1.1.428 - 2026-01-01

**A guard that could not decide is not a guard that failed, and the line names it**

The exhaustive CI job went red at a113b4c with every guard printing ok, and the one line a reader saw was
"cannot decide scripts/check_guards_fail.py  no case reasons: 6 of 6 named reason(s) verified by their own
check". Two faults in one message, and neither was a guard failure.

The first: check_guards_fail treated any non-zero exit from a guard's clean run as the guard failing on an
unmodified tree. 3 is the fleet's "cannot decide" - a browser that would not start under a loaded CI box, a
source that did not answer - and a case built on it would be judging nothing. It is counted apart now, named as
"could not decide in this copy of the tree (exit 3)", and it is still not a pass: the harness exits 3.

The second: both sentences went to stderr, and a runner that prints the last line of stdout showed neither. They
go to stdout as well, so the line a job summary shows names the guard and the reason class.

A guard that genuinely fails on a clean tree keeps the meaning it got in 1.1.421 - one fault, its own run is
where it is read - and the two are now different sentences rather than one.

tests/test_guards_fail.py plants a guard that returns 3 in a clone and requires the harness to name it on
stdout, exit 3, and not call it a failure. The test runs the harness from the working tree and points it at the
clone, because a test that runs the harness from the clone judges the last commit instead of this code.
## 1.1.427 - 2026-01-01

**The batch is not a speed win, and the page says so with the measurement that proves it**

Main approved a sentence saying one process saves 14% over three, and it was measured once in 1.1.419. Measured
again tonight on the same three rows, four rounds, minutes apart: the batch was 41% ahead, then 112% behind, then
180% behind, then 27.6% ahead. The sign flips, because what decides that number is how fast the sources answer,
not how many processes asked them. A single round of it is a coin toss, and the 14% was one toss.

So the page states the spread and what it means: the batch is not a speed win, and the reason to use it is the
per-row case files and one refusal policy for the file. `scripts/measure_batch_cost.py` runs both arms, several
rounds, and writes every round with its time to `results/batch-cost.json`; the figures are that file's extremes,
and `check_page_replay_claim.py` reads the sentence back against them. The guard compares numbers as numbers now
rather than integers, since a percentage is a figure like any other.

This is the second number tonight that a second measurement took away. The first was 0.36 s/row, which I refused
to publish; this one had already been approved for the page, and the honest answer is that it should never have
been a speed claim.
## 1.1.426 - 2026-01-01

**Replay and freshness are different claims, and the page says so in one place**

The page carries "75 of 75 saved cases replay to the identical verdict" and, further down, a durability line that
re-asked every source and found 230 of 2581 comparisons gone. A reader can take the first as the second, and the
page did not stop them: the only sentence between the two said a replay proves the code is stable, not that the
verdict is right - true, and about correctness rather than freshness.

The beat between the replay mechanism and the discovery mechanisms now says both halves: a replay recomputes from
the evidence the case file already holds, with the network cut, so it cannot see a source change its mind, and
that is what the durability line measures by asking the sources again. No new number, because both numbers are
already on the page and already guarded; the fault was where they sat relative to each other.
## 1.1.425 - 2026-01-01

**A row costs requests, and the page says how many**

The batch landed with a time cost and no request cost, which is the number that decides whether a file is polite
to a free source: a run that finishes in a second can still have spent a thousand requests. The limits section
now says it. An address in the committed batch sample asked 7 of the 12 sources the tool knows, and 4 of the 7
were lookups that cost one request each while 3 were blocklists downloaded once for the whole file, so a file
costs about its rows times four requests, plus the lists.

Both halves are figures, not prose. `scripts/render_figures.py` counts a row's sources from the row's own
evidence fields and calls a source a blocklist when its name ends "(public download)" - the same marker the
case file uses - publishing the split only when every row in the sample agrees. `check_page_replay_claim.py`
reads "4 of the 7 were lookups" off the page and requires that figure and the sources-asked figure, and the
batch sample test requires the figure to be the fields of every row.

One fault found on the way, worth writing down: the first version of the helper was inserted inside `figures()`,
so every line after it became part of the helper and `figures()` returned None. The writer failed loudly
(`len(None)`) rather than writing a file with no figures, which is the behaviour to keep - a generator that
silently emits an empty artefact is how a page ends up with no numbers and a green build.
## 1.1.424 - 2026-01-01

**The number I pulled out yesterday goes back, with a figure under it**

1.1.423 added the sources limit and left out the sentence's sharpest number on purpose: "an address in the
committed batch sample was asked 7 of the 12" was true, was in the sample, and nothing on the page read it back.
An unguarded number on the page in the same commit that guards the other two is the fault this repository spent
a night removing, so it came out.

It is back now because a figure owns it. `scripts/render_figures.py` reads `sources_asked` from the basis of
every row in `bench/batches/2027-01-01/` and publishes it only when the rows agree - a sample whose rows were
asked different numbers gives no figure rather than one row answering for the rest. `check_page_replay_claim.py`
reads "was asked 7 of the 12" off the page and requires that figure and the Sources figure, and
`tests/test_cli_batch.py` requires the figure to be the sample's own basis.

Seven of twelve is the number that makes a verdict legible: five sources were not asked, and the case file names
each one rather than leaving "not read" to read as "read and clean".
## 1.1.423 - 2026-01-01

**The limits say how many sources there are, and the guard reads it back**

The limits section named what the tool cannot do and never said how much it asks: twelve sources behind seven
collectors, and fewer for any one indicator because certificate transparency covers names and the two blocklists
cover names and URLs. That is the number that makes "no signal" mean something - a verdict from seven asked
sources is not a verdict from one - so it is a limit, ninth in the list, with its own sentence.

Both numbers are figures the guard reads back: `scripts/check_page_replay_claim.py` now takes "12 sources behind
7 collectors" from the page and requires the published Sources and Collectors figures. Its matcher strips tags
before matching, because a styled number sits between two spans and the sentence a person reads is not the
markup - the fourth claim in that guard was the one that found this.
## 1.1.422 - 2026-01-01

**The batch has a number on the page, and a guard that reads it**

Batch mode landed in 1.1.418 and 1.1.419 and the page did not mention it, so the one thing a batch does that
a single run cannot - replay every row on its own - was a fact in a changelog rather than a claim with a number
behind it. It is a mechanism on the page now: three indicators in one process, three case files, three rows
replayed to the identical verdict.

The number is not typed. `bench/batches/2027-01-01/` is a committed batch sample, `scripts/render_figures.py`
replays it with `ioctrace.cli.replay_counts` - the same function the CLI prints its replay line from - and
`scripts/check_page_replay_claim.py` reads the page's sentence back and compares it with that figure. The
sentence says what the replay is: rows recomputed from the evidence each row carries, with no network, which
proves the verdict follows from the evidence and not that the sources still agree today. Freshness is the
durability line's number, not this one.

`replay_counts` and `replay_rows` are public for that reason: the printer and the figure now count from one
place, so a page that disagreed with the CLI would be a red build rather than a second, quieter measurement.

## 1.1.421 - 2026-01-01

**One broken guard is one fault, not two**

When a guard fails on an unmodified copy of the tree, `check_guards_fail.py` reported that its mutation case
"would prove nothing" and went red beside the guard. True, and a second red for the same fault: on 1 January
check_bounds failed on a clean tree - a bound the batch work had added without a registry entry - and the
harness failed with it, so one broken guard took two jobs' worth of attention and disabled its own proof for a
run.

The harness names the case as not run now, prints the guard's own words once, and exits 3 - cannot decide about
that guard - rather than claiming a fault of its own. The guard's own run is where the failure is read, and a
caller that retries on 3 retries the gate, which is the right response to "this harness could not judge that
guard in this tree".

Proved by planting a failing guard in a clone: the case is named as not run, the harness exits 3, and the
message no longer contains "would prove nothing". `tests/test_guards_fail.py` holds it.

## 1.1.420 - 2026-01-01

**The batch's bounds are written down, all eleven of them**

`scripts/check_bounds.py` failed the exhaustive job at 1.1.418: the batch work added bound-shaped lines with no
entry saying what happens when each is hit, and a bound nobody wrote down is how input goes missing. Eleven
lines, in three entries rather than one - the cap, the row table's cuts, and the file name's cut - because they
are three different promises:

- **The cap** (`BATCH_LIMIT = 50`, `--limit`, and the check that refuses a longer file): the file is refused
  with its own count and the cap before the first network call, and no source is asked.
- **The row table's cuts** (40 characters of the indicator, 80 of the reason, 38 in the replay line): the table
  line is cut and the row is not - the file written for that row and the `--json` output carry both in full, and
  the line number that identifies the row is never cut.
- **The file name's cut** (60 characters): the name is cut after a filesystem-safe substitution and keeps the row
  number in front, so two rows with similar indicators still get different files.

`BOUNDS.md` and the README's count sentence were regenerated from the registry: 48 bounds, 38 named when hit, 3
display only, 7 that cut nothing.

## 1.1.419 - 2026-01-01

**A batch replays row by row, and the rows that were never decided are counted apart**

The command line refused every batch file and sent the reader to the page's control. It replays one now, and
the shape of that replay is the point: every decided row is recomputed from the evidence inside that row, the
report is a line per row, and the total is "N of N row(s) replayed to the identical verdict" - not a
batch-level pass. Rows that were never decided (a refused indicator, a collector fault) are named and kept out
of the denominator, because a denominator that includes them lets a batch of refusals read as a clean run.

Exit codes follow the single case: 0 every decided row reproduced, 4 every row reproduced with its signals in a
different order, 3 at least one row did not reproduce, 1 the file holds no decided row to replay.

Measured on a captured three-line batch: 2 of 2 decided rows replayed to the identical verdict, 1 row counted
apart, in 2.8 s. Proved by tampering: a row whose stored score is edited to 99 reports MISMATCH and exits 3.

## 1.1.418 - 2026-01-01

**A file of indicators, one row at a time, each row its own case**

A SOC analyst does not triage one indicator at a time, so a tool that only takes one is a demo of a tool.
`ioctrace --file list.txt` enriches a list - one indicator per line, `#` comments and blank lines skipped -
and `--save-dir DIR` writes one file per row.

Three guarantees, each held by a test rather than promised:

- **Per-row provenance is the single case's.** A decided row is written as a `ioctrace.case/1` file, the same
  schema and the same evidence a single run writes, so `--replay` on that one file recomputes the row alone.
  The batch object is `ioctrace.batch/1` - the schema the console already writes, with `surface: "cli"` - so a
  list triaged in the browser and a list triaged here are the same artefact.
- **A partial batch is honest per row.** A row that could not be decided is written too, under
  `ioctrace.row/1`, with its status and the reason; nothing is dropped. Exit 0 when every row was decided, 1
  when a row was refused or errored, 3 when no row could be decided at all. 2 stays argparse only.
- **The cap refuses before the first network call.** 50 rows by default, `--limit` to raise it. A file over
  the cap is refused with its count and the cap, and no source is asked: a run that enriched 499 rows and then
  refused the 500th has already made 499 rows of requests against free sources.

Measured on three rows: 3.54 s as three separate command-line runs against 3.04 s in one process, so batch is
a 14% saving from process start and one blocklist load - not a speed feature, and the page will not say it is.
One row asks at most 12 free sources, fewer when a source already answers it.

## 1.1.417 - 2026-01-01

**Both numbers on the first screen, both held to the measurement**

The hero already said every field carries its source, URL and UTC fetch time, and 1.1.415 put the replay
number in it. The provenance claim carried no number at all, which left the page's two strongest claims
unequal: one measurable on the first screen, one only deeper down. It reads "1511 of 1511 fields in the
committed capture" now.

`scripts/check_page_replay_claim.py` reads both claims back out of the page - whitespace collapsed, because a
rendered region carries the generator's newlines - and compares each with `results/figures.json`, which the
measurement writes. It is a table of claims rather than one pattern, so the next number added to the first
screen is a row, not a new guard.

Measured three ways: the committed page passes with both claims matching; a page with 1500 substituted for 1511
refuses with "the page says 1500 of 1511 ... and the committed measurement is 1511 of 1511"; an emptied page
refuses naming both missing claims. `check_page_fields` now reads 6 claims across the two pages and still
passes, and `check_page.py` still matches the committed bench.

## 1.1.416 - 2026-01-01

**A mutation case asks the guard what it reads**

The generator case for `check_page.py` took the FIRST "N of M" on index.html and incremented it. When
1.1.415 put "75 of 75 saved cases replay" in the hero, that stopped being a figure `check_page.py` reads - it
polices the claims the committed run makes - so the mutation changed bytes and proved nothing, and the guard's
correct acceptance of the broken page was reported as the guard's fault. The generator cases 17-24 job went
red at 6660d20 for it.

The case asks the guard now. It imports `check_page`, takes the first claim `check_page.figures()` names, and
removes that claim from the page; then it re-parses with the guard's own `FIGURE` reader and requires the set
of claims to have changed and the true claim to be gone. A case that asserts only "the text changed" passes on
any markup move, which is what happened here - the third instance tonight of a case drifting from the thing
its guard reads.

Measured: `--from 19 --count 1` rejects with "page check: malicious flagged: the page shows 51 of 50, the bench
produces 50 of 50", and `check_generator_fixtures.py` applies all 44 cases.

## 1.1.415 - 2026-01-01

**The page's main claim now carries its number, and a guard keeps it true**

The hero sold the differentiator - a verdict you can replay - as a sentence, and the number behind it (75 of
75 saved cases replaying to the identical score, band and signal order) was further down the page. It is in
the sentence now, because that is the claim that separates this from a free reputation service: they tell you
an answer, this tells you an answer you can recompute.

A typed number is the fault this repository spent the night removing, so `scripts/check_page_replay_claim.py`
reads the sentence back out of the page - whitespace collapsed, because a rendered region carries the
generator's newlines - and compares it with `results/figures.json`, which the measurement writes. Measured
three ways: the real page passes; an emptied page refuses with "carries no ... sentence" (exit 1); a page with
70 substituted for 75 refuses with "a stale number is usually a real number from an older run" (exit 1).

It is listed in `check_absent_subject.py` as a document guard, so the sweep holds it to that refusal, and the
guard floor went up by one.

Putting the sentence in the hero also caught a positional fixture, which is the reason to write the sentence
above the guarded claim rather than below it. `tests/test_self_test_safety.py` mangles the FIRST "N of M" on
the page and requires `check_page_fields` to refuse; with "75 of 75 saved cases" above the fields claim, the
mangled copy hit a sentence that guard does not police, the guard passed, and the test went red over a page
that was correct. The test finds its claim by the shape the guard polices - "N of M ... fields" - and fails
loudly if there is none, instead of taking whatever comes first.

## 1.1.414 - 2026-01-01

**The cannot-decide rule follows the value across functions**

The rule added in 1.1.402 reads each guard's `main()` and pairs a did-not-decide print with the return beside
it. On 1 January that missed the worst instance in the tree, and reading it by hand is how it was found:
`check_theme.py` asked its helper `cases()` for the browser results with `problems, contrast, surfaces =
cases(...)` and then did `if problems is None: return 0`. The refusal was printed inside the helper, the
status was decided in the caller, and neither half looked wrong alone - a launch that did not come up made
the guard green without operating the theme control at all.

The rule reads every function now, not only `main()`, for the shape "a name bound from a call in the same
function, tested with `is None`, whose branch ends in `return 0`". A tuple target counts, because that is the
shape the instance had. `not x` is deliberately not this shape: `check_staged`'s `if not intended: return 0`
is a documented decision that a clean tree is not a fault. Nor is a literal `False` or `0.0`, which is what a
first draft counted as 0.

Measured: 49 branch(es) on a call's None across the tree, none of them turning it into a pass; 32 prints in a
main() paired with return 3; 17 guards run with no browser and no node on PATH. Proved against the real
instance: the rule run over `check_theme.py` as it stood at 93326c3 reports
"check_theme.py:336 in decide() turns 'case_problems' from a call into return 0", and reports nothing on the
tree after 1.1.411.

## 1.1.413 - 2026-01-01

**All sixteen: the replay claim guard is the last one on the shared retry**

`check_replay_claim.py` has ten `replay(...)` call sites and one `copy_probe(...)`, and every one of them took
its first launch as final. They go through two thin wrappers now - `_replay` and `_copy_probe` - each of which
is `chrome_launch.retry` around the one-launch function, so a silent launch at any of the eleven is retried once
on another port and the guard refuses with 3 only when both are silent.

That closes the list. The survey by `--remote-debugging-port` now finds 17 guards that launch a browser and all
16 that are guards in the sweep on the shared module (the seventeenth is the retry module's own test harness).
`tests/test_chrome_launch_retry.py` names all sixteen, so a guard that drifts back to its own copy is a red
build rather than a habit.

Measured against the real page after the change: 20 replay(s) at 2 width(s), 8 exported row(s) compared with
the file, 1 copy button clicked and the clipboard read, 2 download button(s) pressed, every case reporting the
verdict, the missing band, the schema and the partial batch it should - 67 s.

## 1.1.412 - 2026-01-01

**The evidence phone guard goes through the shared retry at all three call sites**

Fifteenth of sixteen. `check_evidence_phone.py` replays three tables - 60 evidence rows, 6 batch rows and 8
signal rows - at two widths, and every one of its three `replay(...)` calls took the first launch as final.
Each is wrapped in `chrome_launch.retry` now, with the announce line naming the table it was replaying, and a
silent launch at any of the three still refuses with 3 rather than reporting a table fault.

Measured against the real page after the change: 60 evidence row(s) replayed from benign-6pm.com.json, 6 batch
row(s) and 8 signal row(s); at 390 every row shows its source URL and UTC fetch time, every batch row shows
its score, band and copy button, all inside the viewport with named cells; at 1440 all three tables keep their
columns, 30 source URL cells show the whole URL wrapping rather than ending in an ellipsis, 90 label cells
wrap to at most 2 lines, 33 value-shaped cells stay on one line, 380 cells read and none carries an invisible
break character, 2 stacked controls share one width - 15 s.

## 1.1.411 - 2026-01-01

**A theme guard that measured nothing reported a pass**

`check_theme.py` decided its exit status in `decide()` while "the browser never answered" was printed inside
`cases()`, and `decide()` returned **0** when `cases()` gave it nothing. A launch that did not come up - the
exact environment fault that turned other guards red tonight - made this guard green without operating the
theme control at all. Nothing measured is cannot-decide, and it leaves with 3 now.

It was found by reading the return while migrating the guard to the shared retry, not by watching a run: on a
machine with a browser the path needs the launch itself to fail. `tests/test_theme_cannot_decide.py` pins it -
`cases()` forced to None must give 3, naming that nothing was operated.

Fourteenth of sixteen: `cases()` is a wrapper around `chrome_launch.retry`, the one-launch body moved into
`_cases_once(..., port)`, and both launches silent still refuses with 3.

Measured against the real page after the change: 5 behaviour case(s) pass, contrast light 408 text node(s)
lowest 8.10:1 and dark 408 lowest 6.01:1, none under 4.5:1, and the dark theme paints 18 surface(s), none
above luminance 0.55 - 6 s.

## 1.1.410 - 2026-01-01

**The cta hover guard gives up its own copy of the retry, and a count was wrong**

`check_cta_hover.py` carried the first copy of the retry: written on 31 Dec after the cross-platform job for
2e8c8ca went red on a launch that did not come up, and the reason `chrome_launch.py` exists. It calls the
module now, so the copy is gone and the announce line still names the width and the second port.

A count worth correcting while checking the list: `check_browser_capture.py` was named among the guards still
to migrate, and it never launches a browser - it reads the batch captures in `bench/results/` and compares
them with the README. A survey of the tree, by `--remote-debugging-port` rather than by the list, finds 17
guards that launch a browser and 13 of them on the shared retry; the three left are `check_evidence_phone.py`,
`check_replay_claim.py` and `check_theme.py`.

Measured against the real page after the change: 8 combination(s) examined (2 control(s) at 2 width(s) in 2
theme(s)) - each answers a real pointer with a computed change, a non-zero transition, and a return to rest
when it leaves, a press that differs from its own hover with :active set, a focus-visible ring of at least
2px reached by real Tab presses, and no lift under prefers-reduced-motion:reduce - 28 s.

## 1.1.409 - 2026-01-01

**The lazy capture guard goes through the shared retry**

Twelfth of sixteen. `check_lazy_captures.py` measured four images at two widths and took its first launch as
final, so a browser that did not come up was reported as "cannot decide" about the captures rather than about
the environment. `check_width` returned a four-part tuple with a sentinel inside it; it returns None on a
silent launch now, and `decide()` calls `chrome_launch.retry`, unpacks the tuple only when there is one, and
still refuses with 3 when both launches are silent.

Measured against the real page after the change: 4 image(s) at 2 width(s), 2 of them start below the first
viewport, none was requested before a scroll, each reserves its height before it loads and loaded when
scrolled into view, 116893 bytes kept off the first load - 11 s.

## 1.1.408 - 2026-01-01

**The section badge guard goes through the shared retry**

Eleventh of sixteen. `check_section_badges.py` measured 14 sections at 2 widths and took its first launch as
final, so a browser that did not come up was reported as "cannot decide" about the badges rather than about
the environment. Its `measure(...)` already returned None on a silent launch, so the change is at the call
site: `chrome_launch.retry` tries once more on another port, and the guard still refuses with 3 when both are
silent.

Measured against the real page after the change: 14 section(s) at 2 width(s), every number badge clears the
section's own words (closest 9px, fields at 1440px) and every page fits its viewport - 4 s.

## 1.1.407 - 2026-01-01

**The chart text guard goes through the shared retry**

Tenth of sixteen. `check_chart_text.py` measured 32 figures at 8 widths and took its first launch as final,
so a browser that did not come up was reported as "cannot decide" about the charts rather than about the
environment. Its `measure(...)` already returned None when no browser answered, so the change is at the call
site: `chrome_launch.retry` tries once more on another port, and the guard still refuses with 3 when both
launches are silent.

Measured against the real page after the change: 32 figure(s) at 8 width(s), every shown drawing keeps its
smallest label at or above 13px (tightest 13.0px at 1440px), every hidden drawing shows its list - 16 s.

## 1.1.406 - 2026-01-01

**The column balance guard goes through the shared retry**

Ninth of sixteen. `check_column_balance.py` launched its own browser inside `decide()`, so a launch that did
not come up was reported as "cannot decide" about the page's columns rather than about the environment. The
launch moved into `run_page(...)`, which returns None when no browser answered, and `decide()` calls
`chrome_launch.retry`: one silent launch gets a second attempt on another port, and the guard refuses with 3
only when both are silent.

Measured against the real page after the change: 3 grid(s) at 1440px, worst column imbalance 58px against a
120px limit, no painted trailing emptiness over 40px - 3 s.

## 1.1.405 - 2026-01-01

**The phone layout guard goes through the shared retry, and a mutation case stops pinning a number**

Two faults turned 151b74e red, and both were the same class as the rest of the night.

`check_guards_fail.py` has its own case list, separate from `check_generators_fail.py`, and its
undecided-message case hunted `return )2` in `check_bounds`. 1.1.399 moved that return to 3, the pattern
stopped matching, and the harness - correctly - reported that the case proved nothing rather than counting
it. It matches the status as a shape now, requires it to be non-zero, and refuses if it is already 0. Both
case files were grepped for every remaining literal exit status in the same pass; this was the last one.

`check_phone_layout.py` turned the CI "guards" job red with "the browser never answered on port 9360" - the
guard was right and the environment was wrong. Its launch moved into `run_page(...)`, which returns None when
no browser answered, and `decide()` calls `chrome_launch.retry`, so a silent first launch is retried once on
another port and the guard refuses with 3 only when both are silent. Eighth of sixteen.

Measured against the real page after the change: 388 content item(s) and 2 image(s) at 390px, scrollWidth
390, every content item ends at least 8px inside, every capture at or above 0.6 scale - 6 s.

## 1.1.404 - 2026-01-01

**The permalink guard goes through the shared retry**

Seventh of sixteen. `check_permalink.py` pressed the button at two widths and took the first launch as
final; a browser that did not come up reported as "cannot decide" for the button rather than for the
environment. It calls `chrome_launch.retry` now, so a silent first launch is retried once on another port
and the guard still refuses with 3 when both are silent.

Measured against the real page after the change: 2 pressed button(s) at 2 width(s), each copied a link
whose fragment holds the list, the box showed the same link, and opening it gave back the text that was
typed - 13 s. `tests/test_chrome_launch_retry.py` names it in the migrated list, so a guard that drifts
back to its own copy is a red build.

## 1.1.403 - 2026-01-01

**A path on another drive is not a relative path**

The Windows job went red at 0f350bc on the two new source-rule tests, with
`ValueError: path is on mount 'C:', start on mount 'D:'`. `os.path.relpath` cannot express a path on
another drive, and a test that points the guard at a temporary directory does exactly that on Windows.
Linux has no such limit, so the whole suite passed locally and in the shallow clone.

`source_problems()` falls back to the absolute path when the relative one cannot be formed, and a test
patches `relpath` to raise so the fallback is pinned rather than hoped for.

## 1.1.402 - 2026-01-01

**The cannot-decide rule reads the source, and nine more guards were using 2**

1.1.399 fixed the seventeen guards whose refusal the runtime probe could measure, by hiding the browser.
The same fault lived in guards that look for something else, where no probe can hide it: a page, a
workflow folder, a case file, a git checkout. `scripts/check_cannot_decide.py` reads each guard's `main()`
now and pairs a did-not-decide print with the return that follows it in the same block, requiring 3. Only
`main()` is read, because a helper returning None is data and its caller owns the exit code.

Nine guards were refusing with 2 and three with 1: `check_bounds`, `check_hero_current`,
`check_history_window`, `check_no_credentials`, `check_page_complete`, `check_workflow_steps`,
`check_case_value_types`, `check_cited_sources` and `check_cli_page_parity`. All twelve leave with 3 now.
Measured: 32 print(s) in a main() paired with a status across the tree, 17 guards run with no browser and
no node on PATH, all at 3. Proved by mutation: `check_bounds` changed back to 2 in a copy of the tree and
the guard failed with "scripts/check_bounds.py:124 says it did not decide and leaves with 2".

## 1.1.401 - 2026-01-01

**A probe that needs a browser checks for one before it measures**

`check_no_silent_skips.py` runs each browser guard twice: once with websocket-client stubbed out and the
browser present, once with the browser absent and the package present. On a machine with no browser the
first half ran anyway, every guard named Chrome where the probe expected the package, and sixteen honest
guards were reported as problems - the guard exited 1 over a fault nobody had. Found while measuring
something else, with `PATH` holding python3 and git but no chrome.

The probe asks `browser_path()` first now. With no browser it runs the browser-absent half, which is the
half that still means something, and refuses with 3 naming the browser it could not find, so a machine
without one reports "could not decide" instead of sixteen faults. Measured both ways: with a browser 90
scripts read and 32 probes run, exit 0; with `PATH` holding only python3, exit 3 naming headless Chrome,
and `tests/test_no_silent_skips_shape.py` holds the second half.

## 1.1.400 - 2026-01-01

**Two CI faults, and both were the environment showing a claim that was never true**

Five jobs went red at 03cb081 while the same suite passed locally, and neither fault was a flake.

The generator case `_silent_skip` hunted its edit with `text.index("return 2", start)`. 1.1.399 moved
every cannot-decide path from 2 to 3, so the case raised "substring not found", the fixtures guard reported
"1 of 44 case(s) no longer fit the artefact they name", and the cases and exhaustive jobs died there. The
case now matches the status as a shape - the next `return <n>` after the marker, which must be non-zero -
and refuses to run if that status is already 0, so it can never quietly prove nothing.

`first_commit_date()` read `git log --format=%ad --date=short`, the author date in the author's own +0530,
while `build_stamp()` dates a build from the commit time in UTC. For a commit landed between 00:00 and
05:30 IST those are two different dates, so the epoch guard looked as if it had refused a date it should
have kept: red at 00:43 on 1 January in five jobs, green again at 05:30 with nothing changed. Both sides
read one timezone now, and a throwaway repository with a commit at 00:30 IST pins the boundary instead of
waiting for the clock.

## 1.1.399 - 2026-01-01

**A guard that cannot decide leaves with 3, not 2**

The exit-code contract is four numbers: 0 verified, 1 the thing is wrong, 2 a usage error and nothing but
argparse, 3 cannot decide - and callers retry on 3 only. With the browser hidden, sixteen guards that drive
headless Chrome and `check_js_tests.py` all printed "cannot decide - headless Chrome ... is not available
here, so nothing was measured" and returned 2. The sentence and the status disagreed: a runner that retries
on 3 never retried them, and a runner that reads 2 as a mistyped command line blamed itself for a missing
browser. `check_no_silent_skips.py` held them to *non-zero*, which 2 satisfies, so nothing in the gate ever
asked for the right number.

41 returns across 17 files now leave with 3 on the cannot-decide path, and the four docstrings that said
"exits 2" say what the code does. `scripts/check_cannot_decide.py` is the line: it runs all 17 with an empty
PATH and requires 3 and a message naming the tool it could not find - 17 of 17 measured, in 0.9 s. Proved
by mutation: one guard changed back to 2 in a copy of the tree and the guard failed with
"scripts/check_permalink.py left with 2, not 3".

## 1.1.398 - 2026-01-01

**The browser retry moves into one module, and six guards use it**

A launch that does not come up turned a green commit red twice in one evening - `check_console_batch.py`
at 77be9f8 and `check_cta_hover.py` at 2e8c8ca - and the first fix was written into one guard's copy.
`scripts/chrome_launch.py` is the one place now: `retry(run_page, port, announce=...)` calls the guard's
own page function, and if it got nothing it calls it once more on port + 100, because a half-started first
browser can hold the port the second needs. Two silent launches still return None and the guard still
refuses, because a browser that never answered is not a pass.

Six guards are migrated and each was run against the real page afterwards: `check_console_chips` (32 s, 12
chips and 2 held-request races), `check_console_partial` (6 s, 8 checks with every source dead),
`check_console_batch` (21 s, 14 checks), `check_controls_hittable` (12 s, 84 controls on 2 pages at 2
widths), `check_page_search` (19 s, 8 checks at 2 widths), `check_cli_page_parity` (16 s, 6 of 392 case
files replayed both ways). `tests/test_chrome_launch_retry.py` holds the helper's behaviour - answers once,
retries on another port, two silences return None, the retry says why - and checks that each migrated
guard imports the helper rather than carrying a copy.

The honest limit: ten guards still launch their own browser and still carry their own wait -
`check_chart_text`, `check_replay_claim`, `check_lazy_captures`, `check_evidence_phone`,
`check_section_badges`, `check_permalink`, `check_column_balance`, `check_theme`, `check_phone_layout`,
`check_browser_capture`. They are the next change, and a first attempt at a scripted migration broke three
of them, which is why this one moves six that were each run and no more.

## 1.1.397 - 2026-12-31

**The durability claim now covers every committed case, and the answer is that a tenth of the evidence is gone**

Run over all 389 committed cases, 2581 comparisons: **2151 unchanged, 58 rotated, 230 gone, 79 did not
answer, 63 the bench has no comparator for.** Eight workers make it a one-minute run instead of five; the
comparisons are independent and a 60-case control at one worker against eight came out within one row of
each other, so the concurrency is not what produces the failures.

Two corrections to the classification, both of which moved hundreds of rows:

- **A 404 is an answer.** 88 of the rows first counted as "did not answer" were `rdap.org` returning 404 -
  the registry has no record of that domain any more. That is evidence that is gone, not a source that
  would not talk to us, and folding the two together would have put 88 rows in the wrong bucket.
- **A source that answers nothing is gone; a source that times out did not answer.** They are separate
  numbers in the sentence because they mean different things to someone deciding whether to trust an old
  case.

What the number says, and it is the product's argument in one line: of 2581 pieces of evidence behind 389
committed verdicts, 83% still says exactly what it said when the verdict was made, 2% has moved, 9% is
gone, 3% could not be reached today, and 2% is a shape the bench does not compare. A tool that re-queries
later gets nothing for the 9%; a case file keeps what it saw, which is why the file is the product.

## 1.1.396 - 2026-12-31

**The durability claim is measured over 60 cases and 502 comparisons, and it names five outcomes**

1.1.395's sentence rested on 10 cases and 84 comparisons. Re-run over 60 committed cases: **502
comparisons - 471 unchanged, 15 rotated since the capture, 6 gone, 5 did not answer, and 5 the bench has
no comparator for.** The sample and the date are in the sentence, so a reader knows what it was measured
over.

Five numbers, not three. "Did not answer" was being folded into "gone", and a source that times out now
may be up again in an hour, while a source with no comparator is a third fact again. Folding them would
put three different things under one word, which is the fault this whole night has been about. The sum is
checked: 471 + 15 + 6 + 5 + 5 = 502.

The guard was widened with it - eight numbers now instead of seven - and the planted fault still goes red
(263 where 471 belongs) while the committed page passes.

## 1.1.395 - 2026-12-31

**The page says what its audit trail is worth, and a guard holds the sentence to the measurement**

The comparison table's audit-trail row ended at "the case replays from its own file with the network cut,
75 of 75" - true, and about the past. It now carries the re-derivation, generated from
`results/durability.json`:

    Re-derived on 2026-12-31: 84 comparisons over 10 committed cases were fetched again - 80 unchanged,
    2 rotated since (a source behaving normally, not a failure), 1 gone, 1 not comparable.

Three verdicts and two named non-verdicts, because rotation is a source behaving normally and folding it
into either "unchanged" or "gone" would be wrong in opposite directions. The sample and the date are in
the sentence, so a reader knows what the number was measured over.

`scripts/check_page_durability.py` is the guard: it reads the seven numbers out of that sentence and
requires them to be the artefact's. It found two faults in itself before it shipped, both worth recording
because they are the same shape twice: the sentence sits inside a generated region, so a pattern over the
raw file saw the generator's newlines and matched nothing - which looks exactly like a page with no claim
on it - and the parenthetical after "rotated since" carries commas of its own, so a `[^,]*` there stopped
inside it and matched nothing either. Whitespace is collapsed before matching now, and the pattern allows
the parenthetical. Proved both ways: 46 planted where 80 belongs is a red build naming both tuples, and
the committed page passes with 7 numbers.

## 1.1.394 - 2026-12-31

**Rotation is its own verdict, and every kind of evidence is now re-derived: 84 comparisons, 80 same**

Two corrections to 1.1.393's durability measurement, both from reading the rows rather than the totals.

**Rotation is not failure and it is not sameness.** The first classification had two verdicts that
mattered - same and changed - and a row that answered with no records at all fell into "not comparable",
which reads like a bench limitation when it is evidence that is gone. Each comparison is now `same`,
`rotated` or `gone`, with two named buckets that are not verdicts: `cannot decide` (the bench has no
comparator for that shape) and `no comparator` (the kind has none yet). A DNS record that rotates has
behaved normally; folding it into "same" would be dishonest and counting it as a failure would punish a
source for working.

**The direct HTTP source is re-derived too.** It was the eight "no comparator" rows: the case stores
`web.http_status` and `web.title`, both of which are re-fetchable. With that comparator, `other` is zero
for the first time - every kind of evidence a case cites is checked by something.

The run, over the same 10 committed cases, measured 2026-12-31T17:04:20Z:

    http   same 47, rotated 0, gone 1, cannot decide 0, no comparator 0
    web    same 5,  rotated 2, gone 0, cannot decide 1, no comparator 0
    tls    same 8,  rotated 0, gone 0, cannot decide 0, no comparator 0
    list   same 20, rotated 0, gone 0, cannot decide 0, no comparator 0

The two rotated rows are pages that answered 403 at capture and answer 200 now - a site changing its
mind about a client, not evidence that vanished. The gone row is a name that stored records and answers
with none. The cannot-decide row is a case that stored neither a status nor a title.

One fault of my own, caught before it shipped: the first version of the kind classifier put the generic
https branch before the blocklist check, so 21 list comparisons reported "no status or title to compare".
A source silently moved into a bucket that cannot check it is the same shape as a guard that reads the
wrong subject, and the order now says so in a comment.

## 1.1.393 - 2026-12-31

**The evidence is re-derivable, and now it is measured: 84 comparisons over 10 committed cases**

The page's argument is not that its verdict beats a keyed tool's; it is that every number can be traced
and checked afterwards. That has a measurement, and `bench/durability.py` is it: take the source URLs a
committed case cites, fetch them again, and compare what comes back with what was stored. `--write`
records every comparison in `results/durability.json` with the date and the sample.

Four kinds of evidence, counted apart because they are checked in different ways:

- **http** (DNS over HTTPS, RDAP, ipwho.is): re-fetch the URL, compare the stored value. 46 same, 1
  changed - an AAAA pair that has genuinely rotated since the capture - and 1 not comparable, a name that
  answers with no records now.
- **tls** (recorded as `socket://host:443`): re-derive the handshake by opening it again and comparing
  the certificate the case recorded. **8 of 8 same.** The handshake evidence is not lost after the fact;
  it was worth measuring rather than assuming, and the count says so.
- **list** (OpenPhish, Phishing Army): **membership**, not a file diff, because the list changes hourly
  and the claim was about the indicator. 20 of 20 same.
- **other**: 8 rows with no re-derivation defined yet - the direct HTTP source, whose stored `web.title`
  and `web.http_status` are re-fetchable and will be the next comparator added. Counted, never dropped.

The first pass over 3 cases found 16 comparable HTTP re-fetches, all identical. This one is 10 cases and
84 comparisons, and the sentence the page will carry must state the sample it was measured over.

## 1.1.392 - 2026-12-31

**The comparison table quoted a stale field count, and the page's prose was no guard's subject**

The landing page's "What a free lookup gives you, and what this adds" table - the section that states
what this tool does that a keyed lookup does not - said "Every field carries the source that returned
it, its URL and the UTC fetch time - 1458 of 1458 fields in this capture". The capture in the
repository holds 1511. Three other copies of that number on the same page said 1511, because those
three were generated regions and this one was typed prose. `check_readme_figures.py` reads the README,
`check_svg_claims.py` reads the drawn numbers, and the page's prose was nobody's subject.

Two changes. The number is a generated region now - `compare_fields` in `scripts/render_page.py` - so
it has an owner like the other three copies. And `scripts/check_page_fields.py` reads every "N of M
fields" on both pages and requires it to be this capture's pair, unless the same line names the archived
capture it is quoting, in which case it has to match that capture.

The first version of that guard accepted any pair the repository held, and 1458 of 1458 is one of them:
an archived capture really did report it, so the guard passed the exact sentence that was wrong. A stale
number is usually a real number from an older run, and the rule has to be about which run the sentence
claims rather than about whether the number ever existed. A second correction came from planting the
fault: the rendered region puts the number on its own line between its markers, so "1458 of 1458" was
not followed by the word "fields" and the first pattern saw no claim at all. The pattern now tolerates
the markers, and the planted fault is caught - "index.html line 698 says '1458 of 1458 ... fields'; this
capture has 1511 of 1511, and the line names no archived capture that reported that pair" - while the
committed page passes with 5 claims.

## 1.1.391 - 2026-12-31

**A browser that does not come up is an environment fault, and one retry tells it apart**

The cross-platform job for 2e8c8ca went red on `check_cta_hover.py`: "the browser never answered at
390px, so nothing was measured and this is not a pass". The commit's guards job was green, and the
failure was a launch that did not come up rather than a hover that failed. The guard was right to
refuse - a browser that never answered is not a pass - but one launch failure should not be the verdict.

`run_page` now launches once more when the first launch never answers, on a different port so a
half-started process cannot hold the second one out, and if the second also fails to answer the guard
still exits 3 and still names what was missing. Three tests hold it: the retry happens and moves the
port, two silent launches still return None, and a first launch that answers is not repeated.

The honest limit, and it is the next change: sixteen other browser guards have the same launch code and
the same exposure - `check_console_chips`, `check_column_balance`, `check_chart_text`, `check_theme`,
`check_replay_claim`, `check_lazy_captures`, `check_evidence_phone`, `check_controls_hittable`,
`check_page_search`, `check_phone_layout`, `check_section_badges`, `check_cli_page_parity`,
`check_permalink`, `check_console_partial`, `check_console_batch` and `check_browser_capture` - and the
same flake hit `check_console_batch` at 77be9f8 earlier tonight. The fix for all of them is one shared
launcher that every browser guard imports, and that is a change of its own rather than sixteen copies of
this one.

## 1.1.390 - 2026-12-31

**The sweep's summary counts the runs, not the tables**

1.1.389's state line read "18 document guard(s) run against 5 emptied document(s), 9 artefact guard(s)
..." - and the 18, the 9 and the 5 were `len()` of the tables. The guards in those tables are run, so
the numbers happened to be true, but they were a claim about what was requested rather than about what
happened. Another lane in this fleet shipped the same shape tonight: a guard printed "and no commit in
this history carries a co-author trailer" from its parsed arguments while the scan it described had never
executed, and the message was the half that made the hole invisible even after the flags were fixed.

The line is now two lines, and the first is counted from the runs:

    absent subject: 18 document guard(s) run against 5 emptied document(s), 9 artefact guard(s) run with
    their file deleted and 5 with their directory renamed away: 18 refused (13 said the thing was wrong,
    5 said it could not decide); 9 refused (7 said the thing was wrong, 2 said it could not decide);
    5 refused (5 said the thing was wrong, 0 said it could not decide)
    absent subject registry: 31 of the 74 guard files in the tree are listed for deletion here, 58 carry
    a mutation case in scripts/check_guards_fail.py, 9 are named as repository or network subjects, 8
    are named as neither; every one of the 74 has a line

The exit-code split is counted from each run's own return code, so a guard that starts refusing with 3
where it used to refuse with 1 shows up in the line. The failure line divides by the number of runs
rather than by the sum of the table lengths, for the same reason.

The rest of the guards this lane touched were read for the same fault and are clear: `check_source_count`
counts the 22 sentences it found and compared, `check_ci_parity` reports what `classify` decided,
`check_chart_text`, `check_column_balance` and `check_section_badges` print their `examined` count, and
`check_test_count` prints the suite it collected.

## 1.1.389 - 2026-12-31

**Every guard in the tree has a line now, and a guard with none is a red build**

The sweep could say what it covered and had no answer for what it did not. Its state line is now a
partition of all 74 guard files, and a guard that appears in none of the buckets fails the sweep:

    absent subject: 18 document guard(s) run against 5 emptied document(s), 9 artefact guard(s) run with
    their file deleted and 5 with their directory renamed away, and every one refused. Every one of the
    74 guard(s) in the tree has a line: 31 measured by deletion here, 58 by a mutation case in
    scripts/check_guards_fail.py, 9 named as repository or network subjects, 8 named as neither (the
    buckets overlap; none is empty)

Three of those numbers are new. Four guards that refused when a document was deleted - 
`check_cli_page_parity.py`, `check_page_search.py`, `check_readme_render.py`, `check_replay_claim.py` -
join the document sweep, which is why it reads 18 rather than 14. Nine guards are named as repository,
package or network subjects, each with the reason there is nothing in the tree to delete: the two
harnesses, the sweep itself, `check_all`, the commit identity, the clone's history window, the installed
package, the served site and the remote branch.

The 58 is the answer to the question the deletion half cannot ask. Deleting a subject tests "does the
guard notice there is nothing here"; planting a wrong value tests "does it notice the subject is wrong",
which is the stronger question, and 58 guards already have a case in `scripts/check_guards_fail.py` that
does exactly that. `check_controls_hittable.py` is one of them and it is not unmeasured: run alone it
takes 23 s, passes the unmodified copy and rejects its own mutation, and on the real tree it examines 84
controls on 2 pages at 2 widths in 13 s.

The ratchet is tested: `tests/test_absent_subject_artefacts.py` plants a guard file with no line in any
bucket and requires the sweep to exit 1 naming it, so the next guard cannot be silent.

## 1.1.388 - 2026-12-31

**Three guards measured nothing and printed a pass, and the sweep found them by deleting what they read**

The absent-subject sweep was taken to every guard in the tree by measurement rather than by reading it:
for each guard not yet covered, the first path it names was renamed away in a copy and the guard was run.
Most refused. Three did not, and each said the same thing in different words:

- `check_chart_text.py`: "0 figure(s) at 8 width(s), every shown drawing keeps its smallest label at or
  above 13px" - exit 0.
- `check_column_balance.py`: "0 grid(s) at 1440px, worst column imbalance 0px" - exit 0.
- `check_section_badges.py`: "0 section(s) at 2 width(s), every number badge clears the section's own
  words" - exit 0.

A measurement of nothing is not a measurement. Each now exits 3 naming what it could not find.
`check_test_count.py` returned 2 - a usage error - for a missing README, and now returns 3, because 2 is
nothing but argparse and a missing document is cannot-decide.

The sweep grew from 24 guards to 28 with those four, and its line says so: "14 document guard(s) run
against 5 emptied document(s), 9 artefact guard(s) run with their file deleted and 5 with their directory
renamed away, and every one refused".

The measurement's own limits, because they are the next person's starting point: `check_all.py` and
`check_controls_hittable.py` timed out (the first runs every guard, the second needs a browser), and 12
guards named no path the measurement could delete, so they are unmeasured rather than cleared.

## 1.1.387 - 2026-12-31

**The sweep proves itself, and reaches the guards whose subject is a directory**

1.1.386 made the absent-subject sweep ask a second question - delete the artefact a guard reads - and its
proof that the sweep catches a passing guard was made by hand: revert `check_ci_parity.py` to the version
that swallowed `OSError`, re-run, watch it go red. A proof made by hand is not a proof the next change
keeps. `tests/test_absent_subject_artefacts.py` now drives the sweep against a fixture of stub guards, in
both directions: every stub refusing is exit 0; one stub that exits 0 is exit 1 naming it, both for an
artefact subject and for a document subject; and a tree whose artefact is not there at all is exit 3,
because deleting nothing and calling the guard's exit a verdict is the same fault one level up.

The sweep also asks the question of a directory now. Five guards were measured by hand before they were
listed, each refusing with exit 1 when its directory is renamed away: `check_assets.py` and
`check_screenshots.py` on `docs/img`, `check_js_tests.py` on `tests`, `check_bench_split.py` on
`bench/results/rows.csv`, `check_page_sources.py` on `ioctrace/sources`. The table is a record of a
measurement, not a guess, and the message says what was run: "10 document guard(s) run against 5 emptied
document(s), 9 artefact guard(s) run with their file deleted and 5 with their directory renamed away, and
every one refused".

That is 24 of the 73 guards. Still a floor: 8 are listed with a reason their subject is none of those,
and the code-subject guards have no line yet.

## 1.1.386 - 2026-12-31

**A guard that reads an artefact and treats "no file" as "nothing to report" passes forever**

The document sweep proved ten guards notice their claim leaving the page. It said nothing about the
guards whose subject is a file in the tree, and the first one tried failed it: with
`scripts/check_all.json` deleted, `check_ci_parity.py` printed "CI runs 21 check(s); the runner runs 21
itself ... 0 declared; 0 unproven" and exited 0. Its `exceptions()` swallowed `OSError` and `ValueError`
and returned an empty dict, so a missing registry read as "nothing is declared" - and the registry is the
one place a check can be declared unable to run locally. The same shape as a source that was never asked
being counted as a source that answered.

Three changes. `check_ci_parity.py` exits 3 naming the file and the command that restores it when the
registry is missing, malformed, or carries no `ci_parity_exceptions` block. `check_exclusion_route.py`
returned 2 - a usage error - for the same missing file, and now returns 3, because a missing subject is
cannot-decide and a caller that retries tests for 3. And `scripts/check_absent_subject.py` runs a second
sweep: nine guards whose subject is an artefact, each run in an untouched copy with its file renamed
away, and each required to refuse with 1 or 3.

Proved both ways. The sweep as committed: "10 document guard(s) run against 5 emptied document(s) and 9
artefact guard(s) run with their file deleted, and every one refused", exit 0. With `check_ci_parity.py`
reverted to the version that swallows the error, the same sweep reports "check_ci_parity.py (without
scripts/check_all.json) passed with its subject gone: ... 0 declared; 0 unproven" and "1 of 19 guard(s)
would not notice their subject disappearing", exit 1.

The floor is now 19 guards of the 73, and it is still a floor: the 55 whose subject is code are listed
with a reason rather than examined, and the artefact sweep names one artefact per guard, so a guard that
reads four files is tested against one of them.

## 1.1.385 - 2026-12-31

**A guard that answers "cannot decide" for a commit that is pushed is a false red**

`scripts/check_pushed.py` asks whether HEAD is on the remote. When the remote has moved on, its tip is
not in this clone, and the guard has to fetch it before it can answer the ancestry question. That fetch
was gated on `rev-parse --is-shallow-repository` being true - which is false in the case that actually
happened. The exhaustive job for 77be9f8 checks out with `fetch-depth: 0`, the remote moved to 63be865
while the job was queued, the fetch never ran, and the guard answered cannot-decide for a commit that
was published. A false red on a green commit, and the message's only remedy was the words "fetch more
history to answer", which is not a command.

Two changes. The fetch is attempted whenever the remote's tip object is missing, not only when the clone
is shallow - a complete clone behind a moved remote is the same problem and now gets the same answer. And
when it still cannot be had, the guard names what each fetch said (its exit code and its last line) and
the command that would answer it here.

Proved with two local repositories and a bare remote, no network: the old guard on a complete clone whose
remote is one commit ahead exits 3; the new one exits 0 with "every commit in this checkout is published
(a fetch answered it)". `tests/test_check_pushed_fetch.py` holds three cases - that one, a local commit
the remote does not have (still exit 1, "work nobody else has"), and an unreachable remote (still exit 3,
naming the failure) - and two of the three fail against the old guard, which is how the test was shown to
test the change rather than the weather.

## 1.1.384 - 2026-12-31

**The inventory is a figure with an owner, so a true sentence can no longer fail it**

Third red in one evening for check_source_count.py, and every one was a sentence that was true:
"Twelve keyless collectors" (a real drift), "it asks five to seven sources" (a range read as a total),
and "The verdicts in this capture cite 4 sources: Phishing Army blocklist (50), RDAP (61), ..." (the
length of a list read as the size of the inventory). Each fix narrowed the prose pattern and the next
true sentence found the gap, because a pattern cannot tell one true statement from another.

The count is now a figure where the figures live. `results/figures.json` already recorded
"Collectors": 7 and "Sources": 12, counted from `ioctrace/sources/`; this guard compares the code with
that recorded value first, so its subject is a number with one owner and no sentence can confuse it.
The counting rule has one owner too: the guard imports `render_figures.source_counts()` instead of
repeating the two regular expressions, so a change to what counts as a source moves the artefact and
the comparison together.

Prose is still read, but only where it states the total, and with one exclusion written into the
pattern and stated in the docstring: a number immediately followed by a colon is the length of a list,
not the size of the inventory. Proved in both directions in `tests/test_source_count.py` (11 cases):
the sentence that went red now passes, a word-count drift still fails, a stale artefact fails with 1,
an artefact carrying no such figure is cannot-decide with 3, and a document that states nothing is
cannot-decide with 3.

The limit, plainly: a sentence that counts a subset and omits the list it counts - "the verdicts cite
4 sources in this capture", no colon - is still read as a total and still fails. That case is in the
test file as a failing case, not as a shape that cannot occur. The rule this evening produced, and it
belongs in the notes for every guard in the fleet: a guard's subject should be a value with an owner,
not a sentence that happens to contain a number.

## 1.1.383 - 2026-12-31

**A guard whose subject has moved out of the document passes forever, and now one check proves it**

check_source_count.py accepted a broken README on 31 December because the claim it reads had moved from
the sample block into the sentence above it: the guard had nothing to break and exited 0. The same shape
arrived again the same evening in check_readme_figures.py - empty README.md and it reported "0 claim(s)
match" and passed.

Two changes. check_readme_figures now exits 3 when it finds no claim to check, saying so and pointing at
where the sentence used to be: found nothing is cannot-decide, never a pass. And
scripts/check_absent_subject.py is the sweep as a guard: it copies the tree, empties README.md,
index.html, FACTS.md, BOUNDS.md and docs/SCORES.md, and runs the ten guards whose subject is a claim in
one of them. Every one must refuse - exit 1 or 3. Eight further guards that read documents but whose
subject is the code are listed with that reason rather than silently excluded.

Planted fault, proved: with check_readme_figures reverted to passing on zero claims, the sweep reports
"check_readme_figures.py passed with every document empty: README figures: 0 claim(s) match the committed
run" and "1 of 10 guard(s) would not notice their subject disappearing", exit 1. Restored, 10 of 10
refuse and it exits 0.

The sweep is a floor, not the whole audit: 73 guards exist, and the 8 named here plus the 55 that read
code or artefacts are not covered by it. What it does cover is the class that broke twice today.

## 1.1.382 - 2026-12-31

**The page says which sources its verdicts rest on, and which answered without being cited**

A source can answer and never matter. The 31 December breaker run is the counter-example that makes the
sentence necessary: Cert Spotter had fired no signal in the published capture, and silencing it cost
four detections in fifty, because a different draw contained four indicators where it was the only
evidence. A page that lists answer rates and says nothing about which fields the verdicts cite invites
a reader to conclude that a quiet source is a useless one.

The source-reliability figure now carries the derived answer: "The verdicts in this capture cite 4
sources: Phishing Army blocklist (50), RDAP (27), OpenPhish (23), Google Public DNS (9). Cert Spotter,
Direct HTTP request, Direct TLS handshake answered here without being cited by a verdict, which is not
the same as being useless: a different draw can need any of them - a run on 31 December lost four
detections in fifty when one of these was silenced."

It is computed by `bench/derive.py` from the case files: each case lists the fields it collected with
the source that produced each one, and the signals its verdict fired with the field each cites, so a
source is cited when a signal rests on a field it produced. The tool's own records - a collector
deadline, the breaker - are not sources and are not counted.

## 1.1.381 - 2026-12-31

**The breaker costs four detections in fifty, so it stays off**

The breaker was built, measured and refused. With it on, in a full run on the same seed and sample as
the published capture:

    median        2.657 s  ->  2.105 s   (-21%)
    p95          10.798 s  ->  7.387 s
    source errors     129  ->  68
    indicators with a source not asked   50 of 75
    blocklisted indicators flagged    50 of 50  ->  46 of 50

Four of the fifty indicators drawn from OpenPhish and the Phishing Army blocklist came back unflagged
once Cert Spotter was cooled, because certificate transparency was the evidence that flagged them. The
median fell a fifth and the matching path stopped working on 8% of the indicators it exists to catch.

That is the trade this tool refuses, and it is the one the breaker's own designer could not see from the
latency numbers: CT had fired no signal in the capture before, so its absence looked free. It was not
free; that capture's sample happened not to contain the four indicators where CT was the only evidence.

So the breaker stays off by default with the measurement in its docstring, `IOCTRACE_BREAKER=on` runs it
for a capture whose question is latency rather than detection, and the four-state plumbing stays because
a capture that ever runs it has to say which sources were not asked. The two runs are kept as
bench/results/breaker-run-2026-12-31.json and breaker-run2-2026-12-31.json.

The published capture is unchanged: 50 of 50 flagged, 0 of 25 benign, median 2.657 s, p95 10.798 s.

## 1.1.380 - 2026-12-31

**The installed package did not start, and nothing local would have said so**

`pip install ioctrace` succeeded and the console script then failed on ubuntu 3.10, ubuntu 3.13, windows
3.12 and macos 3.12 with `ModuleNotFoundError: No module named 'atomic_io'`. `ioctrace/breaker.py`
imported a module that ships with the repository and not with the package, which resolves from the
source tree and nowhere else. A published package that installs and then will not start is the worst
class of fault this project can have: the person who hits it has already trusted us enough to install.

The import is a relative one now, and `breaker.py` writes its state file itself rather than borrowing a
script from the repository - a package may not depend on the tree it was built in.

`scripts/check_install.py` is the gate that would have caught it before the push: it builds a throwaway
environment, installs the package, imports every module in it and runs the console script's `--version`.
Planted fault, proved: with the old top-level import back, it exits 1 and prints the traceback from
site-packages; removed, it exits 0 with "17 module(s) imported, and the console script starts it".
A run that cannot build here exits 3 rather than calling the package broken.

Two guards also had to be told about the new module: `IOCTRACE_BREAKER` and `IOCTRACE_BREAKER_STATE` are
declared in the credentials guard with what they are for, and the breaker's four constants are bounds in
bounds.json with the rule each one enforces. A new module here has to satisfy packaging, the credential
declaration and the version record, and nothing said so until three guards went red.

## 1.1.379 - 2026-12-31

**A source that was not asked is a column, not a silence**

rows.csv carries a `skipped` column written by bench/measure.py from the breaker's own fields, and
bench/derive.py counts it twice: the latency split's clean group requires no errors AND no skips, so a
silenced source can never make an indicator look clean, and the availability block states
`indicators_with_a_source_not_asked` and `sources_not_asked` beside the error counts. Without it the
31 December breaker run read 33 of 75 indicators as "every source answered" when Cert Spotter had been
silenced on 67 of them.

## 1.1.378 - 2026-12-31

**The weight cap has a ledger, and a raise without a line fails**

The console cap was raised five times in two days and each raise lived in a prose note while the number
changed quietly, which is what made it a log of the page's growth rather than a limit. page_weight.json
carries a ledger now: one line per raise, chained from the value it replaced, with the date and the
reason. check_page_weight.py fails a cap edited without a line under it, a chain with a hole, and a
line with no reason.

## 1.1.377 - 2026-12-31

**A source that was not asked says so, and the guard that lost its subject reads again**

CI at 8276bc0 was red because moving the collector and source counts out of the captured sample block
left the mutation harness looking for a literal that no longer existed: the guard had nothing to break
and passed over a broken README. The mutation now derives its target from the sentence it breaks, and
the README states the counts in digits again.

Also landed: the source breaker, built and off by default. A source is cooled only when it has refused
three times in a row AND its answer rate is under a quarter over at least eight asks; the cooldown is
six hours and ends in one probe. A skipped source is recorded as breaker.<name>.skipped and the verdict
sentence says it: "Cert Spotter (SSLMate) CT API was not asked: cooled after 4 refusals in a row, and it
has answered 1 of 8 asks".

## 1.1.376 - 2026-12-31

**The conditions on a verdict are list entries that render, not clauses glued onto a sentence**

Three conditions arrived one at a time - a source that did not answer, a field from a cached answer,
the partial-answer warning - and each one was another clause appended by hand. `score.js` grew 2.9 KB
over that period and the sentence read worse at the end than at the start, which is what a concatenation
does: it has no shape to grow into.

Each condition is now an entry in a list, rendered in a fixed order by one function that takes the
condition and the set of sources it has already named. A fourth condition costs an entry, not a clause,
and "name the source once" is a property of the renderer rather than an assertion in a test. The
sentence is unchanged word for word, which is the point of a refactor.

Measured honestly: the refactor came out 0.1 KB longer than the version it replaces, not shorter, so
the trim to fit came from the comments rather than the code. console.html is at the cap - 207000 bytes,
frozen, and this landing fits under it with the comments carrying the same reasons in fewer words.

## 1.1.375 - 2026-12-31

**The closing clause of a verdict reads as one sentence instead of three**

1.1.373 added the cached-answer fact to the sentence an analyst pastes, and the result ran to 42
words in two clauses and named the same source twice: "1 field came from a cached answer fetched 71
minutes earlier (Cert Spotter (SSLMate) CT API), not from this run. 1 source did not answer (Cert
Spotter (SSLMate) CT API) and was left out of the score, so this verdict is drawn from a partial
answer." Honest, and worse to read than what it replaced.

The conditions on a verdict now share one closing sentence, and a source named in both is named once:
"1 source did not answer (Cert Spotter (SSLMate) CT API) and was left out of the score; 1 field is
from a cached answer 71 minutes old. This verdict is drawn from a partial answer." Every fact survives
- the count, the source, the age, the partial answer - and the same case reads in 64 words instead of
70, with the source once.

Both scorers change together and a test asserts the source appears once. The README's two sample
blocks are re-captured from a real run of this build, since the fence names the build they came from.

## 1.1.374 - 2026-12-31

**The README's sample output was a sentence the tool does not print**

Two fenced blocks in the README showed the tool's output. Both were written by hand, and both had
drifted: the live block said "1 corroborating signal from 7 keyless collectors (12 sources)", which no
build of this tool has ever printed, over a capture from 24 December; the replay block carried the same
old date. `check_source_count.py` read the two numbers in the live block and was satisfied, because 7
collectors and 12 sources were right - nothing asked whether the sentence around them was output. The
same defect keyhawk had that afternoon: a published value no run produces.

Both blocks are now the head of a real run, captured today: `docs/sample-output.txt` (41 lines, one
live run of 1.10.16.1) and `docs/sample-replay.txt` (5 lines, that case saved and replayed). Each block
says in its fence which build and date produced it and which transcript it quotes, and
`tests/test_readme_sample_is_real.py` requires the marking, requires the named build to be the build in
this tree, and requires the block's lines to be the head of the transcript it names. Planted fault: one
trailing space on the VERDICT line and the test names the line, the sample and the run.

`check_source_count.py` now skips a fenced block marked `captured` when it counts the claims about
collectors and sources, because a sample of one run is not a statement about the inventory - this run
asked 7 of the 12 sources, since the rest do not cover an address. The counts themselves moved out of
the sample and into the sentence above it, where a claim belongs: "the seven keyless collectors read
twelve keyless sources between them". 22 copies of the two counts agree with the code.

## 1.1.373 - 2026-12-31

**A field that came from a cached answer says so where the analyst reads it**

The 31 December capture holds 8 certificate fields built from one cached CT answer, fetched 70
minutes before the case that carries them. The collector marked them - a `ct.from_cache` field with
`cached_at` and `age_seconds` - and the mark was in the case file and in the fields table, and in
nothing an analyst quotes. A certificate field beside a verdict reads as something observed for this
indicator; here it was one answer, cached, from a source that answered 1 of 75 asks.

The verdict sentence now carries it: "1 field came from a cached answer fetched 71 minutes earlier
(Cert Spotter (SSLMate) CT API), not from this run." The basis carries `cached_answers` so the CSV
and the saved case say it too, and both scorers change together. Writing the second one caught a
parity fault worth naming: Python's `round()` is banker's rounding, so 70.5 minutes printed as "70"
from the command line and "71" from the page. The age now rounds the same way in both, and a test
pins the sentence.

## 1.1.372 - 2026-12-31

**A field fetched before its case was collected has to say why**

A saved case may hold a field whose fetch time is older than the case. Two collectors do that
legitimately: the two public blocklists are downloaded once per pass, and the Cert Spotter collector
re-emits a cached answer when the free API refuses with HTTP 429, stamped with the time it was really
fetched and marked by a `ct.from_cache` field carrying `cached_at`. Measured across the 342 committed
case files: 8 CT fields, every one marked, and 682 blocklist fields, which are exempt by name.

Nothing checked it, and the gap showed up as a measurement fault rather than a data one: reading a
case's span from its first fetch put `cloudflare.com` at 4245 seconds, because a CT answer fetched at
10:02 sat inside a case collected at 11:12. The data was honest; the reading was not, and no check
would have told either of us which.

`tests/test_old_fields_say_why.py` reads every committed case, counts the fields it examined, and
fails naming any field older than its case that is neither a pass-level blocklist nor covered by a
cache marker. It also plants the fault it describes - the same case with its marker dropped - and
requires the check to notice, so a version of this test that cannot fail is itself a failure.

## 1.1.371 - 2026-12-31

**The sentence that states a verdict now states how much of the tool spoke**

The 1.1.368 capture found that no indicator in it had every source answer. Every number on the page
was computed from a partial set of sources, and the one sentence an analyst pastes next to a score
said "3 corroborating signals from 5 keyless sources" - the answers, never the denominator. A reader
could not tell a verdict resting on five of five sources from one resting on five of nine.

The sentence now reads "from 5 of 9 keyless sources asked", and the verdict's basis carries
`sources_asked` beside `sources_answered` and `sources_failed`, so the CSV export and the saved case
say it too. The denominator is the distinct sources that produced a field or an error: a source that
answered some fields and then failed on another is asked once, not twice, and a source that was never
asked is not counted. A verdict saved by an older build has no `sources_asked`, and the sentence falls
back to answered plus the named failures rather than crashing or claiming every source answered.

Both scorers change together, string for string: `ioctrace/score.py` and `score.js`. Three tests:
the denominator appears in the sentence and in the basis, a source that both answered and failed is
counted once, and a saved basis without the field still reads truly.

The page already carried the per-source denominator as a figure - answered / asked for each of the
seven sources, with Cert Spotter at 1 of 75 - which is what made the per-indicator gap visible: the
page knew the coverage and the sentence did not.

## 1.1.370 - 2026-12-31

**rows.csv was one line, and the writer that made it can no longer be asked to**

The bench writes `bench/results/rows.csv` through `atomic_io.write_text(..., newline="")`. That
argument does not mean "leave the line endings alone": it means "replace every newline with this
string", and the string was empty, so every line terminator in the file was deleted. The 1.1.368
capture committed a rows.csv that was a single 11,975-byte line - the header's last column, `error`,
fused onto the first indicator, and 75 indicators with nothing between them. A reader that split the
file by lines saw one row.

The arithmetic guards did not see it because they parse the field stream, and `derive.py` read zero
indicators and reported a disagreement with an empty file rather than with a file of the wrong shape.
CI's generator harness found it: `generator cases 25-32` at 6cdb633 said `check_bench_split.py`
already fails on the artefact as committed, so it cannot show it would notice a change.

Three changes. The writer sets `lineterminator="\r\n"` and stops passing `newline`. `atomic_io.
write_text` refuses `newline=""` with a ValueError that names what it would do, because a terminator
that deletes every terminator is never what a caller means. And `tests/test_rows_csv_matches_cases.py`
asserts the shape first - one line per indicator, the fourteen columns the harness writes, the row
count the summary states - then reads every row back against the case file it names, so a column that
slips by one cannot pass as data. `scripts/regenerate.py --check` now runs `bench/derive.py --check`
and `check_bench_split.py`, so the routine that precedes a commit catches a corrupt capture.

The file is repaired from its own bytes: the 989 fields split as 14 header columns, then 13 per row
with the empty `error` column fused into the next boundary. Every one of the 75 rows was checked
against its case file - indicator, kind, score, band, signals, field count, error count - and all
agree; the three that differ by a `www.` prefix are rows whose host the collector followed to its
registrable name, which is the 1.1.356 hop and not a slip.

## 1.1.369 - 2026-12-31

**The pictures still showed the old p95, and the render is not byte-for-byte repeatable**

The full run moved p95 from 8.375 s to 10.798 s. The page's numbers moved with it; the three PNGs in
docs/img did not, so a reader looking at the picture saw a number the page's own results no longer
held. Re-rendered from the committed page: the images now show 10.798 s, and docs/img/screenshots.json
records the commit they were rendered from and the five figures that commit held.

While re-rendering, the question worth answering is whether a re-render is a no-op when nothing has
changed. It is not, for one image. Rendering the same page three times in a row:

    console-hash-card.png, console-hash-card-390.png, console-verdict-8.8.8.8.png,
    console-verdict-8.8.8.8-390.png, ioctrace-mech-1440.png, ioctrace-numbers-1440.png
        identical bytes every time
    ioctrace-hero-1440.png
        a different byte stream each render

Measured on the hero: the differing box is exactly the headline text block, 5077 pixels differ, and
99.6% of them sit on or beside a glyph edge, with a maximum local difference of 177 levels. Both
images show the same words, in the same place, at the same size - the difference is text
rasterisation, a glyph landing a fraction of a pixel differently between runs, not content. So the
hero's hash moves whenever it is rendered, and a guard that compared its hash against a stored one
would go red on every landing for no reason.

`check_screenshots.py` therefore keeps checking provenance - which commit, which figures - and not
pixels, and a change to a published figure now has a second step in the routine: re-render the
screenshots before the commit. The four console images are stable enough that this is the only one
that cannot be hash-compared.

Cost: four seconds to render all seven images.
## 1.1.368 - 2026-12-31

**The full run, after two changes to the thing it measures**

The published measurement was captured on 29 December, before the same-site redirect rule and the CT
cache. The spot check said the numbers would hold; this is the measurement. Old and new side by side,
same sample, same seeds (50 malicious - 25 OpenPhish, 25 Phishing Army - and 25 Tranco benign):

    detection, malicious flagged            50 of 50    ->  50 of 50      unchanged
    detection, benign flagged                0 of 25    ->   0 of 25      unchanged
    replay, cases matched                   75 of 75    ->  75 of 75      unchanged
    provenance, fields covered           1458 of 1458  -> 1511 of 1511   up 53, coverage still 1.0
    latency, median                          2.771 s   ->   2.657 s      faster
    latency, p95                             8.375 s   ->  10.798 s      slower
    latency, max                            10.966 s   ->  16.011 s      slower
    source errors                                 115  ->       129      worse
    indicators with an error                 70 of 75   ->  75 of 75      worse
    indicators where every source answered        5   ->        0       none this run

The matching path is unchanged across two code changes, which is the strongest thing the page can say
about it. The 53 extra fields are the abuse contact and the HTTP fields the www hop was hiding - what
those two changes were for. The tail moved the other way and the reason is in the same table: source
health was worse today. Every indicator hit at least one failing source and there were 14 more source
errors than the 29 December capture. The CT cache does not help a run over 75 domains it has never
seen; it helps the second run of the same domain, which is what it was built for.

Four things the new numbers broke, each fixed rather than overwritten:

1. The page stated "0.000 s" as a latency for the bucket where every source answered, which was empty
   this run. A median over zero indicators is 0, and a page that prints it is claiming a measurement
   it does not have. The card, the chart, its description, the caption, FACTS.md and the README now
   say no indicator was in that state, and the figure is not written at all when the bucket is empty
   (28 figures this capture, 29 last).
2. The README's header picture and its alt text still said p95 8.375 s; both now say 10.798 s.
3. Two figures-stamp tests pinned the capture date 2026-12-29T02:51:09Z. They read it from the
   capture now, because a date that moves with every measurement belongs to the artefact.
4. Two tests pinned the capture's numbers - 115 error events, 100 of 479 requests, 292 case files.
   They read them from the file and require the sentence to carry them, so the next capture does not
   turn them red for the right reason about the wrong thing.

The record keeps every measurement with its date and its terms: 27 December (a spot check of ten
fresh indicators), 29 December (the full run this replaces, kept as summary-2026-12-29.json and
rows-2026-12-29.csv), 31 December (this one), and the 31 December spot check beside it. The spot check
is described as a spot check everywhere it appears.

Cost: 75 indicators over four budgeted passes, about six minutes of wall clock.

## 1.1.367 - 2026-12-31

**The matching path still holds after the redirect and CT changes**

The published 50 of 50 and 0 of 25 were captured on 2026-12-29, before the same-site redirect rule
and the CT cache landed. This asks whether the numbers still hold at 1.1.366, on the same terms as
the 27 December spot check: ten indicators drawn at random (seed 20261231) from the cached OpenPhish
list and ten from a fixed benign list.

    10 of 10 blocklisted indicators came back suspicious or worse, scores 39 to 82
    10 of 10 benign domains came back no_signal, score 0

Recorded as bench/results/spot-check-2026-12-31.json with the command, the sample and every band, so
a later claim can cite a file rather than a memory. It is a spot check that the published number
still holds at this version, not a second full measurement: the full run is 50 positives and 25
benign and comes from bench/measure.py.

Cost: about 97 seconds for the twenty indicators.
## 1.1.366 - 2026-12-31

**A document that cites results and is in no list is a citation nobody watches**

The freshness check covered five documents by name, and a sixth that cites results - 
docs/figures-staleness.md - was in no list at all, which is the shape this repository keeps
finding: a guard in no list is checked by nothing, and a document in no list is a citation nobody
is watching.

Every document that cites a results file is now either checked or listed as history with a reason.
CHANGELOG.md is the one history entry: a changelog states what a number was at that release, which
is a historical statement rather than a claim about now, so freshness is the wrong question for it.
Measured before adding it: the changelog has 11 citations and 13 numbers its files no longer hold,
every one of them correct for the release it describes. A rule that judged it would be red forever.

Coverage now: 10 citations in 4 documents, all younger than the files they cite, and nothing that
cites results is outside the list.

Four more tests: an unlisted document is found, a listed one is not, tests and bench are not
documents, and every history entry states a reason.
## 1.1.365 - 2026-12-31

**Cannot-decide was honest and still turned the gate red**

1.1.358 made `check_pushed.py` answer cannot-decide, exit 3, when a depth-1 clone does not hold the
remote's newer commit - which was right, and which turned the exhaustive job for da11f6b red anyway,
because that job treats a 3 as a non-zero exit. The answer was honest and the gate was still red:
a guard that cannot decide in the environment it runs in is a guard that never passes there.

It now completes the history instead of guessing. When the remote's tip is not in this clone it runs
`git fetch --unshallow <remote> <branch>`, then asks the ancestry question with the whole history
present. The three answers are all reachable and all tested:

    shallow clone, remote moved on, fetch works      -> 0, and says one fetch answered it
    shallow clone, remote unreachable                -> 3, cannot decide
    commit genuinely only on this disk               -> 1, with the count of unpushed commits

One shallow fetch was tried first and is wrong: a depth-1 tip arrives with its parents cut off, so
`merge-base --is-ancestor` still cannot connect the two and the guard would answer "not pushed" for
a commit that is published. That is the same false verdict in a new place, which the test caught
before the push.

Cost: one unshallow on the rare run where the remote moved during the job; nothing on the common path.
## 1.1.364 - 2026-12-31

**The cited-value check compares numbers now, and it catches the fault that started it**

The date guard could not catch the case it was built for: the page was written after the comparison
file, so the dates agreed while the sentence's numbers were wrong. The check now parses instead of
matching substrings, and it is enforced because it passes both directions.

Five false positives, treated as the specification rather than as noise:

    1.00 against a file holding 1.0          passes - same number, different spelling
    0.98 against 0.981                       passes - a two-place display of a three-place value
    0.97 against 0.981                       fails  - a different number does not round to it
    1.1 read out of "75 by 1.1.91"           passes - a version-shaped token is not a measurement
    a number the file mentions in its prose  fails  - a history note is not a value the file holds

That last one is the finding inside the finding. The comparison file describes its own history -
"the first run recorded 0.18-7.96 s" - so a substring check against the raw file passed a sentence
quoting exactly the stale number this guard exists for. Values now come from the structured body:
numbers in the JSON, never numbers in a string.

The clause, not the window: the page's speed claim sits 539 characters before its citation, and a
700-character window pulled in the page-weight figures and attributed them to the benchmark file.
The sentence is bounded by the block it sits in - a list item or paragraph for HTML, a blank line or
full stop for prose.

Both directions proved on copies: the page quoting 0.18-7.96 s while the file says 0.35-4.92 s is
two findings and exit 1; a hundredth out (0.35-4.93) is one finding and exit 1; the committed tree
is zero and exit 0. Six of the fifteen tests in tests/test_cited_freshness.py are the five false
positives and the planted wrong number.

Cost: reads 9 citations and their files, about 60 ms.
## 1.1.363 - 2026-12-31

**The build stamp named a commit that was amended away**

1.1.362 was pushed with `build.json` naming 98719ad, which no longer exists anywhere: it was the
commit before an amend, and the amend rewrote it. So the published page would have said it was
built from a commit nobody else has - the exact fault `check_pushed.py` exists to catch, created
by the amend that added the guard's own harness case.

The stamp is regenerated at the commit that carries it, and the lesson is in the routine: an amend
moves the commit, so the stamp taken before it is stale by definition. Regenerate after the amend,
or amend before regenerating - never one and then the other.

Cost: none.
## 1.1.362 - 2026-12-31

**A cited number had no relationship to the file it came from, and nothing compared them**

The page quoted "0.18-7.96 s" from a comparison file for about forty minutes after the tool had
changed underneath it. Nothing in the repository could notice: the number was cited, not computed,
and the figures rendered from a file are held by the generators while a number written into prose
beside a citation was held by nobody.

`scripts/check_cited_freshness.py` compares the two dates that mean something, never today: the
citing document's last commit, and the cited file's own measured date. A month-old number that is
still correct passes, because the file it cites has not moved. A sentence older than its source
fails. A cited file with no date fails, because a citation nobody can date is not one a reader can
trust. A document whose own date cannot be read fails rather than passing quietly. Constants by
design - generated files that move with the documents that cite them - are listed with their
reasons, because a rule loosened to cover them would stop catching the real drift.

Measured at the head: 9 citations, 0 of them older than their source. So the class was not hiding
a stale number today; the guard's value is the next time a source moves under a sentence.

What it does NOT catch, stated because it matters: the fault that started this. The page was
written after the file, so the dates agree while the number in the sentence was wrong. That needs
a value comparison, and a naive one is not ready: `--values` reports 5 numbers in 9 citations and
all 5 are false positives - "1.00" against a file holding 1.0, and "1.1" read out of a version
string. A value check needs numeric comparison and a version exclusion before it can be enforced,
and that is the next change rather than this one.

Nine tests in tests/test_cited_freshness.py: older than the source fails, newer passes, no date on
the cited file fails, no date on the document fails, a missing file fails, an exception is skipped,
every exception states a reason, and the file's own date beats the date in its name.
## 1.1.361 - 2026-12-31

**The comparison's ioctrace row was an hour out of date, and the page quoted it**

The speed limit on the page cited 0.18-7.96 s and 24-40 fields. Both were true when they were
measured, before the same-site redirect rule and the CT cache landed. Remeasured at 1.1.360 on the
same five indicators, same machine:

    before   0.18-7.96 s   24-40 fields
    now      0.35-4.92 s   25-43 fields

The field count rose because the three domains now carry the web.* fields the www hop was hiding,
and the tail shrank because a rate-limited CT request no longer waits out its timeout for nothing.
The abuse contact is on 4 of 5, matching whois indicator for indicator. The page quotes the new
range and still cites the file, and the file records that it was remeasured, when, and what moved.

dig, whois and curl are unchanged: they are the same tools they were an hour ago, and a row that
was measured once is not remeasured to look fresher.

Cost: none.
## 1.1.360 - 2026-12-31

**A published figure said 39 bounds where the source says 41, and the chain lived in a head**

Adding the CT cache's two bounds entries moved bounds.json to 41 and left `results/figures.json`
publishing "Bounds stated 39". CI caught it in the exhaustive and generator-cases jobs; the
generator harness's baseline assertion refused to mutate against a guard that already fails on
an unmodified copy, which is the right behaviour and the second time today that a generated
artefact was left stale by a change that moved its source.

Which file had moved: `bounds.json`. Both entries are real and named - `ct-cache-key` and
`ct-cache-window` - and BOUNDS.md, the README's split and the figure all agreed at 41 once the
generator ran. Nothing was regenerated over a disagreement; the figure was simply behind.

The fix at the cause is `scripts/regenerate.py`: one command that runs every generator in the
order they depend on each other, then every check that asks whether an artefact is the one its
source would produce. The order is in the file: the test count before the documents that state
it, the figures before the page that quotes them, the assets after the page and the build stamp
last because it hashes the page. `--check` runs the same checks without writing.

Cost: 23 seconds for the full chain, and no thinking about the order next time.
## 1.1.359 - 2026-12-31

**A rate-limited CT request no longer costs the certificate history**

Measured on 31 December, ten runs of cloudflare.com in a row: the free Cert Spotter API answered
twice and returned HTTP 429 eight times. Each miss cost seven fields, and the run was otherwise
complete, so the verdict was drawn from a source that had not answered.

A fresh answer is now cached with the time it was fetched. When a request is rate limited, the
cached answer is served inside a six-hour window, every field it produces carries the timestamp
of the fetch that really produced it, a `ct.from_cache` field names the cache's age, and the 429
is still recorded as a source error - so the partial-answer sentence names it and the reader can
see both that the source was incomplete and what stood in for it.

Measured after, five runs of the same indicator on the same machine:

    run 1  5.22s  7 ct fields  fresh
    run 2  3.09s  7 ct fields  fresh
    run 3  0.82s  7 ct fields  fresh
    run 4  2.63s  7 ct fields  fresh
    run 5  2.01s  8 ct fields  from cache, age 2s, and the 429 recorded

Before this change run 5 would have had no CT fields at all. A stale cache is not served: past
the window the run reports the failure and nothing else.

Four tests in tests/test_ct_cache.py: a fresh answer is cached and a rate limit serves it, the
cached fields keep the time they were fetched, a stale cache is not served, and a rate limit
with no cache is still an error.

Cost: one small JSON file per domain in the existing cache directory, written best-effort.
## 1.1.358 - 2026-12-31

**A shallow clone called a published commit "work nobody else has"**

The guards job for 14eae59 went red with:

    pushed: HEAD 14eae5966ece is not ... refs/heads/main, which is 0ff2590a46e2 - a commit that
    exists only on this disk is work nobody else has

The commit was published. The clone was depth 1, so it did not hold the remote's newer commit,
and `merge-base --is-ancestor` failed for want of the object rather than because HEAD was off
the remote. The guard could not see the answer and said "wrong" instead of "cannot decide".

It now asks whether the remote's tip is in this clone at all. When it is not, the answer is
cannot decide, exit 3, naming both shas and saying a shallow clone cannot see it - which is
what the post-deploy job and a developer's full clone will then answer for real. When the
remote's commit is present, the ancestry question is answered as before: 0 when HEAD is
published, 1 when it is not.

Three tests in tests/test_check_pushed_shallow.py build real repositories: HEAD at the remote
tip (0), a depth-1 clone whose remote moved on (3), and a commit that is genuinely only on
this disk (1). The guard's no-case reason still verifies.

Cost: one `git cat-file -e`, only on the path where the shas already differ.
## 1.1.357 - 2026-12-31

**A file was overwritten and thirteen tests went with it, and every guard passed**

`cat > tests/test_redirect_policy.py` wrote over a file that already existed. Thirteen tests
of the fetch boundary were deleted, the suite went from 534 to 530, and nothing in the
repository was in a position to notice: the count guard and the suite agreed with each other
because both measure the tree, and the tree was self-consistent. The only witness was a count
that moved, and it took a subtraction to see it.

Two guards, because there are two faults.

`scripts/check_test_delta.py` records the number of tests in every tests/test_*.py in
results/test_counts.json and fails when a file has fewer than it recorded, unless
results/test_removals.json names that file with a reason and a count. A note that explains
too few, or a note for a removal that did not happen, is red as well - a note nothing reads
is a comment. `--write` records today's counts.

`scripts/new_test.py` writes a new test file and refuses a path that already exists, naming
what is there and how many tests it has. There is no --force.

Nine tests in tests/test_test_delta.py plant both faults in a temporary tree, including the
two shapes a naive note-check would pass: a note that explains one of two removals, and a
note left behind after the tests were restored.

Cost: the guard reads 89 small files, about 20 ms.
## 1.1.356 - 2026-12-31

**Two thirds of the domains people paste got no HTTP facts, because of the www hop**

The Direct HTTP collector refused any redirect that left the host it was asked about. Right
for a cross-site hop, wrong for a host that redirects to its own www subdomain. Measured on
20 popular domains asked for their own page:

    no redirect                        6 of 20
    redirect to a subdomain           13 of 20   cloudflare.com -> www.cloudflare.com, google.com -> www.google.com,
                                                 microsoft.com, apple.com, amazon.com, wikipedia.org, bbc.co.uk,
                                                 nytimes.com, reddit.com, python.org, mozilla.org, paypal.com, shopify.com
    cross-site redirect                1 of 20   stackoverflow.com, 302 with an empty Location

13 of 20 got no HTTP-level facts at all. After the change all 20 do, on the same sample, with
the same command, and the one cross-site case follows nothing because a 302 with no Location
names no target.

The rule is the site, not the string: the same origin, or a subdomain of the host that was
asked about, or the host's own registrable name, and nothing else. The registrable name comes
from a committed snapshot of the Public Suffix List's multi-label ICANN section (5,491
suffixes, fetched 2026-12-31, regenerated and checked by scripts/fetch_public_suffixes.py). A
suffix match was the cheap version and wrong in both directions: `evil-example.com` is not
`example.com` and `example.com.evil.net` is not either. With no snapshot the registrable name
is unknown and the parent direction is refused, so a missing file narrows the rule.

Both hosts stay in the evidence: `web.redirect_chain` and `web.final_url` name the hop, so a
case file replays the same chain.

Nine tests in tests/test_www_hop.py. They live there and not in tests/test_redirect_policy.py
because that file already existed with thirteen tests of the fetch boundary, and writing over
it - which is what happened first - deleted them; the suite count going from 534 to 530 is how
it was caught. Two entries added to bounds.json for the snapshot read and the label slice.

Cost: one 67 KB data file read once per process, no extra request.
## 1.1.355 - 2026-12-31

**A range's upper bound was read as a count claim**

`check_source_count.py` failed the committed tree on f0f700e - "a published document says 7
sources and the code has 12" - because the page's new limit says "it asks five to seven
sources instead of one". That sentence is about one run, in a list of limits; the guard read
the upper bound as a total. It turned three CI jobs red (guards, exhaustive, generator cases
1-8), the last two only because they refuse to mutate against a guard that already fails on
an unmodified copy.

Two changes, in the order they were needed:

1. The sentence now says "five to seven of them instead of one", which also removes an
   ambiguity it had: in a list of limits, "five to seven sources" reads as though the tool
   has seven in total, and it has twelve.
2. The guard skips a number that follows "to " or a hyphen, so a range's upper bound is not
   a count claim, and still catches a plain one. Six tests in tests/test_source_count.py,
   planted both ways against a document written for the test: "five to seven sources" and
   "5-7 sources" pass, "7 sources" and "Twelve keyless collectors" still fail, and a
   document that states no count at all still fails.

Cost: none.
## 1.1.354 - 2026-12-31

**The speed the tool loses, stated on the page with the number**

The page claimed an audit trail and never said what it costs. Measured today on five public
indicators, same machine, same input, against the two tools a person already has:

    ioctrace   0.18-7.96 s   24-40 fields, every one with its source URL and fetch time, a verdict, a replayable case
    dig        0.02-0.10 s   DNS records only, unlabelled
    whois      0.01-0.05 s   19-79 labelled pairs, the abuse contact on 4 of 5
    curl -I    under 0.05 s  HTTP headers only

So the tool is 2 to 80 times slower than dig and 4 to 800 times slower than whois, because
it asks five to seven sources instead of one. That is now the eighth limit on the page,
with the reason and the numbers, and with the four keyed reputation services named as
unmeasured rather than estimated - they need a key this project does not hold, so no row is
written for them.

The measurement is recorded as bench/results/comparison-2026-12-31.json, with the exact
command behind each column, so the page cites a file rather than a memory of a run.

Cost: none at run time; the page grew 844 bytes.
## 1.1.353 - 2026-12-31

**"1 source(s) did not answer ... and were"**

The partial-answer clause shipped at 1.1.352 read `1 source(s) did not answer (RDAP (rdap.org
bootstrap)) and were left out of the score` on the live page, which is how I found it: by
driving the page and reading the sentence back. A number in front of a bracketed plural is
not a sentence, and the singular test I wrote asserted only "and was left out", so it passed
a clause a reader would notice was wrong.

The clause is now written whole for each count - `1 source did not answer (X) and was left
out of the score` / `2 sources did not answer (X, Y) and were left out of the score` - and the
tests assert the whole clause rather than one half of it, plus a sweep that no verdict's
sentence contains `source(s)` for any count from zero to three. Both sides changed together;
score.js is compared to score.py string for string.

Cost: none, it is the same string with the count spelled out.
## 1.1.352 - 2026-12-31

**A partial answer was quoted as a whole one**

Ten runs of the same indicator, cloudflare.com, one after another:

    Cert Spotter (SSLMate) CT API   answered 2 of 10 runs, rate limited (HTTP 429) 8 times
    every other source              10 of 10
    fields per run                  34 when CT answered, 27 when it did not
    wall time                       2.0-2.5s when CT answered, 6.5s when it was rate limited

The failures were named on the terminal under SOURCE ERRORS and counted in the verdict's
basis, but the band was `no_signal` with identical wording on all ten runs, and the one
sentence a reader pastes into a report said "0 corroborating signals from 5 keyless
sources" and stopped there. Seven fields of evidence were missing and the sentence did not
say so.

The verdict's basis now carries the failed sources by name, and the sentence says how many
did not answer, which ones, and that the verdict is drawn from a partial answer:

    0 corroborating signals from 5 keyless sources; 27 of 27 fields carry their source URL
    and fetch time, so the verdict replays from the saved evidence. 2 source(s) did not
    answer (Cert Spotter (SSLMate) CT API, Direct HTTP request (socket)) and were left out
    of the score, so this verdict is drawn from a partial answer.

Not a refusal: the free CT API rate limits, so refusing every run it missed would refuse
half the runs and tell the reader nothing. Not a lower band either - the band says what
matched, and lowering it would claim a signal that did not fire. The band stays, the
sentence carries the gap, and the failed sources are named on both sides.

Cost: no extra request. Five tests in tests/test_verdict_statement.py; both sides changed
together because score.js is compared to score.py string for string.

## 1.1.351 - 2026-12-31

**The abuse contact was collected from a shape no registry sends**

`rdap.abuse_email` was written, wired to the collector and never landed on a real
indicator. The vcard property it read is a bare string in the value slot, and the code
only accepted a list: every registry checked (APNIC, ARIN, Verisign, MarkMonitor) sends
the string, so the field was always empty and the page and the case file both implied the
source had nothing to say. The page's own collector did not read the field at all.

Measured on the same five public indicators before and after, against `whois` over port
43 (keyless, the tool a person already has):

| indicator | whois abuse contact | ioctrace before | ioctrace after |
| --- | --- | --- | --- |
| 1.1.1.1 | helpdesk@apnic.net | absent | helpdesk@apnic.net |
| 8.8.8.8 | network-abuse@google.com | absent | network-abuse@google.com |
| example.com | none (IANA reserved) | absent | absent |
| github.com | abusecomplaints@markmonitor.com | absent | abusecomplaints@markmonitor.com |
| cloudflare.com | registrar-abuse@cloudflare.com | absent | registrar-abuse@cloudflare.com |

0 of 5 before, 4 of 5 after, agreeing with whois indicator for indicator. Both sides now
read a string, a list of strings, and a list of property objects; duplicates are dropped
and order is kept.

Cost: no extra request - the RDAP answer was already fetched for the fields beside it.
The five-indicator run is 14.3s wall, dominated by the sources unrelated to this field.

## 1.1.350 - 2026-12-31

**The staleness guard was checked by nothing the harness runs**

`scripts/check_figures_stale.py` landed with three tests and no harness case, so the mutation harness did
not know it existed: it was a guard whose failure would have been discovered by reading rather than by a
gate. It cannot have a mutation case - the fault it looks for is "the commit that last touched this line
changed the value's text and the published value did not move", which needs two commits with a known
relationship, and a mutation copy is one snapshot with no ancestry - so it gets a named reason with a
verifier, the same shape as the four others.

The verifier builds the two commits and requires both cases the note demands: a change to a line outside
the computation stays quiet, and a rewrite of the computing line with the value unmoved is reported with
the commit, the line and the value.

    no case reasons: 6 of 6 named reason(s) verified by their own check

Cost: the verifier builds a two-commit repository and runs the guard's check twice, about a second.

## 1.1.349 - 2026-12-31

**The class-hunter already existed; it could not see "skip"**

`check_no_silent_skips.py` is this repository's guard for "a branch that says it could not decide and then
exits 0". It matched a list of phrasings and the `nothing was ...` shape - both written after an earlier
miss - and it prints its own counts and refuses to pass on zero scripts.

It still could not see the first word. vajra's case, applied here: a branch that prints `skip  foo: the
ref is not there` and returns 0 was **not** recognised as a did-not-decide message, which is exactly the
branch that sat in `check_readme_row_numbers.py` until 1.1.337. It is matched now by the word the line
opens with - skip, cannot, could not, unable, unverified, not checked, no token, no network, no browser,
no credential, no such - and the same 79 scripts now yield **86** did-not-decide messages instead of 75.
None of them exits 0, which is the property the guard exists for.

The words that must not match still do not: `all guards pass` and `nothing was stale` are both quiet, and
both are held by a test. Nine tests in the file now.

Cost: none.

## 1.1.348 - 2026-12-31

**The write-sweep, and the one guard it turned up that answered "cannot decide" with a failure**

Swept all 70 `check_*.py` files one at a time on a clean tree, running `git status --porcelain` after
each. **Every one left the tree clean** - nothing in this repository's gate writes the artefact it
checks, including `check_guards_fail.py`, the mutation harness, which was killed mid-run at 12 seconds
and still left nothing behind. It mutates scratch copies, which is the fix the fleet settled on rather
than a signal handler.

The sweep turned up one guard answering the wrong question: `check_screenshots.py` exited **1** with

    screenshots: the sidecar names commit e01a6cd, which this clone does not carry, and this clone is
    shallow (9 commit(s) reachable on main): either the commit was never here or it sits beyond what was
    fetched, and this run cannot tell which

An honest sentence and the wrong code - 1 says "the thing is wrong", and this run could not look. It
exits **3** now, and the message no longer carries the internal marker. Four tests on `verdict()`: no
problems is 0, a cannot-decide alone is 3, a real fault alone is 1, and a real fault outranks a
cannot-decide.

Cost: none.

## 1.1.347 - 2026-12-31

**A Windows checkout made the served page look like a different page**

The Windows runner failed 1.1.346 with the harness verifier for `check_live.py`:

    check_live.py: its no-case reason is false - the same bytes on a local server did not pass (exit 1):
      score.js   served 082e1f74, committed 3b150eed
      mech.js    served 44f5bf9d, committed 9160f9be

The verifier serves the working tree over loopback and the guard compares what it fetched with the
commit's blob. On Windows the working tree holds CRLF and the blob holds LF, so every text file
"differed" and the guard reported a page that is not the commit's - which is the same fault as 1.1.329,
where `check_build` blamed a page for its checkout's line endings, and it arrived by a different road.

The comparison is now about content: line endings are normalised on both sides for text, and a file that
is not UTF-8 or that carries a NUL in its first 8 KB is compared as raw bytes, because normalising a
binary would compare something a reader never downloads. Three tests: a CRLF copy against an LF commit is
the same content, a real difference is still a difference, and a PNG's bytes are compared as they are.

Cost: one decode attempt per file compared, and no change to what the guard reports.

## 1.1.346 - 2026-12-31

**Two reds from the last three landings, both real**

`check_test_count.py` failed on the platform legs: `index.html says [500] tests, the suite runs 504`. My
last three landings added tests and skipped the test-count writer to save a minute, so the page stated a
number the suite no longer ran. The page says 505 now, and the writer is back in the chain for every
landing rather than for the ones that happen to have time.

`check_pushed.py` failed with `HEAD d7183b3 is not ... refs/heads/main, which is e6d5943 - a commit that
exists only on this disk is work nobody else has`. That was the opposite of true: d7183b3 was on the
remote, and the remote had moved on one commit while the job was running. The guard compared for equality
and called any difference unpublished. It now asks the question that matters - is HEAD an ancestor of the
remote tip - and says so:

    pushed: HEAD d7183b3 is on ... refs/heads/main, which has moved on to e6d5943 - every commit in this
    checkout is published

A test builds a two-commit repository, points the guard at the first commit with the second as the remote
tip, and requires exit 0.

Cost: one `git merge-base --is-ancestor` per run.

## 1.1.345 - 2026-12-31

**The first cell is the claim, and it was not read**

`check_readme_row_numbers.py` built the cells it compares with `[c for i, c in enumerate(cells) if i !=
column and i != 0]` - index 0 dropped as "the label". A row states its figure in that cell: *"**13**
results, 10 rules"*. So for a row shaped that way the guard compared the detail cells and never read the
claim the row exists to make.

Measured on this page before the change: **20 rows cite a source and 0 of them state a number in the
first cell**, so nothing was being missed here - which is why the gap could sit unnoticed. The next row
written in that shape would have been unchecked, and the pass line would have looked the same.

The first cell is compared like any other. The clean README still passes with 26 numbers checked, and a
test commits a row whose first cell states 13 against a source that carries 12 and requires exit 1 with
the stale row named.

That fixture caught its own version of the trap on the first run: the row and its header were written in
the wrong order, so the guard examined nothing and said so - *"EXAMINED NOTHING ... so this run is not a
pass"* - rather than passing over zero rows. A guard that reports zero rows as a pass would have hidden
both this and the case's own mistake.

Cost: none.

## 1.1.344 - 2026-12-31

**A mutation to a value the source already carries proves nothing, and one of my comments quoted
another repository's measurement**

The case added in 1.1.343 changes a row's answered count from 6 to 7 against a source that holds 6. It
passes only if the guard rejects 7 - but nothing in the case said that 7 is absent from the source, so a
future edit to the fixture could make it a case that cannot fail while still looking like coverage. That
is the trap in proving a guard by mutation: loghawk mutated a row `9 -> 8` and saw green, because its
source happened to carry 8; the same row mutated to a value the source does not carry was rejected.

The case now asserts the drift target is not in the source's own numbers before it runs, with the reason
written next to the assertion. It still passes.

The same commit corrects a docstring that quoted dastavej's `9 -> 8` result as though it had been
measured here. It had not: this repository's measurements are `6 -> 7` accepted by the old guard (19
numbers checked, 7 single-digit not compared) and `6 -> 77` rejected (20 checked). A measurement quoted
from another repository is the same failure as a comment stating a number nobody re-measured.

Cost: none.

## 1.1.343 - 2026-12-31

**`len(n) > 1` was a silent exemption, and it exempted the figures this table is made of**

`check_readme_row_numbers.py` collected a row's numbers and kept only those longer than one character,
so every one-digit figure in every row was never compared. It read as a noise filter for prose. It was an
exemption, and it covered exactly the numbers these tables state: this page's own source table has 6, 3,
0 and 1 in it.

Proved both ways in a clone, with the mutation committed:

    row changed 6 -> 7    old guard: rc 0, "19 number(s) checked, 7 single-digit number(s) not compared"
    row changed 6 -> 77   old guard: rc 1, "20 number(s) checked, 1 problem(s)"

The checked-count moving by one between those two runs was the only visible sign. With every number in a
value cell compared:

    clean README           rc 0, "26 number(s) checked, 0 problem(s), 0 single-digit number(s) not compared"
    row changed 6 -> 7     rc 1, "STALE 'Cert Spotter (SSLMate) CT API': states 7 and
                                 bench/results/summary.json does not carry it"

The count of what was not compared stays in the line and is now zero, so a reader can see the zero rather
than trust it. A test commits a README whose one-digit answered count is 7 against a file that says 6 and
requires exit 1 and the stale row named.

The general shape, which is why this is worth a version of its own: anywhere a check filters tokens before
comparing them - digits, words, paths - the filter is a decision about which drift will be invisible. Ask
what a value has to look like to be skipped, and whether that is the shape a real drift takes.

## 1.1.342 - 2026-12-31

**The staleness guard, narrowed until its false positive passes**

`docs/figures-staleness.md` asked for the line-level rule and said which case decides whether it is worth
having: a change to a comment or to a line outside the computation must stay quiet. `scripts/check_figures_stale.py`
implements it on the map `figure_lines.py` derives: `git blame -L <line>,<line>` names the commit that last
touched the computing line, the parent holds the value before it, the file holds the value now, and a line
that moved with the value standing still is the fault.

The first version was too wide, and the repository proved it immediately: run on a complete clone it
reported **25 stale figures, every one of them against the same commit** - `ca68786`, which reindented
`bench/results/summary.json` from one space to two. Every line in the file changed bytes; no value changed
meaning. That is precisely the false positive the note warns about, and a rule that fires on a reformat is
the timestamp rule wearing a line number.

The narrowing: compare the value's own text on that line, before and after. A reindent leaves `0.836`
alone; a change from `1` to `1.0` does not, and that is a real edit to the value's rendering with no move
in the number. After narrowing, on a complete clone at 1.1.341:

    figures stale: 25 figure(s) examined, each one's computing line either untouched or its value moved with it

and exit 0. A shallow clone is refused at exit 3, naming why: the commit that last touched a line may be
outside it, so a green line there would be a true number about a partial history.

Three cases: a change to another line stays quiet, a computing line rewritten with the value unmoved is
named with the commit, the line and the value, and a value that moved with its line is not called stale.
The middle one is the true positive; the first is the one that decided the shape of the rule.

## 1.1.341 - 2026-12-31

**A clean tree is not a fault**

`check_staged.py --intends-all` exited **1** when the tree matched HEAD and held no untracked file, with
*"the tree matches HEAD, so there is nothing to check and nothing to commit"*. The sentence was true and
the code was wrong: a guard that is red when there is nothing to do is a guard people learn to ignore,
and that is how a real failure gets waved through - the same failure as a minute of red after every push.

It prints `nothing staged, nothing to check: the tree matches HEAD and no file is untracked` and exits
**0**. The refusal stays for the case it exists for: a file that is named, in the tree, and not in HEAD -
`new_reader.py is new and not staged`, exit 1 - which is the case that let 1.1.332 ship without its two
new files.

Verified in a scratch repository: a clean tree exits 0; the same tree with one untracked file exits 1 and
names it; staged, it exits 0 again.

## 1.1.340 - 2026-12-31

**Moving a code from 2 to 3 left two things asserting 2, and CI said so first**

1.1.337 changed `check_pushed.py`'s two cannot-decide branches from 2 to 3. Three assertions elsewhere
still expected 2: two cases in `tests/test_check_pushed.py` and the harness verifier for its no-case
reason, which checks the guard's own exit code. All three went red on the platform legs of 1.1.337 and
1.1.338, and the harness said it plainly:

    check_pushed.py: its no-case reason is false - against a remote that does not exist it exits 3,
    not 2, so it answers without asking the remote

The verifier did its job: it asserted a number, the number moved, and it refused to keep calling the
reason true. All three now expect 3, and the verifier's own sentence says "cannot-decide at exit 3".

The lesson is the one this repository keeps relearning: a change to an exit code is a change to every
assertion about it, and the local suite run that missed these did not include the file that asserts them.

## 1.1.339 - 2026-12-31

**The aggregate inherits the codes it aggregates instead of flattening 3 into 1**

`check_all.py` counted every non-zero guard as a failure. With `check_commit_identity.py` refusing a
shallow clone at exit 3 - which is correct, and which is the state of this working clone - the full
local gate went red on every run for a reason nobody should act on, and printed `FAIL` for a check that
had not found a fault. A gate that is red for a known, honest reason teaches people to ignore red.

The aggregate now carries the three outcomes apart:

* `cannot decide <guard>  <its last line>` for exit 3, counted and named, not a failure;
* `FAIL <guard>` and its last six lines for anything else non-zero;
* `ok` for a decided pass, and a decided count.

and exits through `verdict(failures, undecided)`: **1** when something failed, **3** when nothing failed
but something could not decide, **0** only when every guard decided and agreed. The summary line now
reads `no guard failed, but 1 could not decide and 66 decided: scripts/check_commit_identity.py`.

Four tests on `verdict` itself: all decided is 0, one undecided is 3, a failure outranks an undecided
check, and no combination ever produces 2, which belongs to argparse and to nothing else.

Also checked, because both were asked of every repo today: `check_all` does not run itself (the glob
excludes it by name), and its profile exclusions are applied to the **run** - `apply_profile` returns
the kept list and the loop iterates that - not only to the count line.

Cost: none.

## 1.1.338 - 2026-12-31

**A caller that retries tests 3, not "anything that is not 0 or 1"**

The fleet settled the four codes today: 0 verified, 1 the thing is wrong, 2 a usage error and nothing
but argparse, 3 could not decide. `check_live.py` follows it since 1.1.336. Its two callers did not.

Both loops treated every code that was not 0 or 1 as "not yet" and waited. That works while the only
non-zero codes are 1 and 3, and breaks the first time a usage error appears: `post-deploy.yml` would
retry a bad flag fifteen times over five minutes and then report that the deploy never caught up. They
now retry on **3 only**, and exit with the guard's own code for anything else, saying which code it was.

`check_workflow_steps.py`: 103 line(s) of run blocks in 3 workflow(s), every status is read in a way that
survives bash -e.

Cost: none.

## 1.1.337 - 2026-12-31

**Two branches that could not decide, and one that said so and returned 0**

vajra's finding, applied here: a guard that hunts this fault by matching a literal word misses the
branches that print something else. Checking every print-and-return in `scripts/` turned up two.

`check_readme_row_numbers.py` caught a `SystemExit` from its own check - a ref that is not there, a
repository without the file - printed `skip  <name>: <reason>` and returned **0**. Nothing had been
compared for that repository. It now prints *"cannot decide <name>: <reason> - nothing was compared for
this repository, so this is not a pass"* and exits 3.

`check_pushed.py` returned **2** for both of its cannot-decide branches - not a git checkout, a remote
that does not answer. 2 is the usage-error code, so a caller testing for a usage error read a missing
remote as a bad flag. Both exit 3.

Three tests: no HEAD is 3, a remote that does not answer is 3, and a ref that does not exist is 3 with
the sentence above. The third runs the real script in a real repository, because the branch it covers is
a `SystemExit` raised inside the check and a mock would not raise it.

Cost: none. Two numbers and one sentence.

## 1.1.336 - 2026-12-31

**"Could not decide" exits 3, because 2 already means "you typed it wrong"**

`check_live.py` is the guard that says whether the served site is the commit it claims. When it could not
read the deployment - a missing token, an unauthenticated rate limit, a commit absent from the clone - it
printed `unverified: ...` and exited **2**. It never claimed success, which was the important half. The
other half: 2 is what argparse exits for a bad argument, so a caller testing "could not decide" would
read a bad flag and a missing deployment as the same fault, and a caller testing only `!= 0` would be
right for the wrong reason.

It exits **3** now, and the docstring carries the table:

    0  verified: the served bytes are the deployed commit's bytes
    1  a contradiction: the deployment claims a commit and serves something else
    2  a usage error: a bad argument, from argparse
    3  this run could not decide: no deployment to read, a commit absent from this clone, a fetch
       that did not answer

Both callers already treated anything that was not 0 or 1 as "not yet" - `post-deploy.yml` retries and
`nightly.yml` retries - and both now exit 3 when their own retries run out, so the step and the guard
agree about what could not be decided. The harness verifier that proves this guard's three answers
expects 3, and its own sentence says so.

Measured after the change, token unset:

    no token, real deployment   rc 0  "the served site is the committed site: 9 files identical, deploy d8c9a67"
    commit absent from clone    rc 3  "unverified: ... that commit is not in this clone, so its files cannot be compared"
    one changed byte            rc 1  named, in the suite

The docstring also carries the test for a missing credential, which is not "does the word token appear"
but "does the credential change the answer": this guard reads public pages and one public API, and an
unauthenticated call answers the same question at a lower rate limit, so a run without a token still
decides - and when the limit does bite, the answer is 3, never 0.

Cost: none. One exit code and its documentation.

## 1.1.335 - 2026-12-31

**The commit is checked against what was staged, not trusted**

1.1.332 went out without the two new files it added. The staging check now names an untracked file
(1.1.334), and this closes the other end: after the commit, `scripts/commit.py` compares the set the
index said it would carry against the set the commit actually carries, path by path and blob by blob.
A path that is missing, or that landed with different bytes, is a refusal naming it, with the amend
command.

    commit: <sha> carries ... as author and committer, 13 staged file(s) passed check_staged, and the
    commit carries all 13 of them, subject ...

Three tests on the comparison itself: a file the commit left out is named, a file committed with other
bytes is named, and the full set passes. The comparison is a function rather than a loop inside main so
it can be tested without committing anything.

Cost: one `git rev-parse HEAD:<path>` per staged path, about a millisecond each.

## 1.1.334 - 2026-12-31

**A staging check that could not see a file the commit did not have**

`check_staged.py --intends-all` builds its list from `git diff HEAD` plus a hash comparison against the
index. A file that is not in HEAD at all differs from nothing, so it appeared in neither, and on 31 Dec
the guard printed *"the tree matches HEAD, so there is nothing to check and nothing to commit"* while
two new files sat untracked. The commit went out without them. The sentence was true about the tracked
tree and false about the commit, which is the shape this guard exists to prevent.

It now asks git for the untracked files as well (`git ls-files --others --exclude-standard`), so a new
file is intended like any other and the loop's own message names it: `new_reader.py is new and not
staged`, exit 1. Staged, the same run passes.

Two tests hold it: an untracked file is named rather than passed, and the same file staged passes. Both
build a real repository, because the question is what git reports and a fixture cannot answer it.

Cost: one `git ls-files --others` per run, about a millisecond.

## 1.1.333 - 2026-12-31

**1.1.332 was pushed without the two files it added**

`scripts/figure_lines.py` and `tests/test_figure_lines.py` were new files. The staging routine compared
the tree against HEAD for files it already knew about, so the two new files were invisible to it, the
commit carried 11 modified files and neither new one, and the changelog claimed a derivation that was
not in the repository. It took `git status --porcelain` after the push to see them, as `??` - which is
the one place they were visible the whole time.

This commit adds them. The defect is in the staging routine, not in the reader: a check that lists what
differs from HEAD cannot see a file that is not in HEAD at all.

## 1.1.332 - 2026-12-31

**The line a figure is computed from, derived rather than typed**

`docs/figures-staleness.md` asked for the narrow question - when a commit changes the line a published
figure comes from and the number does not move, is that stale? - and named its own cost: the map from a
figure to its line was not published anywhere and had to be derived.

`scripts/figure_lines.py` derives it. Each figure already publishes the file it lives in and the key
path inside it, so the key path is walked through the owner's own text and the line is wherever that
leaf value sits. No line number is typed anywhere.

    figure lines: 25 of 29 figure(s) mapped to the line that computes them in their owner file

The four it does not map are printed by name with the reason, and `--check` does not fail on them
because they have no single line by their nature:

* *Bounds stated* is the number of entries in `bounds.json`, so every line inside the array computes
  it and no single line does;
* *Saved case files on disk*, *Collectors* and *Sources* are owned by a directory, not a file.

A key path that is not in its owner's text is a failure at `--check`, because that is a figure whose
line could not be found rather than a figure that has none.

Four tests hold the properties that matter: a nested value maps to its own line, an array member maps
to its own line, a repeated value is not confused with its twin (a mapping by value alone would put
both on one line), and a key path that is not in the file is reported missing rather than guessed.

Three defects the derivation itself had, all found by running it rather than by reading it: a nested
object lost the name of the member it belonged to when a value ended; the frame above a closed
container was not told to expect a key, so every path after the first nested object was named after a
member that had already ended; and `"0"` from a key path was not the same path element as `0` from the
text, which made five array figures read as having no line.

Cost: one text scan per owner file, cached, about 20 ms for the whole map. The staleness guard itself
is not in this commit - it consumes this map, and it needs the true-positive and false-positive cases
the note requires before it ships.

## 1.1.331 - 2026-12-31

**The guard that says whether a deploy is real had nothing proving it**

`check_live.py` is the check that decides whether the served site is the commit it claims. It had no
case in the mutation harness, on the belief that it needs a deployed page. It does not: it carries
`--base` and `--assume-deployed`, and those are enough to build its case without the network.

A verifier now stands up a local HTTP server over this tree and requires all three answers: the same
bytes pass, one changed byte fails at exit 1 naming `index.html`, and a commit that is not in this
clone refuses at exit 2 with *"cannot be compared"*. That last one is the answer a sweep could not
read on 31 Dec, when the same line was exit 2 from the guard and 0 from the pipe it was read through.

The reason it has a verifier rather than a mutation case is stated in the harness: a mutation copy
has no server, so the only fault a copy could show is a file difference, not a served one. `--reasons`
now reports `5 of 5 named reason(s) verified by their own check`.

The docstring carries the pipe note next to the exit-code table: a caller that pipes reads the last
command's status, and `${PIPESTATUS[0]}` is the one it wants.

Cost: the verifier copies the tree and serves 9 files over loopback, about a second.

## 1.1.330 - 2026-12-31

**A case that failed for its own reason, and a typed number that rotted inside the hour**

The `exhaustive` job runs every guard against a mutated copy of the tree. On 1.1.329 it went red with
two problems, and both were mine:

*`check_build.py fails on an unmodified copy (exit 1), so its rejection of the mutation would prove
nothing`.* The harness copies the tree to a temporary directory before breaking one file, and a copied
tree is not a git repository. The commit-existence check added in 1.1.328 asked `git cat-file` whether
the recorded commit exists, got a failure because there is no repository there at all, and reported
"not in this repository" - a false statement about a copy, and one that made the guard red before any
mutation. It is a fourth answer, not a failure: *"this tree is not inside a git repository, so whether
the record's commit <sha> exists cannot be decided here; the served files, their hashes and both
pages' meta tags are checked"*.

*`check_page_weight.py: the mutation was not applied, so the case proves nothing: the page does not
state its own weight to break`.* The mutation looked for the literal `126.5 KB of code`; the page had
said `126.6 KB` since the previous landing. A typed number in a fixture rots with the measurement it
copies. It is now derived from whatever the page says.

Cost: one `git rev-parse` per check, and no new work in the harness.

## 1.1.329 - 2026-12-31

**The Windows job blamed the page for the checkout's line endings, and a refusal described a state
that was not there**

Two wrong statements, both found by reading a real job log rather than a summary of one.

*The page was called broken when the checkout had rewritten it.* The Windows leg of `cross-platform`
went red with `index.html hashes 74978983bd61 and build.json says 7d2a1c31ce2e, so the page a reader
downloads is not the page this record describes`. `74978983bd61` is exactly the raw hash of the same
page with CRLF line endings, which is what a Windows checkout writes into a file whose committed blob
holds LF. The page was right and the working tree was not the repository's bytes. The hash comparison
now asks the second question before it blames the page: if the same bytes with LF endings match the
record, it says so - *"index.html is checked out with CRLF line endings, so the bytes on disk are not
the bytes this repository stores and serves; with LF endings they hash 7d2a1c31ce2e"* - and the page
is not a problem. Bytes that match neither form are still a failure.

*A refusal said no identity was configured when one was.* The environment's global git config is
`Instinct Agent <agent@instinct.com>`, so a fresh clone is not unconfigured: it inherits an agent
identity, and a commit made in it would be authored by the agent. The guard printed "no local
identity and nothing staged", which is false about the state it refuses on. It now prints the identity
the clone would commit as and names the environment variables that pin it.

His GitHub web-editor address, `samrudh2006@users.noreply.github.com`, is now accepted as his own -
the test is "his handle or his gmail", not gmail only.

Cost: one extra in-memory hash of `index.html` on a mismatch, and one `git config --get` pair when
nothing is staged.

## 1.1.328 - 2026-12-31

**The build record named a commit this repository does not have, and the check agreed with it**

A mutation case for the build stamp plants a commit sha that does not exist in the repository. Two of
its variants failed correctly: a bogus sha in `build.json` alone was named, and a wrong per-file hash
was named. The third variant - the same bogus sha written consistently into the record *and* both
pages, with the per-file hashes recomputed to match - **passed**. Nothing in the check asked whether
the commit it names is a commit. A record that lies consistently is the one shape a consistency check
cannot see, and it is the shape a reader is most likely to trust, because the page and the record agree.

The check now asks git whether the named commit exists, and answers three ways instead of two:

* present - the record is checked against it as before;
* absent because this clone is shallow - `build: cannot decide - this is a SHALLOW clone and does not
  hold <sha>, so whether the record names a real commit is unverifiable here`, printed as an
  unverifiable result, not as a pass and not as a failure;
* absent in a complete clone - `build.json names commit <sha>, which is not in this repository, so the
  page advertises a build that does not exist`.

Two defects this run's CI found in the first version of the change, both fixed here:

* the new `index.html` hash read crashed with `FileNotFoundError` in a tree holding only a binary and a
  record - a fixture, or a broken checkout - so a crash stood where a verdict belongs. A tree with no
  `index.html` is now a named problem: *"index.html is not in this tree, so the page a reader downloads
  cannot be hashed and this record cannot be checked"*.
* the test asserting the recorded commit's ancestry failed in the test jobs, which check this
  repository out at `fetch-depth: 1`: the recorded commit is genuinely not in that clone. That is the
  third answer, not a failure, and the test now skips there naming the clone as the reason.

Cost: one `git cat-file` per check, and one extra `open` of `index.html` (already read for the hash).

## 1.1.327 - 2026-12-31

**The identity guard answered about a history it could not see**

In a real `--depth 1` clone, `check_commit_identity.py` printed `every one of the 1 commit(s) in the
whole history is Venkata Satya Samrudh Dwivedula <…> as author and committer` and exited 0. Every word
of that is true and the claim is false: the clone holds one commit, the sentence says "the whole
history", and nothing in it says the history was partial. A shallow checkout answered a question about
a history it could not read, with a number that looked like an answer.

It now refuses:

    commit identity: cannot decide - this is a SHALLOW clone, so the history it would read is not the
    history this check is about. A shallow checkout holds only the commits it fetched, and a green line
    from it would be a true number about a partial history. Run `git fetch --unshallow origin`, or read
    the identity in a complete clone.

Exit **3**, and the message carries **no count** - a refusal that formats the number it could not read
("the last 0 commits are not the history this check reads") is a right refusal carrying a nonsense
figure, which is the shape two other lanes hit tonight.

Proved in real repositories, not in a fixture: a `git clone --depth 1` of this tree reports
`--is-shallow-repository` true and the guard exits 3 with that message; the complete clone at
`/workspace/ioctrace-history` reports 456 commits and exits 0 with `every one of the 456 commit(s) in the
whole history is …`. The harness's reason for this guard having no case was rewritten to match, and its
verifier now proves both branches - a one-commit repository that is not shallow passes, and the same
repository made shallow by writing `.git/shallow` must refuse at exit 3 with the word SHALLOW and no
count. `--reasons` reports `4 of 4`.

One fixture bug worth recording: the verifier's first version committed as `reason probe
<probe@example.invalid>`, so the guard failed it for the fixture's identity and the verifier read that as
a broken refusal. A fixture that fails the guard for the fixture's own reason is the same fault as a
check that agrees with itself, in the other direction.

## 1.1.326 - 2026-12-31

**The build-stamp test asserted a value that moves the moment it commits**

`d8dfdf6` is red on all four platform legs, and the cause is one test of mine:
`test_the_recorded_commit_is_a_commit_that_changed_a_published_file` compared `build.json`'s `commit`
with `published_commit()` computed now. Those two are equal only BEFORE the landing commits - the
record is written from the tree that is about to be committed, and `published_commit()` at the new HEAD
returns the new commit, because the landing changed `app.js`. It passed locally because I ran it
pre-commit and failed on every platform, which ran it post-commit.

The property that holds on both sides is what the test now asserts: the recorded sha is 40 hex, its
`short` is its first twelve, it is an ancestor of HEAD, and the commit it names changed at least one
**published** file outside the stamp's own. The comment in the test says why the equality is not
asserted, so the next person does not put it back.

Proved by running it after committing 1.1.325, where it failed with
`'d8dfdf6c28d4…' != 'fed371bfa4e6…'`, and then passing once it asked the stable question.

## 1.1.325 - 2026-12-31

**A proposal for the figures-staleness rule, written down before it is built**

`docs/figures-staleness.md` states the narrow question - when a commit changes the line a figure is
computed from and the published value does not move, is that a stale figure? - and why the rule I first
proposed would have been wrong. "Owner file newer than the stamp" fires on most commits, so it would be a
tripwire satisfied without looking, which is the failure `check_hero_current`'s own comment warns about;
it also contradicts the stamp's meaning, since the stamp is the capture's time.

What it asks for instead: name the commit, the line, the hunk range and the published value on both
sides (`figures.precision is computed from bench/measure.py:118, which 3f2a91c changed, and the
published value did not move`), and carry a false-positive case - a commit that changes a comment in the
owner file must not fire - because a rule that cannot tell a comment from a computation is the timestamp
rule wearing a line number.

It also records that `render_figures --check` already recomputes all 29 figures from their owning files,
which is stronger than any timestamp comparison: this is a narrow addition, not a replacement. The
missing piece is a derived mapping from a figure to the line that computes it, which is why this is a
proposal rather than a half-built guard.

## 1.1.324 - 2026-12-31

**Two guards caught the build stamp, and the writers had not**

`cross-platform` went red on `74842ca`, `ad866dc` and `0498f72`, and the harness named the cause:
`check_hero_current.py` and `check_page_weight.py` fail on an unmodified copy. Both are real, both are
mine, and both came from the commit meta tag 1.1.322 added - **and neither was visible to me because I
ran the writers, which passed, and not the guards, which did not.** That is the "a check that agrees
with itself" family one more time.

* `check_hero_current` is the tripwire that fires when a line which could alter the verdict card has
  changed since the pictures were captured. It ignores stamp lines by name (`ioctrace-build`, the asset
  tokens, `var VERSION`), and the new `<meta name="ioctrace-commit">` was not on that list - so a
  release stamp counted as a layout change and the tripwire fired on the release that added it. The
  rule now names `ioctrace-commit` too, with the reason beside it, and the guard's own line reads
  `since the pictures were committed at 772f7b5, the layout has not changed in a line that could alter
  the card`.
* `check_page_weight` budgets each page's own code. The meta tag added 83 bytes to console.html's
  eight-file sum and pushed it 83 bytes past a 202000-byte budget:
  `console.html is 197.3 KB, over its 197.3 KB budget by 0.0 KB`. Raised to 203024 with the reason
  here rather than shaved elsewhere, which is the guard's own stated remedy.

Both now pass on the tree and in a copy: `hero current: 2 layout file(s) and 2 picture(s) ...` and
`console.html: 197.3 KB of code in 8 file(s) (budget 198.3 KB)`.

**The harness was right and does not need a pass case added.** Its report reads like "the guard fails
before the mutation", but the clean copy was genuinely failing: `check_page_weight` fails on the real
tree as well, and `check_hero_current` fails in the worktree because console.html had changed. The
distinction the report asks for already exists - the clean run's exit code is checked separately from
the broken run's - so the fix belonged in the two guards' rules, not in the harness.

## 1.1.323 - 2026-12-31

**Correction: a measurement's date is the measurement's, and the build variable does not touch it**

`results/figures.json` was committed in **1.1.321 and 1.1.322 dated `2022-01-01T05:00:00Z`**, and the
fault was mine: 1.1.321 made the figures stamp honour `SOURCE_DATE_EPOCH` "for reproducibility", and this
sandbox exports `SOURCE_DATE_EPOCH=1641013200`, which is 2022-01-01. A December 2026 capture was
published as a 2022 artefact in two pushed commits, and the tests I wrote asserted the wrong behaviour,
so they passed while it happened.

The rule the code now follows, by artefact kind:

* **A measurement artefact** - `results/figures.json`, anything whose numbers describe data captured at
  a time - is dated by the measurement, inherited from its input. `SOURCE_DATE_EPOCH` is not consulted:
  a build variable cannot know when a measurement was taken, and a stamp that is wrong is worse than one
  that is merely unreproducible.
* **A build artefact** - this record and the pages it describes - takes `SOURCE_DATE_EPOCH` when it is
  set and sane, otherwise the commit time of the commit whose files it publishes, otherwise the clock.
  An epoch earlier than this repository's first commit is an environment leak, so it is printed against
  that first commit, refused, and the next source is used:
  `SOURCE_DATE_EPOCH is 1641013200 (2022-01-01T05:00:00Z), earlier than this repository's first commit
  (2026-12-28) - an environment leak, not a build date; refusing it and falling through`.

`build.json` now carries `generated_from` beside `generated_at`, naming which source dated it (`the
commit time of ad866dc35f28`), so a reader can tell a measurement date from a build date. The figures
file is back to `2026-12-29T02:51:09Z`, and its writer prints `dated 2026-12-29T02:51:09Z (the
measurement's own capture, not this build)`.

Nine tests cover the two kinds: the figures stamp ignores the epoch (including the sandbox's own value)
and is unchanged by a malformed one; the build stamp accepts a sane epoch, refuses a 2022 one naming both
dates, refuses a malformed one, and the record says which source answered.

## 1.1.322 - 2026-12-31

**The build stamp is two claims that check each other**

`build.json` named a version and the hash of every served file, and both pages carried
`<meta name="ioctrace-build" content="ioctrace 1.1.321">`. Neither said which COMMIT was served, so a
reader could confirm the page was some release's page but not which one, and a page and a record could
each be right about a different build.

Now the record carries `commit` (full sha), `short` and `html_sha256` - the sha256 of the served
`index.html` BYTES, so a reader with two fetches and `sha256sum` can check the page without a clone -
and both pages carry `<meta name="ioctrace-commit" content="<sha>">`. `check_build` compares the two
directions: a page naming a commit the record does not is the same fault as a page naming a version the
record does not, and a page whose bytes hash differently from the record is not the page the record
describes.

The commit is derived, not typed: it is **the newest commit that changed a published file, with the
stamp's own files left out** (`index.html`, `console.html`, `build.json`). A meta tag cannot name the
commit that contains it, and a stamp that counted itself could only ever name itself. `stamp_build`
refuses to write a record when git cannot name that commit, because a wrong sha is worse than none.

Proved by mutation, not by reading: with `html_sha256` corrupted, `check_build` fails with
`index.html hashes dcdf747c04ce and build.json says 000000000000, so the page a reader downloads is not
the page this record describes`; with the record restored it passes. Five tests cover the record, the
missing commit, the wrong hash, the derived commit and the meta tag on both pages.

## 1.1.321 - 2026-12-31

**The figures file's stamp: derived, reproducible, and refusing to be ignored**

`results/figures.json` carries `measurement_generated`, and until now nothing said where it came from or
proved it could not drift: `render_figures.py` copied `summary["generated_at"]`, which is right - the
figures are that capture's numbers, so the file is dated by the capture and not by the minute the
renderer ran - but it was an unexplained assignment, and a build that took its stamp from the clock
would look identical while producing a different file on every run.

`measurement_stamp()` now says what it is and where it comes from, and honours `SOURCE_DATE_EPOCH`, the
standard way to ask a build for a reproducible stamp. A malformed value is refused rather than ignored:
`SOURCE_DATE_EPOCH is 'yesterday', which is not a whole number of seconds since the epoch. Refusing to
ignore it and stamp this file from somewhere else` - a build that offers reproducibility and then
quietly stamps itself from somewhere else is worse than one that never offered.

Four tests, and the first one is the one that matters: **two renders a second apart hash identically**,
with the sleep in the test because two builds inside the same second would match by accident under a
clock stamp. The others pin the stamp to the capture, and prove the epoch is honoured and a malformed
one refused.

**Not done, and named rather than left implied:** the stamp is derived from the capture the figures
describe, not from the newest of every file they read. A figure whose owner file changed after the
capture can still be published under a stamp older than that file, and nothing yet notices. The check
for that - a guard that fails when an owner file is newer than the stamp - is the next piece, and it
needs its own case or a verified reason like the two guards added earlier tonight.

## 1.1.320 - 2026-12-31

**The history guard now points at a complete clone when one is beside it**

`git clone --filter=blob:none https://github.com/Samrudh2006/ioctrace.git /workspace/ioctrace-history`
returned 0 in 21 seconds where `--unshallow` and `--deepen=500` both hit 124 at the timeout: a complete
commit graph with no file contents is what a history question needs, and it fits a command window on
this mount. The clone is not shallow, holds 456 commits and reaches back to 2026-12-24, against the
working clone's 304 commits back to 2026-12-28.

`check_history_window` now looks for `<checkout>-history`, requires it to be complete, and says so on a
second line:

    history window: this clone is SHALLOW - it holds 304 commit(s) back to 2026-12-28 (7aead90fa1b6), ...
    history window: a complete clone of this repository is at /workspace/ioctrace-history - 456
    commit(s) back to 2026-12-24 (6bc42a793b4a) - so ask it about history; the answer above is this
    checkout's window, not the whole history.

A shallow or missing directory is not offered, because pointing a reader at a truncated clone is the
fault this guard exists to stop; and with none found it says so and gives the one command that makes
one. The first line stays about the checkout it was asked about, so the verifier that compares it with
git's own answer for that directory is unchanged.

## 1.1.319 - 2026-12-31

**The theme guard's wait could be satisfied by the page it was replacing**

The `exhaustive` job on `5916f58` failed on `check_theme.py`: `a stored light with an OS dark gave
data-theme='dark' aria-pressed='true', expected none/false: the stored choice must beat the system`.
The same job passed on `56c42b8`, one commit later, and eight local runs pass - so it is a flake, and a
flake in a guard is a fault of its own: it teaches people to ignore red.

The mechanism is in the wait, not in the theme code. `load()` navigated, then waited for
`document.readyState === 'complete' && !!document.getElementById('theme-toggle')`. **That condition is
already true for the document being replaced**: after `Page.navigate` the old page is still loaded, still
complete and still has the control, so the loop can break before the new navigation commits and every
reading after it describes the previous load - where nothing was stored yet, which is exactly the
`data-theme='dark'` the job reported against a stored light.

The fix marks the outgoing document (`data-guard-load="stale"`) before navigating and requires the mark
to be gone, so the wait waits for the new page rather than for any ready page. Both loads go through it.

**What is proved and what is not:** the condition's pre-satisfaction is a property of the code and is why
the wait could not wait; the fix removes it; `check_theme` passes, 8 of 8 locally, and prints its full
line. I did not reproduce the CI failure locally - eight runs before the fix passed too - so this is a
mechanism removed rather than a failure reproduced, and it is written down that way.

## 1.1.318 - 2026-12-31

**How far back this clone can see, said out loud**

This repository's own clone is shallow: `.git/shallow` holds `7aead90f`, the oldest reachable commit is
2026-12-28, and it holds 301 commits where CI's full clone sees 451. Nothing in the tree said so, and
the same guard printed both numbers in the same words - `check_commit_identity` reported "every one of
the 301 commit(s) in the whole history" locally and "451" in CI, and only a reader comparing the two
would know the first had a window under it.

`scripts/check_history_window.py` says which clone answered: `this clone is SHALLOW - it holds N
commit(s) back to <date> (<sha>), and a history-reading guard sees nothing before that date`, with the
command that would unshallow it; or `this clone is complete` when it is. It exits 0 either way, because
a shallow clone is a legitimate way to work and a failure here would be red on the checkout rather than
on the code - and it is not a skip either, since the window is the whole of what it has to say.

`scripts/check_pushed.py` (1.1.316) and this one take the enumeration floor from 66 to 68, and both are
named with reasons that have their own verifiers: `--reasons` now prints `4 of 4 named reason(s)
verified by their own check`. This one's verifier requires its answer to agree with git's own answer for
the same directory, so it reads the clone rather than reciting a sentence.

Unshallowing did not work inside a command window: `git fetch --unshallow origin` and
`git fetch --deepen=500 origin` both returned 124 at the timeout, and the commit count moved only
because new commits were made, never because history arrived. The clone stays truncated at 2026-12-28
and every history number quoted from it carries that date.

## 1.1.317 - 2026-12-31

**Two tests assumed history a shallow CI checkout does not have**

`017eaeb` and `2e54cdb` are both red on cross-platform, on four platforms, and the log says why:
`FAIL: test_a_deploy_that_moved_past_this_checkout_is_verified_against_its_own_commit` with
`unverified: ... this checkout is 017eaeb, and that commit is not in this clone`. Both new tests built
their subject with `HEAD~1`, and CI checks out with `fetch-depth: 1`, so there is no `HEAD~1` there.

The guard was right and the tests were wrong, and the guard's own sentence is the proof of it: given a
commit the clone does not hold it answered cannot-decide rather than guessing. A test that cannot build
its subject must say so rather than pass, so `older_commit()` now verifies `HEAD~1` exists and skips
with that reason when it does not; locally, where this clone holds 301 commits, the two tests run.

This is the shallow-clone trap the fleet was warned about at 07:16, found in my own tests seven minutes
later - and the same one my clone has: `.git/shallow` holds `7aead90f`, so the local history starts at
2026-12-28 and holds 301 commits against CI's 451.

## 1.1.316 - 2026-12-31

**A guard for the commit nobody else has**

A landing that commits and only then discovers it cannot push leaves a real commit that exists nowhere
but on this disk - the state that must never exist, because the work reads as done. `scripts/check_pushed.py`
asks the remote itself with `git ls-remote` and compares the sha with HEAD, because the local refs cannot
answer it here: pushes go to an explicit URL, so `origin/main` is dozens of commits stale and
`git rev-list --count origin/main..HEAD` reports work that is already on the remote. That number is the
trap - it is wrong in the direction that looks alarming.

Three outcomes, each proved by running it: HEAD is the tip of the branch (pass, `pushed: HEAD ... is the
tip of ... refs/heads/main`); HEAD is not (fail, naming both shas and how many commits are not on the
remote); the remote does not answer or has no such branch (cannot decide, exit 2, naming what was
missing - a read that fails is not a mismatch). Four tests cover the decision; the plumbing was proved
against the real remote, a branch that does not exist, and a host that does not exist.

**What it does not prove, and the correction that made me say so:** `ls-remote` is a READ, so it cannot
prove write access - chainfish found that a preflight built on it passed with a deliberately broken
askpass, because a public repository needs no credential to be read. The smallest thing that
authenticates for write is `git push --dry-run`, and it belongs before a commit rather than after one.
This guard is the after-the-fact check that the sha landed; the dry-run is the before-the-fact check
that it can.

It has no harness case and its reason has its own verifier, as 1.1.314 established: a mutation copy has
no remote, so the verifier points the guard at a remote that cannot exist and requires cannot-decide at
exit 2, which is the failure mode that would make the exemption false. `--reasons` now reports
`3 of 3 named reason(s) verified by their own check`.

## 1.1.315 - 2026-12-31

**The nightly went red, and the guard was asking about the wrong commit**

The scheduled full gate failed on `ffff825` with `FAIL scripts/check_live.py` and
`unverified: GitHub Pages last deployed 2c7bebd (success, 2026-12-31T01:11:20Z), this checkout is
ffff825`. Read from the job log, not inferred: the nightly started at 01:03, waited for its own deploy
to become the served site, ran the full gate, and eleven minutes in a newer commit deployed and became
the served site. So the deploy did exactly what it should and the guard reported the checkout as the
subject when the subject is the deployed commit.

`check_live` now compares the served bytes with the commit the deployment claims whenever this clone
holds that commit, which the jobs that need it already do (`fetch-depth: 0`). Three outcomes, each
proven with the guard's own line:

* the deployed commit is this checkout's HEAD - unchanged, `the served site is the committed site: 9
  files identical, deploy 2c7bebd`;
* the deployed commit is in the clone and is not HEAD - `the served site is the deployed commit: 9
  files identical to <sha>`, exit 0, and the line above it names both commits;
* the deployed commit is not in the clone - `unverified: ... and that commit is not in this clone, so
  its files cannot be compared`, exit 2, unchanged. No guessing.

A deploy that claims a commit and serves something else still fails, naming the files and both hashes;
that branch is now reachable while this checkout is on a third commit, which it was not before. Three
tests cover the new branch, its contradiction case, and the missing-commit case.

Two comments had become false and were corrected in the same commit: the guard's docstring said a
deployed commit that is not this checkout is unverified, and the nightly's header said the wait existed
because check_live compares with the checkout. Both now say what the code does.

## 1.1.314 - 2026-12-31

**A reason with nothing checking it is a claim, and this harness exists to remove those**

Two guards are named as unable to have a case, and until now that naming was itself unverified: the
harness required the reason to be a sentence, not that the sentence be true. PhishScope's finding that
half its environment-bound reasons were false is the reason this could not stand - a false exemption is
worse than a broken guard, because a broken guard fails and an exemption protects nothing while reading
as honest.

Each reason now has its own check, and `python3 scripts/check_guards_fail.py --reasons` runs them:

* `check_all.py` - "it is the runner" - holds only if a workflow actually invokes
  `scripts/check_all.py` and the census excludes it. Both are read, not assumed.
* `check_commit_identity.py` - "it needs history" - builds the tree the reason describes: a temporary
  repository with one commit and the guard copied into it. The guard must report 0 commit(s) checked
  and exit 0. If it ever starts checking that commit, the reason is false and a case is possible.

A reason whose check is missing, fails, or crashes is reported and fails the run: a crash is not a
verdict, so it is unproven rather than a pass. A full run verifies the reasons and prints
`no case reasons: 2 of 2 named reason(s) verified by their own check`; a run pointed at a temp tree with
`--root` does not, because the reasons are about this repository's CI and its own history - the first
version of this verified them there too and turned a planted-tree test red, which is how the scope was
found.

Four tests cover it: a name with no verifier, a verifier that says no, a verifier that crashes, and the
two real reasons against the tree as it is now.

## 1.1.313 - 2026-12-31

**A case for the drawings' labels: text painted under the page's type floor**

`check_chart_text.py` had no case. Its subject is a band of widths nothing else looks at: a drawing is
scaled to its column, so its labels shrink with the page, and between 720 and 900 the pipeline's
sub-labels painted at 8.0 to 10.3px while the drawing was still shown. The mutation puts
`svg text{font-size:9px}` inside the page's last style block - a CSS rule beats a presentation attribute,
so it reaches every drawing at once - and the guard answers with the width and the smallest label it
measured.

Cost 83.7s, every drawing measured at eight widths twice, so it is the second most expensive case in the
harness and joins the slow half with that number in the comment above `SLOW`.

## 1.1.312 - 2026-12-31

**A case for the chips: a click answered with a different question**

`check_console_chips.py` had no case. Its subject is the six chips above the console's two inputs: four
fill the indicator box and start a run, two load a committed case and replay it, and a chip that puts
something other than its own label into the box answers a reader's click with a different question. The
mutation points the first Try chip at its own label with a suffix, so the value and the name no longer
agree, and the guard answers with the chip's name, the value it actually filled, and the box it went
into.

Cost 66.9s - six chips pressed at two widths, plus a race against a run in flight - so it joins the slow
half and the comment above `SLOW` carries it second by size.

## 1.1.311 - 2026-12-31

**A case for the remember box: a list stored on the visitor's device without asking**

`check_console_batch.py` had no case. Its subject is the only control on the console that writes to the
visitor's device, and the promise it makes is narrow: nothing is stored unless the box is ticked, what is
stored is named out loud with its size and time, and Clear deletes it. The mutation ships the box already
ticked, so a visitor who never asked stores their list, and the guard answers `the remember box is
already ticked when the page loads`.

Cost 41.9s, so it joins the slow half, and the comment above `SLOW` carries that number beside the others.

## 1.1.310 - 2026-12-31

**A case for the partial run: a thinner verdict that does not say it is thin**

`check_console_partial.py` had no case. Its subject is the page's own argument: the console cannot read
the public blocklists or another site's TLS headers, so a run missing them must say it is partial and
name what was skipped, and a score without that list is the failure mode the tool exists to avoid. The
mutation makes `batch.js`'s `partialNote` return nothing, and the guard answers `nothing on the page
says the run is partial` - the sentence it exists to require, gone.

Cost 11.9s, so it stays in the fast half. That made the comment above `SLOW` name a count of fast cases,
which the next case would have made wrong: it now says the fast half fills most of a command window,
with the 53s measurement dated and no count in it. A comment that states a number the set changes is a
fixture that has not been told it is one.

## 1.1.309 - 2026-12-31

**A case for the hero buttons' hover: a pointer that changes nothing**

`check_cta_hover.py` had no case. Its subject is the fault the guard was written for: the hero buttons
shipped with a computed filter of `none` and a transition of `0s`, and every other browser guard asks
whether a control can be pressed, not whether it answers a pointer before it is pressed. The mutation
deletes the page's `.btn:hover` rule, and the guard answers with the selector that no longer answers the
pointer, naming that filter, transform, border colour and text colour are all identical at rest and
under the pointer.

This is the most expensive case in the harness: 104.2s, a real pointer at two widths in two themes, run
once on the clean copy and again on the broken one. It fits one command window on its own and nothing
else does beside it, so it joins the slow half, and the comment above `SLOW` now names it first.

## 1.1.308 - 2026-12-31

**A case for the section badges: the number moved down onto the section's own words**

`check_section_badges.py` had no case, and its subject is a fault no computed-style check can see: the
section number is a `::before` with no box in the DOM, so when it lands on the eyebrow, only a
measurement of the pseudo-element's own box finds it. The mutation adds a phone-width rule inside the
page's last style block that moves the badge down, and the guard answers `390px fields: badge
'counter(step, decimal-leading-zero)' occupies 20,1623 32x29 and the text starts at 20,1646 335x26, so
the number paints over the section's own words ('the evidence')` - six sections, at 390 only, with 1440
clean.

Two attempts that did not land, both recorded because they are the useful part:

* resetting the phone rule's left padding to 0, which is the fault the docstring describes, no longer
  reproduces it: at 390 the badge now sits above the text with a 24px gap, so the guard correctly
  passed the tree. The layout moved on and the fixture had to follow it.
* appending the new rule after `</style>` left it inert - content past the closing tag is not CSS - and
  the guard correctly passed that too. The rule goes inside the block, and the mutation says so.

Cost 48.4s cold against 4s of its own browser work, so it joins the slow half by the cold number. That
is the third cost category and it now has its own paragraph above `SLOW`, beside the guard's work and
the copy: this case and `check_generator_fixtures` are both dominated by the tree copy, and the next
person will measure 4s and wonder why they are in the slow half.

## 1.1.307 - 2026-12-31

**A case for the generator fixtures: the artefact moves under the case written against it**

`check_generator_fixtures.py` had no case, and its subject is the fault that took CI red on 30 December:
a generator case edits an artefact by its shape, the artefact moves, and the run says "the guard could
not break it", which reads as a product fault and is not. The mutation renames every `.replay-result`
rule in `style.css`, so the generator case that appends a verdict-card rule raises `style.css no longer
carries the verdict card's rules` and the guard answers `generator fixtures: 1 of 44 case(s) no longer
fit the artefact they name`.

The first version of the mutation renamed only the first of the four occurrences, and the harness
correctly passed the tree: the generator case asks whether the selector is anywhere in the file, and it
still was, so the case still applied. The mutation was too weak, not the guard - the second version
renames all of them and the guard rejects the tree.

Cost: 46.9s on a cold mount, 0.3s immediately after. Its guard applies all 44 mutations in 0.2s, so the
rest is the tree copy and the number is a property of the mount's cache. It is placed in the slow half
by the cold number, because a fast-half run has to keep fitting 53s.

## 1.1.306 - 2026-12-31

**A case for the CI parity guard: a generator slice that ends one case early**

`check_ci_parity.py` had no case, and its second subject is the one that rots quietly: the workflow
slices its generator cases by hand, as a `from`/`count` pair in the matrix, so a slice that stops one
case short does not appear as a skip - it appears as nothing. The mutation shortens the first pair by
one, derived from whatever count the matrix states, and the guard answers `SLICES the workflow slices
(cross-platform.yml: 1-7, cross-platform.yml: 9-16, ...) never run case(s) 8 of 44, so CI is green over
cases nobody ran`. It costs 43.4s - the guard walks every script and test on a copy twice - so it joins
the slow half, and the comment above `SLOW` now carries that measurement instead of the older two.

## 1.1.305 - 2026-12-31

**A case for the phone evidence table: the two columns the claim is about, off the edge**

`check_evidence_phone.py` had no case. Its subject is the console's central claim - every field carries its
source URL and the UTC fetch time - and the fault it was written for: at 390px the table was wider than its
panel, so the URL and the fetch time sat behind a horizontal scroll while the source name wrapped into four
lines. A minimum width on the table is the smallest way to take that away, and the guard answers `390px:
the evidence table keeps 611px of sideways scroll even though its rows are blocks, so a reader drags a
scrollbar over content the blocks already show`. It costs 31.5s, so it is in the slow half.

## 1.1.304 - 2026-12-31

**The rule that kept being broken is now a tool**

"Never pipe a gate: `$?` after a pipe is the last command's status" failed three times on 31 Dec, and the
third time it put a false claim in a changelog. A rule that keeps being broken by a person under time
pressure is a rule with no tool behind it, so the harness has one now:

    python3 scripts/check_guards_fail.py --probe check_stage_names.py

runs one guard in a fresh copy and prints its output and its exit code separately - `probe:
check_stage_names.py exited 0` - and returns that code. There is no pipe in the path, so there is nothing
to misread. It uses the same copy and runner as the cases, so a probe and a case cannot disagree about
which tree the guard read.

It costs about 45 seconds, because the copy is the expensive part on this mount, and that is stated here
rather than discovered later.

## 1.1.303 - 2026-12-31

**The guard had no gap; my probe was piped into `tail`**

1.1.302 said `check_controls_hittable.py` did not catch a 1% overlay and left that undecided. That was
wrong, and the way it was wrong is the rule this lane has had all night: the probe ran
`python3 scripts/check_controls_hittable.py 2>&1 | tail -3` and then read `$?`, which is `tail`'s status,
while the guard's own problem lines were cut off by the same pipe. Run bare, the same overlay fails the
guard with 12 `is covered` lines.

Four variants were then run bare, each with its exit code captured directly: a `body::after` overlay at 1%
and at 50%, and a `position: fixed` div at 1% and at 100%. All four are caught, 12 lines each. So the guard
has no alpha threshold and no blind spot for pseudo-elements, and the "undecided" note in 1.1.302 is
withdrawn.

## 1.1.302 - 2026-12-31

**A case for the covered control, and the two mutations that were not the fault**

`check_controls_hittable.py` had no case. Its subject is a button that renders, reads correctly and even
answers a scripted click, but has something painted on top of it - the fault a synthetic click cannot see.

Corrected in 1.1.303: this entry first said a `body::after` overlay at 1% was not caught and left it as an
open question. It WAS caught - the probe had piped the guard into `tail`, so the exit status read was the
pipe's and the problem lines were cut off. The guard catches every overlay variant tried. The working mutation answers `is covered - the point at ... hits ... instead`, 12 times
across two pages and two widths. It costs 70.9s in the harness, so it is in the slow half.

## 1.1.301 - 2026-12-31

**A case for the dark theme: a control a visitor can find, and a palette that stays**

`check_theme.py` had no case. Its subject is the fault the page shipped once - a dark palette only a
devtools user could reach, then a control that rendered but did not persist, then a surface that ignored
the palette. The mutation renames the control's id, which is the smallest change that takes the way in
away, and the guard answers `THEME: no element with id theme-toggle, so a visitor has no control to click`.
It costs 55.4 seconds - five behaviour cases at two widths in a browser - so it is in the slow half and is
run by name: `--case check_theme.py`.

## 1.1.300 - 2026-12-31

**The slow half outgrew the window, so a single case can be named**

Five slow cases - `no_silent_skips`, `no_fixtures`, `hero_current`, `js_tests`, `permalink` - and the slow
half did not finish in 115 seconds. The split that made the harness verifiable locally stopped doing so the
moment it grew, which is what a split does when it is two fixed halves of a growing set.

`--case GUARD` runs one named case and nothing else: `--case check_permalink.py` takes 27 seconds and
prints `cases: --case runs 1 of 45 case(s)`. A name with no case is a refusal - `nope.py has no case, so
--case names nothing to run and this is not a pass`, exit 2 - because a partial run that silently runs
nothing is the failure mode the harness exists to catch. A test holds that.

## 1.1.299 - 2026-12-31

**A case for the permalink button, proved by pressing it with the list taken out**

`check_permalink.py` had no case. Its subject is the sentence on that button: a colleague opening the link
gets the same list, because the list lives in the fragment and never reaches a server. The mutation takes
the fragment away where the link is built - `return location.origin + location.pathname;` - and the guard,
which presses the button, reads the clipboard and opens the result, answers `1440px: the copied link
carries no list in its fragment ('file:///tmp/.../console.html')` and `opening the link gave back '', not
the list that was typed`. Costs 26.8s, so it goes in the slow half, which is now five cases.

## 1.1.298 - 2026-12-31

**A case's cost is a property of the environment, and the harness says so**

Three cases tonight turned out to be expensive because of where they run rather than what they do:
`check_js_tests` takes 3.4s on the real tree and 48.5s as a case, because node runs nine files in the
clean half and again in the broken one on a copy that sits on this mount. The harness now says that where
the slow names are declared: a number measured here is an upper bound elsewhere, and a case that shells
out to a runtime (node, python, a browser) declares which half it belongs to and why - otherwise the next
person moves it to the fast half and wonders why the gate doubled.

Both halves measured after the note and the four slow cases: `--only fast` 40 cases in 67s, `--only slow`
4 cases in 59s. Both fit one command window, which is what the split is for.

## 1.1.297 - 2026-12-31

**A case for the JavaScript tests, which nothing ran before 1.1.219**

`check_js_tests.py` had no case. Its subject is that every JS test file runs and exits 0, and it exists
because nothing ran them at all until 1.1.219. The mutation appends a `throw` to `tests/csv_test.js`: the
file still runs, node exits non-zero, and the guard answers `js tests: csv_test.js exited 1: Error: the
case mutation`.

It costs about 48 seconds - node runs all nine files in the clean half and again in the broken one, on a
copy on this mount - so it goes in the slow half by name, which leaves `--only fast` at 40 cases in about
85 seconds and `--only slow` at four cases. The ratchet moves to 44.

## 1.1.296 - 2026-12-31

**The manifest check no longer depends on the writer being right**

1.1.295 fixed `digest()` so a binary file is hashed as its bytes. That fix alone would have been a rule
two scripts share, and the fault it repaired was exactly a rule two scripts shared. So `check()` now
asserts the property directly: for any served file with a NUL in its first 8 KB, the hash in `build.json`
must be the sha256 of the bytes on disk. Text is still recorded as its normalised bytes, because that is
what the committed blob holds on any checkout; a binary file has no line endings, so a normalised hash for
one is a hash of bytes nobody can download.

A test makes the writer's rule deliberately wrong - `digest` normalising everything - and requires the
check to fail anyway. That is the difference between a checker and a checker that agrees with its writer.

All 20 recorded files were hashed against their own bytes: 20 match, none is a normalised hash.

## 1.1.295 - 2026-12-31

**The manifest hashed a picture it had rewritten, and the check agreed with it**

`build.json` exists so a stranger can hash what they downloaded. It said
`docs/img/console-hash-card-390.png` was `aa63dbeb...`; the bytes the server sends hash `6362902f...`. The
cause is one line in `stamp_build.digest()`: it normalised line endings in EVERY served file, and that PNG
holds 4 CRLF pairs and 214 lone CRs as pixels, so 218 bytes were rewritten before hashing. `check_build.py`
passed because it imports the same `check` and normalises the same way - a check that agrees with itself
while a reader hashing the download gets a mismatch no deploy can repair.

Text is still normalised, because a Windows checkout writes CRLF into files whose blobs hold LF and that
made every page look stale there. A file with a NUL in its first 8 KB is hashed as it is. `build.json` now
records `6362902f...` for that picture, which is what `sha256sum` on the file says, and a test holds both
halves: a binary fixture with CRLF hashes to its raw bytes, a text fixture to its normalised ones.

## 1.1.294 - 2026-12-31

**The identity guard is named, with the measurements that make the name true**

`check_commit_identity.py` reads the last fifty commits, so a case needs history it can read. Measured on
31 Dec: a depth-1 clone gives it none - `--limit 2` over a one-commit clone reports `0 commit(s) checked`
and passes, which is the guard being honest about a checkout with no history rather than a case - and a
depth-50 clone did not finish in 100 seconds against 23 seconds for depth 1. A case would add minutes to
every gate run, so the guard goes into `NO_CASE` with those numbers and with the way in stated: a synthetic
repository of two commits, the second by a wrong author, which needs a case kind this harness does not have.

The run's line now reads `2 are named with the reason they cannot have one and 20 have no case yet`, and
each of those two names carries a reason a reader can check rather than a promise.

## 1.1.293 - 2026-12-31

**The harness was still excusing a guard it had already given a case**

`check_hero_current.py` was named in the harness's `NO_CASE` with the reason "it has a worktree to read and
still needs a case" - and 1.1.289 gave it one. So the run printed `2 are named with the reason they cannot
have one` while one of those two had a case and passed it every run: the same overclaiming line the
harness exists to catch, in the harness itself. It is removed from `NO_CASE`, and the line now reads `1 is
named with the reason it cannot have one and 21 have no case yet`, which is true.

A cost measured for the next one, not landed: `check_commit_identity.py` reads the last fifty commits, so a
shallow clone gives it nothing to read. A `--depth 50` clone did not finish in 100 seconds on this mount,
against 23 seconds for `--depth 1`. Its case therefore needs either the guard's `--limit` flag with a
one-commit clone, or a history cheap enough to build, and that decision is the next run's.

## 1.1.292 - 2026-12-31

**The row guard was right; its line was not, and my reading of it was wrong**

1.1.291's entry claimed `check_readme_row_numbers.py` compares one number per row and that a row can state
a wrong answered or asked count. That was wrong on both counts, and the way it was wrong is worth keeping:
the guard compares every number it keeps, and it drops ONE-DIGIT numbers by design, because "1 of 300" and
"0 false positives" appear in half the files on a page and cannot be evidence of anything. My mutation had
moved an answered count from 6 to 7 - both one digit - so nothing was compared, and I read that as the
guard not checking the column. Moving 75 to 76 fails it, and moving the answered count to 16 fails it too.

What was wrong is the guard's own line: `19 row(s) with a named source, 19 number(s) checked` reads to a
person as "the row was checked", and seven one-digit numbers in those same rows were never compared. The
line now ends `7 single-digit number(s) not compared`, so it says what it did rather than what it sounds
like it did. A test holds the sentence in place, and the harness case moves the answered column by ten -
proving a second column is compared, not the same one twice.

## 1.1.291 - 2026-12-31

**A case for the README row numbers, and the two numbers in a row it does not check**

`check_readme_row_numbers.py` had no case. It reads the README and the file each row names at HEAD, so it
uses the clone route. The mutation moves the failed count in the first row that names a `summary.json`
pointer, and the guard answers `STALE 'Cert Spotter (SSLMate) CT API': states 68 and
bench/results/summary.json does not carry it`. The clean clone passes with `19 row(s) with a named source,
19 number(s) checked, 0 problem(s)`.

Corrected the next release: this entry first said the guard compares one number per row and that a wrong
answered count passes. That was wrong, and the correction is in 1.1.292 - the guard compares every number
it keeps; it drops ONE-DIGIT numbers by design, and the count I moved was 6.

## 1.1.290 - 2026-12-31

**A case that has to commit, in a clone of its own**

`check_svg_claims.py` reads every artefact with `git show HEAD:<path>` - by design, "so a stale checkout
cannot answer for it". Proved: editing the header SVG's drawn p95 in a worktree left it green, `8
number(s) checked, 0 stale`. So its case has to commit before the guard can see the mutation, and it is
the one case in this repository that needs to.

It does not use a worktree. A worktree shares this repository's object store, and the attempt to isolate
the commit with `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES` still left a loose object in
`.git/objects` - unexplained, and that route is not used again. The case clones instead:
`git clone --quiet --depth 1 file://<root>` takes 23 seconds on this mount, and a clone cannot write into
the store it came from. Clean run passes with `2 svg(s), 8 number(s) checked, 0 stale`; the committed
mutation answers `UNCLAIMED docs/img/ioctrace-header.svg: draws '9.375' ... and no claim accounts for it`.
The case costs 0.8s once the clone is warm. The ratchet moves to 42.

## 1.1.289 - 2026-12-31

**A case for the hero picture, and the guard that writes nothing does not need a throwaway store**

`check_hero_current.py` had no case, and it was on the list as needing a throwaway object store because it
reads git. It does not: the case mutates `style.css` in a worktree and commits nothing, so the guard's own
second rule answers - a layout file that differs from HEAD counts as newer than every commit. The worktree
passes with `hero current: 2 layout file(s) and 2 picture(s) - since the pictures were committed at
772f7b5, the layout has not changed in a line that could alter the card`; the mutated worktree answers
`HERO CURRENT: console.html or style.css differs from HEAD in 3 line(s) that could change the card, so the
pictures were taken from a layout this tree no longer holds`. The object store is untouched because
nothing commits, which is the rule that made a throwaway store look necessary in the first place.

The first measurement of this case was about a hundred seconds and it is in the slow half by name on that
basis; the isolated broken run is four seconds, so the harness's own per-case line will say whether that
was the case or a cold worktree. The ratchet moves to 41.

## 1.1.288 - 2026-12-31

**A case for the cited source, and the guard moved into the worktree cases**

`check_cited_sources.py` had no case. Its subject is a citation a reader cannot follow - a page stating a
number and naming the file that produced it, where git does not have that file - and the mutation adds
exactly that: a citation of `results/not-a-real-file.json`, before the page's closing body tag. It also
moves into `GIT_GUARDS`, because in a copy without `.git` every path reads as untracked and the guard
would fail on a clean copy for the copy's reason: that list is now four, and a worktree is how those four
get a history to read. The worktree passes with `8 of 8 pages read, every cited result path is tracked (8
paths)`; the mutated one answers `FAIL results/not-a-real-file.json is cited at index.html:899 and is
absent`. The ratchet moves to 40.

## 1.1.287 - 2026-12-31

**A case for the cited capture, moved in the citation**

`check_browser_capture.py` had no case. Its subject is the README's two cited browser runs saying what the
files hold - and it exists because one section was once duplicated and the second copy cited the same
capture for different numbers. The mutation moves the field count in the README's own sentence by one, so
the citation no longer matches the capture it names. The copy passes with `browser capture: 1 batch
capture(s) and 1 timing run(s) quoted in the README, and every number in those paragraphs is the one the
file holds`; the mutated copy answers `README.md: the paragraph citing
bench/results/batch-web-2026-12-27.json does not say '**143 fields, all 143 carrying their source URL and
fetch time**', which is what the capture holds`. It costs 34ms. The ratchet moves to 39.

## 1.1.286 - 2026-12-31

**A case for the derived blocks, moved inside the block the guard recomputes**

`check_bench_split.py` had no case. Its subject is the three blocks in `bench/results/summary.json` that
`bench/derive.py` computes from `rows.csv` rather than taking on trust, and it recomputes every one. The
mutation walks into the first derived block with a numeric leaf and adds one to it, so the summary stops
matching its own rows; it moves a number rather than writing one, because the bench re-measures. The copy
passes with `latency split, source health and capture interval match rows.csv: 75 indicators, 70 with a
failing source, ...`; the mutated copy answers `capture: summary.json says {... "hours_since_previous":
4.4 ...}`. It costs 0.5s, so it goes in the fast half. The ratchet moves to 38.

## 1.1.285 - 2026-12-31

**The test count was left behind by the test I added, and the guard said so in its own words**

`a28a9f3` went red in the guards job with `index.html says [452] tests, the suite runs 453; run
scripts/check_test_count.py --write`. That is exactly right: 1.1.282 added a test to
`tests/test_guards_fail.py` and the README, FACTS.md and the landing page were never restamped, because I
ran the new test file rather than the whole suite and the count I was checking never moved. The guard's
remedy was the fix, run as printed, and the count is 453 in all three places now.

Worth stating plainly: a test count is a fixture, and adding a test without running the counter is the
same fault as a fixture naming a count. The guard is the only thing that noticed.

## 1.1.284 - 2026-12-31

**A case for the field spelled the same on three surfaces, and the marker the guard actually uses**

`check_value_rendering.py` had no case. Its subject is one field value reading the same on the terminal,
the Markdown report and the landing page - the fault that put a Python list repr in front of an analyst
copying a value into a ticket. The mutation appends a value to a list-valued field in the case file. My
first marker was the terminal, and the guard answered about the page instead, which is correct: the
terminal and the report are rendered from the case file at run time, so moving the file moves them with
it, and the page's evidence table is the copy that stands still. The marker follows the guard's own
words. The copy passes with `value rendering: 9 list-valued and 2 object-valued field(s) ... read the same
on the terminal, the report and the page`; the mutated copy answers `the landing page shows dns.a as
'104.20.23.154, 172.66.147.243' and the case file holds '104.20.23.154, 172.66.147.243, not-the-value'`.
The ratchet moves to 37.

## 1.1.283 - 2026-12-31

**A case for the page's figures, moved in the file the page reports from**

`check_page.py` had no case. Its subject is the page agreeing with the committed bench - the flagged
counts, the provenance share, the latency figures - and its docstring states the rule it enforces:
enumerate every copy, compare each to its source, fail on any disagreement. The mutation moves the
committed run's median latency by a second, so the page and the file it reports from disagree; it reads
the figure out of the JSON rather than writing one down, because the bench is re-measured. The copy
passes with `page numbers match the committed bench (3 figures, 42 occurrences)`; the mutated copy
answers `the page states 2.771 s as a latency, and no committed run produces it` and `the page does not
show the current run's latency figure 3.771 s`. The ratchet moves to 36.

## 1.1.282 - 2026-12-31

**The harness splits by name so a local run fits a window, and the split is checked**

The full harness takes about 110 seconds, longer than one command window, so a local verification was
either killed or had to trust a half-read log. `--only fast` and `--only slow` split it by the two cases
whose failure paths hold most of the runtime - `check_no_silent_skips.py` and `check_no_fixtures.py`,
named rather than thresholded, so a case that gets slower is added by hand rather than silently moving a
line. A partial run says so and says the ratchet was not checked: only the run with every case can claim
coverage held. Measured on 31 Dec: `--only fast` 33 of 35 cases in 49s, `--only slow` 2 of 35 in 5s,
both green, and the whole run unchanged at ~110s.

The per-case seconds printed by `--verbose` put those two at 43.0s and 39.3s during a full run, and the
slow-only pass ran both in 5s - so the per-case figures are not reproducible on their own and are a
reading of a loaded run, not a property of the case. The split is worth having either way; the number
that names a case is not yet trustworthy, and the changelog says so rather than quoting it as a fact.

## 1.1.281 - 2026-12-31

**A case for the page's coverage token, derived from both counts it states**

`check_page_sources.py` had no case. Its subject is the honesty claim the page makes about which sources
it can read: the list it cannot read, the reasons, the parity sentences, and the `WEB_COVERAGE` token
every downloaded row carries. The mutation reads `read: N` out of `collect.js` and adds one, because both
counts move whenever a collector is added and a fixture naming them would stop testing anything the first
time one moved. The copy passes with `sources: 12 on the command line, 5 read by the page, 7 named as not
readable, every one decided; ... the CSV's coverage token says sources-5-of-12`; the mutated copy answers
`collect.js declares WEB_COVERAGE read 6, total 12; the page reads 5 of the command line's 12 sources, so
every downloaded row would state the wrong coverage`. The ratchet moves to 35.

## 1.1.280 - 2026-12-31

**A case for the guard that catches a --write flag with no write behind it**

`check_no_write_flag_without_writing.py` had no case. Its subject is a script that offers `--write` and
cannot change a file, which is how `check_source_count.py --write` was accepted once: the guard's own
failure message told the operator to run a remedy that did not exist. The mutation strips every writing
construct the guard looks for out of `scripts/check_page_weight.py` and leaves the flag, because removing
one form and leaving another would let the case pass for the wrong reason. The copy passes with
`write flags: 85 script(s) read, 8 offer --write and every one of them contains a write`; the mutated copy
answers `FAIL scripts/check_page_weight.py accepts --write and contains nothing that writes a file, so an
operator told to run it would run a flag that cannot change anything`. The ratchet moves to 34.

## 1.1.279 - 2026-12-31

**The exclusion's route named a workflow that does not run the guard, and a test that counted to one**

`f02c42f` went red on all four platform jobs with `ci: scripts/check_generators_fail.py - the route names
nightly.yml and it does not run this guard`. It was right: nightly runs `check_all` with no profile, which
names no guard, so the route described a mechanism that never mentions the thing it claims to cover. The
route names the generators matrix now, which runs this guard by name in six parallel jobs.

The same red exposed a fixture that named a count: the test asserted the repository has exactly one
exclusion, so adding a second failed a test about routes for a reason that had nothing to do with routes.
It reads the number out of the config now and asserts every declared exclusion was examined.

## 1.1.278 - 2026-12-31

**The gate stops running the 44 generator cases CI already runs six ways**

The exhaustive job took over eight minutes on `211a44c`, and a large part of it was
`check_generators_fail.py` running all 44 cases - the same 44 the generators matrix runs in six parallel
jobs on every push. The `ci` profile now excludes it, with the reason and the route in
`scripts/check_all.json` beside the one existing exclusion: the matrix runs every case, and nightly runs
the whole gate with no profile. A local `python3 scripts/check_all.py` still runs it, so the guard keeps
its place in the gate a person runs; what it stops doing is running twice in the same CI run.

The profile says what it did: `profile ci: 69 of 71 guard(s) run here, 2 excluded by name above`, and
`check_ci_parity` still reads `CI runs 21 check(s); the runner runs 21 itself`.

## 1.1.277 - 2026-12-31

**A case for the README's p95, which derives the figure it breaks**

`check_readme_figures.py` had no case. Its subject is every figure the README states - the header alt
text's detection claims, the p95 latencies - and the guard exists because one of those numbers went
stale once. The mutation reads the p95 out of the README and adds a second to it, so the case cannot
itself go stale the way the sentence it guards did: a fixture that names a latency stops testing
anything the first time the bench is re-measured. The copy passes with `README figures: 10 claim(s)
match the committed run`; the mutated copy answers `readme figures: the README states p95 9.375 s, and
the committed run's p95 figures are 8.375 s, 1.710 s, 7.063 s`. The ratchet moves to 33.

## 1.1.276 - 2026-12-31

**A case for the guard that reads a sentence, aimed at the sentence**

`check_stage_names.py` had no case, so nothing proved it can fail. Its subject is one sentence on the
landing page - which of the code's own words name the five stages - and it exists because the page once
claimed the code's names while four of the five were words the code does not use. The mutation now aims
at that sentence: the copy stops saying which words are the code's, and the guard answers
`STAGE NAMES: the page no longer says which of the code's own words name its five stages`. The clean copy
passes with `the page names 5 stage(s) - enrich, provenance, weight, not_checked, replay - and every one
of those words is in the code`. The ratchet moves to 32.

A note on how the case was proved: the first attempt ran the guard outside the mutation context, so it
read the restored file and passed, and the case looked broken when the proof was. The second runs the
guard inside the `with`, which is the only way the mutation is present when the guard looks.

## 1.1.275 - 2026-12-31

**The exhaustive guard run got its own job, because one job was answering two questions**

The guards job on `33a1933` took 12 minutes 20 seconds, and seven of them were one step:
`check_all.py --profile ci`. A red on that job could mean a named check or the exhaustive run, and the
only way to tell them apart was to read the step list. `check_all` runs as its own job now, beside the
named checks, so `guards` answers "did the named checks pass" and `exhaustive` names the guard that
failed in its own output. The same 21 checks run on every push, in parallel instead of in a queue.

The harness also prints per-case elapsed seconds in its `--verbose` line now. Its slow case had been
assumed to be the one that ran the real suite; measuring it showed the suite case was not the cost, so
the number is printed rather than remembered.

## 1.1.274 - 2026-12-31

**A stamp that printed success while a page was still stale, and a case that no longer runs the suite**

`f979698` shipped a tree where `index.html` still pointed at `console.html`'s previous hash:
`stamp_assets.py --write` reported "re-stamped" and returned 0, `check_asset_versions.py` failed the
tree, and a second process run of the same command fixed it. Whatever the cause, the writer was
claiming a fixed point it had not checked. It now re-stamps every page after the loop and refuses to
return 0 while any page is still stale, naming the page and saying the write did not converge.

`check_test_count`'s case ran the whole 452-test suite inside its copy. The branch under test does not
need the real suite, only a suite whose count it can compare against the prose, so the copy now gets
three tests and prose rewritten to say three through the guard's own patterns - and the guard's own
line reports `README states 3 tests in 3 place(s) ... and the suite runs 3`. The harness still takes
about 110 seconds for its 31 cases, so the dominant case is something else; that is the next
measurement, not a claim.

## 1.1.273 - 2026-12-31

**The harness swept a copy another run was judging, and a guard that could not look said nothing**

CI on `59223c4` went red in the `guards` job on both platforms: `check_test_count.py` failed on an
unmodified copy with `FileNotFoundError: README.md`. Three things had to be true at once, and all three
were. Every run swept `/tmp/guards-fail-*`, so a run starting while another was mid-case deleted the tree
that case was judging. The copy loop skipped a tracked path that was missing from the working tree without
saying so, so a case could judge a tree that was not this repository. And the guard itself treated its
subject file's absence as a traceback instead of "I could not look".

A tree is now swept only when its name carries this process's pid and it is older than thirty minutes; a
copy that lost a tracked path is a named problem, not a silent skip; and `check_test_count.py` says
`cannot decide - README.md is not here` and exits 2. The sweep test now holds all three halves: an old tree
of ours goes, a young tree stays, another lane's directory stays.

## 1.1.272 - 2026-12-31

**A sweep that deletes by prefix, and the test that says it does not delete more**

A killed process runs no `finally`, so every harness run killed by the command window left its temporary
tree behind - 285 of them by the end of the night. The harness sweeps them at start-up now, and it only
ever removes names beginning with the prefix it creates its own trees with, because `/tmp` is shared and a
cleanup that matches loosely can delete another lane's work in progress. That is the one way a cleanup
becomes the fault, so a test holds it: a matching directory goes, a directory from another lane stays.

The test found it doing exactly that to itself first - the test's own trees carried the harness's prefix,
so the sweep removed them and the harness then failed to find `scripts/`. They use a different prefix now,
which is also the honest thing: a test's tree is not the harness's tree.

7 tests. Tests 449 -> 450.

## 1.1.271 - 2026-12-31

**The staging case needed git and no commit at all**

`check_staged` compares every tracked file with its index blob by hashing, because `git status` and
`git add` both consult a stat cache that hides a same-size rewrite. Its case edits a tracked file in a
worktree and leaves it unstaged:

    STAGING: README.md differs from the index; a commit now would not include it

No commit is made, so nothing is written to this repository's object store - which is why this case is
safe in a worktree while the two-commit case is not. That distinction is now the reason the last git case
is still unwritten rather than an excuse for all three.

    guards fail when broken: 31 of 65 guard(s) have a case (floor 31) ... 32 have no case yet

`check_hero_current` is the last one, and it needs a commit that changes the layout without re-capturing
the pictures. Under `GIT_OBJECT_DIRECTORY` pointed at a throwaway store, or in a clone, it is a piece of
work; committing into the shared store to prove a guard is not.

Two runs of the harness were killed by the command window tonight and left their temporary trees behind -
285 of them in `/tmp`, which I cleared. The `finally` removes the tree on any normal exit; a killed process
runs no `finally`, and a sweep at start-up is the obvious next small improvement.

## 1.1.270 - 2026-12-31

**The first case that needed git, and it needed nothing else**

`check_no_fixtures` reads paths through `git ls-files` and refuses a case field that names a source URL
without the UTC time it was fetched at - the shape a hand-written file has. In a directory with no `.git`
it answered "git named no paths at all", which was the copy's fault; with a worktree it does its job:

    no fixtures: example-com.json field dns.status names a source URL but no UTC fetch time

The case drops one field's `fetched_at` and requires those words. It needs no commit, so it was the one of
the three git cases that could be written without touching the object store at all.

    guards fail when broken: 30 of 65 guard(s) have a case (floor 30) ... 32 have no case yet

Two of the three git cases remain: `check_staged` (a committed file changed and left unstaged) and
`check_hero_current` (a layout change committed without re-capturing the pictures). Both commit, and a
worktree shares this repository's object store - a case cut short mid-commit can leave a corrupt loose
object there, which is a fault nobody would connect to a harness. They will be written either with
`GIT_OBJECT_DIRECTORY` pointed at a throwaway store or in a clone, and not before that decision is made
deliberately rather than at the end of a run.

## 1.1.269 - 2026-12-31

**A clone took 61 seconds, a worktree takes two, and an exemption turned back into work**

1.1.268 gave the three git-reading guards a clone. Cloning this repository here takes **61 seconds** for
12 MB on a slow mount, so a clone per case blew past the command timeout and the harness could not finish
in one call. A detached worktree shares the object store and is ready in about two seconds, and it is a
real repository to the guards: `git ls-files` works, the index is its own, and the history is there for
the guard that compares two commits. The worktree is removed in the same `finally` that removes the copy.

The exemption reasons are rewritten too, because 1.1.268 made them half true. They said these guards
"read the repository's own git index, which a copied tree does not have" - true before, misleading after,
because it reads as permanent. They now say what is actually the case: the guard has a worktree to read
and still needs a case, and what that case would be.

    guards fail when broken: 29 of 65 guard(s) have a case (floor 29) ... 32 have no case yet

Three cases and one exemption remain unwritten among the git guards, and they are the next work rather
than a claim that the guards cannot be proved.

## 1.1.268 - 2026-12-31

**A guard that reads git was being judged in a directory with no git**

`check_no_fixtures` failed on the harness's clean copy with "git named no paths at all, so this check
examined nothing" - the copy's fault, not the tree's. The harness copies tracked files and leaves `.git`
behind, so every guard that reads git itself was being asked to judge a repository that is not one.
Three of them are in that position: `check_no_fixtures` lists paths through `git ls-files`,
`check_staged` reads the index, and `check_hero_current` compares two commits.

Those three get a clone now, and everything else keeps the cheaper copy. The run is still under 70
seconds, which is why the split exists: cloning for all 29 cases took the harness past two minutes and
into the command timeout.

None of the three has a case yet. A clone gives them a tree they can judge, but each needs a mutation
aimed at what it reads - a committed file changed and left unstaged for `check_staged`, two commits for
`check_hero_current` - and those are the next pieces of work rather than something to bolt on at the end
of a run.

    guards fail when broken: 29 of 65 guard(s) have a case (floor 29) ... 33 have no case yet

## 1.1.267 - 2026-12-31

**A guard whose sentence says "the table" and a probe that changed the prose above it**

`check_limits_backed` reads the README's limits table: each row names the test or script that makes the
limit true, and the guard fails when a named script is not in the repository. The first probe renamed
`scripts/check_bounds.py` in the paragraph above the table, and the guard correctly passed - that
paragraph is not the claim. Aimed at the table row, it fails:

    FAIL 'Every bound the code applies is listed' names scripts/check_bounds_gone.py, which is not in this repository

The case finds whichever row cites a script and renames that one, so it does not go stale when the table
is rewritten.

    guards fail when broken: 29 of 65 guard(s) have a case (floor 29) ... 33 have no case yet

That is the fourth clean probe tonight that was aimed at the wrong sentence, and the tally is now worth
stating plainly: five probes that looked like weak guards, one of which was real. The default when a probe
passes is that the probe is wrong, and the only way to settle it is to read the guard's sentence and aim
at exactly its subject.

## 1.1.266 - 2026-12-31

**A guard I twice called clean was clean because my mutations were aimed wrong**

`check_scores_dated` passed two probes and I had it down as undecided. The third probe settled it: strip
the build from a score row ("2026-12-30, build 1.1.167" becomes "2026-12-30") and it fails, and so does
stripping the date. The first two mutations changed a score value and a row's formatting, neither of
which is the claim - "every score is dated and names the build it measured". The case derives the row it
breaks from whatever the file says, so a new build number does not make it stale.

    guards fail when broken: 28 of 65 guard(s) have a case (floor 28) ... 34 have no case yet

That is the third time tonight a clean probe turned out to be my mutation rather than the guard, which is
why the harness refuses a mutation that did not change the bytes and why each case has to make the guard
say its own words rather than merely exit non-zero.

## 1.1.265 - 2026-12-31

**Two more guards have been seen failing, one of them in a browser**

`check_page_citations` (the landing page's spot check changed from "10 of 10" to "11 of 10", which is
not what the committed spot-check file says) and `check_lazy_captures` (a below-the-fold capture made
`loading="eager"`, so a reader on a phone downloads a picture they may never reach - it reports 4
problems across 4 images at 2 widths).

    guards fail when broken: 27 of 65 guard(s) have a case (floor 27) ... 35 have no case yet

`check_lazy_captures` is the first browser case in the harness, and the harness stays under 70 seconds
with it. Three probes came back clean and are left alone: `check_no_fixtures` (the mutation did not
apply - the field I aimed at is not in that case file), `check_limits_backed` (renaming a cited script in
prose is not a claim it reads) and `check_bench_split` (appending a blank line to `rows.csv` changes no
number it derives).

## 1.1.264 - 2026-12-31

**The clean half of every case, checked rather than assumed**

1.1.263 found that the harness was letting a guard resolve its own tree, and that fix raised the question
it should raise: the *clean* half of a case - "the guard passes the unmodified copy" - could have been
true because the guard was reading the real repository and never looked at the copy at all. A guard that
never ran is indistinguishable from a guard that passed.

So the harness prints it now. `--verbose` gives one line per case, and the run is the answer:

    check_case_value_types.py        pointed_at_copy=True  clean_exit=0 broken_exit=1 says_it=True
    check_input_bounds.py            pointed_at_copy=True  clean_exit=0 broken_exit=1 says_it=True
    check_bounds.py                  pointed_at_copy=False clean_exit=0 broken_exit=2 says_it=True
    ... 25 lines, one per case

All 25 clean halves pass, all 25 mutations are rejected with the guard's own words, and the two guards
that accept `--root` are both pointed at the copy. `check_bounds` exits 2 rather than 1 because a
malformed registry is "cannot decide", which is the right code for it.

## 1.1.263 - 2026-12-31

**The harness was running some guards against the wrong tree**

`check_case_value_types` refused a mutation when it was given `--root` and passed the same mutation
without it, and the difference is the whole finding: a guard left to work out which tree it is reading
from its own `__file__` or the working directory can be looking somewhere other than the copy that was
broken. The harness points every guard that accepts `--root` at the copy now, and a test holds the argv
it builds.

Two of my own mistakes on the way to that, both recorded because both are the kind that look like a
guard being weak:

  * the first probe mutated `cases/example-com.json` in a copy and ran the guard with no `--root`, so the
    pass proved nothing about the mutation;
  * the second attempt built the replacement with `re.subn`'s template syntax, so `\'` arrived as a
    literal backslash and the JSON held `{\'listed\': True}` - not Python source, so the guard was
    right to pass it.

The guard was correct both times. Its case is in the harness now, and the line is

    guards fail when broken: 25 of 65 guard(s) have a case (floor 25) ... 37 have no case yet

1 test. Tests 448 -> 449.

## 1.1.262 - 2026-12-30

**A deploy that failed on GitHub's side, recorded rather than retried silently**

`pages build and deployment` failed for `bb3bb62` (1.1.261) at the deploy step, after the Jekyll build and
the artifact upload both succeeded. The log says what it was:

    Creating Pages deployment failed
    HttpError: other side closed
        at createPagesDeployment (.../api-client.js:125:1)

That is the runner losing its connection to the Pages API, not a fault in the tree: the same commit
built, uploaded and passed every check, and the served page stayed on 1.1.260 until the next push
re-triggered a deploy. The token this lane pushes with cannot re-run a workflow - `POST
/repos/.../actions/runs/<id>/rerun-failed-jobs` answers 403 "Resource not accessible by personal access
token" - so the remedy is the next push, which is this one.

Recorded here because a deploy that failed for a reason outside the repository looks exactly like a
deploy that failed for a reason inside it until somebody reads the log, and the next reader should not
have to read it again.

## 1.1.261 - 2026-12-30

**One more guard has been seen failing**

`check_input_bounds` compares the read bound the page enforces (`app.js`'s `READ_LIMIT`) with the bound
the README states, and with the other three copies of it. Moving the constant by one character makes it
name both numbers. The case derives the new value from whatever the constant currently is, so it does not
go stale the first time the bound changes.

    guards fail when broken: 24 of 65 guard(s) have a case (floor 24) ... 38 have no case yet

## 1.1.260 - 2026-12-30

**One more guard has been seen failing**

`check_evidence_table` compares every row of the landing page's evidence table against the case file it
claims to come from, cell for cell. Renaming one field in the page (`rdap.found` to `rdap.foundx`) makes
it report a problem and say how many rows it compared, which is the difference between a guard that
looked and a guard that counted.

    guards fail when broken: 23 of 65 guard(s) have a case (floor 23) ... 39 have no case yet

Three probes came back clean and are left alone: `check_value_rendering` (a label's case changed in
`app.js` - it compares the surfaces a reader takes away, not the page's own capitalisation),
`check_generator_fixtures` and `check_cli_page_parity` (both refused the mutation because the string I
aimed at is not in the file any more, which is a probe that modelled the wrong thing rather than a guard
that missed the fault).

## 1.1.259 - 2026-12-30

**Three more guards have been seen failing, and the Windows leg is green**

`check_page_limits` (the console told a visitor "at most ten indicators" while `extract.js` caps at 10 -
the mutation says twelve and the guard names both numbers), `check_asset_versions` (an asset token in a
page made stale against the file it loads) and `check_no_break_rules` (a `white-space: nowrap` rule
removed from the stylesheet).

    guards fail when broken: 22 of 65 guard(s) have a case (floor 22) ... 40 have no case yet

And the platform that found the `relpath` fault has confirmed the fix: `cross-platform` on `bf5b80e` and
on `9e4c237` both completed success, `windows-latest` included, with `post-deploy` and `pages build and
deployment` green on the same commits. The two reds stay in the history.

One probe came back clean and is left alone: `check_scores_dated` passed when a score row's date was
changed, because it checks that every row is dated and names a build, not that the date is the build's
date. Whether it should check the latter is a question about the guard's claim, not a case.

## 1.1.258 - 2026-12-30

**Three more guards have been seen failing**

`check_no_tmp_paths` (a literal `/tmp` path added to a guard - the fault that turned two CI legs red
earlier tonight), `check_list_markup` (a `<figure>` as a direct child of a `<ul>`, which is what
Lighthouse named on 1.1.162) and `check_same_phrases` (the page saying "undefined" where the command
line says "no band in the file"). Each passes the unmodified copy and rejects its own mutation with its
own words.

    guards fail when broken: 19 of 65 guard(s) have a case (floor 19) ... 43 have no case yet

Two probes came back clean and are left alone rather than forced: `check_stage_names` passed when a
display label in the page was changed (`not_checked` to `not-checked`), and
`check_no_write_flag_without_writing` passed when a `--write` string was renamed in a message rather than
in the flag. Neither mutation is the fault those guards describe, so neither is a case yet - the same
distinction that produced the one retraction tonight.

## 1.1.257 - 2026-12-30

**Two reds on windows-latest, both mine, both in a test I wrote an hour earlier**

1.1.255 and 1.1.256 went red on `windows-latest / python 3.12` and green everywhere else. The cause is
one line in the guard I widened in 1.1.255: `scan()` called `os.path.relpath(path, ROOT)`, and on
Windows a path on another drive has no relative form - it raises `ValueError: path is on mount 'C:',
start on mount 'D:'`. The four tests that call `scan()` with a file in a temp directory hit it, and the
guard that names a credential read crashed before it could name one.

The tests found a real defect, which is what they were for, and the defect was in the code under them
rather than in the test. `scan()` names the file it cannot place now - the path itself, not a relative
one - and a test simulates the Windows failure by making `relpath` raise, because on Linux every path
has a relative form and the case cannot otherwise be reproduced here.

1 test. Tests 447 -> 448.

Both reds stay in the history. They were reported as red at the time and they are fixed at this commit,
not rewritten.

## 1.1.256 - 2026-12-30

**A list of phrasings always misses the next wording**

`check_no_silent_skips.py` looks for a check that prints "I did not decide" and then exits 0, which is
the vacuous pass in its most direct form. It carried a tuple of the sentences that count - "cannot
decide", "nothing was measured", "nothing was checked" and six more - and on 30 December the new
"cannot decide" message in `check_bounds` said "nothing was decided", which is not one of them. A guard
that printed it and returned 0 would have passed the check that exists to catch exactly that. A probe
that made it return 0 did pass.

The shape is matched now, not the sentence: "nothing was" or "nothing is" followed by a verb that means
the check did not decide - decided, measured, compared, pressed, driven, checked, read, examined,
verified, counted. The verb list matters in both directions: `check_test_count` prints "nothing was
stale" when its rewrite found nothing to do, and that is a pass, so a bare "nothing was ..." pattern
would have made every run red.

The count moved with it, which is the evidence the shape reached further than the list: 57
did-not-decide messages before, 63 now.

    guards fail when broken: 16 of 65 guard(s) have a case (floor 16) ... 46 have no case yet

Two more guards have cases: `check_no_silent_skips` itself (the mutation above) and `check_assets` (an
image reference that is not on disk).

4 tests. Tests 443 -> 447.

## 1.1.255 - 2026-12-30

**A guard whose name promised more than its scope delivered**

`check_no_credentials.py` opens with "No credential is read anywhere, which is what 'no paid service'
rests on", and until tonight it scanned `ioctrace/` only. The pages load seven scripts from the
repository root, and a token read in `app.js` would have been outside the check that says no token is
read anywhere. A probe appended `var apiKey = 'abcdef123456';` to `app.js` and the guard passed.

The scope is the shipped scripts now, with the shapes a page can use: a secret-shaped variable holding
a literal, a secret-shaped key in local or session storage, and the header and query patterns it already
knew. If no shipped script is found the guard says it cannot decide rather than passing over nothing. Its
pass line says both counts: "16 module(s) in ioctrace/ and 7 shipped script(s) read no key, token or
account".

5 tests, and a case in the harness - appending the literal to `app.js` must make it say "whose name says
it is a credential".

The other open probe is settled the other way, and recorded so nobody re-opens it: `check_theme` passing
when a colour token is renamed is correct. It claims the control, its persistence, the contrast measured
in the browser, and that no dark surface is lighter than the dark ground - not that every token is used.
A rename is a fault it never claimed, and the probe modelled the wrong thing.

    guards fail when broken: 14 of 65 guard(s) have a case (floor 14) ... 48 have no case yet

5 tests. Tests 438 -> 443.

## 1.1.254 - 2026-12-30

**Two more guards have been seen failing**

`check_version` (the version in `ioctrace/__init__.py` changed to 9.9.9 while the other three places
still said 1.1.253) and `check_no_telemetry` (a `fetch` to a host that is not one of the sources the
project names) now have cases. Both pass the unmodified copy and reject their own mutation with their
own words.

    guards fail when broken: 13 of 65 guard(s) have a case (floor 13) ... 49 have no case yet

Two probes came back clean and are recorded as undecided rather than fixed: `check_theme` passes when a
colour token is renamed, and `check_no_credentials` passes when a string shaped like a GitHub token is
appended to `app.js`. Both may be correct scopes - `check_theme` checks the control and its behaviour
cases rather than the palette, and `check_no_credentials` reads the Python modules and says so - but
"may be" is not a decision, and tonight's one retraction came from assuming a clean probe meant a weak
guard. Each gets read before either is called a finding.

## 1.1.253 - 2026-12-30

**A misspelled key used to switch a check off without saying so**

`scripts/check_all.json` declares one profile, `ci`, whose `exclude` names the guard that cannot run
against a checkout. A probe for the guards-fail harness renamed that key to `excluded` and
`check_exclusion_route.py` passed: it examined no exclusion, checked no route, and printed "0
exclusion(s) in 1 profile(s), each with a reason and a workflow that exists and runs the guard". A
sentence about every exclusion, over a file that had none.

An unknown key in a profile is a problem now, because the only thing this file can mean by a key the
guard does not read is a typo. The keys it reads are `exclude` and `note`; anything else is named:

    profile 'ci': 'excluded' is not a key this guard reads, so anything meant by it is not being checked

Two cases joined the harness with it, and a third guard as well: `check_phone_layout` (a landing page
whose viewport meta is renamed, 44 problems across 399 items at 390px) and `check_exclusion_route` (the
typo above). The line is

    guards fail when broken: 11 of 65 guard(s) have a case (floor 11) ... 51 have no case yet

2 tests. Tests 436 -> 438.

## 1.1.252 - 2026-12-30

**A correction, and the case that proves it**

1.1.250's changelog said `check_workflow_steps` "passes a mutation that removes `rc=0` from the
post-deploy workflow, so it does not check what its name suggests". That was wrong, and the fault was in
the probe, not the guard. Removing `rc=0` leaves `true` on its own line followed by
`python3 scripts/check_live.py || rc=$?`, which is still the safe shape: `||` exempts the line from
`bash -e`. The guard passed because the workflow was still correct.

The guard does what its pass line says. Its case now turns `|| rc=$?` into `; rc=$?` - the shape it
exists for - and requires it to say "reads a status after a bare command under bash -e". That mutation
has to skip comment lines: the workflow explains the fault in a comment above the step, and the first
version of the case mutated the explanation and the guard, correctly, passed.

The census is pinned against a name collision too, because this repository has the pair that exposes it.
Cases are matched by exact filename, never by stem, so `check_page_complete.py` cannot count
`check_page_weight.py` as covered; two tests hold that - one asks which of the two a single case covers,
the other requires every case key to be a guard that exists.

    guards fail when broken: 9 of 65 guard(s) have a case (floor 9) ... 53 have no case yet

2 tests. Tests 434 -> 436.

## 1.1.251 - 2026-12-30

**A malformed bounds registry is judged, not crashed on**

`check_bounds.py` died with `KeyError: 'id'` when an entry in `bounds.json` had no id. That was found by
a probe for the guards-fail harness, not by a user, and it is the same class as the rest of tonight: a
guard that raises on the file it was meant to judge decides nothing, and a traceback in a gate reads as
a red for the wrong reason while naming neither the entry nor what is wrong with it.

The registry's shape is one function now, `malformed(entries)`, which names the entry by position, says
what it lacks, and covers the three shapes a hand edit produces: an entry with no id, a claim with only
one of `file` and `match`, and a registry that is not a list at all. `main()` prints each one and exits
2 - cannot decide, which is not a pass - instead of raising.

It has its own case in the guards-fail harness, so it cannot regress quietly:

    guards fail when broken: 8 of 65 guard(s) have a case (floor 8) ... 54 have no case yet

4 tests. Tests 430 -> 434.

## 1.1.250 - 2026-12-30

**Four more guards have been seen failing**

The harness from 1.1.249 had three cases. It has seven now: `check_source_count` (a README stating 13
sources where the code has 12), `check_page_weight` (a landing page stating a weight its files do not
weigh), `check_hero_stamp` (a capture date that is not the committed run's), and `check_build` (a served
file one comment longer than the hash in `build.json`). Each one passes the unmodified copy and rejects
its own mutation with its own words:

    guards fail when broken: 7 of 65 guard(s) have a case (floor 7) ... 55 have no case yet

The floor went from 3 to 7 with them, so it cannot fall back. One of the four cases had to be derived
rather than typed: the test-count mutation names no number, because the number grows every release and a
fixture that names one stops testing anything the first time it moves. That is the same rule the other
fixtures in this repository follow, applied to a mutation.

Two things the probe found and this release does not fix, recorded so they are not lost: `check_bounds`
crashes with a `KeyError` when `bounds.json` carries an entry without its `id` - a guard should say what
is malformed and exit non-zero, not raise - and a mutation that removes `rc=0` from the post-deploy
workflow leaves `check_workflow_steps` passing, so that guard does not check what its name suggests.
Both are cases to add, and the first is a bug.

## 1.1.249 - 2026-12-30

**A harness that breaks the tree on purpose, because a guard nobody has seen fail is not a guard**

1.1.248 proved by hand that four guards can fail. This is the general form. `scripts/check_guards_fail.py`
copies every tracked file into a temporary directory, runs a guard there and requires it to pass; then
mutates one file through `scripts/mutation.py` - which refuses unless the bytes really changed - and
requires the guard to exit non-zero and to say the words that explain what it found. A guard that passes
the mutated tree fails the harness; so does one that fails the clean copy, because then its rejection
proves nothing about the mutation; so does one whose failure line does not name the fault.

Three guards have cases today - `check_page_complete` (a page missing `</html>`), `check_type_scale` (a
size step that is not a pixel value), `check_test_count` (a README stating a count the suite does not
run) - and the line every run prints is the ratchet:

    guards fail when broken: 3 of 65 guard(s) have a case (floor 3) ... 59 have no case yet

The floor is what must not fall. 59 guards are still proved only by their own green run on a tree that
is not broken, and the number is printed rather than implied, so the gap cannot quietly stop being
mentioned. Three guards are named with the reason they cannot have a case here: `check_hero_current`
compares two commits and needs the repository's history, `check_staged` reads its own git index, and
`check_all` is the runner.

3 tests hold the harness itself: a guard that always exits 0 must be reported as passing a tree it should
reject, a guard that fails before the mutation must be reported as proving nothing, and an honest guard
must pass with the ratchet printed.

Tests 427 -> 430.

## 1.1.248 - 2026-12-30

**The verdicts had never run, only the functions under them**

Yesterday's two releases added the code that proves writers work: `atomic_io` replacing every in-place
write, `check_page_complete` holding the rule, and `check_test_count --write` reading back what it wrote.
All of it was tested at the level of its parts and none of it at the level of its verdicts. `trace`
over the suite found what no test had executed:

- `check_page_complete.main()` had never returned 2 and never returned 1. The "cannot decide, no page was
  found" branch and the branch that prints `FAIL` and exits non-zero were both dead in the test suite -
  the functions they call were covered, the wiring that turns a problem into a non-zero exit was not.
- `atomic_io` had two dead branches: the directory fsync that cannot open the folder (best effort, must
  not fail a landed write) and the cleanup that cannot remove the temporary file (must not hide the error
  that stopped the write).
- `check_test_count`'s `--write` path had never run under a test at all, which is why the `.group(1)` bug
  in it survived until it crashed on a real stale page yesterday. The rewrite-and-verify logic is
  `write_all(count) -> (changed, stale)` now, and `main()` is tested through its own exit codes.

Every one of these is now covered and mutation-tested on copies under `/tmp`: a no-page tree that reports
success, a problems branch that returns 0, a folder fsync that fails the write, a cleanup that hides the
real error, a stale verdict that never fires, and a rewriter that reports nothing changed are each caught
by exactly one test. `trace` reports zero unexecuted lines in `atomic_io.py` and only the `__main__` guard
in `check_page_complete.py`.

The larger finding is that this is a family, not three files. Every guard here has a failure path that
only runs when the tree is broken, and the suite runs against a tree that is not. `check_generators_fail`
already holds that shape for the 44 generator cases - 43 must fail, 1 must pass. A harness with the same
shape for the guards themselves is the next piece of work, and it is the thing that would have caught
yesterday's bug before it shipped.

6 tests, both directions mutation-tested. Tests 416 -> 424.

**And the guard that checks staging was blind to it too.** `--intends-all` built its list from
`git diff HEAD --name-only`, which consults the same stat cache, so the same-size fixture was left out of
the list the guard then examined - the guard looked at everything except the file that had drifted. It
hashes every tracked file against its index blob now and adds whatever differs to the list, which is the
comparison bare mode already made; on the real tree it immediately named the fixture that four releases
of `git add` had skipped. Three tests, and the comparison is mutation-tested by making it report nothing.

Tests 424 -> 427.

## 1.1.247 - 2026-12-30

**Every size on the pages is a declared step, and the headline stagger finally runs**

The landing page rendered seven sizes typed into forty rules with no declaration anywhere: the scale was
the sum of what each rule happened to say. The steps are custom properties now - `--fs-13` and its
neighbours - declared once in `style.css` and once in the landing page's own `<style>`, because that page
carries its styles rather than linking the console's. Every `font-size` on both pages is one of those
steps or a relative unit. Values are unchanged: 817 visible elements, and the computed font-size
distribution is identical before and after (13px 395, 16px 242, 14px 134, 20px 17, 48px 13, 24px 9, 12px 7).

The first attempt at that got it wrong in a way only a measurement catches: the tokens went into
`style.css`, which the landing page does not link, so every `var()` resolved to nothing and the page
rendered at the browser default - the 16px count jumped from 242 to 728 in the before-and-after probe.
`scripts/check_type_scale.py` now fails if the two token blocks drift, if any size is a literal, or if the
stylesheet declares none.

The headline stagger had never run. The script that wraps the headline's words bailed on any `h1` whose
innerHTML contained a tag, and this page's headline carries a `<br>` and an `<em>` - so the effect was
declared and invisible, with nothing marking it as not running. It walks the text nodes now and leaves the
markup where it is: 10 wrapped words and delays of 0s, 0.024s, 0.048s on the served page, where the same
probe found zero wrapped words before. The two hero pictures are re-captured from the changed layout rather
than excused with a no-change note, and the landing page's weight is re-recorded.

The scroll-linked motion on the page is `mech.js` moving the mechanisms HUD's stage marker as rows reach
the line. It is a scroll-linked indicator, not content motion, and it is described as one.

5 tests for the type-scale guard, both rules mutation-tested. Tests 409 -> 414.

**And the fixture git stopped noticing.** `tests/browser/console_drive.html` carries the console's asset
token, `?v=` plus eight hex digits, rewritten by the stamping step on every release. Eight hex digits is
the same length every time and the rewrite lands in the same second as the previous one, so git's stat
cache - same size, same mtime - kept the old blob and `git status` called the file clean. It had been
carrying the 1.1.243 token through four releases. `tests/test_worktree.py` caught it, because that test
compares content and not the status output; `git add` did not, because it trusted the same cached entry.
The fix here is `git update-index --cacheinfo` with the blob hashed from the file. The fixture is one file
and the trap is general, so the note lives here rather than nowhere.

## 1.1.246 - 2026-12-30

**`--write` reads back every file it wrote, and fails when a place it read is still stale**

1.1.244 shipped a README whose test badge still said 390 while the suite ran 405, and the guard caught it
in CI. The remedy is the one thing nobody checks, because the guard that would catch it is the guard that
just ran: `--write` rewrote the places it knew about, reported success, and one of the places it reads had
not moved.

It prints what it changed by path now - `written: README.md` - and reads every file back after writing it.
If a place this guard reads is still stale, the run names it and exits 1: "STILL STALE after --write: ...
the rewriter did not reach every place this guard reads, so its own remedy is incomplete". A writer that
verifies its own output is the only way a remedy stops being a second thing that can be wrong.

Reproduced before fixing, as asked: a stale badge planted in the README, one `--write`, and the badge is
409 again with `written: README.md` naming the file that moved. What is still not established is which
state at 1.1.244 left the badge behind - the same command fixes it now from the same starting point - so
that is recorded as unexplained rather than explained away. Tests 409 -> 409.

## 1.1.245 - 2026-12-30

**The source-health figure carries its denominator, and the two counts explain themselves**

The record held 115 and no denominator: "115 source errors across 75 indicators" reads as a rate, and a
hub page printing the 115 alone reads as one. The same capture also holds 100 failed source requests out of
479 asked, in its per-source table, so the record supports a denominator for that number and not for the
115 - and inventing one for the 115 to make the row look complete is exactly what must not happen.

The sentence is built once, in `bench/source_health.py`, and both generated surfaces read it: "115
collector error events across 75 indicators; 70 hit at least one; 100 of 479 source requests failed
(20.9%)". The page's hand-written sentence says the same, and the method note in `summary.json` - and in
the generator that writes it - now explains why the two counts differ: the per-row column counts a retry
attempt as its own event, the per-source table counts one failure per source per indicator, and the
15-event difference is retries and deadline abandonments. Two counts of nearly the same thing differing
without an explanation is what a reader uses to dismiss both.

4 tests, and removing the denominator turns two of them red. Tests 405 -> 409.

## 1.1.244 - 2026-12-30

**Every writer of a page or a JSON a page reads goes through one atomic write**

A page written with a plain `open(path, "w")` is truncated and then filled. A run killed between those
two leaves a prefix of the new text: a file that still draws its header and has lost its footer and its
console script. That is plausible-but-wrong rather than obviously broken, so it ships - beaconhunter
measured it on 30 December across five rounds, five of five in-place writes leaving a prefix and five of
five temp-then-replace writes intact, and found its own `docs/index.html` at 0 bytes.

`scripts/atomic_io.py` is the one way a writer here replaces a file now: the text goes to a temporary
file beside the target, is flushed and fsynced, and is moved on with `os.replace`, which is atomic within
a filesystem. A failure before the replace leaves the old file untouched and removes the temporary. Twelve
writers go through it - `render_page`, `stamp_assets`, `stamp_build`, `render_bounds`, `render_figures`,
`render_screenshots`, `check_test_count`, `check_page_weight`, `render_facts`, `render_readme`,
`derive` and `measure` - which between them write the pages, `build.json`, `results/figures.json`,
`docs/img/screenshots.json`, `FACTS.md`, `README.md`, `BOUNDS.md`, `results/page_weight.json` and the
measurement JSON and CSV. No plain in-place text write is left in any of them.

`scripts/check_page_complete.py` holds both halves: every page ends with `</html>`, ends with a newline
and is above a 2000-byte floor, and every declared writer imports `atomic_io` and holds no in-place text
write. The floor catches the empty and near-empty states; the closing tag catches the truncated one, which
a size floor alone would miss on a 40 KB page that lost its last 8 KB. 15 new tests across the two files,
and each rule mutation-tested - the closing-tag check and the in-place rule each turn one red.

Also in this release: the console's page-weight budget rose from 200000 to 202000 bytes because the
ticket line moved into `batch.js` beside `csvLines`, with the reason recorded in `scripts/page_weight.json`.
Tests 390 -> 405.

## 1.1.243 - 2026-12-30

**The ticket line lives beside the CSV, and says "no answer" for a row nothing was asked about**

The ticket line the copy button produces was built inside `app.js`, where no test could reach it, so
1.1.242 fixed the CSV and left this printing `0/100 NO SIGNAL` for a row whose verdict is no result. Two
shapes of one claim, one of them proved and one not, is how they drift. It is in `batch.js` beside
`csvLines` now, one definition, and `app.js` calls it.

A no-answer row reads "no answer - nothing was asked, so there is no score"; a scored row is unchanged,
and a skipped row still says why it was not queried. `tests/ticket_test.js` holds all three plus the top
signal and the failed-request count, and the JavaScript suite is 9 files where it was 8. Removing the
no-answer branch turns one red. The CSV test from 1.1.242 and this one are now beside each other, which is
the point: the next change to either has to face both.

`check_replay_claim` caught the ticket change on its first run, which is what a guard is for, and it was
holding the wrong rule: "the ticket line carries its score" is false for a row with no score. It holds
both directions now - a no-answer row must leave the score cell empty, state `no answer` as its band, say
so in the ticket line and state no `/100` there; a scored row must carry its score in both. A row stored
by an older build carries no `no_answer` flag, so the guard reads the same statement the scorer makes:
no field in the basis means no source answered. Proved by putting the stored score back in the CSV, which
turns the guard red, and by the run that found it.

## 1.1.242 - 2026-12-30

**The CSV export states "no answer" for a row nothing was asked about**

The page's card prints an em dash and "no answer" when a verdict is no result - a hash, where no keyless
source is asked at all. The batch CSV printed the row's stored score and band, so a hash arrived in a
spreadsheet as `0,no_signal`: a clean verdict, in the file an analyst opens in Excel, for an indicator
nothing was asked about. The report and the terminal were fixed in 1.1.241; this is the export.

A done row whose verdict is no-answer now leaves the score cell empty and states `no answer` in the band
column, and a scored row is unchanged. Four assertions in `tests/csv_test.js`, two of them for the scored
row so the change cannot blank a verdict that exists; putting the stored band back turns one red. Tests
390 -> 390 - the count is Python tests, and this one is a JavaScript case.

The ticket line the copy button produces still prints `0/100 NO SIGNAL` for such a row. It is not fixed
here because it cannot be proved quickly: the line is built inside `app.js`, nothing exports it, and the
only thing that reads it is a browser driving the copy button, which the committed batch does not do for
a no-answer row. Moving it into `batch.js` beside the CSV, where a test can reach it, is the next step.

## 1.1.241 - 2026-12-30

**A verdict of "no result" is not a score of zero in the report or the terminal**

The page has said so since it grew the no-answer note: an em dash where the score goes and "no answer"
where the band goes. The terminal and the Markdown report went on opening with "VERDICT 0/100 band: NO
SIGNAL" and "**Verdict:** 0/100, band **no_signal**" directly above a sentence saying nothing was asked -
a clean-looking headline over its own contradiction. Found by enriching a hash, where no keyless source
is asked at all, and reading the report it wrote.

Both surfaces state it now: "VERDICT no result (no source answered, so there is no score to state)" and
"**Verdict:** no result - no source answered, so there is no score to state". A real verdict still states
its score and band. 4 tests: the terminal and the report for a no-answer verdict, and both again for a
real one, so the change cannot quietly blank a score that exists. Mutation-tested: each surface's branch
removed in turn turns one test red. Tests 386 -> 390.

## 1.1.240 - 2026-12-30

**A tampered case has to differ from the one it came from**

`check_replay_claim` builds a copy of a case with its stored score raised by five and requires the page
and the command line to notice. `min(100, score + 5)` cannot raise a case that already scores 100, so for
such a case the "tampered" copy is the original - and the guard would be asked to notice a change that
was never made, which reads as a guard that caught something when it was handed nothing to catch. The
same shape was in the batch path, and there it was worse: the first scored row was raised, so a batch
whose first row scored 100 left the tamper a no-op while later rows could have been raised.

Both refuse now rather than proceeding with an unmodified copy: a case at the ceiling stops the run
naming its score, and the batch path takes the first row that can actually be raised, or stops naming how
many scored rows it found and that all of them are at 100. 6 tests, including both refusals and the row
that is chosen when the first one cannot be raised; putting the first scored row back turns one red.
Tests 380 -> 386.

## 1.1.239 - 2026-12-30

**The hover guard samples a settled state instead of a fixed moment**

`check_cta_hover` read each state 0.45 s after the pointer moved. That is a race by construction: too
short on a loaded runner, where the transition has not finished and the guard reports a control that
answers no pointer, and needlessly slow on a quiet one. It is the shape that would explain the cta-hover
case failing once in CI at 1.1.234 and passing at 1.1.238 with no change to the guard - which is the
kind of red that teaches people to re-run a job.

Each state is now read through `_settle`, which polls the computed style until it stops changing and
returns the settled value, with a two-second ceiling. It does not widen what the guard accepts: a
control that never changes settles on its resting value and is still reported. Both directions were run
in a browser: on the real page the guard passes in 28.6 s, faster than the 40 s it took with fixed
sleeps, and on a copy whose hover rules are neutralised in its own inline styles it exits 1 with four
problems naming the state that gave it away. 4 tests hold the shape - no fixed sleep before sampling,
all five state reads through `_settle`, a ceiling so a dead control cannot hang the run - and taking one
read back out of `_settle` turns one red. Tests 376 -> 380.

## 1.1.238 - 2026-12-30

**A guard for the workflow shape that failed twice in one night**

`python3 scripts/check_live.py; rc=$?` ends a `run:` step on the non-zero exit before `rc` is read,
because GitHub runs those blocks under `bash -e`. A retry loop written that way runs once and gives up,
which is a false red generator - and it happened in `post-deploy.yml` on its first real run and in
`nightly.yml` an hour earlier, which would have failed every night for the deploy's timing.

`scripts/check_workflow_steps.py` reads every `run:` block in every workflow and fails on either shape:
a command followed on the same line by `; rc=$?`, and a bare `rc=$?` on a line of its own. It reads the
workflow text rather than importing YAML, so it needs nothing installed on a runner. 92 lines of run
blocks in 3 workflows, every status read in a way that survives `-e`. 8 tests hold both shapes and both
repairs, and that only `run:` blocks are read at all. Mutation-tested: each rule removed in turn turns
one test red. Tests 368 -> 376.

## 1.1.237 - 2026-12-30

**The retry loop reads the status without `bash -e` ending the step first**

The post-deploy job fired on the push - the trigger works - and failed on its first real run with
`unverified: GitHub Pages last deployed d1a805e, this checkout is 53d4c7a`. The message was right and
the loop was wrong: a GitHub `run:` step executes under `bash -e`, so `python3 scripts/check_live.py;
rc=$?` ended the step on the non-zero exit before `rc` was ever read. The retry that exists to wait for
a deploy that is seconds behind ran once and gave up, which is the false red the whole exclusion is
meant to avoid.

Both workflows read the status with `rc=0` then `python3 scripts/check_live.py || rc=$?` now, which is
exempt from `-e`, and the comment beside it says why. The same fault was in `nightly.yml`'s wait step,
written the same way an hour earlier, and it would have failed the nightly for the deploy's timing every
night.

Found by running the job rather than by reading it: the same line works in a shell without `-e`, which
is how it passed here and failed there. A guard for the shape - a step that reads `$?` after a bare
command - is the next thing to add, and is not in this release. Tests 368 -> 368.

## 1.1.236 - 2026-12-30

**The post-deploy job runs on the push, and a case that fails on a clean artefact says why**

The post-deploy workflow was written with `on: workflow_run` for the "pages build and deployment"
workflow. It never fired: the workflow was registered in the same minute as the deployment it should
have followed, and two further pushes and their deployments produced no run of it at all. A trigger that
has to be watched to know whether it works is not a mechanism, so the job runs on the push itself, the
same event `cross-platform` runs on, and waits up to five minutes for the deploy to catch up - which is
exactly what the exclusion says it cannot do inside the push build. Exit 1 is still a contradiction and
still fails at once; a run that never decides still fails, naming that.

`check_generators_fail` reported a case as "already fails on the artefact as committed" without saying
what the guard said. On 30 December the cta-hover case failed that way in CI at 569c787 and passed here
a minute later, and the log held no reason at all. The message now quotes the guard's own last line,
proved with a probe guard that prints and exits 1: the message ends "it said the guard said this line
and stopped".

CI at 1.1.234, stated either way: run 52760737389 is red - ten jobs green, `generator cases 1-8` failed
on that cta-hover case, which is why the message above exists. The next wake reads the guard's own line
on the next occurrence instead of guessing. Tests 368 -> 368.

## 1.1.235 - 2026-12-30

**A scheduled full gate behind the post-deploy trigger, and a route where every named workflow counts**

The post-deploy workflow is the early mechanism: it runs `check_live` when the pages deployment
completes. A trigger that has to fire is a mechanism only once it has been seen to fire, and the first
one had not - the workflow was registered in the same minute as the deployment it should have followed,
so there was nothing to read yet. Resting the exclusion's route on an unobserved trigger is the same
promise the route made before.

`.github/workflows/nightly.yml` is the guarantee behind it: every night at 20:17 UTC it checks out main
and runs the whole gate with no profile, so every guard the CI profile excludes runs somewhere on a
schedule nobody has to remember. It waits for the served site to become this checkout first, retrying
for five minutes, because a nightly that ran a minute before an edge caught up would be red for the
deploy's timing - the same false red the exclusion exists to avoid.

The exclusion's route now names both workflows, and `check_exclusion_route` requires every workflow a
route names to exist and to run the guard. It used to accept one of them: a route naming two where only
one runs the guard is a route with a stale half, and deleting the half that works would leave the other
reading as coverage. 11 tests, two of them new - one where a route names two workflows and one does not
run the guard, one that the nightly workflow runs `check_all.py` with no profile at all, because a cron
that ran the CI profile would exclude the same guard and promise nothing. Mutation-tested: the
per-workflow requirement removed turns two tests red. Tests 366 -> 368.

## 1.1.234 - 2026-12-30

**The excluded guard has a workflow now, and the exclusion has to prove it**

`check_live` is excluded from the CI profile because a push build starts before the deploy finishes, so
it would fail for the deploy's timing rather than for the code. The route it was excluded *by* read
"the local runner and the deploy verification after each push", and nothing in the repository did that:
`cross-platform.yml` runs `check_all --profile ci`, the profile that excludes the guard, so the guard
ran only when a person remembered. The sentence was true of an intention and false of the repository.

`.github/workflows/post-deploy.yml` runs it now: it triggers when the `pages build and deployment`
workflow completes, checks out the commit that deployment published, and runs `check_live` against the
served site. Unverified - the edge and the deployment list lag a finished build by seconds - is
retried for up to eight attempts; a contradiction fails at once; a run that never decides fails naming
that. `check_live` also sends a token when the environment has one, because an unauthenticated API
call from a shared runner IP gets 60 requests an hour for the whole runner, which is how this job would
say "could not decide" every time.

`scripts/check_exclusion_route.py` makes the exclusion prove itself on every run: each exclusion must
name a guard that exists, a reason, and a route naming a workflow under `.github/workflows` that exists
and that runs the guard. Deleting the workflow, or dropping `check_live` from it, is a red build. 9 new
tests, and the real configuration is one of them. Mutation-tested: the "workflow runs the guard"
requirement removed, one test red; the "workflow exists" requirement removed, one error; and the old
habit route put back in the real configuration is reported as "the route names no workflow, so it is a
habit rather than a mechanism". CI now runs 21 checks, all of them run by the runner. Tests 357 -> 366.

## 1.1.233 - 2026-12-30

**An output flag with `--replay` is refused, not silently ignored**

`ioctrace --replay case.json --md report.md` exited 0 and wrote no file. The reader was left holding a
path to nothing, and a script that asked for `--json` got the comparison's prose instead. Found
reading the report surface: the Markdown file on disk looked like it had just been written and was a
stale report from an earlier run, which is how a flag that does nothing looks like a flag that worked.

A replay collects nothing, so there is no fresh case to write. `--md`, `--save` and `--json` are
refused with `--replay` now, naming the flag and what to do instead, the same way `--timeout` is
refused when the tool cannot honour it - and the refusal lives in one function so a second copy inside
`main()` cannot disagree with it. The help text says which flags need a fresh run.

5 new tests: each of the three flags is refused, a refused run writes no file, a plain replay still
runs, and the refusal is the one function `main()` asks. Mutation-tested: the refusal removed turns
three tests red, refusing only `--md` turns two red. Tests 352 -> 357.

## 1.1.232 - 2026-12-30

**The citation check reads every page a reader can open, and its excuses prove themselves**

`check_cited_sources` held two page names in its own source - `index.html` and `README.md` - so
`console.html` was never read: a result path cited only there could be absent from the repository and
nothing would say so. The pages are read from the tree now, every root page and document plus the
docs folder, and a tree with no pages fails rather than passing with nothing.

The three paths it excused as "generated" - `eval/results/scores.jsonl`, `bench/data/sweep.jsonl`,
`bench/data/sweep.json` - are cited by no page in the repository. The excuses had outlived the
sentences they were written for, which is worse than no excuse: an entry there covers nothing and
would cover the next untracked citation too. An exception now has to prove itself - still cited by a
page and still untracked - or the run fails naming it, and the list is empty because none of the three
was still doing any work. 8 pages read, 8 cited result paths, every one tracked.

9 new tests: the console page is read, history is not read as a page, a page added to a temp tree is
read, an excuse no page cites fails, an excuse for a tracked file fails, an excuse that is cited and
untracked is accepted, a tree with no pages fails, and `main()` reads what `pages()` returns rather
than a list of its own. Mutation-tested: the typed pair back inside `main()` turns two tests red.
Tests 343 -> 352.

## 1.1.231 - 2026-12-30

**The bounds scan reads every module the tool ships, not a list typed beside it**

`check_bounds` held 18 file names in its own source and skipped any of them that was not there.
`value_text.js` shipped in 1.1.222 with bounds of its own - it is the module that decides how a list
and an object are printed - and nothing scanned it, because nobody remembered to add it to the list.
Four more modules were outside the scan the same way: `ioctrace/__init__.py`, `ioctrace/__main__.py`,
`ioctrace/score.py` and `ioctrace/sources/__init__.py`. None of the five holds a bound-shaped line
today, which is why nothing had failed: the scan was reading 18 of the 23 files the tool ships.

The list is read from the tree now - the root browser scripts plus every module in the package - so a
module added next week is scanned without editing the guard. A source that is listed and not in the
tree stops the run instead of being skipped: a skipped file is a file whose bounds are silently not
accounted for, and a scan that quietly reads less is the fault this guard exists to catch. 136
bound-shaped lines in 23 files, 37 entries in bounds.json, every one claimed.

6 new tests: the module the typed list missed is scanned, every root script and package module is
read, a module added to a temp tree is picked up, tests and bench are not scanned, `hits()` reads what
`sources()` returns rather than a list of its own, and a listed-but-absent source stops the run.
Mutation-tested: a typed list inside `hits()` turns two tests red, skipping a missing source again
turns one red. Tests 337 -> 343.

## 1.1.230 - 2026-12-30

**The hero guard's pictures are read from the page, not typed into the guard**

`check_hero_stamp` held two picture paths in a list in its own source. That list is a list that goes
stale the day a picture is renamed or a third one is added to the card: the page would name a file
nobody checks, and the guard would keep passing on the two it still remembered. The pictures are read
from the page now - every `src` and `srcset` inside the `<picture>` whose alt text carries a
collection time - so a picture added to the card is examined without editing the guard, and one the
page names and that is missing fails with its own name.

A page that names no such picture fails rather than passing with nothing: an empty list used to mean
"nothing to check", which is the shape of a guard that cannot fail. A block that mentions a collection
time without a timestamp - the hash card's "its collection time" - is not this claim and is not
included, which is the difference between reading the page and pattern-matching the word.

`check_screenshots` already reads `docs/img` and the sidecar rather than naming pictures, so it needed
nothing. 7 new tests hold the derivation both ways: the real page yields its two pictures, a third one
in a `srcset` is picked up, a named-and-missing picture is a problem, an empty page fails, and a
timestamp-less mention is not a claim. Mutation-tested: putting the hand-typed list back turns two
tests red, letting the empty list pass turns one red. Tests 330 -> 337.

## 1.1.229 - 2026-12-30

**The row check reads the commit under test, not the one before it**

`check_readme_row_numbers` defaulted to `origin/main`. On a push to the base branch the
remote-tracking ref is the commit before this one, so a commit that fixes a stale README row was
checked against the row it had just fixed: the guard read the past and reported it as the present,
and the fix could never pass the check that reads it. The default is `HEAD` now, with the reason
beside it, and `--ref` still takes any commit a caller wants to ask about.

The same mistake sat one layer down: the README was read at the caller's ref while a source file in
this repository was always read at `origin/main`, so a row and the file it quotes could come from two
different commits. Both now come from one. A sibling repository is still read at the commit this
repository pins it at, never at the sibling's own `origin/main`, because a number checked against a
newer commit than the one drawn is stale in the way the pin exists to prevent; with no pin recorded
the fallback is `origin/main`, which is a drift question rather than a check and says so in a comment.

`check_svg_claims` already read at `HEAD` but told the operator `origin/main` when it could not
decide. A message that names a different ref from the one it read cannot be trusted about the thing
it just did, so it names `HEAD` now.

Both directions are held by 5 new tests in a real repository: the row and its source agree, then a
commit moves the source and leaves the row behind, then the next commit fixes the row. The fix passes
with the default, `origin/main` still reports the stale row, and the commit that left it stale is red
- without that third case a check that never failed would satisfy the other two. Both fixes are
mutation-tested: defaulting back to `origin/main` turns two tests red, pinning same-repository sources
back to `origin/main` turns two red. Tests 325 -> 330.

## 1.1.228 - 2026-12-30

**A mutation harness cannot run a guard against bytes it never broke**

A harness that mutates an artefact and then runs a guard is testing the guard only if the mutation
is in the bytes the guard reads. When it is not - the write went to another copy, a stamping step put
the original back, the transform matched nothing - the guard passes, the harness reports a clean
result, and the case proves nothing. The run looks exactly like a guard that noticed the fault, which
is how a mutation test that was never applied reads as coverage.

The write, the assertion that the bytes changed, and the assertion that they were put back now live
in one place, `scripts/mutation.py`, and a harness gets a mutated file through it or not at all:

    with mutation.mutated(path, lambda text: text.replace("308", "999")) as target:
        run_the_guard(target)

Inside the block the file holds the transform's bytes, read back from disk rather than trusted to the
write, because a text-mode write can normalise line endings and a mutation that only changed those is
not the fault the case means. Outside it the file is byte-for-byte what it was, or the helper stops
the run. A transform that returns the text it was given raises rather than running the guard, and it
puts the original back before it does, so a refused case cannot leave the tree mutated for whatever
runs next.

`check_generators_fail` now mutates its 44 cases through the helper instead of its own write and
restore, and a case whose transform changes nothing is reported as a case that could not break its
artefact rather than as a guard that noticed something. Proved end to end: a no-op case run against
the real mirror refuses with "the transform left every byte as it found it". Tests 315 -> 325, and
each of the helper's three checks is mutation-tested - drop the no-change refusal, the read-back, or
the restore verification and a test goes red.

## 1.1.227 - 2026-12-30

**The control guard prints what it read, and its one decision is a function with tests in both directions**

The ratchet landed in 1.1.226 with a drop direction nobody had seen fire. A mutation that removed a
control left the count at 25, and from outside that has two possible causes - the mutation never
reached the page the guard loads, or the count is not counting what the selector suggests - which
cannot be told apart by looking at the number. The guard now prints the file it resolved and loaded
on every run, with its size and modification time:

    console.html at 390px: read /workspace/ioctrace/console.html (11952 bytes, mtime 2026-12-30 17:41:25)

Enumerating the selector at 390 showed 30 elements matched and 25 counted, five skipped for
`display: none`, with the Enrich button third in the counted list - so the count was per-control all
along, and the earlier mutation had been gone by the time the guard ran. On a copy under `/tmp` with
that one button removed the count fell 25 to 14 and the guard exited 1 naming both numbers: eleven
because Enrich gates ten controls that the replay only renders after it runs. That cascade is why the
failure now prints the controls the page still holds, so the missing one can be named by comparison
instead of guessed from a count.

The comparison itself moved out of `decide()` into `drop_problem()`, a pure function, with 7 tests:
a page holding what is recorded passes, a page holding more passes, a drop names the page, the width,
both numbers and the difference, and one test fails if `decide()` ever compares the count itself
again so the two cannot drift apart. Both directions mutation-tested - a `drop_problem` that always
passes turns three tests red, the old comparison restored inside `decide()` turns the one-definition
test red. Tests 308 -> 315.

The guard is green bare: 84 control(s) on 2 page(s) at 2 width(s), every one scrolled into the
viewport with the element at its middle being the control itself.

## 1.1.226 - 2026-12-30

**The control count is a ratchet per page and per width, printed on every run**

`check_controls_hittable` carried a hand-typed floor of ten controls for `index.html` and eighteen for
`console.html`, with nothing saying what the numbers meant. The pages hold 15 and 19 at 390 and 19 and
25 at 1440 - so the floor had been satisfied by a number eight controls below reality, and a page that
lost one would not have failed until it lost eight.

The number is a ratchet now, one per page per width, and the run prints the measured and the recorded
count side by side every time: "index.html at 1440px: 19 control(s) examined, 19 recorded". A drop
fails with both numbers and the difference named, and the message says which line raises it when the
change was deliberate. It is not derived from the page - the count is the thing being guarded, so
deriving it would compare the page with itself.

Stated plainly because it is unfinished: the drop direction is not proved. Removing the Enrich button
from `console.html` and re-running left the examined count at 25 at both widths, which either means
the mutation did not reach the page the guard loads or that the count is not per-control as it
appears to be. Until that is settled this guard catches a page that loses eight or more controls,
which is what it caught before - the ratchet makes the number visible and the failure exact, and the
proof that it fires on a single control is the next item.

## 1.1.225 - 2026-12-30

**The hero guard watches every stylesheet the console loads, not the two names typed into it**

`check_hero_current` decides whether the hero pictures can have gone stale by looking at the files
that paint the verdict card, and it looked at a hand-typed pair: `style.css` and `console.html`. A
second stylesheet would have altered the card with the guard never looking at it - the same shape as
the build record that hashed fourteen files while the page loaded twenty.

The list is read from `console.html` now: the page itself, plus every local stylesheet it links, with
query strings stripped and remote URLs ignored. `tests/test_hero_layout.py` holds all three
directions - the real page yields exactly `console.html` and `style.css`, a page with a second
stylesheet yields both, and a remote stylesheet is not treated as a local file.

## 1.1.224 - 2026-12-30

**The guard floor counts the repository, not what a profile leaves**

The CI profile went red on its first real run with two lines that contradicted each other: "FAIL only
65 guard(s) are enumerated and the floor is 66" beside "profile ci: 65 of 66 guard(s) run here, 1
excluded by name above". `run_all` set `enumerated = guards()`, then replaced it with the profile's
kept list, and the floor check compared that - so naming a guard as excluded from the build read to
the floor as having deleted it, and the exclusion mechanism could never be used without failing the
run that used it.

The floor is compared against the count the tree holds, before any profile is applied: an exclusion
is a named decision about where a guard runs, and a deleted guard is a gap in the set. Only the
second should fail.

The decision is its own function now, `floor_problem(in_tree, floor)`, so both directions are held
without running 66 guards: `tests/test_ci_profile.py` asserts that an exclusion leaves it silent and
that one missing guard produces the sentence naming the floor. Seven tests in that file.

## 1.1.223 - 2026-12-30

**The build record lists the files the pages load, derived instead of typed**

1.1.222 added `value_text.js` and the served page loaded it - `console.html` carries
`value_text.js?v=e9b94ea8` - while `build.json` still hashed fourteen files and did not name it. So
the one file the console's value rule lives in was the one file a reader could not verify against the
record, and `check_build` passed because it compared the record with itself.

The list was typed into `stamp_build.py`. It is read from the two pages now: every `src`, `href` and
`srcset` target that resolves to a local file, with query strings and fragments stripped. The record
grew from fourteen files to twenty, and the six it had never named are the ones it should have had all
along - `value_text.js`, `fonts/fonts.css`, `privacy.html`, `terms.html`, `sitemap.xml` and `FACTS.md`.

## 1.1.222 - 2026-12-30

**The console's value rule is a module a test can require**

1.1.213 made one rule for a field value on all four surfaces, and the console's quarter of it lived
inside app.js's IIFE with a live-page read as its only proof - evidence that is true today and
unknown in three weeks. It is `value_text.js` now, loaded by console.html and called by app.js, with
`tests/value_text_test.js` holding the rules: a null and an undefined and an empty list say "(none)",
a list is its items joined, an object is compact JSON with its keys sorted, a boolean and a number
are their text, and no value carries a Python single quote.

`scripts/check_js_tests.py` runs it, so the console's rule is checked on every push alongside the
seven files that were being run by nothing yesterday.

## 1.1.221 - 2026-12-30

**The JS test guard says "nothing to run" on a different drive instead of crashing**

1.1.219's guard went red on Windows within the hour: a test directory under `%TEMP%` sits on `C:`
while the checkout is on `D:`, and `os.path.relpath` raises `ValueError: path is on mount 'C:',
start on mount 'D:'` rather than returning something. So the message that says a directory holds no
test file crashed, and the test that asserts that message failed with a traceback instead of the
sentence.

The path is shown as given when it cannot be made relative. Third Windows path fault of the day,
after the alternates CRLF and the profile's backslashes - all three the same shape: a check reading
a path the platform spells differently.

## 1.1.220 - 2026-12-30

**The CI profile excludes one guard, and says why and where it runs instead**

The first run of the profile (974cd32) took twelve minutes over all 65 guards and failed on exactly
one of them: `scripts/check_live.py`, which compares the served site with the checkout. A push build
starts before the deploy has finished, so that guard fails for the deploy's timing rather than for
the code - a real exclusion, not a convenience one.

The exclusion names the guard, the reason, and the route it runs by instead: the local runner and
the deploy verification after each push. The profile line says what it now covers - "65 of 66
guard(s) run here, 1 excluded by name above" - and the three failure modes still stand: an exclusion
naming a guard the runner lacks, one without a reason and a route, and a profile name absent from the
config all fail the build.

## 1.1.219 - 2026-12-30

**Seven JavaScript test files that nothing ran are run now**

Moving the console's value helper towards a module turned up something worse than the helper: the
repository holds seven test files under `tests/*.js` and nothing executes them. The runner runs the
Python suite with `unittest discover`, which does not see a `.js` file, and no workflow step named
one either. Run by hand they all pass - which is the dangerous version, because a green nobody sees
is one bad merge away from a red nobody sees.

`scripts/check_js_tests.py` runs every `tests/*.js` with node and fails the build on the first
non-zero exit, naming the file and its last line. It says what it examined - "7 file(s) run, every
one exited 0" - and it fails rather than passes when the directory holds no test file, and exits 2
naming node when node is not on PATH.

`tests/test_js_tests_guard.py` proves it fails: a directory with a passing and a failing file must
exit 1 naming the failing file, and an empty directory must exit 1 rather than pass. It is in CI and
counted in the guard floor, which rises to 66.

## 1.1.218 - 2026-12-30

**The provenance column shows the whole URL instead of an ellipsis**

The console's evidence table cut every source URL to `https://raw.githubuserconte...` under a
sentence promising "the exact URL that was fetched". The truncation was deliberate once - a
`word-break: break-all` had split a token, and `white-space: nowrap` on the cell had widened the
table past its panel - so the link got a 200px cap with an ellipsis and the whole URL in its title.
But a provenance column that truncates cannot do the one thing it exists for: a reader is meant to
open the source and check the claim.

The URL now wraps at any character in a smaller mono, whole, and the ellipsis is gone. Ugly and
complete beats tidy and unusable on the surface whose value is that every claim can be checked.

`scripts/check_evidence_phone.py` now requires the opposite of what it required before: at 1440 no
source URL cell may end in an ellipsis or be held on one line with `nowrap`, and the URL column is
exempt from the two-line label rule for the same reason the value column is - it is data whose whole
job is to be checkable. Its pass line says what it now examines: 30 source URL cells show the whole
URL, wrapping rather than ending in an ellipsis.

## 1.1.217 - 2026-12-30

**The CI profile compares guard names with forward slashes on every platform**

1.1.216's profile went red on Windows within minutes: `os.path.relpath` returns backslashes there, so
a config naming `scripts/check_page.py` matched nothing, every exclusion looked like a guard this
runner does not have, and the Windows unit suite failed with the message meant for a rotted
exclusion. The same class as the alternates CRLF earlier today - a check that reads a path the
platform spells differently.

Both sides of the comparison are normalised to forward slashes now, in the one place that builds the
set of known guards and in the filter that uses it.

## 1.1.216 - 2026-12-30

**CI now runs every guard, not the twenty-one that were named in the workflow**

A cross-repository audit found this repository's largest quality gap: the local runner defines 65
guards and the push workflows invoked 21 of them, so a green build covered a third of the suite and
nothing said which third. Every "guards pass" reported from a terminal today was a local verdict.

`scripts/check_all.py` gained `--profile NAME`, and `scripts/check_all.json` gained a `profiles`
block. A profile runs the enumerated guards minus an exclusion list; each exclusion prints by name
with its reason and the route it runs by instead, and the profile's own line counts what ran and what
did not. Three things fail rather than warn: an exclusion naming a guard this runner does not have,
an exclusion without a reason and a route, and a profile name that is not in the config. The CI
profile is empty today - CI installs Chrome and websocket-client, so every guard can run there - and
the workflow gained one step, `check_all.py --profile ci`, which runs all 65.

`tests/test_ci_profile.py` holds the three failure modes plus the pass-through case, five tests.
Measured: local runner 65 of 65, CI 65 of 65, zero excluded.

## 1.1.215 - 2026-12-30

**A field name no longer splits mid-identifier in the evidence table**

Reading the console's evidence table at 1440 showed `lists.phishing_a` on one line and `rmy` on the
next: the field column is narrow enough at that width that a long key broke wherever the line ended,
in the column whose whole job is to name the field. A name split mid-token reads as a rendering
fault, and a reader copying it gets an identifier that is not the one in the case file.

A `<wbr>` after each dot lets the name break where a reader expects an identifier to break, and
nowhere else - no `white-space: nowrap`, which would overflow at 390, and no `break-word`, which
would split it anywhere.

`scripts/check_evidence_phone.py` still passes at both widths: 380 cells read, no cell wider than
itself, no table keeping a sideways scroll, and the 120 label cells still wrap to at most two lines.

## 1.1.214 - 2026-12-30

**An object's JSON reads the same on the page as on the command line**

1.1.213 made an object render as JSON everywhere, and the console and the command line then
disagreed about the spaces: the page printed `{"entries":260,"list_last_modified":null,...}` and the
terminal printed `{"entries": 260, "list_last_modified": null, ...}`. Same data, same key order, two
spellings - the small version of the fault 1.1.213 fixed, and the one a reader comparing a screenshot
with a terminal would notice first.

The Python side writes compact JSON now, in the same three places that render a value, so the
terminal, the Markdown report and the landing page's table produce exactly the text the console
does: `{"entries":260,"list_last_modified":null,"listed":false,"matched":null}`.

Verified on the live console, not in a test: the captured example.com case was loaded at 1440 in
headless Chrome and its two blocklist rows read the JSON above, character for character.

## 1.1.213 - 2026-12-30

**One rule for a value on all four surfaces, and an object is JSON**

Reading the same case on each surface found four spellings of one field value. The console printed a
blocklist field as `listed: false, matched: , entries: 260, list_last_modified: ` - its own
key-colon-value list - and an empty list as `(empty)` and a null as `-`; the terminal and the
Markdown report printed Python source, `{'listed': False, ...}`; the landing page's table printed the
same Python source. One value, four spellings, and none of them the JSON the case file holds.

The rule is now one, in the four places that render a value: a null and an empty list say `(none)`,
a list is its items joined with commas, an object is JSON with its keys sorted, and anything else is
its text. The console's `valueText` follows the same rule, so a reader comparing the page with the
file sees the same value rather than three dialects.

`scripts/check_value_rendering.py` now compares the object rule too: 9 list-valued and 2
object-valued fields on `cases/example-com.json`, plus the 2 empty-or-null fields on the saved
malicious case. Its repr markers were narrowed to the ones only a repr produces - `['`, `']`, `{'` -
because a JSON object's separators are the same characters as a Python tuple's, and the old marker
list would have failed the very output it should accept. Proved by mutation with the tree restored:
printing an object with `repr` fails it naming the harm.

## 1.1.212 - 2026-12-30

**The corpus type sweep that turned a migration into a print statement is now a guard**

Reading a blocklist field printed as `{'listed': True, 'matched': ...}` looked like a schema fault:
Python source where a JSON object belonged, which would have meant converting the collector and
re-writing every committed case. The sweep said otherwise - 295 case files, 5,304 fields, not one
holding a string that parses as a dict or a list - so the files were right and the printer was
wrong.

That sweep is `scripts/check_case_value_types.py` now, because a check run once proves today and a
guard proves tomorrow: a value that is a string and parses as a Python dict or list fails it, and a
tree with no case file fails it rather than passing on nothing. It reads 295 files and 5,304 fields
in about a second, is in CI, and carries `--root` so its own test can point it at a tree built to be
wrong.

`tests/test_case_value_types.py` runs it three ways: a value held as source text must fail, the same
value held as data must pass, and an empty tree must fail rather than pass.

## 1.1.211 - 2026-12-30

**An empty value says so instead of leaving a blank cell**

Reading the terminal for the saved case `malicious-rbxawards.info` showed `dns.addresses` with an
empty value column - the case file holds an empty list there, because the domain does not resolve -
and `rdap.handle  None`, which is the Python word for a JSON null. The blank cell is the worse of
the two: a reader cannot tell an empty value from one the renderer failed to produce, so the one
piece of information the field carries, that there are no addresses, was the piece that vanished.

An empty list and a null now render as `(none)`, in one rule shared by the terminal, the Markdown
report and the landing page's evidence table, so no surface disagrees with another about the same
field.

`scripts/check_value_rendering.py` now reads a second real case and requires, for every field whose
value is an empty list or a null, that its row says `(none)` and does not print the word `None`.
Proved by mutation with the tree restored after each: making an empty list render blank fails
("shows dns.addresses without saying the value is empty, so a reader cannot tell an empty value from
one that failed to render"), and making a null render as `None` fails the same way.

## 1.1.210 - 2026-12-30

**The terminal stops printing a list field as Python**

Reading the terminal for `github.com` showed `dns.a  ['140.82.114.4']` and `dns.mx  ['0
github-com.mail.protection.outlook.com.']`: the Python repr of a list, brackets and quotes
included. The landing page and the console printed `140.82.114.4`. One field, two spellings, and
the surface an analyst pastes into a ticket was the one carrying the brackets - the same fault as
the page calling a table verbatim, one surface further out. The Markdown report had it too.

The page's rule is the one kept, in one place: a list is its items joined with commas, and
`_as_text` is what the terminal, the Markdown report and the shortening all go through. The JSON
export keeps the array, which is the machine-readable copy.

`scripts/check_value_rendering.py` compares the terminal, the report and the landing page's table on
one real committed case: no Python repr on any surface, every list-valued field shown as the case
file holds it, and the page's cell equal to the same text. Proved by mutation: putting `repr` back,
joining the page's cell with a semicolon, and a case with no list values each fail it naming the
harm. `tests/test_render_values.py` holds the rule itself, including a nested list.

## 1.1.209 - 2026-12-30

**Two faults CI found in 1.1.208, both of them mine, both of them fixed forward**

The runner went red on 2c8afcd in two jobs, and neither was the announce line itself.

`check_hero_current` held two definitions of one fact. It ignores version stamps when it decides
whether a change could alter the card, and it counted them when it decided which commit the pictures
are older than - so every release stamped `console.html`, moved that commit, and invalidated the
no-change record the previous release had written. It fired for the first time on the next release:
generator case 44 failed because the record named 5042ec0 while the last commit to touch a layout
file was 2c8afcd. There is one definition now: `last_commit` returns the newest commit whose diff
holds a line that could alter the card, and `meaningful_changes` uses the same rule. Pictures keep
the plain answer, because a PNG's diff is the word "Binary" and a picture's age is the commit that
last wrote it.

`scripts/check_generators_fail.py` wrote `.git/objects/info/alternates` with a trailing newline in
text mode, which is CRLF on Windows, so git read the object directory as `...objects\r` and reported
that it did not exist: the Windows unit suite went red on the test that runs that mirror. The file is
written with no trailing newline now, which is also what git itself does.

Proved locally: generator case 44 passes (pristine accepted, a mutated `style.css` rejected by the
hero guard), the hero guard passes in the real tree and inside a fresh mirror, the alternates file
holds the bare path, and the progress test is green.
## 1.1.208 - 2026-12-30

**A killed generator run now names the case it died in**

Reading a slice of `scripts/check_generators_fail.py` at the 118-second limit exposed a guard that
could not report its own progress. Its per-case line printed on completion, so a kill left a bare
exit and nothing else: a slice of eleven cases was killed twice without saying which case was
running, and the single case that mutates `app.js`, whose rejecting guard drives a browser, could
not finish even alone and said nothing either. A guard that proves other guards can fail was itself
unable to say where it stopped, which is the truncated-verdict-into-a-green shape this lane has
been bitten by twice today.

Each case now prints `N/44 <artefact>  running` before its work starts, and writes the same line to
a file whose path the run's own pass line names, so a kill that also loses the last line of stderr
still leaves the case behind. Measured on the slice that failed before: `--from 9 --count 1` prints
`9/44 .github/workflows/cross-platform.yml  running` before the completion line, and leaves
`/tmp/ioctrace-generators-current-9-9.txt` holding that line.

`tests/test_generators_progress.py` runs that slice end to end and requires the running line, its
order against the completion line, the record file and the path in the pass line. Proved by
mutation in the working tree with the file restored after each: deleting the announce call, making
it write no file, and making it print nothing each fail the test naming the harm.

## 1.1.207 - 2026-12-30

**The indicator box's placeholder ends a whole thought at 390**

At 390 the indicator box is about 340 pixels wide and the placeholder was 67 characters, so what a
reader met first on the page they use most read `8.8.8.8, example.com, https://ho` - a URL cut off
mid-scheme. Nothing was broken by it, and the section below already names every form the box accepts,
so the placeholder was spending its width repeating a list that was being truncated in the act.

It now reads `8.8.8.8, example.com, or a hash`, 31 characters, whole at 390 with room to spare. The
forms it dropped, a URL and a file hash, are named in the prose directly under it.

Read at 390 with the eye before and after: the old text clipped at "https://ho", the new one ends at
"or a hash" inside the box.

## 1.1.206 - 2026-12-30

**The evidence table is the case file it cites, cell for cell**

The landing page introduced its evidence table as `cases/example-com.json` "verbatim" and the table was
not. All 41 rows printed a fetch time of `07:26:35` with the date dropped, so a reader could not tell
which day the case was captured or that the two blocklist rows were 20 minutes older than the rest.
Two values were cut short with an ellipsis, `tls.issuer` at "Is.." and `lists.phishing_army` at "'T".
A reader who opened the file to check the table - the one thing the table exists for - found three
disagreements and no way to tell which side was wrong.

The table is generated from the file now: every fetch time is the full `2026-12-24T07:26:35Z`, both
values are whole, and the heading's count and the paragraph's capture date come from the same file.
The paragraph says what it renders rather than claiming "verbatim", and that a list value is joined
with commas.

`scripts/check_evidence_table.py` rebuilds the table from `cases/example-com.json` on its own, without
the renderer, and compares all four cells of all 41 rows plus the heading count and the capture date.
Proved by mutation: a dropped date, a truncated value, a dropped row, a wrong heading count, a deleted
sentence and a deleted region each fail it with the reader's harm named. Local: 41 rows and 41 fields,
every value, source and UTC fetch time matches cases/example-com.json.

## 1.1.205 - 2026-12-30

**The ticket line names its top signal instead of counting a list it does not print**

Reading the ticket-line export found a row that said "2 signals: Domain does not resolve in DNS (dead, or taken
down)" - a count introducing one entry, which reads as a list that lost an entry. A reader pasting that into a
ticket cannot tell whether the row has two signals and one was dropped, or the count is wrong.

With more than one signal the line now says "2 signals, top: <label>", so the count and the single name are
different statements rather than one contradicting the other. One signal and no signal read as they did.

`scripts/check_replay_claim.py` now reads every ticket line the batch export produces and fails when a line's count
is above one and it is followed by a single name: it reports the line itself. Local: 20 replay(s), no problem.

## 1.1.204 - 2026-12-30

**A leading space no longer hides a formula in the exported CSV**

The batch CSV neutralises any cell a spreadsheet would treat as a formula, and its pattern was `/^[=+\-@\t\r]/` -
the character at index zero. A spreadsheet trims leading spaces before it decides, so " =1+1" is as live as "=1+1",
and the exported file left that one alone. Found by reading the CSV as a spreadsheet rather than as text, which is the
one artefact here whose audience is not the page.

The pattern is now `/^\s*[=+\-@\t\r]/`, and `tests/csv_test.js` covers the space-prefixed forms alongside the
bare ones - " =1+1", "  +cmd|' /C calc'!A0", " \t=SUM(A1:A9)". The count of neutralised rows in that test now
derives from the list of cases rather than being typed as 6, so adding a case cannot leave the count behind.
Proved by mutation: restoring the old pattern fails seven checks, naming " \t=SUM(A1:A9)" as the cell that kept its
leading space and its formula.

## 1.1.203 - 2026-12-30

**The saved case cannot carry two not-checked lists that disagree**

Reading a saved case file the way a reader meets it - `--save` and then open the JSON - showed the not-checked list
twice: once under `evidence`, once under `verdict`. The verdict's copy is taken when the verdict is scored, so a
reason added to the evidence afterwards would leave the file with two answers to "what was not checked", and the
reader of a saved case has no way to tell which one the run meant.

The saved verdict's list is now derived from the evidence it is written beside, so the two cannot drift apart.
`tests/test_not_checked.py` gained the case that proves it: score a case, append a reason afterwards, save, and
require both lists in the file to be equal and to carry the late reason. Proved by mutation: with the derivation
removed the test fails, and with it in place the file's two lists agree.

## 1.1.202 - 2026-12-30

**The fixtures are checked before a run spends minutes discovering they no longer fit**

Every generator case edits an artefact by its current shape - a sentence, a marker, a block of the workflow - and
every one of those shapes can move. When one does, the case raises while CI is running it and the run says "the
guard could not break it", which reads as a product fault rather than a stale fixture. That is exactly what happened
twice today: case 41's fixed slice block moved from 33-42 to 33-44 when two cases were added, and CI went red on a
case whose only problem was that it had been written against a count that grows.

`scripts/check_generator_fixtures.py` applies every mutation to the artefacts in the tree and requires each one to
apply, without running any guard: 44 case(s) applied - 43 edit an existing artefact and 1 adds one - in 0.07s. A
mutation that raises is reported with its case number, its artefact and the sentence the fixture itself gave: proved
in a copy with the workflow's generators job deleted, it reports "41. .github/workflows/cross-platform.yml: the
workflow no longer carries a slice matrix in the shape this case breaks". Guard floor 62.

## 1.1.201 - 2026-12-30

**The slice-gap case edits the last slice it finds, not a block that moves**

1.1.199's CI run went red on generator case 41 with "the workflow no longer slices the generator cases in the shape
this case breaks". The case mutated a fixed block of the matrix, and every case added to the suite since moved that
block: adding case 43 and case 44 moved the last slice to 33-44 and left the case looking for 33-42. A case written
against a fixed block is a case that goes stale every time the thing it guards grows, which is the same fault the
suite exists to catch, one level up.

It now finds the last slice in the workflow by pattern and drops one case from it, so it keeps working however many
cases the suite has. Local: case 41 passes against the 33-44 matrix ("rejected by scripts/check_ci_parity.py").

## 1.1.200 - 2026-12-30

**One band label, and a Markdown table a pipe cannot break**

The band had three spellings: `NO_SIGNAL` on the terminal, `no signal` in the page's card, `no_signal` in the replay
line. Two of those are labels and one is the value. The terminal now renders the label the page renders - "band: NO
SIGNAL" - and the replay line keeps the machine value, because a data echo should look like data.

Reading the `--md` report found a second fault the terminal did not have: only the value column escaped a pipe, so a
pipe in a signal's detail, a source name or a source URL split that row into extra cells. The report is the artefact
a reader keeps, and a row that silently gains a column is worse there than on a terminal that can be re-run. Every
cell now goes through one escaper.

Held by two new tests in `tests/test_terminal_table.py` (5 tests now): the terminal's band line must read "NO SIGNAL",
and a field row whose title, source and URL all contain a pipe must still carry exactly six pipes for five cells.
Proved by mutation: restoring the enum label and the unescaped source fails both ("a pipe inside a value split the
row into extra cells: '| `web.title` | Example \\| Domain | Direct | HTTP request | ...'").

## 1.1.199 - 2026-12-30

**The terminal's field table lines up, and a test holds it**

Reading `python3 -m ioctrace example.com` with the eye - the CLI had been tested and never looked at, the way the
pages were before tonight - showed the source column starting at thirteen different x positions. The cause was one
format string: the value column was padded to 50 characters while `_short` truncates at 72, so every value between
the two pushed the rest of the row right. Measured on that run, the 38 field rows were 122 to 163 characters wide.

The value column is now padded to the truncation width, and the source column is padded to the longest source name,
so the fetch times line up too. Measured after: all 38 rows are 163 characters.

`tests/test_terminal_table.py` holds it without a network or a captured case - it builds rows from synthetic
values, including one at exactly the truncation width and two source names of different lengths, and requires every
row to be the same width. Proved by mutation: restoring the old padding and the unpadded source name fails all three
tests ("two source names of different lengths made the rows ragged: [116, 130]").

## 1.1.198 - 2026-12-30

**A guard that says when the hero pictures stopped being true**

The hero pictures are the landing page's claim about what the console looks like, and nothing compared them with
the console: the picture at 390 was found showing the signals card's paragraph drawn over itself, a fault the
console had fixed four releases earlier.

`scripts/check_hero_current.py` makes the comparison. It fails when `style.css` or `console.html` has changed, in
any line that could alter the verdict card, since the pictures were committed - and when either file differs from
HEAD. Release churn is not a change: the asset references and build meta that every version bump rewrites are
filtered out, because demanding a re-capture on every release is the fastest way to make a tripwire people satisfy
without looking.

A deliberate no-change can be recorded in `docs/img/hero-currency.json`, and it must name the commit it was made
against and carry a note of at least twenty characters - so the next layout change makes the record name the wrong
commit and the guard asks again.

Proved in a copy, three ways: an uncommitted layout change fails with "style.css or console.html differs from HEAD
in 2 line(s) that could change the card"; a committed one fails with "the layout changed in 2 line(s) since the
pictures were committed (e9dd569), the last of them at 8e9a15c"; and the same tree with a record naming 8e9a15c and
a note passes, its line saying "a deliberate no-change is recorded against 8e9a15c". Generator case 44 holds the
first shape, the README reads 43 of 43, the workflow's last slice covers 33-44, and the guard floor is 61.

## 1.1.197 - 2026-12-30

**The page-weight guard's remedy now does what it says**

The landing page states its own weight ("124.0 KB of code and 97.2 KB of pictures") beside a number the files
hold, and when the sentence went stale the guard told the reader to run `check_page_weight.py --write` and then
`render_page.py --write`. The second command never touched that sentence - it fills the FIG regions from
`bench/results/summary.json`, and this sentence is not one of them. A remedy that returns success and changes
nothing is worse than a vague one: it spends the reader's time and teaches them the message is not worth trusting.
This is the second time today a failure message in this repository named a command that does nothing.

`check_page_weight.py --write` now writes the sentence itself from its own measurement, and the failure message
names only that command. Measured in a copy: with the sentence stating 98.6 KB of pictures against a measured 97.2,
the guard exits 1 with "run scripts/check_page_weight.py --write"; running that command prints "wrote '124.0 KB of
code and 97.2 KB of pictures' into index.html" and the guard then passes. Generator case 43 holds it: the page's
weight changed beside the measured number must fail, and the README's coverage sentence now reads 42 of 42.

## 1.1.196 - 2026-12-30

**The assertion found a case that was already vacuous, and needed two refinements to be right**

1.1.194's assertion went red in CI on its first run against the whole suite, on a case that mutates `console.html`
- which is what it was built to catch. Two things were wrong with the assertion rather than with the case, and both
were found by running it.

First, it compared the copy's build record with the text the case wrote. Stamping rewrites a page's own asset
references, so a case that mutates `console.html` has its bytes legitimately changed again before the guard runs;
the comparison is now against the file as it stands after stamping, plus a requirement that the file is still
mutated (it differs from what the case started with).

Second, one case breaks the asset hash in the page's own URLs, and stamping is exactly what puts that hash back - so
that case cannot be re-stamped. It now declares `{"restamp": False}`: it runs as written, and the assertion requires
the record to disagree with the file on disk, which is the fault that case creates.

Local: slices 17-24, 25-32 green (8 rejected each), and the previously failing case passes with the guard still
rejecting its mutation. The 33-42 slice exceeds one call and is left to CI, which runs all five slices on every push.

## 1.1.195 - 2026-12-30

**The hero picture was showing a fault the page no longer had**

Reading the landing page at 390 with the eye found the signals card's paragraph drawn over itself, with an "open"
label across it - inside the hero picture. The live console does not do that: the overlap was fixed in the console by
the layout work of 1.1.181 to 1.1.184, and the picture, captured at 1.1.179, kept showing it. The landing page's
largest image was therefore a claim about the console that the console contradicts.

Both verdict pictures are re-captured from a fresh run of 1.1.194, collected 2026-12-30T06:38:40Z and committed as
`bench/results/cases/live-8.8.8.8.json`; the bar and the alt text name that run and `check_hero_stamp.py` compares
all four statements. Same dimensions (1250x890 and 734x1400), quantised to 128 colours as before: 41,132 and 46,038
bytes against 42,636 and 45,897. Read back at full size before committing: the signals card renders as one paragraph
and the evidence table's fetch times are whole.

## 1.1.194 - 2026-12-30

**The generator harness refuses a mutation the page would never load**

Every case breaks an artefact and requires the owning check to notice. When the artefact is one the page loads -
`app.js`, `batch.js`, `index.html`, `console.html` - the page loads it by the hash `build.json` records, so a
mutation that is not re-stamped leaves the page serving the unmutated file. The guard then measures the original,
passes, and the case reads as "the guard noticed" when it noticed nothing. Tonight that shape appeared twice: a
guard run in a copy timed out rather than failing, and the only reason it was caught is that a person was watching.

The harness now decides it. After writing a mutation to a served asset it re-stamps the copy (`stamp_assets.py
--write` then `stamp_build.py --write`) and requires the copy's build record to hash to the mutated bytes; if it
does not, the case fails with its own message - "the mutation never reached the page" - instead of running. The
record is put back in step when the file is restored, so the next case in the same run is measured against a page
that matches its own record.

Proved by mutation in a copy whose `stamp_build.py` was replaced with a no-op: case 8 (index.html, checked by
`check_cta_hover.py`) reports "index.html is a served asset and the copy's build record still says '84ca0c45ae6c'
for it while the mutated file hashes to '6c2b5c7dd0b5', so the page would not have served the bytes this case
broke". With the real stamper it passes and the guard still rejects the mutation.

## 1.1.193 - 2026-12-30

**The batch path names the schema it found, and files an unreadable file as an error**

1.1.192 fixed the single-case replay. The batch replay has its own catch block with the same shape, and it was
worse: a file claiming `ioctrace.batch/9` was answered with "not an IOCTRACE batch file (expected schema
ioctrace.batch/1)" - the expected schema but never the found one - and the answer went into the status line with no
class at all, so a file that could not be read was indistinguishable from a batch that replayed.

It now says "has schema \"ioctrace.batch/9\"; a batch file is ioctrace.batch/1", and sets `status error` on the
status line for a file it could not read, clearing it again when a later read succeeds. `p.status.error` carries the
critical colour.

`scripts/check_replay_claim.py` feeds the unknown-schema batch to the batch input at both widths and requires the
found schema, the expected schema and the error class: 20 replays, up from 18. Its browser harness gained a
"batch-status-any" wait condition, because a file that cannot be read answers "could not replay ..." and never
reaches "replay:" - waiting for the replay line burned the timeout and reported a missing answer for a page that
had answered at once. Proved by mutation: with the old message and no class restored in a copy, the guard reports
"a batch file with an unknown schema does not say which schema it found" and "carries the class 'status', so a
reader and a check cannot tell it from a batch that replayed".

## 1.1.192 - 2026-12-30

**The page names the schema it found, and does not call an unreadable file a mismatch**

The command line and the page had never been compared on the same file. Replaying the same cases through both -
three committed cases, a copy with its stored score raised, a copy with no fields, a copy with no band, a copy
claiming an unknown schema - they agree on the score, the band, the field count and the mismatch wording in every
case but one.

A file claiming schema `ioctrace.case/9` reads, from the command line, "`<path>` has schema 'ioctrace.case/9'; a
case file is ioctrace.case/1", which says what is wrong and what to do. The page said only "not an IOCTrace case
file", and filed it under `replay-result mismatch` - the same class as a verdict that did not follow from its
evidence, so a reader with a newer file learned nothing and a check could not tell the two apart.

The page now says "has schema \"ioctrace.case/9\"; a case file is ioctrace.case/1", and a file that could not be
read gets its own `replay-result error` class. `scripts/check_replay_claim.py` replays the unknown-schema copy at
both widths and requires the found schema, the expected schema and the separate class: 18 replays now, up from 16.
Proved by two mutations in a copy: restoring the old message fails with "does not say which schema it found", and
restoring the old class fails with "a file that could not be read is filed under the class 'replay-result
mismatch'".

## 1.1.191 - 2026-12-30

**The generator harness can now hold a guard whose job is not to fire**

Every case in `scripts/check_generators_fail.py` broke an artefact and required a failure. A guard whose whole
purpose is not to fire - it must not read a gitignored build file as a fixture, must not read a wrapped label as
a missing field - cannot be held by that shape at all, so those guards had no case and their false positives were
only ever caught by a person noticing.

A case now carries its expectation. `"fails"` is the old shape; `"passes"` adds something a guard must tolerate
and requires the run to stay clean, printing its own line ("tolerated by ...") so it cannot be confused with a case
that never ran. A tolerated case whose guard fires fails with "REJECTED an artefact it must tolerate ... which is a
finding where there is no fault".

First instance: a case that adds `scripts/__pycache__/tolerated_fixture.cpython-312.pyc` and requires
`check_no_fixtures.py` to stay clean - the artefact that turned the lane red in 1.1.190. Proved non-vacuous by
dropping the `--exclude-standard` filter from the guard in a copy: the case then reports "REJECTED an artefact it
must tolerate - it adds a gitignored build artefact, which no guard may read as a fixture".

The README now states both counts, and the guard compares both against its own case list: **41 of 41** must fail,
**1 of 1** must stay clean, 42 of 42.

## 1.1.190 - 2026-12-30

**The fixtures guard asks git, instead of deciding by filename**

`scripts/check_no_fixtures.py` walked the working tree and flagged any path whose name looked like a fixture. A
local `pytest` or `py_compile` leaves `scripts/__pycache__/*.pyc` behind - ignored by `.gitignore`, impossible to
commit, and shaped like data - so the guard turned the lane red for a file that was never going anywhere. A guard
that fires on a gitignored artefact teaches the lane to ignore the guard.

It now reads the paths git would actually commit: `git ls-files` for tracked files plus
`git ls-files -o --exclude-standard` for untracked ones git does not ignore. Measured both ways: with
`scripts/__pycache__/fake_fixture.cpython-310.pyc` in the tree the guard passes and reports "none of the 571
path(s) git would commit looks like a fixture"; with an untracked `cases/mock-capture.json` it still fails, naming
the path and the schema problem. When git cannot answer, the guard fails rather than passing.

## 1.1.189 - 2026-12-30

**Exit 0 now means measured, never could-not-measure**

Five browser guards were passing in CI while measuring nothing: they said they could not decide and returned 0,
so every green run counted them as passing. 1.1.188 supplied the missing package; this makes the absence itself a
failure, so a runner image change or a renamed module cannot quietly restore the decorative green.

Every guard that says it did not decide now leaves with status 2, and its message names what it looked for and did
not find - "websocket-client (python -m pip install websocket-client)" or "headless Chrome (no google-chrome,
chromium or chromium-browser on PATH)" - instead of the general "cannot decide where headless Chrome is absent",
which sent the first reader looking for a browser that was on the runner all along. 16 guards, 38 such branches.

`scripts/check_no_silent_skips.py` holds the rule two ways: it reads every script for the shape "said it could not
decide, then exited 0", and it runs each of the 16 browser guards twice - once with websocket-client replaced by a
module that refuses to import, once with a PATH that holds no browser - requiring a non-zero exit that names what
was missing. 62 script(s) read, 45 did-not-decide message(s), none exits 0, 32 probe(s) all fail closed.

`scripts/check_ci_parity.py` now also reads the workflow's slice matrix and requires the generator slices to cover
every case exactly once, so a slice that stops short - or a deleted generators job - fails instead of leaving CI
green over cases nobody ran.

Proved by generator cases 40 and 41: case 40 makes a guard say it could not decide and exit 0 (the guard reports
the source line, the exit-0 run under the hidden package and the one under the hidden browser); case 41 drops the
last case from the workflow's slices (parity names the missing case). 41 of 41.

## 1.1.188 - 2026-12-30

**CI could not run the browser guards, and they passed instead of saying so**

The generators job went red on its first run, and the reason was worth the red: five guards that drive headless
Chrome - `check_cta_hover.py`, `check_console_batch.py`, `check_permalink.py` and `check_replay_claim.py` twice -
accepted a broken artefact on the runner. They looked for the `websocket-client` package, did not find it, said
they could not decide, and exited 0. On every green run those five were decorative.

This release supplies what they need: the `guards` and `generators` jobs install `websocket-client` before they
run. The failure that made it visible is the falsifiability suite running in CI, which landed in 1.1.187.

## 1.1.187 - 2026-12-30

**The guard that proves every other guard can fail now runs in CI, in slices**

`scripts/check_generators_fail.py` breaks one number in each generated artefact and requires the owning check
to notice. Nothing in `.github/workflows/cross-platform.yml` ran it, so a green cross-platform run said "the
guards pass" and said nothing about whether any of them is able to fail - the falsifiability check was
local-only, which makes every other green light a weaker claim than it reads.

The workflow now has a `generators` job with five matrix slices over the 39 cases (1-8, 9-16, 17-24, 25-32,
33-39). Each slice prints its own range; the slice that reaches the last case is the one that compares the
README's coverage sentence, which is how the guard was written to be sliced. `fetch-depth: 0` because a case
that breaks the screenshot sidecar or a commit's identity reads history, and a shallow clone would let those
cases pass by seeing nothing.

## 1.1.186 - 2026-12-30

**A value can be split by a character the page cannot paint, so the check reads the characters**

1.1.185 guarded the rule that keeps a batch value whole, but a value's integrity is not a rendering
property. A zero-width space inside a hash renders on one line at 1440 with nowrap holding it, and paints
nothing, so no rendered-page check for "this value is on one line" can see it - measured, the mutated page
still showed the indicator on one line. What it breaks is the value: a copied hash with U+200B in it fails an
equality check, and the split it causes only appears where wrapping is forced, on the phone layout.

`scripts/check_evidence_phone.py` now reads every rendered cell's text on the evidence, batch and signals
tables at 390 and 1440 and fails on U+200B, U+00AD, U+200C, U+200D or U+FEFF, naming the cell, the character
and the text it sits in. It fails rather than passing when it read no cell at all. 380 cell(s) read, none
carries one.

Proved the way the rest are: `scripts/check_generators_fail.py` case 39 inserts a zero-width space inside the
indicator a batch row renders in app.js and requires the guard to reject it - the run reports
"390px batch: the 'indicator' cell's text carries U+200B (ZERO WIDTH SPACE), so the value it shows is not the
value a reader copies". 39 of 39 cases.

## 1.1.185 - 2026-12-30

**The rule that keeps a batch value whole is now read, because the page could not prove it**

`table.batch td, table.batch th { white-space: nowrap; }` is what stops the batch table's hash, score and line
number from splitting; `td.muted` is released because a row's explanation is prose. An attempt to prove that
from the rendered page failed: a 320px fixed batch table, a 26px font at desktop, a 420px fixed table, and the
nowrap rule deleted with 420px forced - none made a value split, so the assertion could not be shown to fail
and it was removed rather than shipped.

`scripts/check_no_break_rules.py` reads the rules instead, and says so in its own line: "no-break rules: 3
rule(s) read from style.css - the batch table's cells and its muted explanation, and the evidence table's fetch
time - and each carries the declaration that keeps a value from splitting (this reads the stylesheet, not the
page)". Two mutations, both fail: the batch rule changed to `normal` ("the rule for 'table.batch td, table.batch
th' does not say 'white-space: nowrap', so a value there can split"), and the timestamp rule changed to `normal`.

Its first version missed the timestamp rule because the selector it parsed began with the comment above the
rule; comments are stripped before parsing now.

Also checked by eye this release, with nothing found: the batch table at 1440 (indicator 44d88612... whole,
scores whole, every row one line) and the signals table at 1440. The signals detail cell reads "matched
rbxawards.info" on one line at 2x - the apparent gap in the 1x capture is a rendering artifact, and the DOM
says one line, 291px.

## 1.1.184 - 2026-12-30

**A timestamp is a value, and the two-line rule let it split in half**

With the columns fixed, FETCHED (UTC) at 12% of the table split its value: "2026-12-" on one line and
"27T06:16:49Z" on the next. It passed the rule added in 1.1.183, because that rule counted lines and the cell
had two of them - and a split timestamp is worse than a split URL, since "2026-12-" reads as a complete and
different date.

The rule is now about the value, not about the line count: a cell whose text is a UTC timestamp stays on one
line at any width. The column is 16% wide (its 20 characters need it) and the cell does not wrap. Guard line:
"33 value-shaped cell(s) (a UTC timestamp) stay on one line". Mutation (the width back to 12% and the nowrap
removed) fails: "1440px: the timestamp '2026-12-27T06:16:49Z' is split across 2 lines".

The distinction, in one sentence, because it has now cost three fixes: a label may wrap, because wrapping does
not change its meaning; a value may not, because a split value is a different value.

## 1.1.183 - 2026-12-30

**The evidence table's columns were sized by their longest string**

At 1440 the SOURCE column came out 75px wide, so "OpenPhish community feed (public download)" stood five lines
tall and every row in the table was that tall; the VALUE column took 442px because one DNS TXT record is a
400-character token. A label is not data.

The evidence table now declares its column widths (15 / 36 / 16 / 21 / 12%) and lays out with
`table-layout: fixed`. Measured at 1440: source cells 5 lines -> 2, value column 442px -> 352px, table 979px
inside its 979px host with no sideways scroll.

The first version of that change was wrong in a way only the picture showed: with fixed widths, the TXT
value's unbreakable token ran straight over the SOURCE column - the value cell's text crossed into the next
column's text. Values break inside their own cell now (`overflow-wrap: anywhere`), and the guard asks each
cell about itself: "1440px: a %r cell's content is %dpx wide inside a %dpx box, so it runs over the next
column".

`scripts/check_evidence_phone.py` also requires now that no label cell exceeds two lines at 1440, and says why
the value column is exempt: it holds a variable-length data value and truncating data would hide the thing the
row exists to show. Mutation (the colgroup removed and the layout returned to auto): "1440px: the 'source' cell
wraps to 4 lines ('Google Public DNS (DoH)'), so a label is setting the row's height".

## 1.1.182 - 2026-12-30

**A source error's URL was a value inside a sentence**

The Source errors list put the URL inside the sentence - "Cert Spotter (SSLMate) CT API
(https://api.certspotter.com/v1/issuances?domain=6pm.com&include_subdomains=true&expand=...)" - so it wrapped
like prose and broke mid-token ("...&expand=iss" / "uer)"). Same fault as the evidence table's URL column, but
nowrap would have been the wrong tool: the fix is the shape. The sentence says what failed and when, and the
URL sits beneath it as a value - one line, ellipsis, the whole URL in the title. On a phone it wraps like the
table's URL does, because one line there pushed the list's min-content width to 901px and scrolled the whole
page sideways (measured 944px against a 390px viewport).

The guard's rule, and the mistake in the first version of it: it only looked at notes that already carried the
new `.err-url` block, so removing the block made it examine nothing and pass - a guard that examines nothing.
It now applies the sentence rule to every note, and the mutation (the URL put back inside the sentence) fails
with "1440px: a source-error sentence still carries a URL inside its text ('Cert Spotter (SSLMate) CT API
(https://api.certspotter.com/v1/issuances?domain=6...')".

Measured at 1440: the URL block is 759px wide, ending 23px inside the panel's right edge, and the 390 page
keeps scrollWidth equal to its viewport.

## 1.1.181 - 2026-12-30

**A source URL is a value, and the page was breaking it like prose**

The evidence table's SOURCE URL column carried `word-break: break-all`, so a URL rendered as
"https://dns.google/resolve?name=8.8.8.8.in-addr.ar" with "pa&type=PTR" on the next line: the one column a
reader checks provenance with was split mid-token. Every width measurement passed, because the text wrapped
instead of overflowing - the fault was semantic, which is why nothing had seen it.

The cell's link now keeps one line with an ellipsis and carries the whole URL in its title, so the value stays
obtainable. `scripts/check_evidence_phone.py` gained the rule and now reports "30 source URL cell(s) keep one
line with an ellipsis and the whole URL in the title". Before the fix the same guard failed with 90 problems:
"1440px: a source URL cell does not end in an ellipsis when it is cut", "a source URL cell has white-space
'normal', so the URL wraps and can break mid-token", "a source URL cell's link does not carry the full URL in
its title".

**The first version of that fix was worse than the bug, and looking caught it**

`white-space: nowrap` on the td made the table 1145px wide and pushed FETCHED (UTC) off the panel: a table
cell's min-content width is the whole URL. The rule moved to the link, which is the block that can be
constrained. The guard now also requires, at 1440, that no cell ends past the viewport and that the table keeps
no sideways scroll - it found 35px of scroll left over from the URL column's 250px floor, which came down to
200px, and the table now fits its panel.

**The verdict card's two buttons stacked ragged at 390**

"Download case JSON" (151px) and "Replay a saved case" (157px), stacked left-aligned, read as a wrap that
happened rather than a stack. They are one column at or below 700px now and share one width, and the guard
requires it: mutation "the verdict card's stacked buttons are [151, 157] wide, not one width: ['Download case
JSON', 'Replay a saved case']".

## 1.1.180 - 2026-12-30

**1.1.179 went out with its derived documents stale, and CI said so**

Adding `bench/results/cases/live-8.8.8.8.json` made the committed case files 292 where the generated documents
said 291. The local gates I ran did not include `bench/render_facts.py --check` or `bench/render_readme.py
--check`, so the push went out red: FACTS.md was out of date, and the unit tests failed on the distribution
(292 != 291) on four platforms.

The fix is the one the guard names: both documents regenerated from the files, and the case-count assertion in
`tests/test_case_builds.py` moved with them. The sentence now reads "The 292 committed case files were saved by
191 by 1.0.0, 75 by 1.1.91, 25 by 1.1.76, 1 by 1.1.178" - the split the files themselves produce.

What went wrong was the gate list, not the guard: a document regenerated by a command is only correct if the
command ran, and the check that proves it did belongs in the pre-push set. Both checks are in the set I run
before the next push.

## 1.1.179 - 2026-12-30

**The hero's capture time was a number no reader could check**

The landing page's console card states "a real run . 8.8.8.8 . captured 2026-12-29T04:07:04Z", and the
verdict picture's alt text names the same collection time. No committed file held that timestamp: not
`summary.json` (2026-12-29T02:51:09Z), not any case file. A reader could not check it, and nothing would have
noticed the day it drifted.

The run is now committed: `bench/results/cases/live-8.8.8.8.json`, exported from the live console at
2026-12-30T03:33:52Z (0/100, band no signal, 20 of 20 fields carrying their source URL and fetch time), and
both pictures are re-captured from that one run at 1250 and 390 so the pair cannot disagree. The bar and the
alt text now state its time, and `scripts/check_hero_stamp.py` compares both against `evidence.collected_at`.

Guard output, and what it says it cannot do: "hero stamp: 4 statement(s) checked - the bar, the alt text and 2
picture(s) all name the run committed as bench/results/cases/live-8.8.8.8.json, collected
2026-12-30T03:33:52Z (the pixels themselves are not read)".

Two mutations: the bar moved one second -> "FAIL the bar says the run was captured 2026-12-30T03:33:53Z and the
committed run was collected 2026-12-30T03:33:52Z"; the case file deleted -> "FAIL
bench/results/cases/live-8.8.8.8.json is missing, so the page's capture time has nothing to be compared with".
The first is case 38 in `scripts/check_generators_fail.py` (37 -> 38, README count follows).

Measured, not asserted: the re-captured pair quantises to 42,636 and 45,897 bytes, and the page's pictures weigh
98.6 KB against 95.9 KB before - 2.7 KB heavier, which is the price of both pictures coming from one committed
run instead of two hand-taken ones. The old pair also disagreed with itself: the desktop picture said
2026-12-29T04:07:04Z and the 390 one said 2026-12-29T04:40:49Z, so the bar could not have been true of both.

## 1.1.178 - 2026-12-30

**The phrase check enumerated its own coverage**

`scripts/check_same_phrases.py` compared two phrases, and the two were a list inside the checker. A third
"no ... in the file" sentence added to `app.js` tomorrow would have been compared with nothing and passed -
an enumeration that does not enumerate itself, the same fault as a guard that names a test which does not
exist.

The sentences are now found rather than listed: every string literal of that shape in either file is
collected, and the two sets must be equal. Pass line: "phrases: 2 sentence(s) found in both app.js and
ioctrace/cli.py - 'no band in the file', 'no score in the file' - and each reads the same words on the page
and on the command line".

Two mutations, the second the one that matters:

- the command line saying "band missing" -> "FAIL app.js says 'no band in the file' and ioctrace/cli.py does
  not, so one surface names a missing thing the other leaves out ... app.js states 2, ioctrace/cli.py states 1"
- the page gaining a third sentence the command line does not have ("no signals in the file") -> "FAIL app.js
  says 'no signals in the file' and ioctrace/cli.py does not ... app.js states 3, ioctrace/cli.py states 2"

The second mutation is a case in `scripts/check_generators_fail.py` (36 -> 37, README count follows), so the
coverage claim is broken on every run rather than only when someone remembers.

## 1.1.177 - 2026-12-30

**Two implementations of one sentence, held together by a check**

The page and the command line both say "no band in the file" and "no score in the file". They are two
implementations because one is JavaScript served to a browser and one is Python run on a machine, and neither
can import the other - so the sentence exists twice, and tonight it drifted three times in three surfaces
before anyone noticed.

`scripts/check_same_phrases.py` reads the phrase out of `app.js` and out of `ioctrace/cli.py` and fails when
they differ, naming both. Pass line: "phrases: 2 phrase(s) compared across app.js and ioctrace/cli.py - a
missing band and a missing score read the same words on the page and on the command line". Mutation: the
command line saying "band missing" instead ->
"FAIL a missing band reads 'no band in the file' in app.js and 'band missing' in ioctrace/cli.py".

`ioctrace/cli.py` carries the reason the copy exists next to the copy, and points at this guard, so the next
person to read "the CLI has its own" does not assume it is the same code. A test on a duplicate is not the same
as no duplicate; this is the check that makes the duplicate safe. Floor 56 -> 57.

## 1.1.176 - 2026-12-30

**The batch note had the same "undefined", one surface further on**

Replaying a batch whose done row had its stored band removed produced:

```
Rows that did not replay identically: no-such-host-zz9q.example (stored 10/undefined, recomputed 10/low).
```

That is the page's own variable name in the note under the table - the fault 1.1.172 fixed in the single-case
sentence, in a different function. The two helpers that name a score and a band are now one pair at module
scope, used by both sentences, so the next place that builds one of these cannot miss them by accident.

Now: "stored 10/100 no band in the file, recomputed 10/100 low".

`scripts/check_replay_claim.py` replays a batch with one row's band removed as well: 14 -> 16 replays at both
widths, requiring the note to say "no band in the file", to contain no "undefined", and to name the row. Proved
by taking the fallback out of the shared helper and running the guard: it fails at both widths on the batch note
("a batch row with no band shows the page's own variable name: 'Rows that did not replay identically:
no-such-host-zz9q.example (stored 10/100 undefined, recomputed 10/100 low).'") and on the single-case sentence,
which is what sharing the helper is for.

## 1.1.175 - 2026-12-30

**The command line had the same "undefined" fault, in Python's spelling**

Replaying a case with the stored band removed printed:

```
stored    0/100 band None
replayed  0/100 band no_signal
MISMATCH - the saved verdict does not follow from the saved fields
```

The page said "undefined" in the same place until 1.1.172; this is the other half of that fault, found by
replaying the same bandless file through the command line after fixing the page. The verdict was right and the
exit code was right (3); only the sentence was the program talking to itself.

Now:

```
stored    0/100 no band in the file
replayed  0/100 band no_signal
```

`tests/test_cli_replay_sentence.py` holds it with two cases: a bandless copy must say "no band in the file",
must not contain "None", and must exit non-zero; the real case must print "band no_signal" and exit 0. Proved
by putting the old line back, which fails the first test.

Test count 274 -> 276.

## 1.1.174 - 2026-12-30

**Two malformed batch files are cases now, and the guard's own assumptions had to give way**

The batch panel was probed with four hand-made files on the live page and behaved well on all four. Two of
them are now cases in `scripts/check_replay_claim.py`: a batch with one done row's stored verdict removed, and
one with a done row's evidence removed. Replays 10 -> 14, at both widths.

Their first run failed the guard eight times, and every failure was the guard's assumption rather than the
page. The generic assertions require an evidence table and both numbers in the note; a row that cannot be
compared has no evidence to render and no stored score to print. The page was already right - "the file says
it was scored but carries no evidence, so nothing was compared", "the file's stored verdict is incomplete (no
score or no basis), so nothing was compared" - so the two cases got their own block, asserting what a file
that cannot be compared must say: the row is not counted as reproduced, the note says why, and the note names
the row.

The mutation keeps the branch and removes the explanation: "(no score or no basis)" leaves the sentence, so the
row is still refused and the reader is no longer told why. The guard fails at both widths:

  REPLAY CLAIM: 390px: a batch file with one row's stored verdict removed does not say why the row was not compared - the note reads "Rows that did not replay identically: no-such-host-zzq... (the file's stored verdict is incomplete, so nothing was compared..."

That is case 36 in `scripts/check_generators_fail.py` (35 -> 36, README count follows). As with case 35, that
case runs the replay guard twice at about 110 seconds, over this environment's per-command cap, so it was
verified by editing batch.js directly and running the guard, and the harness case is what makes it recur in CI.

## 1.1.173 - 2026-12-30

**The sentence from 1.1.172 is held by a case now, and the first mutation of it proved nothing**

`scripts/check_replay_claim.py` now replays a third file at both widths: a copy of the saved case with its
stored band removed. It requires the result line to say "no band in the file", to contain no "undefined", and
to be a mismatch. Replays 8 -> 10, and the pass line says so.

The first mutation of it passed, which is the interesting part. Replacing `saidBand(stored.band)` at its first
call site left the guard green: the bandless case is a mismatch, and the first call site is in the "Replay
matched" sentence, which a mismatch never reaches. The mutation was in the wrong branch, not the wrong idea.
Retargeted at the helper every branch shares - the fallback `return (typeof v === "string" && v) ? v : "no band
in the file"` becomes `return v` - the guard fails at both widths:

  REPLAY CLAIM: 390px: a case with no band shows the page's own variable name: 'Replay MISMATCH: stored 82/100 undefined, recomputed 82/100 critical...'
  REPLAY CLAIM: 390px: a case with no band does not say the band is missing - it reads 'Replay MISMATCH: stored 82/100 undefined...'

The same mutation is case 35 in `scripts/check_generators_fail.py` (34 -> 35, README count follows). That case
runs the replay guard twice, which is about 100 seconds - over this environment's per-command cap - so it was
verified by mutating app.js directly and running the guard, and the harness case is what makes it recur in CI.

## 1.1.172 - 2026-12-30

**A replay of a case missing its band said "undefined" to the reader**

Replaying a case file with the band removed produced: "Replay MISMATCH: stored 0/100 undefined, recomputed
0/100 no_signal". A score of "40" as a string produced "stored 40/100 no_signal". The sentence was built by
concatenating the stored verdict's fields, so a field that is absent or the wrong type reached the reader as
the page's own variable name.

Each half is now named for what the file holds. The same two files on the fixed page:

- "Replay MISMATCH: stored 0/100 no band in the file, recomputed 0/100 no_signal. ..."
- "Replay MISMATCH: stored no score in the file no_signal, recomputed 0/100 no_signal. ..."

The verdict itself is unchanged - both still report MISMATCH - so this is a sentence fix, not a scoring one.
It was found by replaying three hand-made case files through the single-case replay control (a string score, a
missing band, a null signal list) and reading what the page said; the batch panel was checked the same way and
correctly refuses a single-indicator file by naming the panel that replays it.

Not yet held by a guard: check_replay_claim.py drives a case whose stored score was raised, not one whose band
is missing. That case is the next wake's first job, with the mutation being the removal of the sentence this
release added.

## 1.1.171 - 2026-12-30

**The other three guards from tonight are broken by the harness too**

1.1.170 covered three of the six guards added tonight, and I said so as if it covered all six. The three that
were missing are in, cases 32 to 34:

- "ok   index.html  rejected by scripts/check_stage_names.py: STAGE NAMES: the page says the code calls a stage
  'attribute', and no file in the tool uses that word" - the caption's old claim, put back.
- "ok   tests/test_cli_timeout.py  rejected by scripts/check_no_tmp_paths.py: FAIL tests/test_cli_timeout.py:58
  names the temporary path '/tmp/does-not-matter.json' in code" - the portable path replaced by the literal it
  replaced.
- "ok   scripts/check_stage_names.py  rejected by scripts/check_no_write_flag_without_writing.py: FAIL
  scripts/check_stage_names.py accepts --write and contains nothing that writes a file" - a flag added to a
  script that writes nothing.

One detail from building the third case, worth the paragraph: the first version wrote the injected line
whole into the harness's own source, so `check_no_write_flag_without_writing.py` counted
`check_generators_fail.py` among the scripts offering `--write` - the harness had become visible to the check
it drives, and the count read 9 instead of 8. The mutator now assembles the flag from two pieces at run time,
so the harness's source does not match the pattern it injects. The guard's own line reads "67 script(s) read,
8 offer --write" again, and case 34 still fails the guard on the injected flag.

The second case needed one change to make it possible: `scripts/check_generators_fail.py` now stands in
`check_no_tmp_paths.py`'s allowlist, because the mutation for that guard has to write a literal /tmp path into
a copy of a test. The pass line says the exception out loud: "131 file(s) read, 2 exception(s) standing
(scripts/check_generators_fail.py, scripts/check_no_tmp_paths.py)". Cases 31 -> 34, and the README sentence
that states the count follows.

## 1.1.170 - 2026-12-30

**The two newest guards are broken by the mutation harness, not only by hand**

`check_list_markup.py` and `check_scores_dated.py` were both proved to fail by hand on the night they landed.
They are now cases in `scripts/check_generators_fail.py`, so the proof runs every time:

- "ok   index.html  rejected by scripts/check_list_markup.py: FAIL index.html line 640: a <figure> inside <ol>
  is a direct child of the list, and a list may only contain <li>" - the chart figure unwrapped again.
- "ok   docs/SCORES.md  rejected by scripts/check_scores_dated.py: FAIL a score row is not dated with a build:
  '| current | 100 | 100 | - | - | 0.016 |'" - the date and build replaced by the word "current", which is
  exactly the shape the document had before 1.1.163.

Cases 29 -> 31, and the README sentence that states the count follows, because the guard compares its own
count with that sentence.

## 1.1.169 - 2026-12-30

**The four quantised pictures say so, next to themselves**

Nothing regenerates those four files, so the saving from 1.1.167 survives only as long as nobody re-captures
them by hand. `docs/img/README.md` now says which four they are, what quantising them did (552,694 bytes to
196,700), that one of them is the landing page's LCP element, and the four lines of PIL that do it again -
with 256 colours named as the fallback if 128 ever shows banding, and the reminder to look at the result at
full size before committing it.

It also says what it does not cover: the captures named in `screenshots.json` are written fresh by
`scripts/render_screenshots.py` and are not quantised, so nobody applies this to a file that will be
regenerated.

## 1.1.168 - 2026-12-30

**The scoreboard takes the row the picture change earned**

Measured on the live page on build 1.1.167, after the pictures were quantised: performance 100, accessibility
100, LCP 1.3s, Total Blocking Time 0ms, CLS 0.016. The row names the build and the date, and its two
unmeasured columns read "-" rather than a number nobody ran - that run asked Lighthouse for performance and
accessibility only.

The 1.1.163 row stays beside it, so the sequence reads: 96 accessibility on 1.1.162, 100 on 1.1.163 after the
list fix, 100 performance and a 1.3s LCP on 1.1.167 after the pictures.

## 1.1.167 - 2026-12-30

**The four page pictures lose two thirds of their bytes, and the landing page's LCP image is one of them**

Lighthouse named the landing page's LCP element: the verdict screenshot in the hero, 115 KB of PNG
downloaded to paint a 370px-wide figure. The same images quantised to 128 colours - no format change, no
markup change, the same filenames and dimensions - come out like this:

| file | before | after |
|---|---|---|
| console-verdict-8.8.8.8-390.png | 115,439 | 39,971 (35%) |
| console-verdict-8.8.8.8.png | 102,662 | 39,836 (39%) |
| console-hash-card.png | 151,996 | 58,366 (38%) |
| console-hash-card-390.png | 182,597 | 58,527 (32%) |

552,694 bytes of pictures became 196,700, and the landing page now states "124.0 KB of code and 95.9 KB of
pictures" (was 248.7 KB) - the page weight guard measured it back from the files.

Quality was checked by looking, not by trusting the ratio: the 390px verdict image was rendered at full size
and read - body text, the monospace indicator line, the partial-run note and both buttons are all crisp at
128 colours, with no banding in the card background.

The pictures are the ones the page shows; the sidecar `docs/img/screenshots.json` records provenance for a
different set of captures and nothing in the repo regenerates these four, so nothing will quietly undo this.

## 1.1.166 - 2026-12-30

**The rule, written where the guard lives**

`scripts/check_scores_dated.py` now carries the sentence in its own docstring: a pass line that overstates
what was compared is the same fault as a scoreboard without a date. It is the shortest true statement of the
fault this release follows, and it belongs next to the guard rather than in a changelog entry a reader has to
find first.

## 1.1.165 - 2026-12-30

**The console page is measured, and no score row can be undated again**

The console page had never been measured. On build 1.1.164 it scores performance 100, accessibility 100,
best practices 100, SEO 100, CLS 0.014, and that row is in `docs/SCORES.md` beside the landing page's, dated
and naming the build.

`scripts/check_scores_dated.py` holds the shape: every score row must carry a date and a build, and the
document must carry the command that produces a row. Pass line: "scores: 3 score row(s), every one dated and
naming a build (the first reads 2026-12-30 on build 1.1.163); the measurement command is in the document".
Two mutations, each its own branch: a row with the date replaced by prose -> "a score row is not dated with
a build: '| the console | 100 | 100 | 100 | 100 | 0.014 |'"; the command block deleted -> "the document
does not carry the command that produces a row, so a reader cannot repeat the measurement".

What it does not do, and says so: it cannot tell whether the scores are still right. That needs a run of
Lighthouse, which is a world claim, and the document carries it as a dated observation with the command.
Floor 55 -> 56.

## 1.1.164 - 2026-12-30

**The live page is measured again after the fix, and the table carries both rows**

Re-measured on the live page on build 1.1.163: performance 99, accessibility 100, best practices 100, SEO
100, LCP 2.0s, Total Blocking Time 0ms, CLS 0.014, First Contentful Paint 1.4s, Speed Index 1.4s. The
1.1.162 row stays in the table with its 96 beside it, so the defect and its repair are both on the record
rather than the old number being quietly replaced.

## 1.1.163 - 2026-12-30

**Lighthouse named an accessibility defect the page had carried for releases, and a guard now holds it**

`docs/SCORES.md` said 100 across the board and had not been re-run since the mechanisms figure was added.
Re-measured on the live page on build 1.1.162: performance 99, accessibility 96, best practices 100, SEO 100,
LCP 1.9s, TBT 70ms, CLS 0.016. The accessibility loss was one audit: "Lists do not contain only `<li>`
elements and script supporting elements" - the mechanisms list held a bare `<figure>` as a direct child,
written there by `scripts/render_page.py`'s chart region, so every release since carried it.

The renderer now wraps that figure in an `<li class="chart-item">` and the CSS gives that item
`display: block` so the figure still spans the row. The same page served locally after the fix scores 100
for accessibility.

`scripts/check_list_markup.py` reads both served pages as text - no browser - and fails when any `<ol>` or
`<ul>` has a direct child that is not an `<li>` (or the `<script>`/`<template>` the spec allows). Pass line:
"lists: 2 page(s) read, 9 list(s) examined, and every direct child of every list is an `<li>`". Mutation, on
a copy under /tmp with the wrapper removed: "FAIL index.html line 640: a `<figure>` inside `<ol>` is a direct
child of the list, and a list may only contain `<li>` (Lighthouse scores this as an accessibility failure)".
The enumerated floor rises from 54 to 55.

`docs/SCORES.md` is now dated, names the build it measured, and carries the exact command, because a score
without a date is a claim about the past presented as the present.

## 1.1.162 - 2026-12-30

**The permalink guard never reloaded the page, so its round trip proved nothing**

`scripts/check_permalink.py` claimed to press "Copy a permalink", open the link and require the list to come
back. It pressed the button, read the clipboard, and navigated to a URL that differs from the current one
only in its fragment - which is a same-document navigation. The page does not reload, the box keeps the text
that was typed, and "the link gave back exactly the list" is true whatever the fragment holds.

Found by mutation: `extract.js` capped its encoder at 400 characters, and the guard passed anyway. The
mutation harness said so plainly - "extract.js: scripts/check_permalink.py ACCEPTED a broken artefact" - and
a direct probe confirmed the mechanism: with the cap in place the copied link was 594 characters and the
"restored" box held all 3,434 characters of the typed list, because the box had never been cleared.

The guard now navigates to `about:blank` first, waits for it, and then opens the link, so the second
navigation is a real document load. With that one line the same mutation is rejected: "PERMALINK: 390px:
opening the link gave back '10.0.0.0, 10.0.0.1, 10.0.0.2, 10.0.0.3, ...'".

The list the guard carries is 300 indicators (3,434 characters) rather than three, because a cap in the
encode path is invisible to a three-indicator case - the case that found this fault. Pass line: "permalink:
2 pressed button(s) at 2 width(s) - each copied a link whose fragment holds the list, the box showed the
same link, and opening it gave back exactly the text that was typed". The mutation is case 29 in
`scripts/check_generators_fail.py` (28 -> 29, and the README count follows), and it takes the behaviour away
from the encoder's length, not the button.

What this says about the other guards: any guard that opens a URL built from the page it is already on can
pass without loading anything. This one did, for eleven releases, and the claim it made was in the README.

## 1.1.161 - 2026-12-30

**The 100,000-character boundary is driven, and the sentence that names it is proved load-bearing**

The console states a limit on the one control that writes to the visitor's device: "Above 100,000
characters it refuses to store the list rather than keep a shortened copy." Nothing had driven it. Probed
live on 30 Dec, it held - 99,999 characters stored and named, 100,001 refused with "the list is 100001
characters, over the 100000-character limit for remembering it, so nothing was stored and nothing was cut",
and the record already stored was left untouched. A probe is not a guard.

`scripts/check_console_batch.py` now types both lists into the page with the box ticked and requires: the
under-cap list is remembered and named, the over-cap list's note names both numbers and says nothing was
stored, the stored record is byte-identical before and after the refusal, and the box still holds what the
visitor typed. Pass line: "console list controls: 14 check(s) at 2 width(s) - ... a list under the
100,000-character cap is stored and a list over it is refused naming both numbers with the stored record
left untouched ..." (10 checks before, 14 after).

The mutation removes the refusal's sentence, not its branch: the code still refuses, and only the two
numbers leave the message. It is a case in `scripts/check_generators_fail.py` (27 -> 28, and the README
sentence that states the count follows), and it fails with "LIST CONTROLS: 390px: a 100,001-character list
is over the cap and the note does not name both numbers - it reads 'Not r...'", 40.6s. Removing the whole
branch would have proved the code exists; this proves the sentence is what holds the claim.

## 1.1.160 - 2026-12-30

**The mutation harness breaks the new limits check too**

`scripts/check_limits_backed.py` was proved to fail by hand on the night it landed. This adds it to
`scripts/check_generators_fail.py`, so that proof is a case that runs every time rather than a transcript:
the case names `test_a_test_that_does_not_exist` beside the first limit in the table and requires the check
to reject it.

The case's own line: "ok   README.md  rejected by scripts/check_limits_backed.py: FAIL 'Every field carries
its source, URL and UTC fetch time' names the test test_a_test_that_does_not_exist, which no file in tests/
defines". Cases 26 -> 27, and the README sentence that states the count follows, because the guard compares
its own count with the sentence: "the guard breaks one number in each generated artefact ... 27 of 27".

## 1.1.159 - 2026-12-30

**Every limit the README states now names the test or guard that holds it**

Adapted from chainfish's proposal (`check_limits_backed.py`, its 7ecdc50), read in full before adopting, and
changed where this repository differs: the suite is a directory rather than one file, evidence may be a
guard script as well as a test, and the untested ceiling is enforced rather than printed.

The README has a `## Honest limits` section with eight claims about this build and a table under
**How each of these is checked.** whose Held-by cells name identifiers only - a test function or a
repo-relative script path. `scripts/check_limits_backed.py` requires a row for every claim, requires each
named test to be defined in `tests/` and each named script to exist, and refuses a cell that names nothing.

Pass line: "limits: 8 claim(s), 7 held, 1 untested (max 1) - every named test is defined in tests/ and every
named script is on disk".

The one untested limit is stated as untested with what a test would have to do: replay shows the verdict
follows from the evidence, not that the file came from a real fetch, which needs a seal this build does not
have. The ceiling is `MAX_UNTESTED = 1` and lowering it is a commit, so the direction is on the record.

`--self-test` runs the check on the committed text, then mutates a copy two ways and requires each to be
rejected naming the missing name: "self-test: the committed mapping passes, and 2 mutation(s) - a missing
test and a missing script - are rejected naming the missing name". The first version of that mutation
replaced a prose mention of `scripts/check_bounds.py` rather than the table cell, so the table kept the real
name and the self-test reported a false acceptance; the mutation now targets the cell, which is why the
second mutation is worth having as its own case.

Tightening the ceiling to 0 makes the check fail: "1 limit(s) are untested and the ceiling is 0; either
write the test or reword the limit to what is true", exit 1. Floor 53 -> 54.

What this does not do, stated in the script's own docstring: it proves the named test exists, not that it
asserts anything. A test can exist, be named correctly and pass vacuously.

## 1.1.158 - 2026-12-30

**A --write that could not write, and a guard for the shape**

Sweeping every writer for the fault found in `check_test_count.py`, one more turned up:
`check_source_count.py` accepted `--write`, its failure message told the operator to run it, and running it
changed nothing and failed again. Nothing called it - the workflow runs the plain check - so the flag
existed only to mislead the one reader who followed the instruction. The flag is gone, and the message now
says what actually fixes it: "edit the sentence named above in the document that carries it; this guard
reads prose it does not own and has no --write". Running the old command now fails loudly with
"unrecognized arguments: --write" rather than pretending.

Every other writer was exercised the way an operator would use it - `--write` then the check - and all pass
on the second run: check_page_weight, check_bench_split, render_bounds, render_figures, render_page,
stamp_assets, stamp_build.

`scripts/check_no_write_flag_without_writing.py` holds the structural half: every script advertising
--write must contain something that writes a file. Pass line: "write flags: 64 script(s) read, 8 offer
--write and every one of them contains a write, 0 exception(s) standing (none)". It cannot prove the write
is the right one, and it says so; it proves the flag is not a dead end. Mutation, on a copy under /tmp: a
stub script with `add_argument("--write")` and no write -> "scripts/fake_writer.py accepts --write and
contains nothing that writes a file, so an operator told to run it would run a flag that cannot change
anything", exit 1. The enumerated floor rises from 52 to 53.

## 1.1.157 - 2026-12-30

**The guard floor follows the new guard**

`scripts/check_all.py` finds guards by glob, so a guard that is deleted stops being run while the summary
line still says every guard passed. The floor is what catches that, and it only catches it if it moves when
a guard is added: 51 -> 52 for `scripts/check_no_tmp_paths.py`, with the reason recorded in
`scripts/check_all.json` beside the number.

## 1.1.156 - 2026-12-30

**A guard for the fault that took out a CI leg, and the two paths it found on its first run**

Two CI legs went red tonight in two repositories for one reason: a literal "/tmp" path in code that runs on
Linux and on Windows. ioctrace's was tests/test_commit_script.py, fixed in 1.1.155.

`scripts/check_no_tmp_paths.py` reads every Python file in the tool, its tests and its bench with tokenize,
so it sees string literals and ignores comments, and fails on a literal that names a path under /tmp. A
docstring is allowed to mention /tmp - that is prose about where a copy goes - so a string containing a
space or a newline is skipped. The pass line counts what it read: "tmp paths: 127 file(s) read, 1
exception(s) standing (scripts/check_no_tmp_paths.py), and no literal /tmp path in code outside them".

Its first run found two more:
- `scripts/render_screenshots.py` gave Chrome a profile at "/tmp/ioctrace-screenshots-profile"; it now
  builds one under `tempfile.mkdtemp()`.
- `tests/test_cli_timeout.py` replayed "/tmp/does-not-matter.json"; the file is never opened - the timeout
  ceiling is refused first - but the name is now built from `tempfile.gettempdir()`, so the test means the
  same thing on every platform.

When it finds one it prints the line it found it on, because a read of a temporary path in a test that
asserts its absence and a write of one are different decisions; the guard reports the line and does not
pretend to decide which it is.

Mutation, on a copy under /tmp: a test file with `P = "/tmp/a-real-path.json"` added ->
"tests/test_mutated.py:1 names the temporary path '/tmp/a-real-path.json' in code ... TMP PATHS: 1 literal
path(s) in 1 of 2 file(s) read", exit 1. Emptying the allowlist on the real tree makes the guard flag its
own two literals, so the exception list is load-bearing rather than decorative.

## 1.1.155 - 2026-12-30

**CI caught a Windows-only fault in the new test, and the fix is portable**

The push of 1.1.154 came back red on one job: "windows-latest / python 3.12", step "Unit tests (no
network)". The fault was in `tests/test_commit_script.py`, which wrote its message file to `/tmp` - a path
that does not exist on Windows. It passed on Linux and on the served page; CI is the only place it could
have been seen.

The test now writes into `tempfile.mkdtemp()` and removes it with `addCleanup`, so the same test runs
wherever the suite runs. Its pass line is unchanged: 7 tests, both refusals proved to fail when the
refusal is removed.

This is the enforcement working as intended: the gate that could not be run here ran there, on a platform
this lane does not have.

## 1.1.154 - 2026-12-30

**The figure that named the code's words now names the words the code actually uses, and a guard holds it**

The mechanisms figure carried the sentence "The stage names are the ones the code uses". Its five stages are
labelled collect, attribute, weigh, say what was not checked and replay. Two of those five - attribute and
say what was not checked - appear nowhere in the tool; the code calls them `provenance` and `not_checked`. A
reader who took the sentence at its word and searched the source for "attribute" would find nothing, and
would be right to distrust the rest of the caption.

The caption now reads "The code's own names for the five, in this order, are enrich, provenance, weight,
not_checked and replay." `scripts/check_stage_names.py` reads that sentence, requires exactly five names,
and requires every one of them to occur as a word in the tool's own files, so the page cannot name a stage
the code does not have and cannot lose the sentence that says which words it does.

Pass line: "stage names: the page names 5 stage(s) - enrich, provenance, weight, not_checked, replay - and
every one of those words is in the code".

Mutations, on a copy under /tmp: "not_checked" replaced by "attribute" in the page -> "the page says the
code calls a stage 'attribute', and no file in the tool uses that word ... 1 of 5 named word(s) are not in
the code"; the sentence deleted -> "the page no longer says which of the code's own words name its five
stages". The unmutated copy of the same page passes, so the case separates the two. The enumerated floor
rises from 50 to 51.

**The gate can be run here again, and the mutation guard was the reason it could not**

`check_all.py` takes about seven minutes, and a single command in this environment is capped at about two.
Two detached attempts to outlive the cap were killed with "detached child processes were terminated after
bash returned", so the gate could not be run at all - the thing that enforces this repository could not run
where the work happens, which is the same class of fault as a guard that only exists in a hook.

`check_all.py --shard K/N` splits the guards into N ranges, asserts before running anything that the ranges
cover every guard exactly once, prints its own range, runs the test suite in the last shard only and says
so in the others, and refuses a bad index: `--shard 5/4` exits 1 with "check_all: --shard 5/4 is not a
shard of a run: index must be 1..4". The floor is still checked against the whole repository, and
`--shard 1/1` is the full gate rather than a weaker thing wearing its name. Measured: 16 shards, 15 pass,
and the four guards of the one slow shard pass individually.

`scripts/check_generators_fail.py` was the guard that could not fit even alone: 26 cases, each running its
guard twice, and every run copied the whole tree including `.git`. `--from N --count M` runs a slice and
prints "cases 7-12 of 26"; the README coverage sentence is checked by the run that reaches the last case.
The copy now builds a small `.git` of its own - refs, HEAD and an alternates file pointing at the real
object store - instead of copying thousands of loose objects across filesystems where a hard link is not
possible. A whole slice of six cases fell from over 110 seconds to 64, and all 26 cases pass in five
slices. The copy still proves it can read the real history: `git cat-file -e HEAD^{tree}` inside it.

**Two guards that could not do what they claimed**

`scripts/check_test_count.py --write` rewrote the README sentence and the landing page tag but never
FACTS.md, which states the same count in the same sentence - so its own remedy left the guard failing, and
a second `--write` printed "README updated: [] -> 274 tests" while the count had not moved. It now writes
FACTS.md too and reports "FACTS.md updated: [267] -> 274 tests"; the pass line reads "README states 274
tests in 3 place(s), FACTS.md in 1, the landing page in 1, and the suite runs 274".

`tests/test_worktree.py` caught the staging trap in this release's own work: `pyproject.toml` was edited
from 1.1.153 to 1.1.154, the two strings are the same length, and after a sandbox pause git's stat cache
called the file clean while the disk held the new version. `git status --porcelain` showed nothing and
`git add -A` skipped it; `git update-index --really-refresh` did not clear it either, and `touch` followed
by `git add` did. The test's sentence is the one that named it: "pyproject.toml - git calls it clean, and
its content is not the committed blob".

**Commits carry his identity by construction, not by a hook**

`.githooks/pre-commit` does not run in this environment: proved by a scratch repository whose pre-commit
and commit-msg hooks each echo their name and printed nothing while the commit went through, and by
`git config --show-origin --get-all core.hooksPath` printing `file:.git/config  .githooks` and
`command line:  /dev/null`. Nothing depended on it for the staging guard - `check_all.py` runs
`check_staged.py --intends-all` as a step - but nothing checked the identity before a commit, and a
readback after the fact is how a wrong identity reaches the remote.

`scripts/commit.py` sets GIT_AUTHOR_NAME, GIT_AUTHOR_EMAIL, GIT_COMMITTER_NAME and GIT_COMMITTER_EMAIL in
the environment it commits with, drops any exported GIT_AUTHOR_DATE, refuses a message carrying a
co-author or signed-off-by trailer, runs `check_staged.py --intends-all` itself, commits, and reads the
four identity fields back. Its refusals are tested by `tests/test_commit_script.py` (7 tests), and each
refusal is proved to fail when the refusal stops refusing: with the identity check removed the script
walks past it to the next refusal and the test fails naming that.

## 1.1.153 - 2026-12-30

**A run where every source fails is driven, and the page is held to what it promises about one**

The console's prose makes three promises about a browser run: it cannot read the public blocklists or another
site's TLS and HTTP headers, a run missing them says it is partial, and the "not checked" list names what was
skipped. Those promises are the page's argument - a score without the list of what was skipped is the failure
mode the tool exists to avoid - and no guard had ever driven a run to check them.

`scripts/check_console_partial.py` serves the repository locally, points every other hostname at a dead port
so no collector can answer, types an indicator, presses Enrich with a real mouse event at 390 and 1440, and
reads what the page says when every source fails. Measured on the served page: "done in 0 fields, 8 source
errors"; the verdict card reads "no answer —/100" with "no source answered for this indicator, so this is no
result rather than a low score"; and a "Partial run:" sentence names the public blocklists and the TLS and
HTTP headers, above a "Not checked" list.

Pass line: "console partial run: 8 check(s) at 2 width(s) - with every source dead, the status reports 0
fields and its source errors, the verdict says no answer rather than a low score, the partial-run sentence
names the blocklists and the TLS and HTTP headers, and the not-checked list is there", 6.0s.

Mutations, both restored byte-for-byte: the partial-run sentence stops naming the blocklists -> "the
partial-run sentence does not name blocklists - it reads 'Partial run: this page cannot read some so...'";
the no-answer verdict stops explaining itself -> "the verdict card does not say this is no result rather than
a low score - it reads 'no answer —/100 no...'". The enumerated floor rises from 49 to 50.

## 1.1.152 - 2026-12-30

**The README's screenshots are re-rendered from the page whose heading they show**

1.1.151 changed the measured-numbers heading to "Five numbers, two files." The README's screenshot of that
section was rendered from an older page and still showed "five files", so the image would have contradicted
the sentence beside it - the same fault, in a picture, where no guard reads.

`scripts/render_screenshots.py` re-renders from e01a6cd, which is the commit carrying the new heading, and the
sidecar records that commit: "screenshots: 3 image(s) recorded as rendered from e01a6cd, a commit on main, and
the 5 figure(s) the record names are what results/figures.json held there and holds now."

This is the first use of the rule added in 1.1.140, that the renderer refuses when the page files differ from
HEAD: the images had to be rendered from a commit, not from a working tree that had not landed yet, so this
took two commits rather than one.

## 1.1.151 - 2026-12-30

**The section heading counted files it does not use**

The measured-numbers section is headed "Five numbers, five files." It has five cards and they cite two files:
bench/results/summary.json three times and bench/results/rows.csv twice. Each card names its own source under
it, so a reader could check the claim line by line and find it wrong at the top of the section. I noticed it
while fixing my own version of the same mistake in 1.1.150, where a sixth card made the heading false.

The heading now reads "Five numbers, two files." and the README's caption of that screenshot says the same,
naming which numbers come from which file. The per-card sources are unchanged and still name the file each
number came from.

## 1.1.150 - 2026-12-30

**The page's own weight is stated in prose, not added as a sixth card, because the heading counts the cards**

1.1.149 added the page's weight as a sixth card in the measured-numbers section. That section's heading reads
"Five numbers, five files." and the five cards under it are the bench's numbers, each sourced to
summary.json or rows.csv. A sixth card made the heading false, and the heading is prose a reader trusts.

The number is stated in a sentence under the section instead: "The page itself weighs 123.8 KB of code and
248.7 KB of pictures, weighed from the files it ships by scripts/check_page_weight.py." It sits outside the
generated region, so the renderer does not own it, and the weight guard compares it with the files: it fails
with "index.html states its own weight as something other than '123.8 KB of code and 248.7 KB of pictures'"
when the sentence drifts, and with "results/page_weight.json records ... ; the files weigh ... now" when the
record is stale. Both mutations were run and restored byte-for-byte.

The self-reference needs two passes and now says so: the sentence is part of the page it measures, so writing
it changes the number, and the guard names the two commands to run rather than leaving a reader to guess.

## 1.1.149 - 2026-12-30

**The page that argues every number can be checked now states its own weight, and a guard checks it**

The landing page's numbers section lists five figures, each generated from the file that owns it. The page's
own weight was not among them: the guard from 1.1.147 measured it, and a reader of the page could not see it.

The numbers section now carries a sixth card - "124.0 KB / 248.7 KB: the landing page's own code and pictures,
weighed from the 4 code and 2 picture file(s) it ships", sourced to results/page_weight.json.
`scripts/check_page_weight.py --write` records that measurement by weighing the committed files, and
`scripts/render_page.py` fills the card from the record, the same way the other five are filled from
bench/results/summary.json.

The guard closes the loop: it fails when the page states a number the files do not weigh ("index.html states
its own weight as something other than '124.0 KB / 248.7 KB'") and when the recorded file goes stale
("results/page_weight.json records 1000 and 254658 bytes for index.html; the files weigh 126991 and 254658
now"). Both mutations were run and restored byte-for-byte.

One wrinkle worth recording, because it is a property of any page that states its own size: the sentence is
part of the page it measures. Writing the card changes the weight, so the order matters - record, render,
then check. It converges in one pass because the sentence's length does not change when the number does, and
the guard says which two commands to run when it has not.

## 1.1.148 - 2026-12-30

**Both pages are weighed now, not just the landing page**

1.1.147 put a budget on the landing page's own code. The console - the heavier of the two, and the one that
carries the tool itself - still had no number of its own; the "59.7 KB, 7 requests" in the record is a
transfer measurement taken by hand, not something a commit is checked against.

`scripts/check_page_weight.py` now walks every page listed in `scripts/page_weight.json` and budgets each one
separately. Measured from the committed files: the landing page is 123.5 KB of code in 4 files plus 248.7 KB
of pictures in 2; the console is 185.8 KB of code in 7 files - app.js 52.8 KB, batch.js 41.3 KB, collect.js
33.9 KB, extract.js 23.8 KB, style.css 14.1 KB, console.html 11.2 KB, score.js 8.7 KB - and no pictures.

Pass line, one per page: "page weight: console.html: 185.8 KB of code in 7 file(s) (budget 195.3 KB), plus
0.0 KB of pictures in 0 file(s); largest file app.js at 52.8 KB". A budgeted page that is missing fails, a
budget file with no pages fails rather than passing with nothing weighed, and the pass line names every page
it examined.

Mutation, restored byte-for-byte: 40 KB added to app.js -> "console.html is 224.9 KB, over its 195.3 KB budget
by 29.6 KB - either take something out or raise the budget in scripts/page_weight.json and say why in the
commit".

## 1.1.147 - 2026-12-30

**The page that publishes everyone else's numbers now has one of its own**

Every figure on the landing page is generated from the file that owns it. The page's own weight was the one
number nobody had: the tool's latency is benchmarked and published, and the page publishing it had never been
weighed.

Measured on the served page at 390 with the browser's own resource timings: 204.4 KB, 7 requests, LCP 152 ms,
CLS 0 - all seven requests same-origin, the page, one picture, the font stylesheet, mech.js, two woff2 files
and the favicon, so the "no third party" claim holds on the landing page as well as in the tool.

`scripts/check_page_weight.py` walks the page's own references and adds up what a commit controls: the markup,
its inline CSS, the scripts and stylesheets it links. Pass line: "page weight: 123.5 KB of code in 4 file(s)
(budget 136.7 KB), plus 248.7 KB of pictures in 2 file(s); largest file docs/img/console-hash-card.png at
148.4 KB", and it fails when a referenced file is missing or the code crosses the budget in
`scripts/page_weight.json`.

Pictures and font files are reported, not budgeted, and the docstring says why: pictures are content and
loaded lazily, and `fonts/fonts.css` declares 70 faces of which a browser picks two or three, so summing them
offline would measure a catalogue rather than a download. What the budget covers is the part that grows a line
at a time in commits about something else - the markup is 87 KB today, most of it inline CSS, and nothing was
watching it.

Mutations, both restored byte-for-byte: adding 20 KB of markup -> "the landing page is 143.1 KB, over its
136.7 KB budget by 6.3 KB"; deleting a referenced file -> "the landing page loads favicon.svg, which is not in
the repository". The enumerated floor rises from 48 to 49.

## 1.1.146 - 2026-12-30

**A deploy the guard could not confirm no longer exits 0**

Noticed while landing 1.1.145: for about ninety seconds after the push, check_live printed "unverified:
GitHub Pages last deployed 7682755, this checkout is ca1ed46" and exited 0 - the same status as "the served
site is the committed site". The line was honest; the exit code was not. Anything that reads only the status
would treat a question the guard could not answer as answered.

check_live now exits 0 only when it verified, 1 when the deployment claims this commit and serves something
else, and 2 when it could not decide - the deploy record lagging, the API rate-limiting, a file that did not
fetch. The reason it stays out of 1 is unchanged and still right: a deploy that is a minute behind is not a
defect in the repository, and a guard that cries wolf gets ignored. What changed is that "I could not tell" is
no longer indistinguishable from "verified".

The two fallback paths in tests/test_check_live_fallback.py asserted 0; they now assert 2, because they were
encoding the old contract. 267 tests pass. Proved both ways: `check_live.unverified("...")` returns 2, the
fallback test that reaches it through `main()` gets 2 with the same message, and the verified run on ca1ed46
still prints "the served site is the committed site: 9 files identical, deploy ca1ed46" and exits 0.

## 1.1.145 - 2026-12-30

**The console's list controls are pressed, including the one that writes to the visitor's device**

The batch panel has three controls no guard pressed: "Analyse list", "Clear", and the "remember this list"
box. The box is the one that matters - it is the only control on the page that stores anything on the
visitor's machine - and its promise is narrow: nothing is stored unless it is ticked, what is stored is said
out loud with its size and time, and Clear deletes it.

`scripts/check_console_batch.py` serves the repository over a local http server, presses all three with real
mouse events at 390 and 1440, and reads the browser's own storage back. It requires: the box unticked and
nothing stored at load; ticking it, analysing a two-line list, the page naming the two entries, showing the
section, storing the list and saying what it stored; Clear emptying the box, hiding the section, clearing the
status, unticking the box, deleting the stored list and saying it deleted it; and, with the box unticked,
analysing a list storing nothing at all.

Pass line: "console list controls: 10 check(s) at 2 width(s) - the remember box starts unticked with nothing
stored, Analyse list reports the entries it found, stores the list only when the box is ticked, and Clear
empties the box, hides the section, deletes the stored list and says so; with every off-server request
blocked", 13.7s.

Three mutations, each restored byte-for-byte: making the box no longer opt-in (`rememberTicked()` returning
true) -> "with the remember box unticked, analysing a list still stored it on the device"; making Clear stop
deleting -> "Clear left the list stored on the device"; ticking the box in the markup -> "the remember box is
already ticked when the page loads, so a visitor who never asked for it would have their list stored".

Two of my own mistakes on the way, both found by the guard failing: typing with per-character key events
landed nowhere, so the guard now types the way a paste does with the browser's own insertion; and the first
version asserted the status still said "found 2 entries" after a 1.5-second wait, by which time the page had
moved on to "querying 1/2" - it now accepts the count in whichever sentence the page is on.

## 1.1.144 - 2026-12-30

**The newest action owns the console's status line**

Found on the live page while pressing the chips: press a Try chip, then a captured-case chip while the run is
still going, and the run's progress message overwrites the case's sentence. The verdict on screen was the
case's; the line under the box said "querying RDAP registration data...", which tells a reader the wrong thing
about what just happened.

`run()` and the captured-case handler now take a ticket from one counter and only the newest writes the status
or re-enables the button - the idiom the batch path already used with `runTicket`/`mine()`.

The first version of the regression case could not fail: with every hostname pointed at a dead port the run
finishes before a local case fetch does, so the older action never finished last and the ordering the case
existed to catch never happened. It passed on both the fixed and the broken code. That is not a guard.

The case now builds the ordering instead of hoping for it. CDP's Fetch domain pauses the run's requests; the
case chip is pressed while they are held; the case reports; then the held requests are released, so the older
action provably finishes last. Against the unfixed code that fails with "a captured case loaded while a run was
in flight (6 request(s) held) ended up reporting 'querying RDAP registration data...' once the run finished";
with the ticket it passes. Both directions were run.

Pass line: "console chips: 12 chip(s) pressed and 2 held-request race(s) driven at 2 width(s) - ... a case
loaded while a run was held open still owns the status line once that run is released", 33.6s.

## 1.1.143 - 2026-12-30

**The three states 1.1.142 added are now guarded, not just measured once**

1.1.142 gave the hero buttons a press state, a focus ring and a reduced-motion rule. I measured all three on the
served page and none of them was guarded: check_cta_hover.py still asked only whether a button answers a
pointer. A measurement is not a guard - the next change could have taken any of the three away and the suite
would have stayed green.

check_cta_hover.py now drives every state at 390 and 1440 in both themes:

  * press - the button is held down with a real mouse event, `:active` must be set, and the pressed state must
    differ from that control's own hover in background, border, colour, filter or transform, so a press that
    is only a hover with a source-order tie fails;
  * focus - real Tab presses from the top of the page must reach the control with `:focus-visible` set and an
    outline of at least 2px that is not `none`;
  * reduced motion - with `prefers-reduced-motion: reduce` forced, the hover must not lift (transform none) and
    must still change something else, so the feedback is not simply deleted.

Two measurement bugs of mine were fixed on the way, both found by the guard failing rather than by reading it:
the document height is now compared inside each control's own rest-to-hover transition, because the page's
height changes between controls as a lazy image arrives and the old comparison measured the page loading; and
the press is released away from the element, because releasing over a link navigates and ends the run.

Pass line: "cta hover: 8 combination(s) examined (2 control(s) at 2 width(s) in 2 theme(s)) ... a press that
differs from its own hover with :active set, a focus-visible ring of at least 2px reached by real Tab presses,
and no lift under prefers-reduced-motion:reduce", 40.8s.

Mutations, each restored byte-for-byte: deleting `.btn.alt:active` -> "the .btn.alt looks exactly like its
hover state while pressed (background 'rgba(0, 0, 0, 0)', filter 'none' ...)"; deleting the focus-visible rule
-> "the .btn takes focus with outline '1px' 'auto', which a keyboard reader cannot see"; deleting the
reduced-motion rule -> "the .btn still lifts under prefers-reduced-motion:reduce (transform
'matrix(1, 0, 0, 1, 0, -1)')".

## 1.1.142 - 2026-12-30

**The secondary button presses, the CTAs take focus, and the lift stands down for reduced motion**

One patch from the design lane, three states, measured here on the built page at 390 and 1440 in both themes.

The secondary's press was inert because `.btn.alt:hover` (0,3,0) outranked `.btn:active` (0,2,0), so a press
kept the hover's filter and label colour and only the transform moved, on a source-order tie. `.btn.alt:active`
now matches the hover's specificity and follows it: pressing "Read the source" takes the background from
rgba(0,0,0,0) to rgb(234,229,245) in light and rgb(21,26,46) in dark, keeps the accent border
rgb(91,33,182) / rgb(217,138,87), returns the label to the resting colour, and holds the transform at
matrix(1,0,0,1,0,0), with `:active` confirmed true at the instant of measurement.

`.btn:focus-visible` and `.btn.alt:focus-visible` add the 2px ring at 3px offset that the theme button, the
search box and the skip target already use. Reached by real Tab presses - 9 at 1440, 5 at 390 - with
`:focus-visible` true and the computed outline "2px solid rgb(91,33,182)" in light. In dark the ring is
rgb(217,138,87): the rule uses the page's own accent variable, so it follows the theme, and that is the one
number that differs from the design lane's measurement, which was taken in light.

`@media (prefers-reduced-motion:reduce)` drops the lift and keeps the feedback: under a forced reduce
preference the primary's hover filter is still brightness(1.07) with transform none, and the secondary's hover
still turns its border and label to the accent with transform none. This is newly verified, not assumed - the
design lane could not force the preference in its environment.

## 1.1.141 - 2026-12-30

**Every chip on the console is pressed, and the case it loads is the case it names**

The console carries six chips above its two inputs: four under "Try", which put their value in the indicator
box and start a run, and two under "or load a captured CLI case", which fetch a committed case and replay it.
No guard pressed any of them, so a chip pointing at the wrong value, or a captured case that stopped loading,
would have gone unnoticed.

`scripts/check_console_chips.py` serves the repository over a local http server (a captured case is fetched,
and a file:// page cannot fetch), presses all six chips with real mouse events at 390 and 1440, and reads back
what the page says. Each captured-case chip must produce the status line its own case file dictates -
"captured case: 1.10.16.1 (2026-12-24T07:26:36Z)" for cases/spamhaus-drop-ip.json - so the guard compares the
page with the file rather than with a sentence typed beside it. Each Try chip must write its own value into
the indicator box and start something. Every hostname but the local server resolves to a dead port through
Chrome's host-resolver rules, so no collector is reached: this measures the wiring and the page's own handling
of a failed source, not the collectors.

Pass line: "console chips: 12 chip(s) pressed at 2 width(s) - each captured-case chip loaded the case it
names, each Try chip put its own value in the indicator box and started a run, with every off-server request
blocked so the wiring is what was measured", 26.1s.

Mutations, both restored byte-for-byte: a Try chip whose data-value is not its label -> "the Try chip
'github.com' put 'github.example' in the indicator box"; removing the captured-case click wiring -> "the
'Spamhaus DROP IP' chip (cases/spamhaus-drop-ip.json) reports ''; that case file says it should say 'captured
case: 1.10.16.1 (2026-12-24T07:26:36Z)'". The enumerated floor rises from 46 to 47.

## 1.1.140 - 2026-12-30

**CI went red on a tree that was fine, and the guard could not tell why**

Run 52595894617, job "guards", step "the screenshots record a commit, and that commit's figures are the ones
recorded": "the sidecar names commit ac2a0eb, which is not in this repository". The commit was in the
repository. The guards job checked out with `fetch-depth: 50`, and ac2a0eb was exactly 50 commits behind the
head, one past the fetched history - so a provenance check that had passed for weeks failed on the day its
subject crossed a boundary nobody had written down. Every other job on that run passed.

Three changes, and the order matters.

The guards job now fetches the whole repository (`fetch-depth: 0`). The depth of 50 existed because the
identity guard reads the last fifty commits; a second guard reads a commit named in a sidecar, which is a
different question with no fixed depth. The repository is 16 MB.

`scripts/check_screenshots.py` no longer asks only whether the object is in the object store. It requires the
recorded commit to be on the branch being checked (`git merge-base --is-ancestor`), and its pass line now names
that branch: "3 image(s) recorded as rendered from 7449dec, a commit on main". When the clone is shallow and
the object is absent it says so and says it cannot decide which of the two reasons applies, instead of
reporting a rewrite it has not established.

The screenshots are re-rendered from the current head, so the record names a commit one back rather than fifty
back, and `scripts/render_screenshots.py` now refuses to render when the page files it captures differ from
HEAD: a sidecar that names a commit the images are not of is worse than no sidecar.

Mutations: a sha that is not in the repository -> "this clone does not carry, and this clone is shallow (120
commit(s) reachable on main): either the commit was never here or it sits beyond what was fetched"; a commit
created on no branch (`git commit-tree`) -> "which is in this repository but not on main - a reader following
the record would not find the page it describes". Both restored byte-for-byte.

## 1.1.139 - 2026-12-30

**The page's own search is driven the way a reader drives it**

The landing page ships a search dialog behind a button in the header: "/" or Cmd-K opens it, it lists the
page's sections, typing narrows the list, ENTER opens the first match and ESC closes it. No guard touched
`.searchbtn` or `#syssearch`, so the whole feature could have stopped working with every check green. This
is the same gap the design lane found on the hero buttons, one feature over.

`scripts/check_page_search.py` presses the header button with a real mouse event at 390 and 1440, types with
real key events, and requires: the dialog opens with the cursor in its input; the unfiltered list names all
7 sections the page has; three queries taken from a section's own words narrow the list and offer that
section; a query that matches nothing says so; ENTER closes the dialog, moves the address to that section
and lands it below the sticky header rather than under it; ESC closes and returns the cursor to the button;
and "/" opens it again. Pass line: "page search: 8 check(s) at 2 width(s) - ... all 7 section(s) ...", 18.0s.

Nothing compared it before. Three mutations, each restored byte-for-byte: removing the ESC handler fails
with "ESC left the dialog open" and "ESC left the cursor on 'sysq' instead of the search button"; removing
the click listener fails with "pressing the header search button left the dialog closed"; making the filter
match everything fails with "the query 'limits' did not narrow the list (7 of 7)" and "ENTER on the query
'limits' went to '#fields' instead of #limits". The guard itself first failed on two of its own bugs - a
stale open state and an id-only focus check - before it was allowed to pass. The enumerated floor rises from
45 to 46.

## 1.1.138 - 2026-12-30

**The command line and the page are compared on the same saved case**

The two front doors share one scorer, and until now nothing compared them: a reader who replayed a case in
the console and the same case on the command line had to take the agreement on trust. This is the lane's
own next item, the CLI's output against the page's.

`scripts/check_cli_page_parity.py` replays six committed case files both ways - every file in `cases/` and
the first and last two of the bench's 294 - and compares the stored score, the recomputed score and the
band, then requires the page to say it used no network and the command line to say MATCH. The sample is
named in the pass line, with the count it left alone, rather than implied to be the whole bench.

Measured before: nothing compared them. After: "cli and page: 6 of 294 committed case file(s) replayed
both ways (3 in cases/, the first and last two of the bench) - the stored score, the recomputed score and
the band agree, and the page says no network was used", in 15.2s. A batch file is named as a batch file:
the command line refuses one by design and says to use the page's control.

Mutation: adding one to the score the command line prints as stored fails with "the page stores 0/100
no_signal and the command line stores 1/100 no_signal" on every sampled file; the file was restored
byte-for-byte. The enumerated floor rises from 44 to 45.

## 1.1.137 - 2026-12-30

**The hover state now has a guard, and a guard can no longer break the repository it checks**

1.1.136 gave the hero buttons a hover state. Nothing in the suite measured it: the design lane found the
buttons flat on the served page, and the same finding would have gone unnoticed a second time, because every
browser guard asked whether a control can be pressed, never whether it answers a pointer first.

`scripts/check_cta_hover.py` drives a real pointer at each hero button on index.html at 390 and 1440, in the
light and the dark theme, and compares the computed filter, transform, border colour and text colour at rest,
under the pointer, and after it leaves. Eight combinations are examined and the pass line says so. A change
counts only if it paints something: brightness(1), contrast(1), translate(0) and an identity matrix differ from
the resting string while leaving the control exactly as it was, so they are refused. A non-zero transition is
required, a return to the resting values is required, the document height must not move, and a control that
changes size on hover is failed. The subject is file://index.html because `check_live.py` proves the served
site is the committed site file for file.

Three mutations were run against it and each restored the file byte-for-byte afterwards: deleting both :hover
rules failed with ".btn.alt does not answer the pointer", setting the hover to brightness(1) with translateY(0)
failed the same way, and setting the transition to none failed with ".btn.alt changes with no transition
('0s'), so the change jumps".

`scripts/check_generators_fail.py` broke a tracked file in place and restored it in a `finally`. A SIGKILL
skips a `finally`: a killed run of that guard left index.html stating 268 tests while the suite ran 267, which
a later commit could have carried. It now copies the tracked tree and .git into /tmp once (0.2s for the copy
loop, against 9.1s for the tar stream it replaced), breaks the copy, runs the copy's own guard against it, and
never writes to a tracked path. It also records the repository's tracked state before and after and fails if
that changed, so a write-through would be reported instead of assumed impossible. The property was observed the
hard way: a run killed mid-case left the tree untouched, where the old code left it broken.

The guard now covers 26 artefacts, including the hover rule, so the sentence in the README that states the
count is compared with the cases the guard runs. The enumerated floor rises from 43 to 44.

## 1.1.136 - 2026-12-29

**The hero buttons answer the pointer, like every other control on the page already did**

Found by the design lane's CTA audit, which measured all nine pages and reported that 9 of 9 primary buttons
show no background, colour, shadow or transform change on hover and a transition-duration of 0s. On this page
the hero's two buttons were the only flat pair: the nav links, the chips and the batch row's copy button all
answered the pointer, and the two buttons a visitor is meant to press did not.

`.btn` now carries a 160ms transition on filter, transform, border-color and colour; on hover it brightens to
`brightness(1.07)` and lifts 1px, and `:active` darkens to `.94` and drops the lift. `.btn.alt` moves to the
accent border and accent text on hover, the same idiom the page's ghost controls use.

Measured on the served page before this change (1.1.135) and on the built page after, at 1440 and 390, in both
themes:

* before: `.btn` filter `none` -> `none` on hover, transition-duration `0s`, at every width and theme;
* after: filter `none` -> `brightness(1.07)`, transform `none` -> `translateY(-1px)`, transition `0.16s`, and
  both return to rest when the pointer leaves;
* `.btn.alt` after: border and text `rgba(32, 27, 51, 0.28)`/`rgb(32, 27, 51)` -> `rgb(91, 33, 182)` in the
  light theme and `rgb(217, 138, 87)` in the dark one, back to rest on mouse-out;
* document height is unchanged by the hover state at every width (10312 at 1440, 18636 at 390), so the rules
  cost nothing at rest.

`:focus-visible` is deliberately not part of this change; it is a separate one.

## 1.1.135 - 2026-12-29

**Both download buttons are pressed, and a file has to arrive**

The export contents are checked by reading `IOCTRACE_UI.batchJson()` and `caseJson()` - which proves the builders,
and proves nothing about the buttons. A handler that throws, a button that is disabled, or a download the browser
refuses would leave the API returning perfect JSON while the reader got no file.

`check_replay_claim.py` now presses "Download batch JSON" and "Download case JSON" with real mouse events, with the
browser's download path pointed at a temp directory, and requires a file to arrive, to parse as JSON, and to carry
the keys it promises (`rows`, `replayed_by`, `tool` for the batch; `evidence`, `verdict`, `replayed_by` for the
case).

Measured on the page at 390: pressing the batch button produced `ioctrace-batch-20261227191735.json`, 7731 bytes,
11 keys; pressing the case button produced `ioctrace-rbxawards.info.json`, 6772 bytes, 6 keys. Proved it can fail:
with the batch button's handler removed it exits 1 - "Download batch JSON: pressing 'Download batch JSON' produced
no file". Guard's line now ends "... 1 copy button clicked and the clipboard read, 2 download button(s) pressed".

No page markup or stylesheet changed in this release.

## 1.1.134 - 2026-12-29

**Every control is hit-tested: nothing is painted over a button**

The guards added tonight press buttons and read what happens, but a scripted click does not care what is painted
over the element it clicks. A sticky bar, a fixed overlay or an absolutely positioned badge could cover the
Analyse button on a phone and every check here would still pass, while a reader found the button dead.

`scripts/check_controls_hittable.py` walks every visible `button`, link, input, select, textarea and
`[role=button]` on both pages at 390 and 1440, scrolls each one into the viewport and hit-tests the middle of its
first line box. The element under that point must be the control itself or something inside it. Off-canvas
elements - the "Skip to content" link, reachable by keyboard and not by pointer - are counted separately rather
than failed. The number examined is printed with a floor per page, so a page that loses its controls fails instead
of passing with nothing checked.

Measured on the served pages: 84 controls across both pages at both widths, every one hittable, 2 off-canvas
keyboard-only elements. So nothing is covered today.

Proved it can fail: with a transparent `position: fixed` overlay added over the whole page, the check exits 1 with
50 problems, including "'Analyse list' (button#batch-run) is covered - the point at [222, 441] hits body instead".
Guard floor rises to 43. Guard's line: "controls hittable: 84 control(s) on 2 page(s) at 2 width(s) - every one was
scrolled into the viewport and the element at its middle was the control itself, with 2 off-canvas keyboard-only
element(s) counted separately".

## 1.1.133 - 2026-12-29

**The batch export says which build replayed it, the same as the case export**

1.1.131 made the single-case export keep the build that collected the file and record the build that replayed
it (`replayed_by`, with `recomputed` beside the stored verdict). The batch export was left as it was, and
measured on a batch whose `tool.version` is 1.0.0 it showed the gap: the export kept `tool: 1.0.0` - correct -
and said nothing about the build that had just read it back. Two exports of the same kind of replay disagreed
about what a replay records, and a batch a newer build replayed was indistinguishable from one it collected.

`replayBatch()` now writes `replayed_by: {name, version}` into the combined object, so the downloaded batch
carries the file's own `tool` block and the replaying build beside it. Measured after: replaying the 1.0.0
batch exports `tool: {name: ioctrace, surface: web, version: 1.0.0}` and `replayed_by: {name: ioctrace,
version: 1.1.133}`.

`check_replay_claim.py` requires both: the exported batch must carry a `replayed_by` version and must keep the
file's `tool` block unchanged. Proved it can fail: with `replayed_by` removed it exits 1 at both widths - "the
exported batch does not say which build replayed it".

No page markup or stylesheet changed in this release.

## 1.1.132 - 2026-12-29

**The permalink button is pressed, and the link it gives is opened again**

"Copy a permalink" promises a visitor can hand the same list to a colleague, with the list carried in the part
of the URL after the `#` so it never reaches a server. Nothing in this repository had pressed the button, and a
button that copied the page address without the list would have passed every check here: the reader would find
out after sending the link.

`scripts/check_permalink.py` loads a batch, types a list, clicks the button with a real mouse event, reads the
clipboard, and then opens the link it got. Measured on the page at 390 and 1440: the clipboard holds
`...console.html#i=8.8.8.8%2C%20example.com%2C%20https%3A%2F%2Fexample.org%2Fpath&n=1`, the box under the button
shows the same URL, and opening it puts back exactly `8.8.8.8, example.com, https://example.org/path` in the
list box with no sideways scroll. So the control works.

Proved the check can fail: with `permalinkFor` changed to return the page address with no fragment, it exits 1
with four problems - "the copied link carries no list in its fragment ('file:///.../console.html')" and "opening
the link gave back '', not the list that was typed". Guard floor rises to 42. Guard's line: "permalink: 2
pressed button(s) at 2 width(s) - each copied a link whose fragment holds the list, the box showed the same
link, and opening it gave back exactly the text that was typed".

No page markup or stylesheet changed in this release.

## 1.1.131 - 2026-12-29

**A downloaded case keeps the build that collected it and the verdict it claimed**

Replaying a saved case and pressing "Download case JSON" produced a file that had rewritten its own provenance.
Measured on `bench/results/cases/malicious-rbxawards.info.json`, collected by ioctrace 1.0.0: the exported file
said `tool: ioctrace 1.1.130` - the build that replayed it - and rebuilt the verdict object from the answer it had
just recomputed. Re-import that export and it can never show a disagreement with itself: the stored verdict has
already been replaced by the replaying build's answer, and the collecting build's name is gone.

`render()` now takes the case file it is rendering from. When the page is replaying, the export keeps the file's
own `tool` block and the verdict the file claimed, and records the replaying build and its answer beside them:
`replayed_by: {name, version}` and `recomputed: {score, band, signals}`. A live run is unchanged - it has no
original, so its `tool` is this build and its `verdict` is what it computed.

Measured after: replaying the 1.0.0 case exports `tool: 1.0.0`, `verdict: 82/critical`, `replayed_by: 1.1.131`,
`recomputed: 82/critical`, 12 evidence fields. With a case whose stored score was raised by five, the export keeps
`verdict: 87` and `recomputed: 82`, so the disagreement survives the download.

`check_replay_claim.py` now reads `IOCTRACE_UI.caseJson()` for both replays and requires the collecting build, the
stored score, the recomputed score, the schema and non-empty evidence. Proved it can fail: with the replay path
reverted, it exits 1 with 14 problems, including "the exported case says it was collected by '1.1.130', the file
says '1.0.0'" and "the exported case does not say which build replayed it".

## 1.1.130 - 2026-12-29

**The JSON export is compared with the file it came from**

The batch JSON is the record a visitor downloads and keeps, and on a replay it is the only artefact that can
show a row did not reproduce: the table shows the recomputed score, the note names the stored one, and the JSON
carries both. Nothing checked that it still carried both. Measured on `cases/batch-example.json` with one row's
stored score raised by five, the export's row reads `verdict: 10/low` (recomputed) beside `replay.stored:
15/low` (the file's), so a reader can see the disagreement.

`check_replay_claim.py` now reads `IOCTRACE_UI.batchJson()` after the replay and requires, for every row, the
indicator, the stored score in `replay.stored`, and that the row's `verdict` is the same score its `replay.again`
block records. An export that quietly replaced the stored verdict with the recomputed one would make a file look
like it always agreed with itself, and would now fail.

Proved it can fail: with the stored score dropped from the replay block, the check exits 1 with six problems,
including "JSON row 3 keeps None as the stored score, the file says 0" and the note losing its stored number.
Guard's line: "replay claim: 8 replay(s) at 2 width(s), 8 exported row(s) compared with the file, 1 copy button
clicked and the clipboard read".

No page markup or stylesheet changed in this release.

## 1.1.129 - 2026-12-29

**The copy button is clicked and the clipboard read, not assumed to work**

Every batch row carries a copy button whose title is "Copy this row as a ticket line". Nothing in this
repository had ever pressed it. A button that renders, flips its label and puts the wrong row - or nothing -
on the clipboard would have passed every check here, and the clipboard is the one place a reader takes a row
away to paste somewhere else.

`check_replay_claim.py` now replays the batch, finds the first copy button, clicks it with a real mouse event
through the browser's input pipeline, and reads the clipboard back with the clipboard permission granted. The
clipboard must hold exactly that row's ticket line - compared with the line the page says it would copy - and
the button must read "copied" afterwards.

Measured on the live page before the guard existed: the clipboard held "no-such-host-zz9q.example (domain) -
10/100 LOW - 2 signals: ... - collected 2026-12-27T19:17:34Z", exactly that row's line, so the control works.
Proved the check can fail: with the handler changed to always copy the first row, it exits 1 - "the copy button
put '10.0.0.5 (ipv4) - not queried: private (10.0.0.0/8) address' on the clipboard, not row 1's ticket line
'no-such-host-zz9q.example (domain) - 10/100 LOW ...'". Guard's line: "replay claim: 8 replay(s) at 2
width(s), 4 exported row(s) compared with the file, 1 copy button clicked and the clipboard read".

No page markup or stylesheet changed in this release.

## 1.1.128 - 2026-12-29

**The CSV row carries the row's own fetch time, not the batch's**

Two exports leave the console with the same row in them: the CSV a visitor downloads and the ticket line the
copy button puts on the clipboard. Measured on `cases/batch-example.json` replayed in the page, they
disagreed. The ticket line said the row was collected at `2026-12-27T19:17:34Z` - its own evidence's fetch
time, which is what a reader checking the source needs - and the CSV's `collected_at` column said
`2026-12-27T19:17:35Z` for that same row, because it wrote the batch's single timestamp into every row. A
reader who downloaded the CSV and copied a ticket got two different collection times for one indicator.

The CSV now writes the row's own `evidence.collected_at` when the row has evidence, and the batch time only
for a row that was never fetched (skipped, unqueried, or refused). Measured after: CSV row 2 and its ticket
line both say `2026-12-27T19:17:34Z`, and the skipped row keeps the batch time.

Two unit checks in `tests/csv_test.js` cover both cases, and `check_replay_claim.py` now compares the exports
with the file at 390 and 1440: every CSV row and ticket line must carry the row's own fetch time, its score
and its indicator. Proved it can fail: with the old column restored, the check exits 1 at both widths -
"CSV row 2 says it was collected at '2026-12-27T19:17:35Z', its evidence says '2026-12-27T19:17:34Z'".
Guard's line: "replay claim: 8 replay(s) at 2 width(s) and 4 exported row(s) compared with the file".

## 1.1.127 - 2026-12-29

**The batch replay's reproduction count is checked in the browser too**

1.1.126 put the single-case replay sentence under a browser check. The batch replay is the other path
that makes the same promise, and it had never been exercised outside the unit tests: drop a batch file in
and the page prints "replay: N of M scored row(s) recomputed to the identical score, band and signal list
from the saved evidence", names any row that did not reproduce, and otherwise says every scored row
replayed.

`check_replay_claim.py` now replays `cases/batch-example.json` at 390 and 1440 as well. The file must be
reported as 2 of 2 scored rows reproduced with the note that every scored row replayed, with all three
rows rendered and the evidence table filled; a copy with the first scored row's stored score raised by
five must be reported as 1 of 2, must say a row did not reproduce, and must name that indicator with its
stored score.

Proved it can fail: with `replayRows` forced to mark every row as reproducing, the check exits 1 with six
problems, including "a batch file with one row's stored score raised by five reported 'replay: 2 of 2
scored row(s) recomputed to the identical score, band and signal list' where 1 of 2 was expected" and "the
note does not name no-such-host-zz9q.example". Guard's own line: "replay claim: 8 replay(s) at 2 width(s)
- ... the batch file reports 2 of 2 scored row(s) reproduced with every row replayed, and a copy with one
row's stored score raised by five reports 1 of 2 and names no-such-host-zz9q.example with its stored
score".

No page markup or stylesheet changed in this release.

## 1.1.126 - 2026-12-29

**The replay sentence is now exercised in the browser, including the case where it must fail**

The console's central claim is the sentence it prints above the evidence when a visitor drops a saved case
file in: that the file recomputed to the same score, band and signal order with no network. The scoring
code is proved in Python by the test suite and the bench replay. What was not proved is that the page a
visitor loads says the right thing - and a page that printed "Replay matched" no matter what it computed
would have passed every check in this repository.

`scripts/check_replay_claim.py` replays two files at 390 and at 1440 and reads the sentence the page
prints. The saved case (`malicious-rbxawards.info.json`, stored 82/100 critical) must report a match and
name that stored verdict; a copy of the same file whose stored score was raised by five must report
"Replay MISMATCH" naming both numbers, with the evidence table filled both times, so a silent failure
cannot read as a match.

Proved it can fail: with `BATCH.compareVerdict` made to return "same" unconditionally, the check exits 1
at both widths - "a file whose stored score was changed by five still reported 'Replay matched: stored
5/100 no_signal, recomputed 0/100 no_signal'". Guard's own line: "replay claim: 4 replay(s) at 2 width(s)
- the saved case (stored 82/100 critical) reports a match naming that verdict, and a copy with its stored
score raised by five reports a mismatch naming both numbers". The guard floor rises to 41.

No page markup or stylesheet changed in this release.

## 1.1.125 - 2026-12-29

**The guard on the source count read past one of the copies**

The page states "twelve sources" in several shapes, and `check_source_count.py` reads every copy of
that number in README, index.html, console.html and FACTS.md - 21 of them. Its pattern allowed one
adjective between the number and the noun (`(?:keyless )?`), and the comparison table says "twelve
public sources", which is not "keyless". That copy was outside the check: with the page changed to
"thirteen public sources" and the code still reading twelve, the guard printed its pass line and exited
0.

The pattern now allows either adjective. The same edit fails: "a published document says 13 sources and
the code has 12", exit 1. The pass line reports 22 copies read, one more than before, which is the copy
that was being skipped.

No page markup or stylesheet changed in this release; the version bump is the only content change.

## 1.1.124 - 2026-12-29

**The signals table stops scrolling the whole page on a phone**

The console has three tables. The evidence and batch tables were fixed in 1.1.120 to 1.1.123; the
signals table was the one nobody had measured, and it is the only one not inside a scroll box. With four
signals - `bench/results/cases/malicious-rbxawards.info.json` replayed at 390 - its four columns came to
400px inside a 333px panel, five of the twenty cells sat outside the viewport, and because there is no
scroll box the whole document scrolled sideways: document scrollWidth 421 at a 390px viewport.

Below 700px each signal is now a labelled block: Weight, Signal, Detail and Evidence field stack under
their names, the four-column header is hidden, and the page measures 375 again with all twenty cells
inside the viewport.

Two smaller faults came out of the same measurement. `.signals .w { width: 74px }` sized the weight
column for the desktop table, and once the cell became a block it kept that width, so its label and
value needed 110px in a 74px box; the phone block now lets it size itself. And the cells are sized
`minmax(0, 1fr)` with `overflow-wrap: anywhere`, as the other two tables are, so a long detail breaks
inside its column instead of widening the row.

`check_evidence_phone.py` now replays a case with four signals as a third table, and at 390 requires the
page not to scroll sideways, the header hidden, every cell named, inside the viewport and holding no
more content than its own box; at 1440 it requires the four-column table unchanged. Proved it can fail:
with the signals phone block removed it reports "a 'evidence field' cell runs to x=268..421 outside the
390px viewport" and six problems; with the detail cell's `data-l` removed it reports "a cell carries no
column name"; with the weight width rule left in it reports "a 'weight' cell holds 110px of content in a
74px box".

## 1.1.123 - 2026-12-29

**No evidence value is cut off on a phone**

With the evidence rows laid out as blocks, the value column was still sized from its widest word, and
the value column's second track was `1fr`, whose minimum is the content's min-content width. A DNS TXT
record is one token - `google-site-verification=fTB0nnb0idOjGN8...` - so the cell measured 530px of
content inside a 289px box: 241px of the record was cut off at the cell edge and the only way to read
the rest was to drag the table's own sideways scrollbar. Every per-cell check in 1.1.120 and 1.1.122
passed, because each cell's box was inside the viewport; it was the content inside the box that did not
fit.

The value column is now `minmax(0, 1fr)` and the cell carries `overflow-wrap: anywhere`, so a token
breaks inside the column instead of overflowing it. Measured on the saved case: the evidence table's
sideways scroll 241px -> 0, the widest cell 530px of content in a 289px box -> 289 in 289, and the
record reads to its last character.

The same measurement on the batch table caught the same fault one level down: `table.batch td` sets
`white-space: nowrap` for the desktop columns, which cut the indicator off 53px into the row (342px of
content in a 289px box). The phone block now sets `white-space: normal` for both tables' cells.

`check_evidence_phone.py` now requires, at 390, that no cell hold content wider than its own box and
that neither table keep a sideways scroll. Proved it can fail: with the wrap rule removed it reports
"the evidence table keeps 241px of sideways scroll" and "a 'value' cell holds 530px of content in a
289px box"; with the nowrap override removed it reports "a 'indicator' cell holds 342px of content in a
289px box".

## 1.1.122 - 2026-12-29

**The batch result shows its score on a phone**

The batch table has nine columns: indicator, kind, score, band, top signal, fields, failed, line and a
copy button. At a 390px viewport it rendered as a table 810px wide inside a scroll box, so a reader saw
two columns - Indicator and Kind - and the score, the band and the failure count, which are the whole
answer of a batch run, sat off the right edge with nothing on screen to say the table scrolled. Measured
on the live console with `cases/batch-example.json` replayed: 3 rows, 24 cells, 18 of them outside the
viewport, table hostScroll 810 against 289.

This is the fault 1.1.120 fixed in the evidence table, in the console's other table. Below 700px the
batch table now renders each row as a labelled block: every cell carries its column name in `data-l`,
the nine-column header is hidden, and the row stacks Indicator, Kind, Score, Band, Signals, Fields,
Failed, Line and then the copy button. At 390 all 24 cells are inside the viewport (widest 289), the
page measures 375, and every row still shows its score, its band and its copy button.

`check_evidence_phone.py` replays `cases/batch-example.json` as well as the saved evidence case: at 390
it requires no sideways page scroll, the header hidden, every cell inside the viewport with a column
name, a score and a band (or a stated reason) on every row, and each copy button fully on screen; at
1440 it requires the nine-column table unchanged. Proved it can fail three ways: with the phone block
removed it reports 21 problems ("a 'signals' cell runs to x=468..648 outside the 390px viewport"), with
the score cell's `data-l` removed it reports 4 ("row 2 shows no score"), and with the whole rule gone it
fails on both tables.

## 1.1.121 - 2026-12-29

**The console no longer scrolls sideways on a phone**

A failure message can hold a long URL with no spaces in it. The notes list uses `pre-wrap`, which
breaks at whitespace, so a list item's minimum width was that URL; the grid column could not shrink
below it, and the whole page scrolled sideways - document scrollWidth 546 at a 390px viewport. The
per-cell checks in 1.1.120 all passed, because every cell was inside the viewport: it was the page
around them that was not.

`.notes li` now carries `overflow-wrap: anywhere`, so the token breaks instead of the layout. The page
measures 375 at a 390 viewport, with no element past the right edge.

`check_evidence_phone.py` now also requires the replayed page not to scroll sideways at 390, and fails
with the measurement when it does. Proved it can fail: with the wrap removed it reports "document
scrollWidth 546 against a 390px viewport".
## 1.1.120 - 2026-12-29

**On a phone the evidence table shows the two columns its own claim is about**

The console promises that every field carries the source URL and the UTC fetch time, so a reader can
check the verdict. The evidence table has five columns and, at 390px, was wider than its panel: the
last two - the URL and the fetch time - sat off the right edge behind a horizontal scroll, and the
source name wrapped into four lines, so a single row stood 140px tall. A reader on a phone saw a table
that looked complete while the two values the claim is about were the two they could not see.

Below 700px each row is now a labelled block - field, value, source, source url, fetched (utc) - with
the table itself set to display:block, because left as a table it kept sizing its columns from the
widest cell and the blocks still added up to 530px inside a 289px panel.

`scripts/check_evidence_phone.py` replays a committed case in the browser (no network: replay
recomputes from the file) and requires, at 390px, that every row shows its source URL and UTC fetch
time inside the viewport with named cells, and at 1440px that the five-column table is unchanged.
Proved it can fail three ways: with the phone block removed (a value cell runs to x=633), with the
cell labels dropped, and with the table left as display:table (cells run to x=573).
## 1.1.119 - 2026-12-29

**The console says why a live run can disagree with the stored case**

Running the console today against `fbhk8e-h3b2um-s49r-uka-kylbz.pages.dev` - an indicator the bench
recorded at 70, band high, flagged by both blocklists at 04:07Z this morning - returns 0, no signal.
That is the tool working: OpenPhish's feed is a rolling list of current entries, so an indicator
listed hours ago can drop out of it. Nothing on the console said so, which leaves a reader comparing
a live run with the case file to conclude the tool is broken.

The console now states it, beside the limits it already states: the two blocklists are live feeds
fetched at the moment of the run, so an indicator that a stored capture listed can drop out of them.

`check_page_limits.py` guards the sentence the way it guards the press limits: it fails when the
sentence disappears, and it fails when `blocklists.py` stops carrying a live https feed URL inside
the `ListSpec` for openphish or phishing_army - which is the fact that makes the sentence true.
Proved it can fail twice: with the sentence removed, and with both feed URLs replaced by snapshot
filenames (the second version of the guard counted every https URL in the file and passed on a
licence link alone, so it now reads the two entries by name).
## 1.1.118 - 2026-12-29

**On a phone the section number moves above the section, and the text gets its width back**

1.1.117 gave every section its 44px number rail back at phone width. That rail cost 44px of a 350px
column on every line: the page grew from 18364px to 21112px at 390, 15% more scrolling to show seven
two-digit numbers. Below 700px the number now sits above the section instead of beside it - the
badge becomes the section's first line, which cannot overlap the words and gives the text the full
width back. The page is 18636px at 390 now, and the badge keeps its 16-17px gap.

At desktop width the badge was clearing the eyebrow by 1px: it sat immediately above it, which passes
but breaks on any line-height change. It is lifted 8px, on the spacing scale, so the gap is 9px.

`check_section_badges.py` reports the clearance on whichever axis separates the two boxes, so the
stacked layout is measured as a vertical gap rather than a negative horizontal one.
## 1.1.117 - 2026-12-29

**Every section's number sits in its own rail, at every width**

Each section draws its number - 01, 02, 03 - with a ::before at left:0, and the stylesheet reserves a
left padding for it twice: 58px on the section rule, 44px at phone width. A later rule, written to set
the vertical band between sections, reset that padding to `var(--s4) 0`. The rail was gone at every
width, so the number painted on top of whatever the section said first - visible on a phone as "03"
over "THE MEASURED NUMBERS", and at desktop width over the mechanisms heading. A computed-style check
would have seen nothing: the badge is a pseudo-element with no box in the DOM.

The section rule keeps its left padding now, the phone rule keeps its 44px, and the limits section -
which narrows its own padding to give the capture room - keeps a 44px rail too.

`scripts/check_section_badges.py` computes each badge's box from the pseudo-element's computed style
and requires that it does not overlap the section's first text block, that it sits inside the viewport,
and that the page still fits. It runs at 1440 and 390. Proved it can fail: with the old rule restored
it reports the overlap at both widths.

The 58px rail narrows the column the drawings scale into, so `check_chart_text.py` immediately caught
the drawings painting at 12.3-12.4px at their old breakpoints; they now switch to their lists at 1200
and 880 instead of 1140 and 840, where their labels still measure 13.0px.
## 1.1.116 - 2026-12-29

**The deferred capture reserves its space, so the page does not jump when it arrives**

1.1.115 stopped fetching the limits capture on load, but left its box empty: the image measured
269x0 on a phone and 1022x0 on a desktop until it arrived, so the page was 597px shorter at 390 and
947px shorter at 1440 than before, and grew by that much when a reader scrolled to it - the cost
moved from the network to the reader, which is not the same thing as making the page lighter.

Both captures now carry their pixel size, and the phone captures - a different shape from the desktop
ones (734x1240 and 734x1630 against 1250x890 and 1250x1159) - get their own reserved ratio below
700px. Measured: the page is 10358px at 1440 and 18364px at 390, exactly the heights it had before
the change, the deferred capture's box is 1022x948 and 269x597 before it loads, and layout shift when
it arrives is 0.

`check_lazy_captures.py` now measures at 1440 and 390 and requires the reserved height to match the
loaded height within 2px. Proved it can fail three ways: dropping the size attributes (0px reserved,
a 948px jump), dropping the phone ratio (249px reserved, a 348px jump at 390), and dropping the
attribute that defers the fetch (requested at y=8690 before any scroll).
## 1.1.115 - 2026-12-29

**The capture below the fold is no longer fetched until a reader reaches it**

The page carries two product captures: one in the hero, one in the limits section about 8,700px
further down. Both were fetched on load, so every reader paid for the second one whether or not they
scrolled to it - 148 KB at desktop width, and 179 KB on a phone, more than half the page's weight on
mobile data. The limits capture now carries `loading="lazy"`.

`scripts/check_lazy_captures.py` proves both halves in a browser: every capture whose box starts
below the first viewport is not requested before any scroll, no capture inside the first viewport is
lazy (that would defer the picture a reader sees first), and scrolling the deferred one into view
loads it with a real natural size. Proved it can fail twice: dropping the attribute (fetched at
y=8690 before any scroll) and making the hero lazy (y=129, inside the first viewport).

`check_phone_layout.py` now asks for every capture and waits before measuring. Without that, a lazy
capture reports naturalWidth 0 and its scale check is skipped - the guard going quiet rather than the
page improving.
## 1.1.114 - 2026-12-29

**Every drawing is readable at the width it is shown, and every label fits its canvas**

Two faults in the band between phone width and a wide screen, and one in every drawing.

The drawings were hidden below 700px and shown above it, but a drawing is scaled to its column, so
its labels shrink with the page. At 720px of viewport the pipeline's sub-labels painted at 8.0px; at
900px they were 10.3px, still under the page's 13px floor. The phone check looks at 390 and the
desktop audit at 1440, so nothing looked between. Each drawing now switches to its text list at its
own measured point: the pipeline (940-unit canvas, 12-unit labels) at 1140px, where its labels are
exactly 13.0px, and the bar charts (720-unit canvas, 13-unit labels) at 840px.

The latency chart carried `median 2.774 s . p95 7.063 s` 52 units past a 720-unit canvas, so the p95
was clipped off the right edge at every width - the drawing rendered, screenshotted cleanly, and
silently dropped a number. The label now carries the p95 alone, which is the number the bar (the
median, named in the caption) cannot show.

`scripts/check_chart_text.py` measures both: at 1440, 1200, 1140, 1000, 900, 840, 700 and 390 it
requires every shown drawing's smallest label to be at or above 13px, every hidden drawing to show
its list, and every label to fit inside its canvas. Proved it can fail three ways: the breakpoint
back at 700 (11.2px at 1000), the bar charts kept from 700 (10.9px at 700), the list never shown,
and the long latency label restored (52 units past the edge).
## 1.1.113 - 2026-12-29

**The dark palette now has a door, and it stays one palette**

The page carried a dark palette that only a devtools user could reach. The head script honoured a
stored `theme`; nothing on the page could store one, and the terminal block kept its lavender surface
on the dark ground. A visitor who prefers dark had no way to ask, and the one page surface that ignored
the palette was invisible to every check in this repository.

The header now carries a control next to the search button. It writes `data-theme` on the document
root and the choice to `localStorage`, keeps `aria-pressed` and the label in step, and the head script
falls back to `prefers-color-scheme` when nothing is stored. The terminal block follows the theme.

`scripts/check_theme.py` operates it rather than reading it, in headless Chrome: OS dark with nothing
stored gives dark; a click writes the choice and flips the label; a second click flips it back; a
stored light beats an OS dark; a stored dark beats an OS light. It then measures contrast in both
themes and requires every text node at or above 4.5:1 (3:1 for large type), and requires that the dark
theme paints no surface lighter than the dark ground.

Measured now: light theme 388 text nodes, lowest 8.10:1; dark theme 388 text nodes, lowest 6.01:1;
the dark theme paints 18 surfaces, none above 0.55 luminance. Proved it can fail six ways: deleting
the control, dropping the system-preference fallback, dropping the `localStorage` write, deleting the
dark terminal surface, darkening that surface while leaving the light ink on it (1.17:1), and freezing
`aria-pressed` all exit non-zero.
## 1.1.112 - 2026-12-29

**Two representations of one dataset now have to agree, or the suite fails**

Every chart on the landing page exists twice: an SVG for wide screens and a text fallback for phone
widths, where the drawing's labels would paint at 4-6px. Both are generated from
`bench/results/summary.json`, so they can drift - a row added to the drawing and not to the list is a
page that tells two readers different things about the same capture.

`tests/test_chart_fallbacks.py` compares them: for every figure with a drawing, the number of
`class="lbl"` row labels against the number of list items (per-source bars 7 and 7, latency split 2
and 2), the replay matrix's 75 cells against the "75 of 75" its one-line fallback states, the
pipeline diagram's five stage boxes against its five lines, and the phone rule itself (the drawing
hidden below 700px, the list shown). Five cases, and the suite now runs 267 tests.

Proved it can fail: deleting one source line from the per-source fallback turns the row-count
comparison red.
## 1.1.111 - 2026-12-29

**The charts' own labels painted at 4-6px on a phone, so the phone gets the numbers as text**

Measured on the served page: each chart is an SVG whose viewBox is 720 or 940 units wide and whose
rendered width at 390 is 308px, so the drawing is scaled to 0.43 or 0.33 and its 13px labels paint at
5.6px and 4.3px. The drawing itself was legible enough to look like a chart, which is exactly why no
check caught it: it loads, it is not zero-sized, it does not overflow, and the numbers in it are
correct.

Each chart now carries a text fallback built from the same data - one line per bar, per latency
group, per replay figure, and the five stages of the pipeline diagram with the two places it refuses -
shown below 700px and hidden above it, while the drawing does the opposite. Measured at both widths:
at 1440 every SVG is block and every fallback none; at 390 every SVG is none and every fallback
block at 14px, with 7, 5, 2 and 1 lines respectively.

At 390 after: 0 leaf gaps over 120px, 0 contrast failures of 369, page 18364px, scrollWidth 375
inside the 390 viewport, every content item at least 8px inside, both captures at or above 0.6 scale.

Stated plainly: at phone width those four sections now carry text where they carry a drawing on a
desktop. That is a deliberate trade - a chart whose labels cannot be read is not a visual, it is a
picture of one - and the numbers are the same numbers, from the same generated region.
## 1.1.110 - 2026-12-29

**Three off-scale sizes at phone width, and a correction to a number I gave**

I had been carrying "five extra type sizes at 390 (11, 18, 19, 20, 32)". Two of those, 20 and 32,
are on the scale already; the real off-scale set was three: the mechanisms HUD at 11px, its step
headings at 18px, and the beat line's clamp floor at 19px. They are 13, 16 and 16 now, so the
rendered set at 390 is 13 / 14 / 16 / 20 / 24 / 32 plus 12 inside the chart drawings, whose type is
part of the drawing and scales with it.

Fixing them pushed three inter-section gaps to 127-132px at 390, because the section header's label
now starts its own row at phone width. The phone bands take one step down the scale (24px instead of
48), which is the same rhythm one notch tighter; the first attempt did nothing, because the band rule
later in the sheet has equal specificity and wins on order, so the phone rule needs `body main
section` to outrank it.

Measured at 390 after: 0 leaf gaps over 120px (was 3), page 17736px (was 18048), scrollWidth 375
inside a 390 viewport, 0 contrast failures, 371 content items at least 8px inside, both captures at
or above 0.6 scale.
## 1.1.109 - 2026-12-29

**The column guard had the same row bug the shared tool had, and my numbers did not change**

The shared column measure compared every column of a multi-row grid against every other column,
which on a two-row grid measures the distance between the rows rather than an imbalance a reader
sees. My guard was written from the same description and carried the same bug. It now groups
columns into rows by their top edge and compares only within a row, and its pass line names the
grid and the row each number came from:

    column balance: 3 grid(s) at 1440px, worst column imbalance 59px (limit 120), no painted
    trailing emptiness over 40px - div.hgrid row 1 of 1: 50px, div.cx-tl row 1 of 1: 59px,
    div.grid2 row 1 of 1: 27px

Still proved it can fail: one install card forced to 900px tall gives "section#install >
div.grid2: columns in row 1 of 1 end 648px apart, over the 120px limit", exit 1.

What did not change: every grid on this page is a single row, so row grouping moves no number. The
corrected shared tool reports no imbalance or painted trailing emptiness at 1440 or 390 with a 60px
threshold, and my worst is 59px, which is the same figure I reported before. Nothing I reported as a
fault disappears, because I never called the 59px a fault.
## 1.1.108 - 2026-12-29

**Section headers were a grid that computed to block, and a guard that would have said so**

Two things, and the second is why the first was found.

`scripts/check_column_balance.py` is the column measure as a guard: for every grid it compares
columns against each other (imbalance over 120px fails), and it counts painted emptiness inside a
box over 40px. A child wider than two thirds of its grid is a spanning child, not a column; a column
whose whole content is one short word is a label rail; and trailing emptiness counts only where the
box paints a background different from its parent's or a border. Painted elements count as content,
not just text and images. Where headless Chrome or websocket-client is absent it says it cannot
decide and exits 0.

Its lines: passing, "column balance: 3 grid(s) at 1440px, worst column imbalance 59px (limit 120),
no painted trailing emptiness over 40px"; failing, with one install card forced to 900px tall,
"COLUMNS: section#install > div.grid2: columns end 648px apart, over the 120px limit", exit 1.
check_all now enumerates 35 guards against a floor of 35.

The fault it led to: `.shead` - every section header - declares `grid-template-columns: 200px 1fr`
with a gap of 36px, and a later rule in the same stylesheet reset it to `display: block`. So the
label rail never happened and all seven headers stacked, which is a declared grid computing to
block: the desktop page had no label column at all, and no phone check or gap measure can see it.
Removing that one declaration restores the rail. Measured after at 1440: page 10358px (was 10514,
shorter because headers now sit side by side), 0 gaps over 120px, 0 contrast failures of 387, 3
grids balanced, phone layout unchanged (370 content items, scrollWidth 390, both captures at or
above 0.6).
## 1.1.107 - 2026-12-29

**A phone-layout guard, and two sentences it caught before it existed**

scripts/check_phone_layout.py loads the page at a 390px layout viewport and fails when scrollWidth
is not the viewport width, when any content element is wider than the viewport, when any content
element ends inside an 8px inset, or when a capture of text renders below 0.6 scale (rendered width
over the capture's own CSS width, natural/2 because the captures are 2x). Full-page band wrappers
are not content, so a full-bleed section reaching the edge is allowed; that is the layout doing its
job. Where headless Chrome or websocket-client is absent it prints "cannot decide" and exits 0
rather than passing silently, so a green run never claims a phone layout it did not look at.

Proved it can fail: forcing the install section to min-width 520px produced four problems - three
content items ending 0-1px from the edge - and exit 1. The passing line names what it examined:
"370 content item(s) and 2 image(s) at 390px, scrollWidth 390, every content item ends at least 8px
inside, every capture at or above 0.6 scale".

check_all now enumerates 34 guards against a floor of 34, and CI runs the same step.

The guard's first catch was not the layout but the prose: check_page_sources.py refused the
comparison section and the hero caption because both said the page "runs the same collectors"
without naming, in the same paragraph, the blocklists and another site's TLS and HTTP headers that
a browser cannot read. Both sentences name them now, and the guard's line reads "6 claim(s) of
parity and each names what the page cannot run".
## 1.1.106 - 2026-12-29

**The comparison section, and the pipeline diagram that was never there**

Two things, one of them a correction.

The comparison section exists now: it names VirusTotal, describes it from its own documentation
(a public API key comes from registering a VirusTotal Community account, read on 2026-12-29 at
docs.virustotal.com/docs/please-give-me-an-api-key and /reference/overview), and says what this page
adds that a reader can go and check - no key or account, every field carrying its source URL and UTC
fetch time, and a verdict that names what it did not check. It also says plainly that the verdict is
not claimed to be better: aggregating sixty engines is a larger signal than twelve keyless sources,
and what is claimed is traceability and replay.

The correction: 1.1.100's message said the pipeline section gained a diagram of the five stages. It
did not. The edit replaced the section's opening tag with an identical string and inserted nothing,
so the section kept 7 text blocks and 0 visuals while I reported otherwise, and the hash card in the
same commit is the only reason that commit's count looked right. The diagram is in the section now,
verified by parsing the section bounds rather than by trusting the edit: the string is inside
#pipeline, and the section measures 796px with 2 visuals at 1440.

Measured after, per section at 1440 (height / text blocks / visuals): fields 2973/15/3,
pipeline 796/7/2, numbers 1399/2/2, mechanisms 1490/22/2, compare 746/9/1, limits 1734/10/2,
install 492/2/1. Every section carries at least one visual. Page 10514px at 1440 (scrollWidth 1425),
17736px at 390 (scrollWidth 390), 0 gaps over 120px, 0 contrast failures of 372.
## 1.1.105 - 2026-12-29

**One spacing scale, and a gutter kept at phone width**

The page declared its own spacing ad hoc: section bands were 26px top and 30px bottom, one was
30/30, and figures invented their own margins. There is now one scale, declared once as custom
properties - 8 / 16 / 24 / 48 / 72 - and section bands take the 48, internal blocks the 24,
figure captions 16. Measured: every section reads 48/48 except the mechanisms band at 30/48,
which keeps a smaller top because its HUD sits directly under the previous section's chart.

The phone gutter: removing the limits section's side padding entirely took the limits capture from
0.58 to 0.84 but left the document at scrollWidth 390 in a 390 viewport, i.e. no margin at all, so
any element one pixel too wide would overflow instead of being absorbed. The section now keeps a
12px gutter at 700px and below: limits capture 284 of 367 = 0.77 at 390, hero 348 of 367 = 0.95,
both above the 0.6 readability line, and the document still stays inside the viewport.

Measured at 1440 after: page 9433px tall (was 9148), scrollWidth 1425, every section band 48/48.
At 390: 16083px tall, scrollWidth 390.
## 1.1.104 - 2026-12-29

**The limits figure was unreadable on a phone because of its column, not its capture**

At 390 the limits card rendered 212px wide from a 367 CSS px capture, a scale of 0.58, so its 13px
text painted at about 7.5px. Re-shooting would have fixed the wrong end: the capture was already
made at phone width, and three nested paddings were eating 138 of the 350 available pixels
(section 44, .limits 24 each side, figure 20 each side).

At 700px and below the limits column now gives way: the section drops its 44px side padding, the
panel keeps 10px, and the figure keeps 8px. Measured after, in CSS pixels (natural/2 is the
capture's own width): limits 308 of 367 = 0.84 at 390 (was 0.58, and 0.32 before the phone
capture), hero unchanged at 0.95. At 1440: hero 0.89, limits 1.54. Every capture on the page is
now above the 0.6 readability line at both widths, and the document stays inside the viewport at
390 (scrollWidth 390).
## 1.1.103 - 2026-12-29

**The product captures are re-shot at phone width instead of being scaled down**

Both product images were desktop captures rendered small on a phone. The limits card is a 625 CSS px
capture shown 964px wide at 1440 (scale 1.54) and 197px at 390 (0.32), so its 13px text painted at
about 4.1px on a phone. Every check passed: the file loaded, naturalWidth was right, the rendered box
was non-zero, nothing overflowed, contrast was fine. A phone reader got a grey rectangle where the
evidence was.

Both captures are now re-shot at a 390 CSS px viewport and served through a picture element with a
(max-width:700px) source, so the phone gets a capture made at phone width rather than a shrunken
desktop one. Verified with currentSrc at both widths rather than assumed: at 390 the served files are
console-verdict-8.8.8.8-390.png and console-hash-card-390.png, at 1440 the wide ones.

Scale in CSS pixels after the change: hero 348 of 367 = 0.95 at 390 (was 0.53), limits 212 of 367 =
0.58 at 390 (was 0.32) - improved but still under the 0.6 line, because the limits figure sits in a
narrow column at phone width and the container, not the capture, is now the constraint. That is the
next pass: widen the figure's column at phone width rather than re-shooting again.

build.json now lists 14 served files, the two phone captures included.
## 1.1.102 - 2026-12-29

**The page names its own build, and build.json proves which files that build is**

GitHub Pages serves this repository from a branch, so there is no deploy step that can write
the commit into the page. What a checker without the repo can still do is confirm that the
files a page is made of are this release's files, so:

- both pages carry a meta tag `ioctrace-build` naming the version, which a reader or a checker
  can read off the served page;
- `build.json` records that version and the sha256 of all 12 served files (pages, scripts,
  stylesheet, the two product images);
- `scripts/stamp_build.py --write` writes both, and `scripts/check_build.py` is the guard: it
  examines every served file and fails when one differs from build.json, when build.json names
  a version the page does not, or when a page carries no build tag.

Proved it can fail, two ways: appending a byte to batch.js gives "batch.js differs from
build.json" and exit 1; setting build.json's version to 1.1.0 gives "build.json names 1.1.0,
the page is 1.1.102" and exit 1. The passing line is "build: 1.1.102, 12 served file(s) match
build.json and both pages name the build". It runs in CI and in check_all, which now enumerates
33 guards against a floor of 33.

Two smaller things this pass turned up and fixed: the card-figure mutation in
check_generators_fail.py pinned the card's type size, so the 1.1.99 type scale broke it (now
size-agnostic); and an alt text I had written carried "20 of 20 fields", an unguarded N-of-M
claim that shadowed the guarded card figure, so the alt says "every field" and the number
stays where a guard reads it.
## 1.1.101 - 2026-12-29

**The hero's product image was hidden on a phone**

The hero panel used to hold a live console at .62 scale, which was unreadable on a narrow
screen, so a media query hid the whole panel under 1040px. It holds a real capture now, so the
rule was hiding the product image from every phone: measured at 390 the hero image was 0x0.
The panel is shown at narrow widths instead, under the hero text.

Measured at 390 after: both images render (333x237 in the hero, 197x183 in the limits section),
0 gaps over 120px, 0 contrast failures of 347, scrollWidth 375 inside the 390 viewport.
## 1.1.100 - 2026-12-29

**The two sections that carried words only now carry a visual**

Measured per section at 1440 (height / text blocks / visuals), two sections on the landing page
had no visual at all: #pipeline at 421px with seven text blocks, and #limits at 622px with ten.
A section can measure a 0px gap and still read as empty when nothing sits in it beside the
words, which is the shape of the complaint this answers.

- #pipeline now carries a diagram of the five stages drawn from the code's own names
  (collect, attribute, weigh, the not-checked list, replay) with the two places the pipeline
  refuses: ProvenanceError on an unattributed value, and a replay that disagrees with the
  stored verdict. Title and desc say the same thing in words.
- #limits now carries the real hash verdict card, captured from the live page: band no signal,
  0 of 100, "no source was asked ... no keyless source covers file hashes". It is the first
  limit shown as the product states it, not as a paragraph about it.

Measured after: images 1 -> 2, gaps over 120px 0, contrast failures 0 of 355, horizontal
overflow 0 elements (the new card overflowed to 1511px until chart images were constrained to
their column, which the measurement caught before the commit).
## 1.1.99 - 2026-12-29

**One type scale on the landing page, and the visuals every section was missing**

Two commits carry this version. The first (edd193f) shipped the landing page's visuals and
said 1.1.99 in its message without moving the version number, which stayed at 1.1.98; this
commit moves it, so the number now matches what both commits describe.

The page declared twelve type sizes between 8.5px and 58px. It now declares seven: 13 for the
smallest print, 14, 16, 20, 24, 32, and 48 for the h1.

Measured at 1440, before and after: sizes rendered 11 -> 6 (13, 14, 16, 20, 24, 48);
characters under 13px 1,459 -> 0; the smallest type on the page 8.5px -> 13px; gaps over 120px
0 -> 0; contrast failures 0 of 352 -> 0 of 352, lowest ratio still 8.1:1; images 0 -> 1 plus
three charts; horizontal overflow 0 elements, and at 390 scrollWidth 409 -> 375 because a
chart caption's long key can now break. At 390 the page still renders five extra sizes from
the hero's zoom rule (11, 18, 19, 20, 32), which is the next thing to take out.

Nothing was deleted to move a measurement: every sentence that was there is still there.

The visuals are the hero's real verdict card for 8.8.8.8 with alt text, and three charts
generated into index.html by scripts/render_page.py from bench/results/summary.json: answer
rate per source (7 bars, 6/75 to 73/75), wall clock split by source health (median 0.836 s
over 5 indicators vs 2.774 s over 70, p95 8.375 s overall, max 10.966 s), and a 75-cell
replay matrix for 75 of 75. render_page.py --check keeps them in step with the capture.
## 1.1.98 - 2026-12-29

**A hash run's no-answer card said sources had failed when nothing was asked**
- Same live hash as 1.1.97 (`?run=1&i=44d88612...`): under "NO ANSWER" the card read "every source this page tried failed, and each failure is listed below with its reason", while the Source errors panel said "No source failed in this run". The statement beside it read "the failures are listed beside it" over the same empty list. No keyless source covers file hashes, so nothing was queried and nothing could fail.
- A hash now gets sentences that match its run: band meaning "no keyless source covers file hashes, so nothing was asked and this is no result rather than a low score"; statement "No source was asked for this indicator: no keyless source covers file hashes, so there is no evidence to score and nothing to replay... what was skipped is listed below"; the no-answer note says nothing was queried; the signals section points at "Not checked" instead of "Source errors". A name or an address keeps every sentence it had.
- Both scorers carry the branch, `score.js` and `ioctrace/score.py`, because the parity test compares their strings; five new Python cases pin the hash sentences, the name/address sentences, the page's branch and the two scorers agreeing on a hash. Mutation-checked three ways: killing the JS branch, killing the Python branch and deleting the page's sentences each fail the suite.
- 262 tests, 32 guards, 37 bounds.

## 1.1.97 - 2026-12-29

**A hash run's card told the reader the command line would have run the blocklists for it**
- Watched on the live page with a real 32-character hash (`?run=1&i=44d88612...`): the verdict card said "Partial run: this page cannot read the public blocklists or another site's TLS and HTTP headers, so no blocklist signal was evaluated. The command line tool runs those checks; its case files load here in full." For a hash that last sentence is false in the way that matters: no keyless source covers file hashes at all, so the command line evaluates no blocklist signal for one either. The page's own not-checked list says so in its first line, and the card contradicted it.
- The card has its own sentence for a hash now: "no keyless source covers file hashes, so a hash gets a format-only answer here and on the command line. The page also cannot read the public blocklists or another site's TLS and HTTP headers, which changes nothing for a hash." A name or an address keeps the sentence it had.
- Node cases pin both: the hash sentence exists and does not contain "The command line tool runs those checks"; a domain run still names the two things the page cannot read.
- `scripts/check_staged.py` is the fourth revision (sha256 ece77e72...): a staged deletion passes, bare mode survives one, non-ASCII paths read unquoted, and a mode-only change counts as a change. Proven here: a staged `chmod +x` passed with "1 file(s) intended, each staged with a different blob or mode than HEAD" and the commit landed with 100755 in the tree. `.githooks/pre-commit` is 100755 in the index - it was 100644, which is a hook a fresh clone cannot run; `core.fileMode` is false in this sandbox, so the index entry was set with `git update-index --chmod=+x`.
- 257 tests, 32 guards, 37 bounds.

## 1.1.96 - 2026-12-29

**The re-issued guards, a pre-commit hook this clone did not have, and one local check retired**
- `scripts/check_staged.py` is the re-issued one: `--intends-all` builds its list from `git diff HEAD --name-only` and fails on an empty list instead of passing. The version I first wired built from `git diff --name-only`, which is empty once everything is staged - it examined nothing and exited 0, the failure mode it exists to prevent. `.githooks/pre-commit` runs it, and this clone had `core.hooksPath=/dev/null`, which turns hooks off entirely: the hook is on (`git config core.hooksPath .githooks`) and was watched blocking a commit - an unstaged edit gave `STAGING: README.md differs from HEAD but is not staged`, HEAD unchanged. A `GIT_CONFIG` override in this sandbox forces hooks off for every git call, so a commit here needs `git -c core.hooksPath=.githooks`.
- `scripts/check_svg_claims.py` is the re-issued one, which binds a claim to the label a figure is drawn under and can carry a scale. `docs/svg-claims.json` names each of the header's four figures with its caption, so a figure drawn under the wrong label fails as WRONG LABEL. My own `scripts/check_header_svg.py` is retired: the shared check does the same job with a claims file a reader can inspect, and two guards on one drawing is one guard too many.
- `scripts/check_readme_numbers.py` is `scripts/check_readme_row_numbers.py` now, the shared name. My `check_readme_figures.py` stays beside it: it checks the README's prose claims against the committed runs, which the row check does not.
- `check_all.py` names `check_staged.py` as a pre-commit hook instead of running it in a sweep, with the reason printed in the skip line.
- 257 tests, 32 guards, 37 bounds.

## 1.1.95 - 2026-12-29

**Three shared guards from soc-suite, and what they found here on the first run**
- `scripts/check_staged.py` compares `git hash-object` against HEAD's blob per file before a commit, so a same-size edit that git's stat cache skipped cannot ship, and prints the `core.checkStat` value it found. Run with `--intends-all`; bare, it says it has nothing to say rather than passing.
- `scripts/check_readme_numbers.py` checks a README table row's numbers against the file the row itself names. On this repository it reported seven UNOWNED rows at once: the per-source answer-rate table named its feed in a column headed "Source", so the guard read a feed name where a file path belonged and nothing in the table named where its numbers came from. The table is generated by `bench/render_readme.py`, so every row now ends with `` `bench/results/summary.json` -> `source_reliability.sources[N]` `` and the first column is headed "Feed". Each row's numbers are checkable against its own node now instead of the whole file.
- `scripts/check_svg_claims.py` reads `docs/svg-claims.json`, which names per drawing the figures it draws; without that file it advises and says in its own line that it is not a pass. Written for `docs/img/ioctrace-header.svg`: the four figures it draws, checked against `results/figures.json`. This runs beside `scripts/check_header_svg.py`, which does the same job with a caption table and no claims file - two guards on one drawing, and the header check is the one that also knows which caption each number belongs to.
- `docs/readme-claims.json` declares the generator self-test's own case count as `not_detection_figures` with the reason, and `check_readme_figures.py` drops that sentence before scanning pairs. The count in the README goes back to `**25 of 25**`: it was written `25/25` for one release only to get past that guard, which is exactly the reworking a correct sentence should never need.
- The three guards are in the runner (floor 33) and in CI (13 checks, 13 run by the runner). A local run needs `origin/main` to be current, because two of them read the committed tree rather than the working tree; the routine now updates that ref after each push.
- 257 tests, 33 guards, 37 bounds.

## 1.1.94 - 2026-12-29

**The README's screenshots were numbers nothing could read, so they now name the commit they are of**
- The three PNGs in `docs/img` show the landing page's figures baked into pixels. Every guard in this repository reads text: `check_page.py` the HTML pages, `render_figures.py` the figures file, `check_header_svg.py` the drawing's text nodes. A screenshot is the one artefact where a stale number is invisible to all of them.
- `scripts/render_screenshots.py` renders each image from the committed page with headless Chrome (the hero at the top of the page, the numbers strip, the mechanisms list) and writes `docs/img/screenshots.json` beside them: the commit, the selector, and the figures that commit's `results/figures.json` held. The sidecar is written by the renderer, never by hand.
- `scripts/check_screenshots.py` reads it and checks three things: every image the README shows is recorded, the named commit exists in this repository, and the recorded figures are what `results/figures.json` held at that commit **and** what it holds now - so the day a capture moves a figure, the guard fails and names the PNG that is behind. Proved by four mutations: a figure the commit does not hold, a commit that is not in the repository, an image the record omits, and a moved capture ("every PNG in docs/img is behind").
- It says what it does not do, in its own output: "This checks provenance, not pixels: nothing here reads the images themselves." A sidecar naming a commit is a claim about provenance, not proof of content, and the README says the same beside the images.
- The images were re-rendered from this release's commit, so they show the current capture (75 of 75, 1458 of 1458, 50 of 50, 0 of 25, 2.771 s with p95 8.375 s), and I looked at all three after rendering.
- It is the twenty-fifth generator case (25 of 25), a new guard (floor 30) and a CI step (11 checks, 11 run by the runner).
- 257 tests, 30 guards, 37 bounds.

## 1.1.93 - 2026-12-29

**The limits section cited two files for four numbers, and nothing opened either file**
- The landing page's limits section says "Ten fresh indicators ... came back suspicious or worse, 10 of 10, and 0 of 5 Tranco domains were flagged, from `bench/results/spot-check-2026-12-27.json`", and its case card says "fields per case 41 here" about the case the page loads. Both were typed beside a file that holds the answer. They are correct today - the spot check holds 10 of 10 and 0 of 5, and `cases/example-com.json` carries 41 fields - and that is exactly the state in which a number goes stale unnoticed, which is what happened to the header's p95 one release ago.
- `scripts/check_page_citations.py` reads both files and requires the page to state what they hold: the flagged and benign counts, the date the spot check was taken, and the loaded case's field count. It fails when the sentence or the citation disappears, because a claim that is dropped is not the same as one that is checked.
- Proved by mutation, five ways: a wrong flagged count, a wrong benign count, a wrong field count, a wrong date, and the cited path replaced with another file. It is the twenty-fourth generator case (24 of 24), a new guard (floor 29) and a CI step (10 checks, 10 run by the runner).
- 257 tests, 29 guards, 37 bounds.

## 1.1.92 - 2026-12-29

**The header drew a p95 no result file held, and nothing read the drawing**
- The header image is the first thing a reader sees: `50 of 50`, `0 of 25`, and `8.978 s p95 LATENCY PER INDICATOR`. It is an SVG, so its figures are text nodes - neither a page nor an image. `check_page.py` reads the HTML pages, `render_page.py` fills the landing page's marked regions, `render_figures.py` checks the published figures file, and all three read past the drawing. It said 8.978 s while `results/figures.json` said 10.371.
- `scripts/check_header_svg.py` reads the drawn text nodes, pairs each figure with the caption under it, and compares it with the figure of the same name in `results/figures.json`. A drawn number whose caption it does not know fails rather than passing, so a new figure in the drawing has to be declared before it can ship. Proved by mutation: the old 8.978 fails with "the header draws 8.978 under 'P95 LATENCY PER INDICATOR'; figures.json says p95 latency is 8.375", a changed denominator fails, and an unknown caption fails. It is the twenty-third generator case (23 of 23), a new guard (floor 28) and a CI step (9 checks, 9 run by the runner).
- The drawn figure is 8.375 s now, from this release's capture, and the drawing was rendered and read back after the change: three figures, the right captions, nothing overflowing.
- The capture itself, taken 08:21 IST after the 08:00 threshold: **50 of 50** listed flagged, **0 of 25** popular domains flagged, **75 of 75** cases replaying identically, provenance **1458 of 1458** fields, latency median **2.771 s** p95 8.375 s, split **0.836 s** where every source answered (5 indicators) against **2.774 s** where one failed (70), 115 source errors across 75 indicators. 3.4 h after the previous capture.
- Two faults found while taking it. The plan was run in four budgeted chunks, and `mark_capture` marked only the last one, so the capture reported "1.5 min after the previous attempt from this machine" about its own third chunk - a warning about another run that did not happen. Every chunk of a plan now carries that capture's timestamp, and the capture block states `plan_chunks` so a reader sees the plan was chunked at all. And the day's archive file kept the day's *first* capture, so the capture after a second capture in one day named the morning's run: `archive_capture` now keeps the day's newest, and the 23:24 capture of the 28th was recovered from git into that slot, which is what turned "6.0 h since the previous capture" back into the 3.4 h it was. Both are covered by tests in `tests/test_derive.py` (257 tests now).
- 257 tests, 28 guards, 37 bounds.

## 1.1.91 - 2026-12-29

**The README cited one capture twice, with different numbers, and neither copy was what the file holds**
- The section "A measured batch, not a claim" appeared twice. The first copy cited `bench/results/batch-web-2026-12-27.json` for 143 fields, 23 source answers and 13 refusals, which the file holds. The second copy cited the same file for 152 fields, 25 source answers, 11 refusals and a `github.com` row at 6/100 band LOW - and the file holds 143, 23, 13, and nine scored rows that all came back `no_signal`. A reader who opened the file the sentence named found other numbers, which is the one thing a citation cannot do.
- Both copies also quoted a wall-clock duration (25.7 s and 18.4 s) that the capture does not record, and the DNS paragraph quoted a serial-versus-concurrent comparison (91/86 ms against 28/24 ms) that `bench/measure_dns.js` no longer produces: it times the DNS phase as one round trip and reports no serial run at all.
- There is one section now, it quotes only what the capture holds, and it says so: the capture records no duration, so none is quoted. The DNS figures come from a run made for this release and committed as `bench/results/dns-timing-2026-12-29.json` - fifteen samples over five domains, DNS phase mean 32 ms median 27 ms, whole indicator mean 1750 ms median 1728 ms - produced by `node bench/measure_dns.js 3`.
- `scripts/check_browser_capture.py` reads each capture and requires the paragraph citing it to state the numbers the file holds, and no others: a duration beside a capture that records none fails, a second section quoting the same capture fails, and a description of a scored row that disagrees with the only band in the file fails. Proved by mutation five ways (field count, answer count, refusal count, an invented duration, the DNS figures), and the two-copy case fails with "README has 2 'A measured batch, not a claim' sections".
- It is the twenty-second generator case (22 of 22), a new guard (floor 27) and a CI step (8 checks, 8 run by the runner).
- 255 tests, 27 guards, 37 bounds.

## 1.1.90 - 2026-12-29

**The facts page counted its CI jobs from the workflow and typed its Python versions beside them**
- FACTS.md said "Windows (Python 3.12), macOS (3.12), Linux (3.10 and 3.13) ... 6 CI jobs: 4 matrix legs on the cli job, plus termux, guards, counted from `.github/workflows/cross-platform.yml` rather than typed here". The job count was counted; the versions next to it were typed, in the same sentence, on the page whose whole promise is that a number there can be traced. Change a matrix leg to 3.11 and the count still said six while the versions said 3.12.
- `bench/render_facts.py` now reads the matrix and writes the platforms sentence from it: "Linux (Python 3.10 and 3.13), macOS (Python 3.12), Windows (Python 3.12) and a Termux userland all run in CI". Proved by mutation: changing one matrix leg to 3.11 fails `bench/render_facts.py --check` with "FACTS.md is out of date".
- The same page's "Twelve sources, none of them keyed" was typed in the generator's template and was the one published copy of that count `check_source_count.py` did not read - it checked the README, `index.html` and `console.html`. It is generated from `ioctrace/sources/` now (through the guard's own counter, so the two cannot disagree), and the guard reads FACTS.md as well: 14 copies of the two counts instead of 12. Mutation: "13 sources" on the facts page fails with "a published document says 13 sources and the code has 12".
- Both mutations are new cases in the generator self-test (21 of 21).
- 255 tests, 26 guards, 37 bounds.

## 1.1.89 - 2026-12-29

**The batch table showed scores and never said which sources it had not asked**
- 1.1.88 put a `coverage` column in the CSV because the note under the table does not travel. The table itself was still silent: a run of sixty rows showed scores, bands and failed sources, and the seven of the twelve sources a browser cannot read were named only inside each row's evidence, one click away - and the row that matters is the one nobody opens.
- The note under the batch table now carries a sentence built from the same token the CSV writes: "This run read 5 of the 12 sources the command line has: 7 it cannot read from a browser are named in the "not checked" list under each row's evidence." A replay says no collector ran, and a batch file written before the token existed says it does not record which sources it read rather than implying it read them all. The counts come from the token, so the sentence and the download cannot disagree.
- `scripts/check_page_sources.py` now also fails when `app.js` stops reading the token into the note: a token nobody displays is a download field, not a statement to a reader.
- Proved by mutation: removing the wiring from `app.js` fails with "app.js no longer puts the coverage token in the note under the batch table". It is the nineteenth case in the generator self-test (19 of 19). Node cases cover the sentence for a page run, a replay, an unrecorded batch, and a token whose counts are nonsense.
- 255 tests, 26 guards, 37 bounds.

## 1.1.88 - 2026-12-29

**A downloaded batch row said nothing about the seven sources the browser never queried**
- The CSV export carries an `input` column because "the note does not travel with the download": a file cut at 20,000 lines and a file read whole exported identical rows. The same was true of the tool itself. A row from a page run and a row from the command line exported identically, while the page reads five of the twelve sources and names the other seven only in the note under the table, which the download leaves behind. In a ticket or a spreadsheet that row read as a full run.
- Every row now carries a `coverage` column: `sources-5-of-12` for a browser run, `replay-no-collector-run` for a replayed file (it queried nothing), and `unrecorded` for a batch that does not say, which is what a file written before this column looks like. Empty was rejected: an empty cell reads as "nothing to report".
- The token is a number typed in `collect.js` (`WEB_COVERAGE`), so `scripts/check_page_sources.py` now reads it and requires it to equal the counts it computes from `ioctrace/sources/` and the page's own collectors - five read, twelve on the command line. A declared coverage that disagrees with the code fails the build.
- Proved by mutation: `WEB_COVERAGE` changed to read 6 fails with "collect.js declares WEB_COVERAGE read 6, total 12; the page reads 5 of the command line's 12 sources, so every downloaded row would state the wrong coverage". It is the eighteenth case in the generator self-test (18 of 18). Node cases cover the column, its position before `neutralised`, and the three values.
- The existing source-count guard caught this change's own prose: the new README sentence said "the seven sources a browser cannot read", which reads as a claim that the code has seven sources. It is "the seven of them" now.
- 255 tests, 26 guards, 37 bounds.

## 1.1.87 - 2026-12-29

**The landing page said the suite has 20 tests; it has 255**
- The rebuild card on the front page carries a tag beside the commands a reader runs to rebuild every number: "rebuild every number offline tests: 20", over a block whose last line is `python3 -m unittest discover -s tests -v`. The suite runs 255. The number a visitor reads before running anything was wrong by 235, on the page that is the project's front door, and nothing read it - `check_test_count.py` checked the README's three mentions, FACTS.md and the badge, and the badge was the same defect one release earlier.
- `check_test_count.py` now reads the tag too, fails when it disappears, and `--write` rewrites it beside the badge it already fixed. The page says 255.
- Proved by mutation: changing the tag to 256 fails with "index.html says [256] tests, the suite runs 255". It is the seventeenth case in the generator self-test (17 of 17).
- 255 tests, 26 guards, 37 bounds.

## 1.1.86 - 2026-12-29

**The page ran five of twelve sources; three sentences said it ran the same collectors and named one omission, or none**
- README's quickstart line said "The page runs the same collectors and the same scorer, without the blocklists, so it labels its own answer partial". The blocklists are one of the two things a browser cannot do: it also cannot read another site's TLS certificate or response headers, which the line above it in the same README says. The batch paragraph said "runs the same collectors and the same scorer over every indicator" and named neither, and the console's batch hint said the same. A reader of any of those three sentences alone was told the page does everything but the blocklists, or everything.
- `scripts/check_page_sources.py` already knew which seven of the twelve sources the page does not read, and said so; it now also requires each of those to have a recorded reason (`REASONS`: the five blocklists, and the two direct-socket collectors behind TLS and HTTP headers), and requires every paragraph on any page that claims to run the command line's collectors to name every reason that exists. A source the page does not read with no reason recorded fails rather than defaulting, so a source added tomorrow forces the decision and the sentence.
- The paragraph is the unit rather than the sentence: the "Live page" line puts the omission in the sentence after the claim, and that reads as one statement. Five claims are checked today - three in the README, two in the console - and all three sentences that understated the omissions were fixed.
- Proved by mutation, four ways: the Live-page line cut back to "without the blocklists" fails with "does not name 'TLS' and 'header' (headers)"; the batch paragraph stripped of its omission fails on 'blocklist'; the console hint stripped the same way fails; and removing one source's reason from `REASONS` fails with "no reason recorded for Spamhaus DROP ... add it to REASONS with the words the pages use for it". It is the sixteenth case in the generator self-test (16 of 16).
- The guard caught its own subject matter twice while being written: the new clause in the README's self-test sentence ("the page's claim to run the same collectors") was read as a parity claim and failed, which is why it now says "the command line's collectors".
- 255 tests, 26 guards, 37 bounds.

## 1.1.85 - 2026-12-29

**One read bound, four places, two different figures**
- README said "a file read only to its first 2 MB" while the page said "one file reads at most 1.9 MB" for the same bound, in the same README, sixteen lines apart. `app.js` sets `READ_LIMIT = 2000000`, which is 1.9 MB, and the page's figure is computed from it, so the page was right and the prose was a number typed beside a measured one.
- The same bound is also written twice more in the JavaScript, where a change to `READ_LIMIT` does not reach: `batch.js`'s fallback when `cutPhrase` is handed no limit, and `extract.js`'s default when `wholeText` is called without one. `scripts/check_input_bounds.py` reads all three, plus the box's display bound (`SHOW_LIMIT`, with its own `fileLabel` fallback), and requires every copy to agree with the one the page hands down.
- It also reads the prose, in the unit each sentence uses: the README's "up to 2,000,000 characters", "read only to its first 1.9 MB", "holds the first 20 KB" and "over 100,000 characters", and `console.html`'s "Above 100,000 characters it refuses to store the list" - that last one was typed beside `REMEMBER_LIMIT` and nothing tied the two. A claim that disappears fails as well, because a claim that is dropped is not the same as one that is checked.
- Proved by mutation, five ways: restoring "first 2 MB" in the README fails with "README.md states the read bound in MB as 2; the code makes it 1.9"; raising `READ_LIMIT` to 4,000,000 in `app.js` alone fails on all four statements and both stale copies; changing `console.html` to 200,000 fails; changing `batch.js`'s fallback fails; removing the display sentence fails. It is the fifteenth case in the generator self-test (15 of 15), and the guard now runs in CI beside the other checks (7 CI checks, 7 run by the runner).
- `check_generators_fail.py` also compares the count in that README sentence with the cases it actually runs, so "15 of 15" is counted rather than typed - the same defect, in the sentence that reports the catching.
- 255 tests, 26 guards, 37 bounds.

## 1.1.84 - 2026-12-29

**The console's stated limits are the code's limits now**
- `console.html` tells a visitor: "A press queries at most ten indicators and stops after 90 seconds". Both numbers were true and both were typed: the extractor's default limit is 10 and the batch budget is 90 000 ms, and nothing tied the sentence to either. Raising the budget to two minutes would have left the page promising ninety seconds while the run kept going.
- `scripts/check_page_limits.py` reads both numbers out of the JavaScript - the extractor's default and `DEFAULT_BUDGET_MS` - and requires the console's sentence to state them, in digits or in words. It also fails when the sentence disappears, because a claim that is dropped is not the same as one that is checked.
- Proved by mutation: setting `DEFAULT_BUDGET_MS = 120000` fails it with "console.html says a press stops after 90 seconds; batch.js sets 120", and changing the sentence's own number fails it the same way. It is the fourteenth case in the generator self-test (14 of 14).
- 255 tests, 25 guards, 37 bounds.

## 1.1.83 - 2026-12-29

**Re-captured 1.5 h later: the clean half is still 0.75 s, and 70 of 75 indicators still hit a failing source**
- Full plan, 75 indicators: **50 of 50** listed malicious flagged, **0 of 25** popular domains flagged, **75 of 75** cases replaying identically, provenance **1444 of 1444** fields. Latency median **2.826 s**, p95 10.371 s.
- Split: median **0.751 s** where every source answered (5 indicators), **2.949 s** where at least one failed, timed out or refused (70). Source health: 118 source errors, 70 of 75 indicators hitting at least one, taken 1.5 h after the previous capture and 2.4 min after the previous attempt from this machine.
- The two captures an hour and a half apart tell the same story, which is the point of the split: the collectors' clean path has been 0.75-1.02 s across three captures tonight, and the headline median has been 2.7-2.8 s because 69-70 of every 75 indicators meet a throttled or dead source. The fields count moves with it - 1444 now, 1490 an hour and a half ago - because a source that never answered contributes no fields.
- 255 tests, 24 guards, 37 bounds.

## 1.1.82 - 2026-12-29

**"There is no fixture file anywhere in the repository" is checked by what a case file contains**
- FACTS.md says every case is a captured live run and there is no fixture anywhere. A filename scan would not check that: a hand-made file called `benign-6pm.com.json` passes one. `scripts/check_no_fixtures.py` reads what makes a case a capture instead - the schema, the build that collected it, a UTC collection time in the evidence, at least one field, and a fetch time on every field that names a source URL - across all 269 case files in `bench/results/cases/` and `cases/`. It also fails on any path in the repository that looks like a fixture, a mock or a stub, which is the part a reader would check first.
- Proved both halves: removing `collected_at` from `cases/example-com.json` fails it with "has no UTC collection time in its evidence", and a `mock-data.csv` in a copy of the tree fails it with "looks like a fixture". It is the thirteenth case in the generator self-test (13 of 13).
- The check excludes its own filename and prose from the fixture scan: a file called `check_no_fixtures.py` is a check about fixtures, not a fixture, and the first run said so about itself.
- 255 tests, 24 guards, 37 bounds.

## 1.1.81 - 2026-12-29

**"No paid service is required at any point" is read from the code now, and "five jobs" is counted**
- FACTS.md says "No paid service is required at any point ... No code path reads a key, a token or an account." Nothing read the code to check it: one added `os.environ["VT_API_KEY"]` would make that false while every other check stayed green. `scripts/check_no_credentials.py` scans every module in `ioctrace/` for a credential-shaped environment read, an `Authorization` header, an `api_key`/`token` parameter, a key in a query string, and a credential library import. It also requires every environment read that does exist to be declared with what it is for: today that is `IOCTRACE_CACHE`, a cache path, and the check prints it so a reader can disagree.
- Proved by mutation: appending a `VT_API_KEY` read to `ioctrace/sources/dns.py` fails it with "reads the environment variable VT_API_KEY, and the pages say no key is ever read". It is the twelfth case in the generator self-test (12 of 12).
- The other claim in the same paragraph was a number a reader could not resolve: "five jobs in `.github/workflows/cross-platform.yml`" against a file with three job keys, four matrix legs on one of them, and six runs in total. The sentence is generated now and says which is which: "6 CI jobs: 4 matrix legs on the cli job, plus termux, guards", counted from the workflow.
- 255 tests, 23 guards, 37 bounds.

## 1.1.80 - 2026-12-29

**"Twelve keyless collectors" was seven collectors reading twelve sources**
- The landing page's mechanisms section said "Twelve keyless collectors: DoH, CT via Cert Spotter, TLS certificate, HTTP headers, redirect chain, blocklists, and the rest", while the code has seven collector modules reading twelve third-party sources. The two words are easy to swap, and nothing read the page: `scripts/check_source_count.py` looked at the README's four copies and only at digits, so a copy written as a number word was invisible to it.
- The sentence now reads "Seven keyless collectors reading twelve sources", and the guard reads `index.html` and `console.html` as well as the README, in both shapes, with number words mapped to numbers. It now compares 11 copies instead of 4; putting "Twelve keyless collectors" back fails it with "a published document says 12 collectors and the code has 7".
- 255 tests, 22 guards, 37 bounds.

## 1.1.79 - 2026-12-29

**`hub_name`: the hub's labels for four figures, mapped once and held**
- soc-suite's reader found zero value disagreements between the hub and `results/figures.json` where the two name the same thing, and four hub labels with no entry here. Each now carries `"hub_name"` on the entry it means: Malicious flagged, Benign flagged, Saved cases re-scored identically, Collector errors in the run.
- The fourth is the one to check: the hub says "Collector errors in the run", and the figure I map to it counts every failure, timeout and refusal per attempt - a collector abandoned at its deadline counts once, and a refused source is asked once more before it is counted. If the hub means collector exceptions only, it is a different number and should not use this entry.
- Three tests hold the mapping: each agreed label points at the entry and key it was agreed for, a label is never used twice, and a mapped figure must be resolvable from its own file so the hub never reads a figure that has no key.
- 255 tests, 22 guards, 37 bounds.

## 1.1.78 - 2026-12-29

**The landing page's figures are generated now, not typed beside a measured number**
- The page showed "1490 of 1490 fields" in one sentence and "1379 / 1379" in the card below it: a capture moved one and not the other, and `scripts/check_page.py` could not see the second because it reads "N of M" while the card writes "N / M". Three captures tonight meant editing five places by hand each time, and the guard catching the staleness was compensating for a design that needed the guard.
- `scripts/render_page.py` fills seven marked regions in `index.html` from `bench/results/summary.json`: the hero line, the provenance note, the measured introduction, the five-number card grid, the live strip, the provenance proof, and the latency item. `--check` regenerates each region and fails on any difference; `check_all.py` enumerates it as a builder that answers `--check` (guard floor 22), and the generator self-test breaks a card figure and requires the rejection (11 of 11). The prose stays written; only the figures move.
- Two claims the renderer corrected on its first run: the page said "12 collectors" where the code has 7 collectors and 12 sources, and it said "Measured 27 December 2026" two captures later.
- The introduction now says the figures are generated, from which capture and by which script, so a reader can tell a generated number from a written one. The provenance the capture carries travels with them: "This capture hit 114 source errors across 75 indicators, 69 of them on at least one failing source; it followed the previous attempt from this machine by 1.9 minutes, which is why the source health here is worse than a rested capture's."
- 252 tests, 22 guards, 37 bounds.

## 1.1.77 - 2026-12-29

**Re-captured with the progress fix in place, and the split shows the same story**
- Full plan, 75 indicators, taken 1.1 h after the previous capture: **50 of 50** listed malicious indicators flagged, **0 of 25** popular domains flagged, **75 of 75** saved cases replaying to the identical verdict, provenance **1490 of 1490** fields.
- Latency median **2.689 s**, p95 10.64 s - and split: median **0.752 s** where every source answered (6 indicators), **2.767 s** where at least one failed, timed out or refused (69). The clean half improved from 1.02 s in the previous capture; the other half is unchanged at 2.8 s, and so is the cause: 114 source errors across the 75 indicators, 69 of them hitting at least one.
- The capture also states what the previous one could not: it was taken **1.9 min after the previous attempt from this machine**, which is the last chunk of the same plan asking the same sources again. That field only exists because the attempts log landed in 1.1.70, and it is the honest reason a reader should discount the source health here rather than read it as the free sources' baseline.
- 252 tests, 21 guards, 37 bounds.

## 1.1.76 - 2026-12-29

**A finished plan can no longer re-publish itself as a new capture**
- Found by running the bench again an hour after the last capture: the run finished in two seconds, made no request at all, and wrote a summary stamped `2026-12-28T21:45:26Z` with "0.9 h since the previous capture" beside it. `progress.json` from the completed plan was still on disk, so all 75 indicators counted as already done, and the run replayed them instead of measuring anything. Nothing in the output said so; the only tell was the wall clock, and the README would have quoted that summary as a fresh measurement.
- A completed run now removes `progress.json` and the partial pair a stopped chunk leaves behind, so a plan can be resumed only while it is unfinished. The two files that phantom run wrote were reverted rather than kept: the committed capture is still the real one from 20:49:59Z.
- 4 new tests, one of which reads the call site, because a helper nobody calls is the same bug with more code; removing the call fails it.
- 252 tests, 21 guards, 37 bounds.

## 1.1.75 - 2026-12-29

**`results/figures.json`: every published figure, with the file and key that own it**
- Added `scripts/render_figures.py`, which writes `results/figures.json` from the files that own each number - 29 figures, each `{name, value, file, keys, computed, note, derivable}`. A citation reads this file at HEAD and resolves the key; a commit is provenance, not the gate. The schema is the one overmatch and kapala already publish, not a new one.
- Generated, not hand-written: `--write` regenerates it from `bench/results/summary.json`, `bounds.json`, the case directory and the source modules; `--check` regenerates it in memory and fails on any disagreement, including a figure published with no owner and an owner with no published figure. It is enumerated by `scripts/check_all.py` as a builder that answers `--check`, so it runs locally and in CI.
- Proved it can fail, the way overmatch did: published `"value": "51"` against a summary that says 50 and got `figures: 'Listed malicious indicators flagged' publishes 51; bench/results/summary.json says 50`, exit 1. It is also the tenth case in the generator self-test (10 of 10), which mutates the published file and requires the check to reject it.
- Three figures have no single field to read - the bounds count, the case-file count, and the collector and source counts - so they are marked `derivable: false` with the note saying what they are counted from, rather than being given a fake key.
- 248 tests, 21 guards, 37 bounds.

## 1.1.74 - 2026-12-29

**The pages' "no account, nothing sent anywhere" is now read from the code**
- Three pages claim "no account" and the console says a saved list is "never sent anywhere". Those are claims about what the shipped JavaScript does with what a visitor gives it, and nothing read the JavaScript: one analytics snippet would have made every one of those sentences false while every existing check stayed green, because the asset hashes would still match and the figures would still agree.
- `scripts/check_no_telemetry.py` reads the shipped scripts and pages. No external `<script src>`, `<link href>` or `<iframe src>` in a page. No telemetry API or vendor name in the scripts - `sendBeacon`, `XMLHttpRequest`, `WebSocket` and the usual vendor globals. Every absolute URL in the shipped JavaScript names a host that `ioctrace/sources/` actually talks to, read from those modules rather than listed in the check, so a source added or removed moves the allow-list with it. Comments are stripped first: a comment cannot make a request, and one of them documents URL handling with an example host.
- Its output today: 4 script hosts checked, every one a source the page names. Mutation-tested by appending a `fetch` to `analytics.example.com` to `app.js`: the check names the host and fails, and it is now the ninth case in the generator self-test (9 of 9), so a future change that breaks it is caught as a broken guard rather than as a passing one.
- 248 tests, 20 guards, 37 bounds.

## 1.1.73 - 2026-12-29

**The tool's own deadline stopped posing as a source**
- Found by the per-source table landed in 1.1.71: five of the 75 cases named "tls_http collector (ioctrace)" as the source of a field, beside eleven named third-party sources. That reads as a twelfth source which is the tool itself, and a reader cannot resolve it, so it looks like a bug in the data. The field is real - it records that the collector was abandoned at its deadline, which is why the tls and http fields are missing from those cases - so it keeps its place and states what it is: **ioctrace itself (collector deadline)**.
- The per-source table no longer counts a `collector.*` field as a source answering, and says how many such fields the capture holds, so the twelve named sources stay twelve. The counting rule is keyed on the field, not on the label, so it holds for cases saved before the rename.
- Proved by exercising the real code path: a collector that overruns its deadline, run through `_run_collector`, records the field with that source and writes "abandoned after 0s" into the reasons. The page's evidence table shows whatever the field says, so a case whose collector was abandoned now names ioctrace rather than a phantom source.
- 3 new tests, 248 in total; 19 guards, 37 bounds.

## 1.1.72 - 2026-12-29

**A check that only CI runs can no longer be invisible**
- Added `scripts/check_ci_parity.py`, copied verbatim from soc-suite at `49a5f53`. It compares the checks the workflows run against what `scripts/check_all.py` enumerates, and counts a check as covered when the runner runs it, when a guard runs it with `--check`, or when a test does; a script naming its own `--check` flag is not evidence for itself. Anything left must be declared with a reason or it fails, and a declaration that has gone stale fails too.
- `scripts/check_all.py` now enumerates `build_*.py` that answer `--check`, not only `render_*.py`. That is the shape of the bug the guard was written for in soc-suite: six checks CI ran were never enumerated locally, so a local run printed "all guards pass" and meant twenty-one of twenty-seven.
- `scripts/check_all.json` gains an empty `ci_parity_exceptions` block with the sentence beside it: "No declarations today: every check CI runs is already run by the runner, and this block exists so the next check added cannot be invisible. An entry here means a check CI runs that this runner cannot, and it has to carry the reason." No waiver was invented to look thorough.
- Its output on this repo: "CI runs 6 check(s); the runner runs 6 itself, 0 through a guard, 0 through a test; 0 declared; 0 unproven". Guard floor raised to 19.
- 245 tests, 19 guards, 37 bounds.

## 1.1.71 - 2026-12-29

**Which source failed, counted per source from the case files**
- The capture's 115 source errors said how many failures there were and nothing about where they came from. Every case file already lists the fields it collected with the source that produced each one, and the errors it hit, so the README now carries a per-source table for the committed capture: Cert Spotter's CT API answered **10 of the 75 cases it was asked (13%)** and was rate limited on the rest; the direct HTTP request answered 35 of 52 (67%, the dead hosts in the latency tail); RDAP 93%, Google DNS 96%, both blocklists 100% of what they were asked.
- A reader can recount every row from `bench/results/cases/`. A source is counted only where it was asked, so the IP-only lists are not charged for a domain-only sample, and the table says so.
- `bench/derive.py` computes the block, `scripts/check_bench_split.py` recomputes it and fails when `summary.json` disagrees with the case files, and 5 tests cover the counting rules - one case per source however many fields it produced, answering and then refusing in one case is one case asked, a source never asked is not a failure.
- 5 new tests, 245 in total; 18 guards, 37 bounds.

## 1.1.70 - 2026-12-29

**Re-captured on a cooler night, and the latency says which half belongs to the sources**
- Full plan, 75 indicators: **50 of 50** listed malicious indicators flagged, **0 of 25** popular domains flagged, **75 of 75** saved cases replaying to the identical verdict, provenance **1487 of 1487** fields. Latency median **2.744 s**, p95 10.347 s - and split: median **1.02 s** where every source answered (6 indicators), **2.837 s** where at least one failed, timed out or refused (69 indicators). Source health in this capture: **115 source errors across 75 indicators**, 69 indicators hitting at least one, taken 38.5 h after the previous capture. The clean half is the collectors; the other half is the free sources and the retry that asks a refusing source once more. That split is what makes a night like this shippable as a measurement instead of a number about the internet wearing the tool's name.
- Two faults found while taking it. First, `summary.json` was overwritten by every capture, so the previous capture disappeared at the moment the new one needed to name it: the first run of this feature reported 109.3 h since the previous capture against a 38.5 h reality. The capture about to be replaced is archived to `summary-<date>.json` now, and the 27 Dec capture was recovered from git into that slot.
- Second, an aborted attempt leaves no trace in the summary, and this capture followed two aborted attempts from the same machine in the two hours before it - which is the likeliest reason its source health is poor. Every invocation now appends to `bench/results/attempts.json`, and the capture states how long after the previous attempt it was taken, so a reader can discount a capture that ran an hour after another. This capture predates the log, so it names none; the next one will.
- 5 new tests, 240 in total; 18 guards, 37 bounds.

## 1.1.69 - 2026-12-29

**A slow indicator now says which part was slow: the source or the collector**
- The re-capture taken tonight moved the median from 1.106 s to 3.225 s, and I did not ship it. Splitting the same capture by source state shows where the difference lives: median 0.863 s to 1.076 s where every source answered (18 indicators before, 3 tonight), and 1.52 s to 3.23 s where at least one failed or refused (57 before, 72 tonight). The one indicator in both samples, cloudflare.com, went from 1 source error at 0.693 s to 2 at 2.349 s. So the collectors' clean path barely moved; the free sources' availability did.
- The README now publishes that split beside the overall latency, each figure with the count it was taken over, plus the capture's own source health (77 source errors across 75 indicators, 57 indicators hitting at least one) and the interval since the previous capture (70.8 h). A number that moved because the free sources throttled says so on the page instead of reading as the tool getting slower.
- `bench/derive.py` computes all three blocks from `rows.csv`, and `bench/measure.py` writes them, so a future capture carries them without anyone typing a figure. `scripts/check_bench_split.py` recomputes them and fails when `summary.json` disagrees with the rows it summarises; the generator self-test breaks the source-error count and requires that check to reject it (8 of 8 now).
- Found while doing it: FACTS.md's reproduce block said "20 offline tests" while the suite ran 227 - a facts page carrying a stale number, the one page that cannot afford one. It reads the count from the README sentence `scripts/check_test_count.py` holds against the suite now, and that guard reads FACTS.md too.
- 8 new tests, 235 in total; 18 guards, 37 bounds.

## 1.1.68 - 2026-12-29

**"Use now" lands on a run, not on a button**
- Measured by an auditor that diffs the page before and after the click: the console opened from the landing page and watched for nine seconds said READY with an empty indicator box and no result. It produced a real result when its own button was pressed - but that is a second press, and "Use now" is the promise that the click was the request. Eight of the other twelve tools in the suite already had the entry point that fixes this.
- The console reads `?run=1` on arrival and starts a run then: the landing page's "Use now" and the frame's "open" both carry `./console.html?run=1&i=8.8.8.8`, so the click lands on a console that is already computing. An indicator can be passed with `&i=`; with none the console runs the address the landing page's own example runs. Opening the console with no parameters still waits for a press, and `run=0` is not a request to run.
- The fix needed a second one: `scripts/stamp_assets.py` rebuilt every stamped URL from its path and version alone, so the next stamp would have silently dropped `run=1` from the landing page. It now keeps the parameters a page carries and only writes `v=`.
- Proved on the live page: `console.html?run=1&i=8.8.8.8` opened cold, no click, produced a verdict and a full evidence table; the landing page's "Use now" was followed with a real click and landed on a console already computing.
- Seven checks in the JavaScript harness and four in Python; removing the arrival block fails one.
- 227 tests, 17 guards, 37 bounds.

## 1.1.67 - 2026-12-29

**A bench run that stopped early no longer writes a complete-looking measurement**
- Found by trying to re-capture the bench tonight. `bench/measure.py` stops starting new indicators after `--budget` seconds and resumes from `progress.json`, but it wrote `summary.json` regardless - and every renderer reads that file. A run that reached 28 of 75 indicators (the benign sample had not even started) wrote a summary with `benign_total: 0` and 28 replay cases, which the README and FACTS.md would then have quoted as the measurement. The partial run was reverted rather than shipped.
- A run that did not finish its plan now writes `summary.partial.json` and `rows.partial.csv`, marks the summary with what it reached and why, and leaves `summary.json` and `rows.csv` alone. Proved by running it: a six-indicator plan stopped at its budget wrote the partial pair with `indicators_done: 1 of 6` and left `summary.json` byte-identical (md5 compared before and after).
- A second fault found the same way: a resumed run died with `FileNotFoundError` when `progress.json` named a case file that was no longer on disk (the cases directory had been cleaned). Progress whose case is gone is now dropped and the indicator re-evaluated; an entry with no case at all - an indicator that errored - is kept, because there is nothing to replay.
- Five checks on the two behaviours; forcing the old paths fails one.
- 223 tests, 17 guards, 37 bounds.

## 1.1.66 - 2026-12-29

**A file with nothing readable says so, not "the first 0 characters"**
- Read on the live page at 1.1.65: a 2.4 MB file of one unbroken token was labelled "the page read the first 0 characters of this 2.4 MB file (up to line 0) and did not read the rest". True, and it reads like a bug in the page rather than a decision about the file. It says "nothing of the file was read: it has no line break or space in its first 2.4 MB, and half a token would be a wrong answer" now.
- Three checks, one of which is that the label never reports a read of zero characters.
- 218 tests, 17 guards, 37 bounds.

## 1.1.65 - 2026-12-28

**The file label stops claiming to read a file it stops reading**
- Choosing a file bigger than 20 KB labelled it "the box below shows the first 20 KB; the page reads the whole file". That is true up to the 2 MB read bound and false over it. Watched on the live page: a 2.2 MB log of 60,001 lines was labelled "the page reads the whole file" while the status line below it said the page had read the first 1.9 MB, stopped at line 51613, and did not read the rest - and the indicator on the last line was correctly absent.
- The label is built by `batch.fileLabel` now, in the same words the status line uses: under the bound it still says the whole file is read, over it it names the characters read, the size of the file and the line it stopped at.
- Five checks, including that the over-bound label never contains "reads the whole file"; forcing the old sentence fails five of them.
- 218 tests, 17 guards, 37 bounds.

## 1.1.64 - 2026-12-28

**The replay number says which build collected the files it replays**
- "75 of 75 cases replay to the identical verdict" is true and narrower than it reads. A replay proves the scorer turns a saved set of fields back into the stored verdict; it does not prove that a fresh run of today's collectors would collect those fields, because a source added since would answer and one dropped since would not be there. Every case file records the build that collected it, and all 193 committed ones were saved by 1.0.0.
- Both sentences that carry the number (the README's measured table and FACTS.md) now say so, and the sentence is generated from the case files by `bench/case_builds.py` rather than written by hand - so re-capturing the cases at a later build changes the sentence without anyone remembering to.
- Five checks: the distribution is read from the files, both documents carry the sentence the files produce, every build found is named, a different distribution gives a different sentence, and an empty directory says there is nothing to replay rather than claiming one. Removing the sentence from the README fails the build.
- 218 tests, 17 guards, 37 bounds.

## 1.1.63 - 2026-12-28

**The command line retries a throttled source too, sized to fit the deadline it has**
- The page retried a 429 or 503 once after a 1.5 s pause and the command line did not, so for the same indicator in the same minute the browser could carry a field where the CLI recorded a source error - two runs of the same tool disagreeing about a fact neither had changed. The README said so rather than fixing it, on the grounds that a 6 s request sits inside an 8 s collector deadline and a pause plus a second 6 s request would not fit.
- It fits if the retry is sized rather than added: `base.get` retries once only when the refusal arrived within the first half of the request's own timeout, and gives the second attempt what is left after the 1.5 s pause. The worst case request time is unchanged, so the 8 s collector deadline still holds, and a refusal that comes back too late is reported as the source's answer with the reason kept on the response.
- Six checks against a loopback server: a 429 then a 200 is retried and the second answer is used; a 503 is retried too; a second refusal is the answer; a refusal arriving after 4 s of a 6 s request is not retried and says why; a 404 is not retried; and the whole call still finishes inside the timeout it was given. Removing the retry fails four of them.
- 213 tests, 17 guards, 37 bounds.

## 1.1.62 - 2026-12-28

**Violet and slate: a light palette of its own, not a tint on the dark card grid**
- The console and the landing page were dark-neutral with one cyan accent, which is the same family as the rest of the set. They are now a light page: a lavender-slate ground (`#f4f2fa`), white panels, a violet-black ink (`#201b33`), hairlines a shade cooler than the ground, the violet (`#5b21b6`) as the only accent, and a burnt amber (`#b45309`) as the single alarm colour. Bands run from slate for no signal to the alarm colour at critical, by weight rather than by four different hues.
- The accent appears where something happens: the primary button, the verdict's band, the row a reader can open, the links. It is not a wash over the panels, and the mark's cyan-blue gradient and its glow are gone.
- The landing page keeps its own layout - a call trace, one step per section - and takes the same palette through its own tokens, so the two pages are one project and not one template in a different hue.
- No behaviour changed: same collectors, same scorer, same export. 207 tests, 17 guards, 36 bounds.

## 1.1.61 - 2026-12-28

**A source that refuses once is not asked again for the rest of the batch**
- Measured on the live page: a ten-indicator batch took 57.9 s, and 34.4 s of it was rdap.org across ten requests, four of which sat out the full 8 s deadline after it began refusing. A six-indicator batch had the same Cert Spotter HTTP 429 on every row. Asking a source again and again after it has said "not so fast" costs a 1.5 s pause, a second request, and sometimes the whole deadline - and the row that paid it could only report an HTTP error it did receive, or a timeout with no reason.
- `collect.js` now remembers the host that answered 429 or 503 for the rest of the batch (the page passes one `refusals` object per run). A later row records `not asked again: rdap.org answered HTTP 429 at 2026-12-28T17:16:42Z in this batch, so this row was left without it rather than asking a source that had just refused`, under the source's own name, so the CSV's `failed_sources` and the JSON both carry it.
- The first indicator still gets its one documented retry, a new batch asks again, and a single indicator (which has no batch) is unchanged. Measured in the node harness: the row after the refusal costs 1 ms instead of 1,502 ms and sends no request.
- Four checks; nulling the refusal lookup fails all four.
- 207 tests, 17 guards, 36 bounds.

## 1.1.60 - 2026-12-28

**The batch CSV names which sources failed, not only how many**
- Measured on the live page at 1.1.59 with a six-indicator batch of real domains: every row carried exactly one failed source, and all six were the same one - Cert Spotter answering HTTP 429 with a quota message. The CSV could say `sources_failed 1` and nothing else, so a reader opening the file away from the page could not tell a shared, temporary quota from a row that is broken. The JSON carried the names and the URLs; the CSV, which is the file that gets emailed on, did not.
- `failed_sources` now sits beside `sources_failed` and names them, deduplicated in the order they happened, joined with ` | `. A row with no failure leaves the cell empty, and an error with no source name says `unknown source` rather than showing nothing.
- Five checks, and removing the cell fails them; `neutralised` is still the last column and `input` still sits before it.
- 207 tests, 17 guards, 36 bounds.

## 1.1.59 - 2026-12-28

**A dual-stack log's addresses are read as the address inside, and documentation ranges say what they are**
- `::ffff:8.8.8.8` - an IPv4 address written the way a dual-stack host logs it - failed every branch and was counted as "other": an address in the visitor's file that the page neither queried nor explained. The hex spelling of the same address, `::ffff:808:808`, passed as a public IPv6 and was queried as something no source recognises. Both are now read as the IPv4 address inside (`::ffff:192.168.1.1` and `::ffff:c0a8:101` come back as a private address with its reason), and a real IPv6 address is not rewritten.
- Documentation and protocol-assignment ranges are listed with their reason instead of being queried: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` and `192.0.0.0/24`. A query on one costs a free source a request and returns a 404 from RDAP and a geo answer about nowhere, which reads as a thin answer about a real incident when it is an answer about an example.
- Nine checks, and removing the 203.0.113 rule fails one of them.
- 207 tests, 17 guards, 36 bounds.

## 1.1.58 - 2026-12-28

**Two runs at once no longer put one file's rows under another file's name**
- Choosing a file starts a run. Choosing a second file while the first is still querying started a second run, and both awaits resolved into the same batch state: the run that finished last reset the state and rendered its own rows, while the file-name line still named the file chosen last. Watched on the live page at 1.1.57 - `first.log` with six indicators, `second.log` dropped 300 ms later with one - the finished page said `second.log (1 KB)` over first.log's six rows, with line numbers 21 to 26 that second.log does not have, and second.log's own indicator was gone.
- Each run now takes a ticket. A run whose ticket is no longer the newest writes nothing - not its rows, not its progress line, not the throttle countdown, not the button - and stops before the next indicator instead of asking free keyless sources for rows that would be thrown away (`batch.run` takes a `shouldStop`).
- Also fixed, seen in the same screenshot: the press sentence ran straight on from the status line ("500 skipped before querying This press read...") because `batchStatus` ends without a full stop.
- Three checks on the wiring, and each of the three stale-run guards fails the build when removed; three node checks on a stopped run.
- 207 tests, 17 guards, 36 bounds.

## 1.1.57 - 2026-12-28

**The press sentence says what the download will say, instead of repeating the note**
- Read on the live page at 1.1.56, the name line and the status line below it said the same thing twice in different words: "the box holds the first 20000 of 126396 characters of incident-big.log, so this press scanned only what is in the box" and then "This press read the 20 KB in the box, the first 20,000 of 126,396 characters of incident-big.log". A reader who has just been told a fact does not need it again one line later.
- The status sentence now carries the part the note cannot: that every exported row says `cut-chars-20000-of-126396` rather than `whole`. It reads the token from `inputCompleteness`, the function that writes the CSV column, so the sentence and the file cannot disagree.
- Two checks changed to pin that, one added for the shared token.
- 204 tests, 17 guards, 36 bounds.

## 1.1.56 - 2026-12-28

**A press on the truncated box exports the box it read, not the file it did not**
- Choosing a file bigger than 20 KB fills the batch box with the first 20,000 characters and runs the whole file. Pressing "Analyse list" afterwards runs the box - a twentieth of the file. The note beside the file name said so on the page; the download did not. Every row of the CSV said `input: whole`, and the batch JSON carried no `stats.cut`, so the file an analyst opens later claimed to describe a complete input it had read a sixth of.
- Watched on the real page with a 126,396-character log, 3,002 lines: the drop read all of it and found the indicator on the last line; the press read 476 lines, dropped that indicator, and exported 500 rows all saying `whole`.
- The press now builds the same kind of cut a file read does (`batch.displayCut`), hands it to the run, and every exported row says `cut-chars-20000-of-126396`. The sentence beside the table names the file and both counts (`batch.displayCutPhrase`), and the no-indicator branch uses that sentence rather than the file-read one.
- Three checks on the wiring and seven on the cut and its sentence; removing the wiring fails both, and emptying the cut's total fails the count.
- 204 tests, 17 guards, 36 bounds.

## 1.1.55 - 2026-12-28

**The CSV export dates each row and names the build**
- The CSV had no collection time and no build. The download file name carries the time to the second, but a name is the first thing a spreadsheet loses when the sheet is renamed, pasted elsewhere or emailed on, and a row that cannot say when it was collected is a number with no date on it. The two columns (`collected_at`, `tool_version`) sit before `input`, so `neutralised` stays last as the README says it is.
- A batch with no time leaves the cell empty rather than inventing one, which is the same rule as everywhere else in this tool.
- `tests/csv_test.js` had a positional check - "a whole input says whole" read column 11 - so adding a column failed it for the wrong reason. It reads the column by header name now: a check that breaks when the header grows teaches people to renumber it rather than read it.
- Five checks added, one made name-based. 201 tests, 17 guards, 36 bounds.

## 1.1.54 - 2026-12-28

**A batch file carries the build that produced it, and the JS harness stops passing a failing run**
- A single case file has always recorded `tool.version`; a batch file recorded `tool: {name, surface}` and no version, so a downloaded batch could not say which build produced it and its replay had nothing to compare. The batch payload now carries the version, `app.js` passes it in, and the batch replay prints the same build note the single-case replay does.
- Found while writing that check, and worse than the thing being checked: `tests/extract_test.js` printed "all checks passed" and exited 0 for a run that had just printed FAIL. Its summary ran at the end of the synchronous body, so an awaited check reported after the verdict and changed nothing - a check that cannot fail the build is not a check. The file now queues awaited checks and prints its summary in a promise, so a failing one exits 1. Proved by emptying the version: the run now prints the FAIL, omits "all checks passed" and exits 1.
- Two checks in `tests/extract_test.js`. 201 tests, 17 guards, 36 bounds.

## 1.1.53 - 2026-12-28

**The verdict card names a source that failed in this run**
- The card carried one sentence, "Partial run: this page cannot read the public blocklists or another site's TLS and HTTP headers", which is about the page's structural limits and is true of every page run. A run where Cert Spotter timed out showed the same sentence as a clean one, and a command-line case file loaded into the page - which does carry `lists.*` fields, so the structural sentence is hidden - showed nothing at all about its own failures. The count was in the status line and the panel; the card is what a reader reads.
- `batch.js partialNote(structural, errorCount)` now returns both sentences: the structural one when it applies, and "N sources failed in this run, so this verdict is thinner than one with every source answering. Each failure is listed under Source errors with its URL and the time it was tried." when any did. The card shows nothing when neither applies.
- Five checks in `tests/extract_test.js`; removing the failure branch fails two of them.
- 201 tests, 17 guards, 36 bounds.

## 1.1.52 - 2026-12-28

**A replay says which build collected the file**
- A case file records `tool.version`. `load_case` read the payload and threw that field away, and the page's single-case replay did the same, so a file saved by an older build replayed as if it were today's answer: "MATCH - the verdict is reproducible from the saved fields". That sentence is true and narrower than it reads. A replay proves the saved fields still score the same; it does not prove a fresh run of this build would collect the same fields, because a source added since would answer and one dropped since would not be there.
- The command line now prints `build     saved by ioctrace X, replayed by Y - a match says these saved fields still score the same, not that a fresh run of Y would collect the same fields`, and a file with no `tool` block says it does not name a build. The page prints the same note on every replay outcome, match or mismatch, from one function in `batch.js`.
- Four tests in `tests/test_replay.py`, four checks in `tests/extract_test.js`. Broken deliberately: emptying the CLI's note fails three tests, emptying the page's fails two checks.
- 201 tests, 17 guards, 36 bounds.

## 1.1.51 - 2026-12-28

**The retry rule is stated, including the one place the two surfaces differ**
- The README said "a refused request is retried once after a 1.5 s pause". The code retries only HTTP 429 and 503 (`collect.js jsonFetch`): a 403, a timeout or a body that is not JSON is not retried, because waiting again does not change it. The sentence now names which refusals are retried, so the arithmetic beside it - 13 refusals, about twenty seconds of waiting - is about throttles and nothing else.
- Reading that rule against the command line found a difference nothing stated: the CLI does not retry at all. One 6 s request sits inside an 8 s collector deadline, so a 1.5 s pause and a second request cannot fit, and a throttled source is recorded there as a source error where the page would have got an answer. That is now said in the README's opening, in the measured section and in the bound table's row for the pause, rather than left for a reader comparing the two surfaces.
- No behaviour changed: prose, one bound entry. 197 tests, 17 guards, 36 bounds.

## 1.1.50 - 2026-12-28

**A failure names the request it happened at, on every surface**
- The page's failure panel rendered `source: reason` and dropped the URL and the time, though every error in the evidence bundle carries `source_url` and `fetched_at`. With two endpoints under one source name - RDAP bootstrap and the registry it redirects to, or the two DNS queries for A and AAAA - the reader could not tell which request failed. The terminal dropped the URL too, while the markdown report kept it.
- All three surfaces now say the same three things. `batch.js` has one shape for a failure (`failureParts`), the panel renders through it with the URL as a link and the time, and the terminal prints `source (url) at time: reason` like the markdown already did.
- The no-answer note said the failures were listed under "What failed", and the page's heading is "Source errors": a reader sent to a section that does not exist. The note names the real heading, and a test reads the name out of the note and requires it to be an `<h2>` on the page.
- The terminal's note beside a shortened reason promised "the case file keeps the whole message", which is untrue above the 300-character cap - the case file holds 300 characters and a `[cut from N characters]` marker. The cap is now one named constant (`evidence.ERROR_CAP`) that both the cut and the sentence read, and the sentence says "the case file keeps up to 300 and names any cut beyond that".
- Four tests: three in `tests/test_failure_panel.py`, three in `tests/test_render.py`, four checks in `tests/extract_test.js`. Each broken deliberately: pointing the note back at "What failed" fails, building the panel line by hand fails, dropping the URL from the terminal fails, and the old sentence fails.
- 197 tests, 17 guards, 36 bounds.

## 1.1.49 - 2026-12-28

**The DNS limits are named, on all three surfaces**
- The bound table's `page-name-limits` row said a name over 63 characters per label, or 253 in all, "is not treated as an indicator". True, and the reader was told only that their input was not an IP, a domain, a URL or a hash - the same sentence as for a typo, with nothing about the reason. A 64-character label is a plausible paste and a plausible typo, and the fix (shorten it, or split it) is not obvious from that sentence.
- The single box and the command line now name the limit: "that name has a label longer than 63 characters; DNS does not allow one, so it is not a name this tool can query", and "that name is longer than the 253 characters DNS allows". Identical words on both, held by two new inputs in the parity table (55).
- In a pasted list the same token used to land under "other tokens" with no example, because a 64-character label with a suffix is longer than the 60 characters an example may be. `setAsideReason()` now has `long-label` and `long-name` kinds, and `setAsidePhrase()` says "N names with a label longer than 63 characters, which DNS does not allow".
- Three tests on the command line side, four checks in `tests/extract_test.js`. Each was broken deliberately: removing the hint fails `test_a_label_longer_than_dns_allows_is_named`, returning "other" from the extractor fails "a label DNS cannot hold is counted by name", and dropping the sentence fails "the sentence names the label limit".
- 191 tests, 17 guards, 36 bounds.

## 1.1.48 - 2026-12-28

**A refusal names the bracket that is missing, not a port that is not there**
- Reading the last three "nothing cut" entries of the bound table against the code found two of them telling the reader the wrong problem. `[2001:db8::1` - a bracketed address copied out of a URL with the closing bracket lost - was refused with "that is a host and a port; paste the host on its own": advice about a port the input does not contain. `http://[2001:db8::1` was refused with "the URL has no host to look up", which sends the reader looking for a host that is right there.
- Both surfaces now name the bracket: "that is an address with one square bracket missing; paste it with both brackets or neither", and for a URL "the URL has one square bracket missing around its address; paste it with both, like http://[2001:db8::1]/". A bracket in a path is not called a missing bracket, and `[2001:db8::1]:443` keeps the port sentence, because that input really has a port.
- `--timeout` was capped at 6 s per request and nothing said so: `--timeout 30` was accepted, ran at 6, and the reader could not tell. `--timeout 0` failed every request before it was sent and left a page of source errors with no line saying the flag had done it. The command line now refuses a value outside 1 to 6, in a sentence naming the ceiling and the 8 s collector deadline behind it, and the help states the range; a `--replay` is refused too, since it queries nothing and would only ignore the flag.
- Five inputs added to `bench/classify-cases.json` (now 53), so the parity test holds the two surfaces to the same words. Six tests in `tests/test_cli_timeout.py`, five in `tests/test_indicator.py`. Each fix was broken deliberately before it was trusted: dropping the bracket hint fails `test_one_bracket_missing_either_end_names_the_bracket`, restoring the old URL sentence fails `test_a_url_with_one_bracket_names_the_bracket_not_the_host`, and accepting a timeout above the ceiling fails three in the new file.
- The bound table's prose for both entries now says what the code does, including the old sentences, so the correction is readable rather than implied.
- 188 tests, 17 guards, 36 bounds.

## 1.1.47 - 2026-12-28

**A saved case keeps the name that was typed**
- 1.1.44 made the command line say "the input was www.example.com; queried as example.com" on the terminal, and left it there: the case file recorded only `indicator: example.com`, so a reader of the file - or a replay - could not tell the name had been normalised. The page's evidence has carried `as_typed` since the same commit.
- `Evidence` now has an optional `as_typed`, written only when it differs, so a case for a plain input stays byte-identical to the files written before the field existed. `enrich()` passes it through, `from_dict` reads it back.
- Two checks in `tests/test_replay.py`: a normalised case round-trips with both names, and a plain case carries no `as_typed` key at all. Removing the write fails the first by name.
- 177 tests, 17 guards, 36 bounds.

## 1.1.46 - 2026-12-28

**Eleven awkward inputs pinned, because agreeing once is not agreeing**
- The parity sweep that found 1.1.45 checked eleven more shapes by hand: `WWW.Example.COM`, a trailing dot, a host with a port, a bracketed IPv6 address, an IDN, `example.com/login`, `javascript:alert(1)`, `www.www.example.com`, `1.2.3.4`, `::1` and a link-local address with a zone suffix. All eleven agreed on both surfaces - but "I ran them once" is the state this project keeps refusing to ship in, so they are in `bench/classify-cases.json` and the parity test holds them from now on.
- The table is now 48 inputs. No code changed; this is the agreement being made a test instead of an observation.
- 175 tests, 17 guards, 36 bounds.

## 1.1.45 - 2026-12-28

**A defanged URL is refused in words, not with a Python traceback**
- Found by running the classify parity table's shape of inputs at the command line: `ioctrace 'hxxp://evil[.]example'` - a defanged indicator, exactly what an analyst pastes from a ticket - died with `ValueError: Invalid IPv6 URL` from `urlsplit`, because the brackets around a defanged dot are read as an IPv6 literal. The page refused the same input in words: "the URL has no host to look up".
- `classify()` now catches that `ValueError` and raises the same refusal the page gives, so the two surfaces say the same thing and neither shows a stack trace to someone who pasted a URL.
- The input is now in `bench/classify-cases.json`, so the parity test covers it; removing the guard makes that test error with the traceback rather than pass.
- 175 tests, 17 guards, 36 bounds.

## 1.1.44 - 2026-12-28

**One input, one answer: the single box and the command line drop "www." too**
- 8f94719 named the substitution on the list path and left the other two surfaces alone. So the same string `www.example.com` was `example.com` in a list, `www.example.com` in the single-indicator box, and `www.example.com` on the command line - one page giving two answers, and the command line a third. The parity table in `bench/classify-cases.json` already carried `www.example.com`, which is how the disagreement showed up the moment the classifiers were compared field by field.
- `collect.js classify()` and `ioctrace/indicator.py classify()` now drop the prefix the way the list path does, and both keep what was typed (`as_typed`). The page's single box prints the same sentence the list does - "the input was www.example.com; queried as example.com" - and the command line prints it under the indicator, before the verdict, through a new `notes` argument to `render.terminal()`.
- The classify parity test now compares `as_typed` as well as kind, host and value, so a surface that keeps the prefix while another drops it fails by name. Removing the strip from `collect.js` fails it on `www.example.com`.
- Two checks in `tests/test_render.py` for the note's position and for the header staying as it was without one.
- Not carried: the command line's case file records the queried name only, not the typed one; the page's evidence carries `as_typed`. That asymmetry is named here rather than papered over.
- 175 tests, 17 guards, 36 bounds.

## 1.1.43 - 2026-12-28

**The command line reads a UTF-16 case file, as the page does**
- `--replay` refused any file starting with a UTF-16 byte-order mark: "case files are written as UTF-8, so re-save it or pass the original file". The page has read exactly that file by its mark since it was written, so one case replayed in a browser and not in a terminal - two answers for one input, which is the failure this project keeps finding in itself.
- `load_case()` now decodes by the mark. A UTF-16 mark whose body does not decode is still named, with its reason and exit 2, rather than traced back. A UTF-16 file saved without a mark is unchanged: both surfaces name it, which `bench/case-file-cases.json` pins.
- Two checks in `tests/test_replay.py`: a real case file re-saved as UTF-16 with a mark replays to a match, and a mark that does not decode as UTF-16 still names the mark. Removing the branch fails both by name.
- 173 tests, 17 guards, 36 bounds.

## 1.1.42 - 2026-12-28

**A dropped "www." is said out loud**
- `classifyToken()` strips a leading `www.` so `www.example.com` and `example.com` are one indicator, and that is right for a host. It was silent: a log line that said `www.example.com` was reported back as `example.com` in the table, the ticket line, the CSV and the JSON, with nothing anywhere saying the page had changed the analyst's own token. The page's own rule is that the analyst's token is shown back.
- The item now keeps what was typed (`as_typed`) and the batch says it: "2 indicators were queried without a leading \"www.\": www.example.com -> example.com, ..." - three examples, then a count of the rest. The queried value and the deduplication are unchanged, so a file that lists both forms still queries one host.
- Four checks in `tests/extract_test.js`: the queried value drops `www.`, the item keeps what was typed, a plain name has nothing to keep, and the note names both sides and stays empty when nothing was normalised. Removing the recorded token fails the note checks by name.
- 172 tests, 17 guards, 36 bounds.

## 1.1.41 - 2026-12-28

**A set-aside count with no example says why there is none**
- Found by feeding the extractor two long tokens (a 70-character label and a 2,049-character string): both were set aside, the sentence said "2 other tokens that are not an address, a name, a URL or a hash", and named no example - because the extractor keeps an example only when it fits in 60 characters. A count with nothing to check it against reads as a page that lost the tokens, and a reader cannot tell whether the thing they were looking for is one of them.
- The sentence now ends "(no example shown: each was longer than 60 characters)" when a kind has a count but no example. The number is read from the extractor's own `ASIDE_EXAMPLE_CHARS` where the page loads it, with a fallback for the Node tests, and a check pins the fallback to the extractor's value so the two cannot drift.
- Four checks in `tests/extract_test.js`: a count with no example says why, names the bound, a count with an example is unchanged, and batch's bound equals the extractor's. Removing the clause fails the first two by name.
- 172 tests, 17 guards, 36 bounds.

## 1.1.40 - 2026-12-28

**The case file for a no-answer run keeps the only thing it has**
- A run where nothing answered saves no fields; its content is the errors and the not-checked list, and those are what a reader (or a replay) has to go on. Nothing pinned that they survive a save and a load - `Evidence.from_dict` could have dropped either and every existing test would still pass, because the cases they use all have fields.
- One check in `tests/test_replay.py`: a case with one failed source, one not-checked item and no fields round-trips to an identical dict, keeps both, stays `no_answer` in the stored verdict and recomputes as no-answer rather than as a clean result. Dropping `not_checked` in `from_dict` fails it by name.
- 172 tests, 17 guards, 36 bounds.

## 1.1.39 - 2026-12-28

**The markdown report stops calling a no-answer run "No check matched"**
- 1.1.37 fixed the terminal renderer and left the markdown one alone. A hash run written with `--md` still said "No check matched in the sources that answered" when no source had answered, and printed an evidence table with no rows and no explanation - which reads as "there was nothing on this indicator" rather than "nothing was asked".
- `render.markdown()` now uses the same branch as the terminal: with no fields it says "No source answered, so no check ran against real data. This is no result, not a clean one", and under the empty table "No source answered, so there are no fields to list. This is not an indicator with nothing on it; see Not checked for what was not asked."
- Two checks in `tests/test_render.py`, and breaking the branch fails the first by name. Fixing one renderer and not the other is the mistake I made in 1.1.23-1.1.24; this time both were checked in the same pass.
- 171 tests, 17 guards, 36 bounds.

## 1.1.38 - 2026-12-28

**A replay of a no-answer case says it has nothing to reproduce**
- Seen end to end: `python3 -m ioctrace 44d88612... --save case.json` (a hash, no keyless source covers it) then `--replay case.json` printed "MATCH - the verdict is reproducible from the saved fields". The file holds no fields at all, so nothing was reproduced: both runs are no-answer and they match because both are empty. That sentence claims evidence it does not have, which is the same clean-versus-no-result confusion the verdict itself avoids and the terminal renderer stopped making in 1.1.37.
- `replay()` now says, when the evidence has no fields: "MATCH - but there is nothing to reproduce: the case file holds no fields, so both runs are no-answer rather than a verdict that follows from evidence". The exit code stays 0: the verdict genuinely did reproduce, and a script that already treats 0 as reproduced should not start failing on empty cases. The sentence carries the distinction.
- One check in `tests/test_replay.py`: a case with only a failed source matches, says "nothing to reproduce", and does not say "reproducible from the saved fields". Breaking the branch fails it by name.
- 169 tests, 17 guards, 36 bounds.

## 1.1.37 - 2026-12-28

**The command line stops calling a no-answer run "none of the checks matched"**
- Seen on a real run: `python3 -m ioctrace 44d88612fea8a8f36de82e1278abb02f` (a hash, which no keyless source covers) printed "SIGNALS - none of the checks matched". Nothing matched because no check ever ran: there were no fields at all. The page has distinguished these two since it was written ("No source answered, so no check was run against real data"), and the command line was the one surface still reading as a clean result.
- `render.terminal()` now says "no source answered, so no check ran against real data - this is no result, not a clean one" when the evidence has no fields, and keeps "none of the checks matched in the sources that answered" when it does.
- Two checks in `tests/test_render.py`: a run with only a failed source says the first and not the second, and a run with evidence keeps the second. Breaking the branch fails the first by name.
- 168 tests, 17 guards, 36 bounds.

## 1.1.36 - 2026-12-28

**README catches up with the permalink count and the remembered-list cut**
- Two claims in README described the behaviour before 1.1.34 and 1.1.33. The permalink bullet named only the fragment that cannot be read; it now also says the link carries its line count, so a cut that still decodes is caught and both counts are named. The remembering bullet said a list over 100,000 characters is refused rather than stored shortened; it now also says a list remembered after a big file is the first 20,000 characters the box held, and that both the save and the restore name the file and what is missing.
- No behaviour change: the code already did both. This is the documentation being made true to it, which is the half of "no silent loss" that is easy to skip.
- 166 tests, 17 guards, 36 bounds.

## 1.1.35 - 2026-12-28

**A list that carries "&n=" in its own text still round-trips through a permalink**
- 1.1.34 reads the line count from the last `&n=` in the fragment. A list whose own text contains `&n=` could in principle confuse that, so the case is pinned: `hashFor()` percent-encodes the list body, so a literal `&n=` arrives as `%26n%3D`, the count stays the real one, and the list comes back unchanged with no complaint about a cut.
- Four checks in `tests/extract_test.js`: the literal is encoded in the link, the list comes back unchanged, no cut is reported, and the count is still the real one. Removing the encoding from `hashFor()` fails the first check by name.
- Named plainly: swapping `lastIndexOf` for `indexOf` does **not** fail these checks, because the encoding is what makes the marker unambiguous - the two would only differ on a fragment the page never produces. The test pins the guarantee, not the implementation detail.
- 166 tests, 17 guards, 36 bounds.

## 1.1.34 - 2026-12-28

**A permalink that was cut in half says so instead of loading part of a list**
- A permalink carries the list in the URL fragment. A long link is exactly what gets cut when it is pasted into a chat or an email, and the page only caught the cut that broke the encoding (`decodeURIComponent` throwing). A cut that lands between characters leaves a valid encoding: it decodes to a shorter list, fills the box, and the page says "a shared link filled the box" about part of a list. Nothing in the old link could tell a whole list from a shortened one.
- The link now carries the line count it was made with (`#i=<list>&n=<lines>`), and `listFromHash()` compares: fewer lines arriving than the link claims means the link was cut, so the box stays empty and the page says "the link says it carried 3 line(s) of a list but only 2 arrived, so it was cut when it was shared or copied. The box is empty rather than half-filled". A link made before this change still loads.
- Six checks in `tests/extract_test.js`: a link starts with `i=`, carries the count, a whole link comes back with no problem, a cut that still decodes fills nothing and names both counts, and an older link without a count still loads. Removing the comparison fails two of them by name.
- 166 tests, 17 guards, 36 bounds.

## 1.1.33 - 2026-12-28

**A remembered list says when it is only the start of a file**
- Open since 1.1.25: the box holds the first 20,000 characters of a big file, so a list remembered from it is shorter than the file, and the restore line reported the characters it restored without saying the file was larger. The page refuses to store a list over 100,000 characters rather than keep a shortened copy, and then kept one of 20,000 out of a 500 KB file without a word.
- The save now records what the box was cut from (`cut_from`: name, shown, total), and both the "Remembered ..." line and the restore line say it: "that is only the first 20000 of 512345 characters of big.log, so the rest of that file is not here".
- Two checks in `tests/remember_test.js`: a save out of a cut box records the fact and the restore carries it while the text stays the text, and a record written before this field loads with no cut fact rather than failing. Removing the recorded field fails the first check by name.
- 166 tests, 17 guards, 36 bounds.

## 1.1.32 - 2026-12-28

**The single-case JSON export can be read without downloading it either**
- `batchJson()` made the batch export readable by a check; the single-case case file had no such route, so the one export an analyst hands on when they file an indicator was the one nobody could read without clicking a download.
- `caseJson()` returns the object the download button writes, byte for byte: the evidence with its fields, `errors` and `not_checked`, plus the verdict.
- 166 tests, 17 guards, 36 bounds.

## 1.1.31 - 2026-12-28

**A file that was barely read is named in characters, not rounded up to "1 KB"**
- Seen on a live run at 2ed436a: a 2.9 MB file whose second line is one 3 MB run of characters with no break. The page read the first 11 characters - everything up to the only line break it found - and the sentence said "the page read the first 1 KB (up to line 1)". `mbText(11)` rounds to one kilobyte, which overstates a read of eleven characters in the one case where the number matters most.
- `cutPhrase()` moved out of `app.js` into `batch.js` (where a test can reach it, the same move as the set-aside sentence) and now says "the first 11 characters" below a kilobyte, keeping MB and KB above it.
- Five checks in `tests/extract_test.js`: a tiny read is named in characters, is not rounded to 1 KB, the file size is still named, a full read bound is named in MB with the limit, and a file with no break says why nothing was taken. Reverting the tiny branch to the old rounding fails two of them by name.
- The CSV `input` token was already exact (`cut-chars-11-of-3000013`), so the page and the export now agree instead of the page rounding what the file names precisely.
- 166 tests, 17 guards, 36 bounds.

## 1.1.30 - 2026-12-28

**The batch JSON export can be read without downloading it**
- `window.IOCTRACE_UI` exposed `csvText()` so a check could read the CSV without a download, and nothing exposed the batch JSON. That export is the record a replay and a ticket rest on, and a check that cannot read it can only read the code that builds it, which is how a missing caveat stays invisible.
- `batchJson()` returns the export the download button writes, byte for byte, so the next check can name the keys the page promises: `truncated`, `capped`, `limit`, `stats.cut`, `stats.set_aside`, `stats.set_aside_examples`, `stats.encoding` and each row's `evidence`.
- 166 tests, 17 guards, 36 bounds.

## 1.1.29 - 2026-12-28

**The export carries how the bytes were read, not only how many**
- 1.1.28 gave every CSV row an `input` column saying whether the input was whole. It said nothing about the decode, which is the other way a row can be missing content: a file read as UTF-16, or one holding bytes that could not be decoded, produces ordinary-looking rows with whatever sat inside those bytes gone. The page said so on the name line; the CSV and the batch JSON did not.
- The decode facts now travel with the batch (`stats.encoding`) into the JSON export, and into the same CSV column as tokens: `read-as-utf-16le`, `undecodable-5000`, `nul-7`. A clean UTF-8 decode still says `whole` and nothing else.
- Four more checks in `tests/csv_test.js`: a UTF-16 file says how it was read, undecodable bytes are counted, NULs are counted, and a clean decode says nothing. Dropping the undecodable count fails one by name.
- The facts are cleared when the box stops being that file (typing, Clear), so a pasted list cannot inherit a previous file's encoding.
- 166 tests, 17 guards, 36 bounds.

## 1.1.28 - 2026-12-28

**The CSV says whether the input was whole**
- The page tells the reader when it cut a file at 20,000 lines, read only the first 2 MB, or stopped after ten indicators with a list still holding more. The CSV did not: rows from a cut input exported exactly like rows from a complete one, and the CSV is the file that goes into a ticket, away from the page that explained it.
- `BATCH.inputCompleteness()` in `batch.js` turns those three cases into one token, and every CSV row now carries it in a new `input` column, just before `neutralised` so that column stays last: `whole`, `cut-lines-20000-of-25000`, `cut-chars-2000000-of-3000000`, `not-queried-12`, or a space-separated combination.
- Six checks in `tests/csv_test.js`: a whole input says whole, the header names the column, a cut input names its lines and its unqueried count, a character cut names both sizes, `neutralised` is still last, and `input` sits just before it. Dropping the unqueried count fails one of them by name.
- The download sentence on the page says what the column means when the input was partial, so the reader is not left to infer it from rows that look complete.
- 166 tests, 17 guards, 36 bounds.

## 1.1.27 - 2026-12-28

**The set-aside sentence moves where a test can reach it**
- 1.1.26 fixed "1 other token that are not an address" and admitted the fix was unproven: the sentence was built inline in `app.js`, so no test touched it. That is the gap the batch notes were moved into `batch.js` to close, and this closes it for the aside builder too.
- `setAsidePhrase()` now lives in `batch.js`; `app.js` keeps a one-line wrapper. Five checks in `tests/extract_test.js`: one token takes a singular verb, the analyst's own token is shown back, a singular count is not called tokens, many tokens take a plural verb with plural addresses, and nothing set aside says nothing. Putting the old plural-only wording back fails the first check by name.
- 166 tests, 17 guards, 36 bounds.

## 1.1.26 - 2026-12-28

**One token is not "tokens that are"**
- The set-aside line read "1 other token that are not an address, a name, a URL or a hash" - seen on a live run of a 25,000-character file while verifying 1.1.25. The count was already singularised; the verb was not.
- It now reads "1 other token that is not ..." and keeps the plural for every other count.
- Unproven in the sense that matters: this sentence is built inline in `app.js`, so no test reaches it. That is the same shape of gap the batch notes were moved into `batch.js` to close, and moving this one is worth doing when the aside builder is next touched.
- 166 tests, 17 guards, 36 bounds.

## 1.1.25 - 2026-12-28

**A press on "Analyse list" says how much of the file it scanned**
- The box under "A file of indicators" shows the first 20,000 characters of a big file, and the file name line says so: "the box below shows the first 20 KB; the page reads the whole file". That is true of the file load, which hands the whole text to the scanner. It is false of the next press on **Analyse list**, which scans `#batch-input` - the display - so a 500 KB log became a 20 KB scan, and the only sentence on screen pointed the other way.
- The page now remembers what the box was cut from, and a press after a big file says: "big.log (500 KB) - the box below shows the first 20 KB; the page reads the whole file - the box holds the first 20000 of 512345 characters of big.log, so this press scanned only what is in the box; choose the file again to scan all of it." Typing in the box, or Clear, drops the memory, because the box is the reader's own text then.
- The sentence is `BATCH.boxScanNote()` in `batch.js`, tested in `tests/extract_test.js` (three checks: both numbers named, the press named as the thing that read less, and the way to scan all of it). Breaking it fails two of the three by name.
- Not fixed by this, and named as open: a box remembered to this device after a big file is stored as the 20,000-character display, so a restore brings back the cut text. The restore line reports the characters it restored, which is honest about what is stored, but it does not say the file was larger.
- 166 tests, 17 guards, 36 bounds.

## 1.1.24 - 2026-12-28

**The markdown table says it too**
- 1.1.23 named the cut values in the terminal, and left the other renderer alone: `markdown()` cuts a value to 120 characters with the same visible ellipsis and said nothing about it. Fixing one renderer and not the other is how two outputs of the same case end up disagreeing about what they showed.
- The markdown evidence table now carries the same sentence, with its own width: "1 of 2 value(s) above are shortened to 120 characters with an ellipsis; the case file keeps the whole value, so save one with `--save PATH` to read it in full."
- Two more tests in `tests/test_render.py` (6 in the file): the markdown notice names the count and the route, and a short value is left unannounced. Breaking the notice fails the markdown case by name.
- 166 tests, 17 guards, 36 bounds.

## 1.1.23 - 2026-12-28

**The terminal says which values it shortened, and where the whole one is**
- `render.py` cuts a field value to 72 characters and an error message to 60 with a visible ellipsis. `bounds.json` recorded that as a display bound and said "the case file keeps the whole value" - true only for a reader who passed `--save`. Someone reading the table alone saw an ellipsis and had nowhere to look.
- The cut is now counted, and the output names it: "1 of 2 value(s) are shortened to 72 characters with an ellipsis above; the case file keeps the whole value, so save one with --save PATH to read it in full", and the same for error messages at 60.
- `tests/test_render.py` (4 tests) covers a short value staying unannounced, a cut value naming the count and the route to the whole one, a cut error message, and that the case file really does hold the 200-character value the notice points at. Breaking it - `if False:` in place of the notice - fails the second case by name.
- The two widths became named constants (`FIELD_WIDTH`, `ERROR_WIDTH`) so the sentence and the cut cannot drift apart. `check_bounds.py` refused the commit until `cli-render-width` claimed the new `_was_shortened()` line; the entry now names both functions and says the output reports the count.
- 164 tests, 17 guards, 36 bounds.

## 1.1.22 - 2026-12-28

**The fallback's test serves the blob, not the working tree**
- The new `check_live` fallback passed in a normal clone and failed twice in the `core.autocrlf=true` clone, which is why every push is checked in both. The test served the working tree, where a CRLF checkout has different bytes on disk, while the guard compares against `git show HEAD:<file>` - the blob, which is what GitHub Pages serves.
- The test now serves the blob bytes for every file from a temporary directory, and a deliberately different file is a copy in that directory rather than a write into the repository. That also removes the last test that edited a tracked file to make its point.
- Both shapes green at this commit: 139 tests, 16 guards, 32 bounds.

## 1.1.21 - 2026-12-28

**When GitHub's API will not answer, the bytes can still be compared**
- `check_live.py` asked two questions - which commit Pages deployed, and are the served bytes that commit's - and gave up on both when the first could not be read. GitHub rate-limits unauthenticated callers, and it did while I was verifying 4e95900: the guard printed "could not read the deployment" six times in a row. True, and useless to a reader who wants to know whether the site is serving this checkout.
- The byte comparison needs no API. When the deployment sha is unreadable it now still fetches every served file and compares it with HEAD's copy, then says which of the three states it found: every file identical ("unverified deploy sha: ... but the served bytes are this checkout's: 9 files identical"), some files different (unverified, naming them, because a deploy that is behind looks exactly like that), or files it could not fetch at all (unverified, naming them).
- `tests/test_check_live_fallback.py` runs the guard against a local server that serves the committed files, with the API patched to fail: identical bytes are reported, a deliberately different `style.css` is named and stays unverified. Proved by breaking: removing the fallback fails both cases.
- What this does not change: an unreadable API is still unverified, never green with a deploy sha it did not read.
- 139 tests, 16 guards, 32 bounds.

## 1.1.20 - 2026-12-28

**A collector that does not apply to this indicator says so**
- The same audit as 1.1.19, applied to the other collectors. ASN and geolocation look up an address, so both copies skip them for a name that does not resolve; certificate transparency belongs to a name, so both skip it for an address. Every one of those skips was silent: the case showed no `asn.*`, `geo.*` or `ct.*` field and no reason either, which reads exactly like a source that answered and had nothing to say.
- Both copies now record it: "ASN and geolocation were not queried: the name does not resolve to an address, so there is nothing to look up" for a dead name, "certificate transparency covers names, not addresses, so it was not queried for this indicator" for an address, and one line for a file hash saying ASN, geolocation and CT do not apply.
- Each note sits where the decision is made, not inside the collector: the page skips CT in `enrich`, so a note added inside `ct()` never fired for an address - found by running the page's own code under node and seeing the empty list.
- `tests/test_orchestration.py` gains three cases, `tests/collect_sources_test.js` gains two, one side each. Proved by breaking: removing the CLI note fails a test, removing the page note fails a node check.
- 137 tests, 16 guards, 32 bounds.

## 1.1.19 - 2026-12-28

**A blocklist that does not cover the indicator says so**
- Observed on a live run, not in a test: `ioctrace 1.10.16.1` returned three list fields - Spamhaus DROP, Tor exit, Feodo - and said nothing about the OpenPhish and Phishing Army host lists, which were skipped because they do not cover an address. A domain run showed the mirror image: two host lists and silence about the three address lists. A reader could take that silence for a clean answer from all five.
- The blocklist collector now records the lists it did not read, with the reason: "these lists do not cover ipv4 indicators, so they were not read: ... - not reading a list is not the same as reading it and finding the indicator absent".
- `tests/test_blocklists.py` gains three cases: an address names the host lists, a domain names the address lists, and every list in the table is accounted for as a field, a skip note, or a failed source. Proved by breaking: removing the note fails three cases.
- 134 tests, 16 guards, 32 bounds.

## 1.1.18 - 2026-12-28

**A route that can never be reached is a case that tests nothing**
- Adding a captured SERVFAIL case exposed a flaw in the harness itself. A case's answers are matched by substring, in order, and "type=A" is a substring of "type=AAAA": wherever the A route came first, every AAAA query was answered by the A body. In `example.com` that meant `dns.aaaa` held an IPv4 address, and both copies agreed on it, so the comparison was green on a value neither of them should have produced.
- Every case's routes are now ordered longest-match-first, and `check_routes()` fails a case whose route can never be reached. (The first version of that check had the direction backwards and flagged the correct order; the message now says which route shadows which, and the tests pin the direction.)
- The new case is `dnssec-failed.org`, a real name whose DNSSEC validation fails: Google Public DNS answers SERVFAIL for all six record types. Those six answers are captured in `bench/captures/dns-servfail.json` with their URLs and fetch time, so the resolver-failure shape both copies must read as a failed source - not as a name without records - is a recording rather than a description.
- Per-source captures are checked too: a case can name a capture for one source (`captures`) and the harness compares the matching route's body and status against the file, so a partly-captured case cannot drift from what was observed.
- Proved by breaking: restoring the A-before-AAAA order fails with "the route 'type=AAAA' can never be reached"; editing the case's DNS answer away from the capture fails with "the case's Google Public DNS (DoH) route is not the captured answer".
- Current result: 8 cases, 61 fields, identical in the page and the command line (was 7 and 58).
- 131 tests, 16 guards, 32 bounds.

## 1.1.17 - 2026-12-28

**Every parity case says whether it is observed or invented**
- 1.1.16 made one case a recording. The other six were still invented shapes, and nothing in the file said so: a reader of a green run could take any of them for traffic someone had watched.
- Each case now declares `shape`: `captured` cases must match the capture file they name, `invented` ones must say what they model and may not name a capture, and a case with no shape at all is a problem, because an unlabelled case reads as whichever the reader assumes.
- Six invented cases now carry what they model - the happy path, an address rather than a name, every source failing at once, a name that is gone, RDAP answering 503, and Cert Spotter refusing a non-registrable eTLD. The seventh is the capture.
- Proved by breaking: removing one case's shape label fails with "the case does not say whether it is captured or invented"; giving an invented case a capture file fails with "an invented case names a capture file"; a case naming a capture that does not exist still fails, and a body that drifted from its capture still fails.
- Current result: 7 cases, 58 fields, identical in the page and the command line.
- 129 tests, 16 guards, 32 bounds.

## 1.1.16 - 2026-12-28

**One parity case is a recording, not an invention**
- The harness's refusal cases were canned: shapes written by hand from what the sources were believed to answer. The 300-character cap on a real refusal was the last claim that rested on one.
- Cert Spotter's 403 embeds the name in its message, so a 129-character name produces a 351-character message. That refusal is now captured, not invented: `bench/captures/certspotter-403-long-name.json` holds the status, the body, the exact URL and the time it was fetched, and the scenario case names it with a `capture` field.
- The harness checks that a case claiming a capture still matches the file - same name, same status, same body - so a canned case cannot quietly drift away from the traffic it says it replays. A case marked as captured is an observation; one without the mark is still an invention, and the difference is now visible in the file.
- Proved by breaking three ways: removing the page's cap diverges with the two strings quoted (330 characters against the full 351); editing the case's body away from the capture fails with "the case's body is not the captured body"; and disconnecting the capture check makes that same drifted case pass silently, which is why the wiring is tested rather than assumed.
- Current result: 7 cases, 58 fields, identical in the page and the command line, with the cap compared across both copies on real traffic.
- 127 tests, 16 guards, 32 bounds.

## 1.1.15 - 2026-12-28

**A source's message is quoted, not reformatted**
- Observed live rather than mocked: Cert Spotter refuses a name it will not search with a 403 whose JSON message is 351 characters, and both copies cut it at 300 with the suffix `... [cut from 351 characters]`. That closes the last unproven claim about the error handling added tonight - until now the 300-character cap had only run in the node harness and against a canned case, because the earlier real message was 289 characters, just under it.
- Running the same 129-character name through the live page and the command line showed a difference the case files do not have: the page's stored error and the command line's were byte-identical (330 characters, same SHA-256), but what the page *rendered* was 329. The API's message contains a double space, and collapsed whitespace ate one character - so text copied out of the panel was not the text in the case file.
- The error list now keeps whitespace (`white-space: pre-wrap` on `.notes.errors li`), so the quoted message renders exactly as stored. Verified on the live page: the rendered text is now byte-identical to the command line's, same length, same SHA-256.
- 124 tests, 16 guards, 32 bounds.

## 1.1.14 - 2026-12-28

**The README's figures are read, not only its test count**
- The badge at the top read `tests: 24` while the suite ran 116 and the sentence further down said 116. `check_test_count.py` read the sentence and nothing else, so the first number a reader sees was ten releases out of date. The badge states the number twice - alt text and image URL - and both are now copies the guard reads and `--write` updates.
- The first version of that fix replaced the whole match instead of the digits and rewrote the tag into `<img 116 src="https://img.shields.io/1161d4ed8">`, which the guard then passed because it could no longer find a number. The patterns now use lookarounds so only the digits are replaced, and `tests/test_readme_badge.py` pins that, the two-copy agreement, and that the guard reads both badge places.
- `scripts/check_readme_figures.py` covers what was left: the header image's alt text, which repeats the headline claims where nobody reads them ("50 of 50 listed indicators flagged, 0 of 25 popular domains flagged, p95 8.978 s per indicator"), and any "N of M" in prose whose denominator is one a committed run produces. The measured table is generated from the summary and cannot drift; the alt text and prose could.
- One sentence is exempt on purpose and the reason is in the code: the README explains the check that caught a stale copy by quoting the wrong figure it caught. The exemption is the phrase "copies of" on that line, not the pair, because exempting the pair would also exempt the header alt - which is exactly where a stale claim hides.
- Proved by breaking: a drifted alt figure ("51 of 50") and a drifted latency ("9.100 s") each fail with the number named; disabling the pair rule fails the test. The quoted example still passes.
- Guard floor 15 -> 16. 124 tests, 16 guards, 32 bounds.

## 1.1.13 - 2026-12-28

**The self-test may break a copy, never the repository**
- `check_all.py --self-test` proved the guards can fail by writing a broken `index.html` into the working tree and restoring it in a `finally`. A `finally` does not run when the process is killed. A run I killed with a timeout left `index.html` reading `079:26:35` for `07:26:35` and `README.md` claiming 113 tests; the next completed run took that corrupted file as its "original" and "restored" it, printing "page restored", so the corruption became the committed state. `check_all` failing before the push is what caught it.
- The mutating routes are gone rather than guarded: `check_page.py` now takes `--page PATH`, so the self-test only ever breaks a copy under `tempfile.mkdtemp()`, and it fails loudly if no guard accepts `--page` instead of falling back to the real file. It also refuses to call itself green if the working tree changed during the run.
- The self-test was also proving less than it claimed. It broke the first eight distinct visible numbers, which are mostly values no guard checks - a fetch time, an ASN, an HTTP status - and after the change it reported "0 of 8 broken numbers rejected". It now breaks the two halves of every "N of M" claim, in place, because a value can appear in a table cell and in the claim a guard reads and breaking the first occurrence broke the cell.
- That exposed a real gap in `check_page.py`: the page shows each claim many times, so one mangled copy - "1379 of 13799" - passed while the true claim was still shown elsewhere. A numerator that belongs to a committed run must now sit next to that run's denominator. `0 of 5` is allowlisted with its reason: 0 is also a real numerator, for `0 of 25`.
- `tests/test_self_test_safety.py`: the self-test's only write target must be the temporary copy (checked by walking its AST, so a re-added write to a tracked path fails the suite), plus the three page cases - committed page passes, broken numerator rejected, mangled denominator next to a real numerator rejected. Broken deliberately and seen to fail: writing to the real page fails the first, disabling the denominator rule fails the third.
- Proved by killing it: `timeout -s KILL 0.05 python3 scripts/check_all.py --self-test` exits 137 and leaves the working tree byte-identical. A full run now reports "8 of 8 broken numbers rejected by a page guard".
- 116 tests, 15 guards, 32 bounds.

## 1.1.12 - 2026-12-28

**One version, and a guard that says so**
- The version was written down three times - `ioctrace/__init__.py`, `pyproject.toml`, and the newest `CHANGELOG.md` heading - and the first two said `1.1.1` while the changelog was ten releases ahead at `1.1.11`. Nothing noticed, because each copy was only ever checked by a person reading it.
- That is not cosmetic: a case file records the version that produced it, so a stale one attributes evidence to a build that did not make it.
- `scripts/check_version.py` now reads all three and fails when they disagree, naming each copy and what it says. The user agent stops being a fourth copy: it is built from `__version__`.
- All three now say `1.1.11`, and this release says `1.1.12` in all three. Proved by breaking: setting `pyproject.toml` one release back, and moving the changelog heading one release ahead, each fail with the copies named.
- The guard is enumerated automatically (check_all globs `scripts/check_*.py`), so the floor goes up to 15 - raising it is welcome, lowering it is a red build. `--self-test` still passes: 8 of 8 broken numbers rejected.
- 112 tests, 15 guards, 32 bounds.

## 1.1.11 - 2026-12-28

**Every collector that reports a status reports the source's reason with it**
- 1.1.10 taught the certificate-transparency collector to keep the API's own explanation of a refusal. RDAP, DNS, ipwho.is, Team Cymru and the blocklist fetcher still reported a bare `HTTP 503`, so a reader could not tell a rate limit from a bad request from a blocked client. The rule is now one function, `refusal_text()` in `sources/base.py`, used by all of them.
- The page keeps the same text from its own fetch layer, in the error message every collector already records, so one rule covers all of them there too. The CT-specific helper is gone; both sides produce the identical string by construction.
- The parity harness gains a sixth case: RDAP answering 503 with a JSON body. It now compares the stated reason for every shared source across 6 cases and 54 fields.
- Proved by breaking: reverting DNS and ASN to a bare status fails 2 collector tests, and dropping the page's fetch-layer reason fails the harness twice with both strings quoted ("fails with different words - command line 'HTTP 503 (code rate_limited: ...)', page 'HTTP 503'").
- `tests/test_refusal_text.py` covers the rule itself (JSON reason kept, HTML body adds nothing, JSON without a reason adds nothing, a body that is not JSON adds nothing) and each of the four shared collectors. `tests/test_ct_refusal.py` is folded into it, because the rule it tested now lives in one place.
- 112 tests, 14 guards, 32 bounds.

## 1.1.10 - 2026-12-28

**A refusal keeps the source's own words**
- The live dead-name run recorded `Cert Spotter (SSLMate) CT API: HTTP 403` on the page and on the command line. The API had answered with a JSON body explaining exactly why: `not_allowed_by_plan` - the name is not beneath an eTLD available for public registration. Both copies threw that away, so the reader could not tell a malformed request from a plan restriction.
- Both copies now keep it, in the same format and with the same cut: `HTTP 403 (code not_allowed_by_plan: ...)`. The page had no cap on an error message at all, so it could put an unbounded API body into a case file; it now cuts at 300 characters with the command line's own suffix, `... [cut from N characters]`, applied once so a cut message is never cut again.
- The parity harness now compares what a failing source **said**, not only which source failed - two copies that fail the same source for different stated reasons have drifted just as surely as two that record different fields. Its fifth case is a 403 with that body. Proved by breaking each side: dropping the page's body capture, dropping the command line's reason, and reverting the harness stub each produce "Cert Spotter (SSLMate) CT API fails with different words".
- Worth recording: the harness's fetch stub had hard-coded `ok: true` for every canned answer, so a non-2xx status could not be expressed at all and the new case would have been read as a 200 with a strange body. The same optimism was in the node test helper. Both now derive `ok` from the status, as fetch does. That is the third time tonight a stub passed on nothing.
- New bound recorded rather than discovered later: `page-error-chars` (300) in `bounds.json`, 32 bounds now, with `BOUNDS.md` re-rendered and the README's figure updated. `scripts/check_bounds.py` failed the build on the unstamped `collect.js` slice before the entry existed, which is the guard doing its job.
- 109 tests, 14 guards.

## 1.1.9 - 2026-12-28

**Certificate transparency does not need an address**
- The command line skipped the CT collector whenever DNS returned no address, with the note "certificate transparency, TLS and HTTP checks were skipped". CT is an API query about the *name*: it needs no address, and a parked or dead name's only evidence is often its old issuances. The page has always queried CT for any domain, so the two copies disagreed, and the command line was the one throwing evidence away.
- CT now runs for every domain and URL; only the TLS and HTTP collector is skipped when there is no address, and the note says exactly that, including that CT was still queried.
- Proved on a real dead name, live network, both sides now identical: `nx-ioctrace-refusal-20261228.example` gives `dns.status NXDOMAIN`, `dns.addresses []`, `rdap.found false`, one source error (`Cert Spotter ... HTTP 403`) and score `10/100 low` from the page and from the command line.
- `tests/test_orchestration.py` pins which collectors a run calls for four shapes (a dead name, a name with an address, an address, a hash). `tests/collect_sources_test.js` pins the page's side of the same decision, including that a hash makes no request at all. Both were broken deliberately and seen to fail: making the page skip CT without an address fails 3 checks, and removing the page's early return for a hash fails 2.
- This is the gap the parity harness could not see. `bench/collect_snapshot.py` calls the collector modules directly, so `enrich`'s choice of which collectors to run is outside the comparison - which is where all three losses in 1.1.8 and this divergence lived. The two sides are now pinned by their own tests instead of by a shared harness.

## 1.1.8 - 2026-12-28

**The command line now says what it skipped**
- Found by running the live page and the command line on the same dead name (`nx-ioctrace-refusal-20261228.example`). The page reported `2 fired of 12 checks` and a source error for Cert Spotter; the command line reported the same score and the same two signals, and a `not_checked` list that said nothing about certificate transparency or TLS, which it had silently skipped.
- Three separate losses of the same kind, all in the command line:
  - `enrich` built `not_checked` from a constant and **assigned** it after the collectors ran, throwing away every reason a collector had already recorded;
  - `_run_collector` merges a collector's `fields` and `errors` out of its buffer and dropped `not_checked`, so a reason written by the collector itself never reached the case. A `--no-lists` run therefore read exactly like a run that downloaded the blocklists and found the indicator absent from them;
  - the hash gap was keyed on kind `"hash"`, which `classify` never returns (it returns `md5`, `sha1`, `sha256`), and its value was a one-tuple rather than a string. A hash verdict scored `0/100 no_signal` with no line saying why it has nothing to say.
- The standing limits are now put in before the collectors run and every reason appends to them; nothing replaces the list afterwards.
- `tests/test_not_checked.py`: four cases, each broken deliberately and seen to fail - removing the buffer merge fails the `--no-lists` case, re-keying the hash gap on `"hash"` fails the hash case, and restoring the assignment fails three.
- Live check after the fix, same dead name: `not_checked` now carries "certificate transparency, TLS and HTTP checks were skipped: the name does not resolve to an address, so there is nothing to connect to". Same dead name, hash run: the abuse.ch line is present.
- Still unseen by the parity harness: `bench/collect_snapshot.py` calls the collector modules directly, so `enrich`'s decision about which collectors to run is not part of the comparison at all. That is where all three of these losses lived.

## 1.1.7 - 2026-12-28

**The parity harness compares the refusals too, not only the happy path**
- Two more cases in `bench/scenario-collectors.json`: one where every source answers wrongly (DNS SERVFAIL, RDAP 200 with errorCode 429, Cert Spotter with an error object, ipwho.is with none of its fields) and one where the name is simply gone (NXDOMAIN everywhere, RDAP errorCode 404, an empty issuance list). They are the shapes the last two landings were about, and the harness only compared a scenario where every source answered correctly - so a future divergence in a refusal path would have gone unseen.
- Cases can now name the sources they expect to fail (`expect_errors`), checked on both sides, for the same reason the field list exists: a case where both sides fail identically must not pass as agreement about a refusal it never produced.
- Proved by breaking the page only: dropping its RDAP errorCode refusal fails with "rdap.found is recorded by the page only (True)", the expected-failure check, and a different failed-source set; restoring the backwards empty-array test fails with "dns.addresses is recorded by the page only ([])". Both are exactly the bugs fixed earlier tonight, now caught by a check rather than by reading.
- Current result: 4 cases, 47 fields, identical in the page and the command line.

**A parity harness for the two sets of collectors**
- The page and the command line each carry their own copy of the DNS, RDAP, CT, ipwho.is and Team Cymru collectors. Tonight two fixes had to be made twice, and only because the second copy was remembered. `bench/parity_collectors.py` now runs both copies over `bench/scenario-collectors.json` - canned answers for every request - and compares what each recorded: a field only one side records, the same field with two different values, or a different set of failed sources is a divergence and exits non-zero.
- The scenario names the fields each case must produce, because a comparison between two sides that both recorded nothing passes on nothing. That check exists because the first run of this harness did exactly that: the scenario's DNS route was written with a trailing `&` that neither side's URL contains, so both collectors failed identically and the harness reported parity on a case where no DNS answer was ever read.
- Proved by breaking it: dropping `rdap.status` from the page fails with "rdap.status is recorded by the command line only", and adding a field to the scenario that neither side produces fails on both sides.
- `tests/test_collector_parity.py` runs it in the suite. Current result: 2 cases, 42 fields, identical in the page and the command line.

**The page's other four collectors had the same wrong-shape readings**
- The CLI copies of RDAP, Cert Spotter, ipwho.is and Team Cymru were each fixed for reading a wrong-shaped 200 as "this source had nothing to say". `collect.js` carries the page's own copies of the same logic, and it had all four:
  - RDAP pushed `rdap.found: true` unconditionally, so a 200 carrying `errorCode` read as a registration. A 404 errorCode is now a real not-found with `rdap.error` recorded; any other code is a failed source naming it;
  - Cert Spotter counted an error object's keys as issuances and then crashed walking it. A non-list body is now a failed source naming the code and message;
  - ipwho.is recorded nothing and failed nothing when the body held none of its fields;
  - Team Cymru read SERVFAIL and REFUSED as "this address has no ASN". Status 0 and 3 stay answers.
- Five cases in `tests/collect_sources_test.js` run the page's collectors under node with fetch stubbed, one shape per source. Each guard was removed deliberately and seen to fail: RDAP 3 checks, Cert Spotter 2, ipwho.is 1, Team Cymru 2.
- Worth recording from that exercise: the first attempt at the Team Cymru bite removed the *DNS* collector's identical status check instead, because the replacement was not unique, and the bite reported 0 failures. A bite that does not fail is as informative as one that does, and the fix was to target the line by its message.

**The README render guard tells "unreachable" from "wrong"**
- It fetches 9 remote images and a live link, so its verdict depends on other people's hosts. A transient 5xx came back as a problem and turned check_all red with no code change - it happened once tonight and passed on the immediate re-run. A guard that goes red for the weather teaches people to re-run rather than read, which is the same failure as a guard that goes quiet.
- A 408, 425 or 5xx is now retried once after a two-second pause. If it still fails, the URL is counted as unverified and named in the summary line ("N could not be verified after a retry (HTTP 503), so they are not claimed to resolve") - a skip that says so, never a silent pass. A 404 is still a problem: that is the file being wrong, not the network.
- Four cases in `tests/test_readme_render.py`: a server error that recovers is not a problem, a persistent one is unverified and recorded with its URL and code, a 404 stays a problem, and no network is a skip. Broken deliberately and seen to fail: dropping 5xx from the transient set fails 2, and removing the retry fails 1.

**The no-signals line stops pointing at the wrong list when nothing answered**
- The signals section still read "No check matched in the sources that answered... read the 'not checked' list" on a run where no source answered at all: the sources that answered were nobody, and the failures were in the other list. Seen on the deployed page in the screenshot of the fixed state, not in the suite.
- With no answer, the line now reads "No source answered, so no check was run against real data. This is not a clean bill of health; the failures are listed under 'What failed'." The page wiring is pinned by the same test that pins the no-answer note.

**The page's own DNS collector had the same two mistakes, and one of them made the no-answer state unreachable**
- Driving the deployed page with every source offline showed the new no-answer state never appearing: the verdict still said "no signal", "0/100", and "1 keyless sources". The cause was in `collect.js`, the page's copy of the collector I fixed on the command line at f0d32b2. It recorded `dns.addresses: []` from queries that had failed, so a run where nothing worked still carried one field, and one field is what tells the scorer a source answered.
- Worse, the condition that writes that field was backwards: `!answers.A` is false for an empty array, because an empty array is truthy in JavaScript. So the negative answer was never recorded when the name really did not resolve, and it was recorded when the query had failed.
- The page now refuses a DNS status other than 0 or 3 as a failed source naming the status, records the negative answer only from a query that answered, and checks emptiness with `.length` instead of truthiness. `dns.status` on the page also names the status (NOERROR, NXDOMAIN, SERVFAIL) rather than writing `RCODE3`, which is the spelling the scorers now accept either way.
- `tests/collect_dns_test.js` runs the page's collector under node with fetch stubbed: a total failure records no field and the verdict says no answer; SERVFAIL records an error naming the status and no address list; NXDOMAIN records the empty address list and the status; a real A answer still reads. Broken deliberately and seen to fail: dropping the status check fails 3 checks, restoring the truthiness test fails 1, and writing the negative answer from a failed query fails 5.

**A run where nothing answered stops looking like a clean indicator**
- Every source failing leaves zero fields, and zero fields scores 0 in band `no_signal` - which is exactly what a harmless indicator looks like. The page showed the band and "0/100" with "nothing matched in the sources that were consulted" underneath, and the statement said "0 of 0 fields carry their source URL and fetch time, so the verdict replays from the saved evidence", which is a false reassurance about a run that produced no evidence at all.
- Both scorers now carry `no_answer` (true when the evidence holds no field) and say it in `band_meaning`: "no source answered for this indicator, so this is no result rather than a low score". `statement()` returns "No source answered for this indicator, so there is no evidence to score and nothing to replay" instead of the replay sentence.
- The page shows "no answer" where the band was, an em dash where the score was, and a note saying that every source it tried failed and each failure is listed below.
- Five cases in `tests/test_score.py`, including one that runs the JavaScript scorer under node and requires it to agree with the Python one on this, and one that pins the page's wiring rather than only its words. Broken deliberately and seen to fail: dropping `no_answer` from either scorer fails 2 and 1 checks, and stopping the page from showing the note fails 1.

**Every signal in the table is proved reachable**
- Four cases in `tests/test_score.py` now cover the whole signal table: one evidence shape per signal, each firing exactly its own signal and scoring exactly its weight; a test that fails when a signal is added or removed without its case; a check that evidence carrying none of the signals fires nothing and scores 0; and a check that an absent field is not a false one (`rdap.found` and `tls.verified` absent fire nothing).
- The point is the class that produced the regression above: a signal nobody can reach is a claim the table makes and the tool never honours. Broken deliberately and seen to fail: adding a signal with no case fails 2 checks, and widening `domain_age_90d` to fire at 400 days fails the exact-signal case.

**A signal that my own change had quietly killed**
- f0d32b2 renamed the recorded DNS status from `RCODE3` to `NXDOMAIN`, and the scorer's dead-domain signal matched `RCODE*` only. So `dns_nxdomain` stopped firing on every new run while still firing on every case file captured before the rename: the same evidence, two answers, depending on when the file was written. I introduced it one landing ago and found it by reading the scorer, which is the piece this lane had audited least.
- Both scorers now accept both spellings, in `score.js` and `ioctrace/score.py`, and the comment says why the old one stays: a saved file has to replay to the verdict it was scored with. `SERVFAIL` fires neither - it is a failed source now, not a dead name.
- The test that would have caught it at the time is the one that is now there: `test_the_collector_and_the_scorer_agree_end_to_end` runs the collector on a real NXDOMAIN response and scores the evidence it produced, so a rename on either side of that boundary fails the suite. Restoring the `RCODE`-only predicate fails it and `test_nxdomain_fires`.
- Parity between the two scorers is unchanged: `node bench/parity.js` scores 193 of 193 committed bundles identically.

**A resolver failure is not a name with no records, and a page is decoded as it says**
- DNS over HTTPS: SERVFAIL and REFUSED carry no Answer list. Read as one, they said the name has no records, and `dns.addresses: []` was recorded - a negative answer nobody gave. Status 0 and 3 (NOERROR, NXDOMAIN) are still answers; anything else is a failed source naming the status, and the negative-answer field is only written when a query actually answered. The PTR path had the same shape and is fixed the same way.
- Response bodies are decoded with the charset the response declares, not always UTF-8. A page served as ISO-8859-1 read as UTF-8 turned every accented character into a replacement, so a recorded title was not the title the page shows. Undecodable characters are counted, and the page collector records `web.body_charset` and `web.body_undecodable` when either applies.
- Eight cases added to `tests/test_source_shapes.py` (four DNS, four decoding). Each guard was removed deliberately and the suite failed: the DNS status check fails 2, the "only from a query that answered" condition fails 1, the declared charset fails 1, the undecodable count fails 1, and dropping the charset field from the page fails 1.

**A 200 with the wrong shape is a failed source, not an empty answer**
- Four collectors trusted a JSON body they did not write, and each read a wrong shape as "this source had nothing to say", which is a claim and a wrong one:
  - Cert Spotter: a body that is not a list was counted with `len()` (an error object has two keys) and then walked as rows, so the count was a lie and the collector raised;
  - RDAP: a 200 carrying an `errorCode` was read as "the domain exists", with no handle, events or nameservers - a registered-looking answer built on a refusal. A 404 errorCode is now a real not-found with the code recorded, and any other code is a failed source naming it;
  - ipwho.is: a 200 with none of country, city, connection or type added no field and failed nothing;
  - Team Cymru over DoH: SERVFAIL and REFUSED carry no Answer list, and read as an empty list they say the address has no ASN. Status 0 and 3 are still answers; anything else is a failure naming the status.
- Ten cases in `tests/test_source_shapes.py`, a positive one per source so the guard cannot refuse a real body. Each guard was removed deliberately and the suite failed: Cert Spotter's removal crashes the collector on an error object, RDAP's fails 2, ipwho.is's fails 1, Team Cymru's fails 1.

**The worktree guard does not go red on a Windows checkout, and it reads the blob**
- `scripts/stamp_assets.py` (and so `check_asset_versions.py`, which delegates to it) normalises line endings before hashing an asset, so a `core.autocrlf=true` checkout does not make every page look stale. The cost is stated in the function's docstring: a change to line endings alone does not change the token.
- The worktree guard now compares the blob's *content*, not only its id. A blob that itself holds CRLF has a CRLF id, so an id comparison calls every such file a difference for ever - and this repository has one: `bench/results/rows.csv` is committed with CRLF. Only a file whose normalised hash misses the id costs a blob read, so the common case stays at about 0.2 s.
- Proved in the order that matters, because the risk is swapping a guard for a no-op: a clean tree passes; a file rewritten with CRLF only passes (the stated cost); a file with one character changed, the same length, with its mtime restored and git calling it clean, fails by name; restoring it passes again. Breaking the blob read - trusting the id again - fails the CRLF case in the guard's own temporary repository and on `bench/results/rows.csv` in this one.
- A note from trying to reproduce the original lie: restoring a file's mtime does not fool git here, because it also reads ctime and the nanosecond field. The "git calls it clean" state had to be made explicit with `assume-unchanged`, which is the same shape the stale stat cache produced.

**The worktree guard does not go red on a Windows checkout**
- `tests/test_worktree.py` now normalises line endings on both sides before comparing a file with its committed blob. A Windows checkout with `core.autocrlf=true` writes CRLF into a file whose blob holds LF, and git is right to call that clean; the byte comparison called it an edit, which would have turned the Windows CI jobs red for nothing.
- The cost is stated in the test's docstring rather than hidden: a change to line endings alone is not caught by this guard; a change to content is.
- Re-proved after the change, in both directions: a README with CRLF endings that git calls clean now passes, and a README with a real uncommitted edit that git also calls clean still fails, naming the file.
- The common case costs nothing: a file whose normalised bytes hash to the committed blob is accepted without reading the blob, so the check runs in about 0.2 s instead of 6 s.

**A blocklist that is not a list is refused, not answered from**
- Every `listed` field is a claim about a whole downloaded list, and "not listed" is only true if the list was read. A blocklist URL answering HTTP 200 with an HTML block page, a captcha wall or a "this feed has moved" notice parses to zero entries, and the tool then reported every indicator as absent - a clean-looking answer built on nothing.
- The body is now refused as a failed source, with the reason, when it looks like HTML in its first 2,048 characters or parses to zero entries. The refusal happens before the body is written to the cache, because a cached body is reused for six hours, and a body already cached that cannot be a list is refetched rather than trusted.
- Bound 31 in `BOUNDS.md`. Five cases in `tests/test_blocklists.py`; broken deliberately and seen to fail: a body check that always passes fails 4 of them, and caching before the check fails the one that requires a refused body to leave nothing behind.
- A lesson that cost time here and is the same shape as the git stat cache: Python's own `__pycache__` masked a restored source file, so a test run read stale bytecode and reported a failure that was not in the code. Clear `__pycache__` (or run with `PYTHONDONTWRITEBYTECODE=1`) before believing a Python test result taken right after an edit.

**A file git calls clean whose content is not the commit**
- `tests/test_worktree.py` hashes every tracked file on disk and compares it with the blob HEAD holds, and fails on any file that is both reported clean and different from its committed content. It does not trust `git status`: the failure mode it is built for is a stale stat cache answering "unmodified" from the index, so `git add -A` never hashes the file and an edit is never committed. A file with real uncommitted work is expected and skipped.
- Proven against that exact shape: with the file marked `--assume-unchanged` and edited, git reported it clean and the test failed naming it; restored, it passes.
- `scripts/check_commit_identity.py` no longer fails in a fresh clone. It checked the identity the next commit would use on every run, which is right for a working checkout and wrong for a clone with nothing staged and no local identity - every clone and CI checkout was red for a risk that does not exist there. It now checks that identity when something is staged or when the checkout carries a local identity of its own, which is the state the sandbox reset left behind and the one the guard exists for.

**A saved case file that will not parse now says why**
- Both replay paths read bytes and decode by the file's own byte-order mark, so a case or batch file saved as UTF-16 (PowerShell's default for `Out-File` and `>`) replays instead of failing.
- When a file is not JSON the message carries a diagnosis beside the parser's own words: an empty file is called empty, a file that ends without a closing brace or bracket is named as possibly cut short, NUL characters are named as a UTF-16 file saved without a byte-order mark, and undecodable characters are counted.
- A file handed to the wrong replay is named as such: a case file given to the batch replay says it replays in the single-indicator replay, and the reverse.
- Tested in `tests/extract_test.js` (plain JSON, UTF-16 with a mark, empty, truncated, BOM-less UTF-16, non-JSON). Broken deliberately and seen to fail: parsing as UTF-8 regardless of the mark fails 3 checks, dropping the truncation note fails 1, dropping the NUL note fails 1.

**A file that is not UTF-8, and a link that was cut, stop looking empty**
- A dropped or chosen file is now read as bytes and decoded by its own byte-order mark: UTF-8, UTF-16LE and UTF-16BE each read as what they are. Before this the page used a UTF-8 read for everything, so a UTF-16 export - which is what Windows PowerShell writes for `Out-File` and `>` - arrived as NULs and replacement characters, the extractor found nothing, and the page said "no indicator found" about a file full of indicators.
- What cannot be decoded is counted and named: the encoding used, the number of characters that could not be decoded, and, for a file with NUL characters and no byte-order mark, the guess that it is UTF-16 saved without one, with the instruction to save it as UTF-8.
- A permalink that cannot be read is named instead of silently producing an empty box: a fragment that is not a list says the address bar carries something else, and a cut link says it cannot be read, that a long link is often cut when shared, and to paste the list instead. Both used to look identical to a page opened with no link at all.
- Tested in `tests/extract_test.js` (UTF-8 with and without a BOM, UTF-16 both ways finding the same three indicators, undecodable bytes counted, NULs counted, and the four permalink cases). Each was broken deliberately and seen to fail: ignoring the byte-order mark fails 3 checks, and making a broken fragment silent again fails 2.

**A list you asked the page to keep is a list it keeps, and says so**
- The batch box remembers nothing by default. Tick **Remember this list on this device** and the list's text is kept in this browser's own storage (localStorage) on this device, so a reload does not lose it; it is never sent anywhere. Unticking the box or pressing Clear deletes it, and the privacy page says the same thing in the same words.
- Every outcome is named instead of implied: stored, with the character count and the time; restored, with the same two figures; refused, with the reason and both numbers; deleted. A browser that blocks storage, or refuses a write, is reported as refusing rather than passed off as saved, and an entry from another version of the page is deleted rather than guessed at.
- The list is capped at 100,000 characters and over the cap it is refused, not truncated: a stored copy quietly shorter than the list it claims to be is the silent loss this tool exists to avoid. Bound 30 in `BOUNDS.md`.
- What is remembered is the text that was analysed, not the box, because the box shows the first 20 KB of a large file. A file big enough to pass the cap is therefore refused with both numbers rather than stored as its visible head.
- 48 tests, including the JS cases in `tests/remember_test.js` and a cross-file check that the cap in the page, the cap in the code and the privacy page agree. Each of those checks was broken deliberately and seen to fail: widening the code cap, restoring the "stores nothing" claim, removing the control, removing the delete call, and truncating instead of refusing.

**What the page can and cannot do about redirects**
- The page's collectors go through `fetch()`, and a browser follows redirects itself without exposing the hops to the page, so the command line's policy cannot be applied there. What the page does do now: `credentials: "omit"` and `referrerPolicy: "no-referrer"` on every request, so a hop can never carry a cookie, an auth header or a referrer to wherever it lands, and the final URL is kept as each field's source so a redirect is still visible in the evidence. Stated on the page, in the limits section, rather than left for a reader to assume the CLI's guarantee covers the page.
- Verified in a browser after the change: example.com still returns 28 fields (ipwho.is answered 429, recorded as a source error as designed). A text check keeps the two options in the one call (`tests/test_redirect_policy.py`, 44 tests).

**A hostile indicator does not choose where the tool fetches**
- `webtls` fetches `https://{indicator host}/`, and the indicator is hostile by definition. urllib followed redirects with nothing of ours in the way, so a page there could answer 302 to a plain-HTTP address on the analyst's own machine - no certificate needed - and the tool would read up to 200 KB of it and write its status, some headers and its title into a case file the analyst shares. A decision about the original host is not a decision about the final one.
- Every request is now http(s) only, to a public address, checked on the address the name actually resolves to: a public name pointing at `127.0.0.1`, at `169.254.169.254` or at any private, loopback, link-local or carrier-grade-NAT range is refused before a socket is opened. The TLS collector applies the same check, since it connects to the same hostile name.
- A redirect may not leave the origin (host **and** port) the request was made about. `rdap.org` is the one caller allowed to leave, because forwarding a query to the registry that answers for the name is its entire job; the blocklist URLs are ours and hard-coded, so they may follow a hop too, and the hop lands in the cache metadata.
- Every hop that is followed is recorded as its own field: on a live run `rdap.redirect_chain` reads `https://rdap.org/domain/example.com -> https://rdap.verisign.com/com/... (302)`. A chain that revisits a URL is refused as a loop and named, where before it was recorded as a plain "302" with no word about the hops.
- A refusal is a source error carrying its reason and the chain, never an empty answer.
- `web.auth_challenge` now carries `WWW-Authenticate`. A 401 with a challenge is a real signal about a host - there is a login there - and it was being read and thrown away.
- 12 new tests (`tests/test_redirect_policy.py`, 43 in total): loopback, localhost, the metadata address, a non-http scheme, an off-origin hop refused, a same-origin hop followed and recorded, a caller that asks to leave and gets the chain, a loop refused as a loop, an error response keeping its status and challenge, and the TLS collector refusing a name that resolves to loopback.

## 1.1.6 - 2026-12-27

**The CSV export no longer hands a spreadsheet a formula**
- A cell that begins with `=`, `+`, `-`, `@`, a tab or a carriage return is a formula to Excel, Sheets and LibreOffice, and the export wrote those through untouched - a security tool handing over the payload in a nicer wrapper.
- Where it was actually reachable: not the paste path. The extractor cannot emit such an indicator, because no kind it produces can begin with those characters (measured: five formula-shaped tokens in an input produce no indicators and are counted as set aside). The reachable path was **replaying a batch file that came from somewhere else** and then exporting it, and any column added later. The fix covers all of them.
- Such a cell is now written with a leading quote, the standard neutralisation, and nothing else about the value changes. Tested with all six leading characters: the exported field starts with `'` and the rest is byte-identical to what was pasted, including a value that also holds a comma and a quote.
- It says so where the reader meets it: the status line reports how many rows were changed when the file is downloaded, and the export's last column (`neutralised`) marks each row that carries one, so a value that differs by a character from the pasted one is explained in the file itself. The JSON download keeps the value exactly as it came in, and the batch object is never edited - asserted in the test.
- The CSV builder moved from `app.js` into `batch.js` so it can be tested in node: `tests/csv_test.js` runs in the suite through `tests/test_csv.py` (30 tests).

**The checks are now tested against broken input**
- `scripts/check_generators_fail.py` breaks one number in each generated artefact - `FACTS.md`, the README measured section, `BOUNDS.md`, the README test count, the README source counts, the asset hashes in `console.html`, the figures in `index.html` - runs the owning check, and requires a non-zero exit. The file is restored byte-for-byte and the restoration is verified. It also runs each check on the pristine artefact first, so a check that was already failing cannot "reject" the broken copy for the wrong reason. Result: **7 of 7 checked**.
- It found a real hole on the first run: `scripts/check_page.py` asked whether a figure appeared *somewhere* on the page. The page shows "50 of 50" in four places; changing one of them to "51 of 50" left the other three correct and the check passed. It now enumerates every occurrence of every bench denominator and requires each to equal the bench's numerator, and it also checks the figures the page quotes from the older committed run (`summary-2026-12-24.json`), which no guard covered.
- The same sweep over every check that greps for a literal: `check_source_count.py` now compares all four copies of the collector and source counts instead of looking for one expected string, and `check_test_count.py` compares every "N tests" in the README instead of only the sentence it owns (`--write` now rewrites its own sentence and reports any other copy rather than editing a sentence it does not own).
- `check_all.py` grew a guard floor: it finds guards by glob, so a deleted or renamed guard would simply stop running while the summary still said every guard passed. A run now fails when fewer guards are enumerated than the floor, and the summary prints both numbers on one line: `all guards pass (13 guards enumerated, floor 13)`. The floor was first written as 14 - the test-suite line miscounted as a guard - and corrected to 13 within minutes of the first run whose exit code was actually read. No guard was lost.
- `check_commit_identity.py` now also checks the identity the *next* commit would use, on every run. A clean history does not mean a clean clone: a sibling repo's sandbox came back on 2026-12-28 with `user.name` set to an agent identity, and seven commits were recorded as that agent before anyone looked. Here, every commit in the history is his as author and committer, and so is the next one.

**A guard that reads the site, not just the disk**
- Every other guard here reads the repository, which proves the repository is consistent with itself and says nothing about what Pages is serving. `scripts/check_live.py` asks GitHub which commit Pages last deployed and, only when that is this checkout, fetches nine files and compares them byte for byte with the committed ones.
- Behind the deploy, or no network, prints `unverified: ...` and passes: being behind is normal for a minute after a push, and a guard that fails for it teaches people to ignore it. A commit that matches while the bytes differ fails and names the files and both hashes.
- Proven in all four states: against the live site (`the served site is the committed site: 9 files identical, deploy 4b17e98`); against a local copy with one hand-edited file (`console.html served c59bb981, committed 47c58d98`, exit 1); with a pretend older deploy (`unverified: GitHub Pages last deployed 0000000 ... this checkout is 4b17e98`, exit 0); and with nothing listening (`unverified: could not fetch ... Connection refused`, exit 0). The guard floor is now 14.

**Replay names the rows it cannot recompute**
- A row that said it was scored but carried no evidence was counted in the replay denominator and named in neither count: the page said "1 of 2 scored rows recomputed" and gave no way to find the other one. `BATCH.replayRows` now gives it a replay object marked missing with the reason, and the note names it: "no-evidence-zz9q.example (the file says it was scored but carries no evidence, so nothing was compared; the verdict shown is the one the file stored)".
- The same crafted file found three crashes behind that gap, each fixed: the totals pass read `verdict.basis.fields` on a row that had no basis; the table render read the same field; and opening the worst row rendered an evidence object that was not there. Each now either recomputes from the evidence that is present or says the file carries none, and the worst-row picker prefers a row it can actually show.
- `tests/replay_rows_test.js` covers an identical row, a tampered one, one with no evidence, one with an incomplete stored verdict and one with neither evidence nor basis (31 tests). Proven in a browser with a crafted batch file: "replay: 1 of 3 scored row(s) recomputed ...; 2 did not, and are named below", both named with their reason.

## 1.1.5 - 2026-12-27

**Every bound in the tool now has to say when it is hit**
- `BOUNDS.md` lists every limit in the page and the command line: **28 bounds, 21 named when hit, 3 display only, 4 that cut nothing**. Each entry says the value, where it lives, and what the reader sees when it is reached.
- The list is data (`bounds.json`) rendered into the page by `scripts/render_bounds.py`, and `scripts/check_bounds.py` scans the source for bound-shaped constructs - a slice, a limit, a max, a timeout, a budget constant - and fails when one has no entry. Proven by adding an unrecorded bound: `1 bound(s) in the code are not in bounds.json: app.js:67 var UNWRITTEN_LIMIT = 500`, exit 1.
- The sweep found and fixed four bounds that were quiet:
  - a blocklist body cut at its 32 MB byte bound was parsed as if complete, so every entry past the cut would be reported as not listed - a false clean. A truncated body is now refused and recorded as a failed source.
  - a collector that raised outside its own error handling died in its thread with only a traceback on stderr; it is now recorded as a source error naming the exception.
  - an error message was cut at 300 characters with nothing to say it had been cut; it now carries `... [cut from N characters]`.
  - a host's own page was read to 200,000 bytes and a missing tech or title was indistinguishable from one that was not there; a cut page now records `web.body_truncated`, and a title over 200 characters is cut with an ellipsis.
- The 2 MB file bound, asked about directly: a cut never lands inside a token - it falls on a line break, or the last space, and a file with neither is not read at all and says why. Measured on a 3,000,000-character file with no whitespace: "No indicator found in oneline.log. This file has no line break or space in its first 1.9 MB, so no indicator was taken from it whole: half a token would be a wrong answer." A 2.4 MB log now also says what to do about it: "Split the file and load the parts, or paste the part you need: one file reads at most 1.9 MB."
- `tests/test_bounds.py` covers the four quiet bounds (29 tests).

## 1.1.4 - 2026-12-27

**A file is read to the end, or the page says where it stopped**
- The console cut every uploaded file to 20,000 characters before the extractor saw it, and said nothing about it. A 305 KB proxy log was read as its first 20 KB. Measured on a generated log whose only indicator sat at character 311,859: the old path found **0 indicators** and its first 20 KB held 192 of the file's 200 mailboxes; the file as a whole holds 1 indicator and 200 mailboxes.
- Now the whole file goes to the extractor, bounded at 2,000,000 characters and cut on a line boundary, and the box under the button shows the first 20 KB as a display only. When the bound is reached the note names it with numbers: a 2.4 MB file reports "the page read the first 1.9 MB (up to line 33333) and did not read the rest". The line-scan bound is named too ("more than 20000 lines").
- Same log, same browser, after the fix: **1 indicator found** (`after-cut-zz5q.example`, at character 311,859) and **200 email addresses** counted.

**Indicators a real log writes, which used to vanish**
- `dst=host.example:8080` - how a proxy or firewall log writes a destination - failed every branch of the extractor and disappeared without a word, while `1.10.16.1:443` was already handled. The port now comes off the name the same way, and the host is queried.
- A token the tool will not query is counted instead of dropped: the note reads "Set aside and not queried: 200 email addresses (mailboxes are not enriched by this tool), 19,004 other tokens". A file of only mailboxes used to report "No indicator found"; it now says how many mailboxes it read and why they were left alone. Internationalised domain names are counted separately for the same reason.
- `app.js` wrote `tool.version` 1.1.1 into every saved case while this file was at 1.1.3; it now says 1.1.4.
- Wording: "1 source request failed or were throttled" is singular now.

## 1.1.3 - 2026-12-27

**The replay claim became a control**
- A downloaded batch can be handed back to the page: "Replay a saved batch" recomputes every scored row from the evidence inside the file, says how many rows came back identical, and names any that did not. The replay path calls no collector, reads no clock and touches no network.
- Proven with the network cut: a three-indicator batch replayed in a browser where every host but `127.0.0.1` was unresolvable - 2 of 2 scored rows identical, the evidence table rendered from the file with its original fetch time, nothing fetched.
- `bench/replay_batch.js` replays a committed batch (`cases/batch-example.json`) without a browser, and `tests/test_batch_replay.py` runs it in the suite (24 tests). A tampered copy fails by name: stored 99/low, recomputed 10/low.
- Stated limit, on the page and in the README: replay shows the verdict follows from the evidence in the file; it does not show the file came from a real fetch, because a consistently edited file would replay identically. Closing that needs a seal over the evidence, which this tool does not have.

## 1.1.2 - 2026-12-27

**A permalink, and what it tells you about itself**
- "Copy a permalink" puts the pasted list in the URL fragment, so a colleague opening the link finds the same input in the box and can press Analyse list themselves. It is the input that travels, never a result.
- The page says, next to the button, that a permalink carries the list itself, that the fragment is never sent to a server, that this page loads nothing from a third party before the button is pressed, and that anyone sent the link can read the list and it will sit in chat history, browser history and the clipboard.
- A link fills the box and says how many lines it loaded; it does not run on its own, because running queries third-party sources and that is the visitor's choice.
- Round-tripped through a real browser: ASCII, newlines and non-Latin text come back identical; the harness page that proved it was deleted after the run.

**Copying a row**
- A button on each scored row copies one ticket line - indicator, kind, score, band, the signals that fired, fields with provenance, failed source requests and the collection time. A skipped or unattempted row copies its reason instead of a score. The clipboard call falls back to a selection copy after 700 ms rather than leaving the button silent.

## 1.1.1 - 2026-12-27

**Every asset URL carries its file's hash**
- GitHub Pages serves these files with `cache-control: max-age=600` and no purge, so a page asking for `extract.js` could run whatever copy the browser kept for up to ten minutes after a deploy. On this day that produced a wrong answer: the live console ran the pre-fix extractor and reported two indicators for a paste that had three in it, while the site was already serving the fix.
- `scripts/stamp_assets.py` writes each local script, stylesheet and framed page's own SHA-256 (first eight hex characters) into the URL that `console.html`, `index.html` and the two `tests/browser/` harness pages ask for. Nothing is hand-kept; the pass repeats until stable, because `console.html`'s hash feeds the iframe URL in `index.html`.
- `scripts/check_asset_versions.py` recomputes every hash on each `check_all.py` run and fails when a page still names an older one.
- Verified in a browser with a warm cache and Pages' own headers: after the file changed, the old URL made no request and served the old code; the hashed URL fetched and ran the new code.
- Still true, and stated rather than hidden: an HTML entry point is itself cached for up to ten minutes, so a returning browser can hold one whole previous page. It now references content-addressed assets, so the worst case is an old page, never a new page running old code.

**An old page with a new script**
- The hash in the URL stops a new page running an old script. It cannot stop the reverse: a returning reader holding yesterday's markup and today's script. Every control in `app.js` is now bound through a lookup that gives up when the element is absent, so one missing button cannot take the other eleven listeners with it, and when the markup it expects is missing the page says it is an older cached copy and offers a reload that bypasses the cache.
- Tested against the previous `console.html` and the previous `index.html` with the current scripts: zero console errors on both, the notice shown on the old console, and the Enrich button on that old page still ran a real collection ("querying Google Public DNS..."). The iframe needs no separate guard: its URL carries `console.html`'s hash, so the frame is always one consistent generation.

**Files bigger than one press**
- A file with more than ten indicators is read in presses of ten. "Query the next 10" continues where the last press stopped, the table accumulates, and the summary is recomputed over everything read so far. Skipped entries are reported once, on the first press, rather than repeated on every page.

**Measured**
- Ten indicators through the page on 2026-12-27: 18.4 s, 152 fields all with provenance, 25 source answers, 9 queried, 1 skipped as private, 11 source requests refused or throttled and named per row. Captured in `bench/results/batch-web-2026-12-27.json` from `tests/browser/batch.html`; a browser run against live sources, so CI does not regenerate it.

## 1.1.0 - 2026-12-27

**The page takes a file**
- A visitor can drop or choose a log excerpt, a CSV export, a ticket or any text file, or paste a list, and the page extracts every IP address, domain, `http(s)` URL and 32/40/64-character hash in it.
- Defanged indicators (`example[.]com`, `hxxp://host`) are refanged before classification; file names, version strings, MAC addresses and timestamps are rejected rather than looked up.
- Private, loopback, link-local, multicast and CIDR entries are listed with the reason they were not queried instead of being dropped, and each row names the line in the visitor's file it came from.
- The run queries at most ten indicators per press, sequentially, and reports how many more the input contained. The batch result downloads as JSON with every evidence bundle in it.

**Tests**
- The extractor's cases run under `unittest` through `tests/test_extract.py` (23 tests now). `tests/browser/batch.html` drives the page's own modules in a real browser for an end-to-end check.

## 1.0.0 - 2026-12-24

First release.

**Evidence model**
- Every field carries a source name, the exact URL fetched and a UTC fetch timestamp. The model refuses to create a field without them, so an unattributed value has no representation.
- Time-dependent facts (domain age, certificates issued in the last 30 days) are computed by the collector and stored as fields, which is what keeps replay honest.

**Collectors (twelve, none keyed)**
- DNS over HTTPS (Google Public DNS), RDAP via rdap.org, Team Cymru ASN and prefix, ipwho.is geolocation, Cert Spotter certificate transparency, direct TLS handshake, direct HTTP response, and the Spamhaus DROP, OpenPhish, Phishing Army, Tor exit and Feodo Tracker lists.
- Each collector runs in its own buffer under a hard deadline. An overrun is discarded rather than scored, and the timeout is written as a sourced field.

**Verdict**
- Thirteen weighted signals across five bands. The score is a pure function of the evidence, so the same case file always produces the same verdict.
- `--replay` recomputes a saved case offline and exits non-zero if the stored verdict no longer follows from the stored fields.

**Interfaces**
- `ioctrace <indicator>` with `--json`, `--save`, `--md`, `--replay`, `--no-lists`, `--refresh-lists`, `--timeout`.
- A static web page that runs the same collectors and scorer in the browser and labels its own run partial, because a browser cannot read the blocklists or cross-origin TLS and HTTP headers.

**Measured on 2026-12-24** (method and sample in `bench/results/summary.json`, regenerated into the README and FACTS.md):
- provenance 1,490 of 1,490 fields; replay 75 of 75 cases identical; 50 of 50 listed indicators flagged; 0 of 25 popular domains flagged; median 0.93s, p95 9.06s.
- Windows, macOS, Linux and a Termux userland in CI, each running the tests, a live enrich, a replay and the installed console script. The Termux job installs Python with `pkg` in the official Termux container.
