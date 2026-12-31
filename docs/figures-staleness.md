# A figure whose line changed and whose value did not: the proposal

`results/figures.json` publishes 29 numbers, each derived from a file that owns it, under a stamp that
is the capture's own time. The question this note answers is the narrow one: **when a commit changes the
line a figure is computed from, and the published value does not move, is that a stale figure or a
correct one?** Nothing in the tree answers it today, and the two obvious rules both fail.

## What is already covered, and why it is stronger than a timestamp

`render_figures --check` recomputes all 29 figures from their owning files and fails on any published
value that differs - `results/figures.json: 29 figures agree with the files that own them`. A figure
whose owner changed and whose number changed is caught there, and no comparison of timestamps can be
stronger than a recomputation.

So this is a **narrow addition, not a replacement**.

## The rule that does not work

"Fail when an owner file is newer than the stamp" fires on every commit that touches bench code without
changing a number, which is most of them. A tripwire that fires on ordinary work is satisfied without
looking, which is the failure mode `check_hero_current`'s own comment names: "the fastest way to make a
tripwire that people satisfy without looking". It also contradicts the stamp's meaning - the stamp is the
capture's time, so a file edited today legitimately sits under a December stamp when its number did not
move.

## The rule that does

For each figure, look at the last commit that touched its owning file, and ask whether that commit's
diff touched **the line the figure is computed from**. If it did, and the published value did not move,
that is the fault.

What it must print, because a reader has to be able to check it without opening anything:

    figures stale: figures.precision is computed from bench/measure.py:118, which 3f2a91c changed
      (hunk -112,7 +112,9), and the published value did not move (0.836 both before and after)

Commit, line, hunk range, and the value on both sides. Anything less is "the owner file is newer",
which is the rule this note rejects.

## The two cases it must carry

* **True positive**: a commit changes the line the figure is computed from and leaves the value alone -
  the guard fires and names the commit, the line and both values.
* **False positive, which is the harder one**: a commit changes a comment in the owner file, or a line
  outside the computation - the guard must stay quiet. If that case cannot be made to pass, the rule is
  too wide and the line-level comparison needs narrowing again before it ships.

The false-positive case is the one that decides whether this is worth having. A rule that cannot tell a
comment from a computation is the timestamp rule wearing a line number.

## Where the line mapping comes from

The figures are built by `scripts/render_figures.py` from named keys in their owner files; the owner and
key are published in `results/figures.json` already. The missing piece is a mapping from a figure to the
line that computes it, which is not published anywhere and would have to be derived - from the owner's
own structure where it has one, and from an explicit table where it does not. That table is the cost of
this guard, and it has to be derived rather than typed, or it becomes the next thing that goes stale.

That is why this is a proposal and not a landing: the rule is clear, and the line mapping is a real piece
of work that should not be half-built.
