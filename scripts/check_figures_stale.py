#!/usr/bin/env python3
"""A figure whose computing line changed and whose published value did not move.

`docs/figures-staleness.md` asks the narrow question: when a commit changes the line a published figure
is computed from, and the number does not move, is that a stale figure or a correct one? The timestamp
rule ("the owner is newer than the stamp") fires on every commit that touches the file, which is most of
them, and a tripwire that fires on ordinary work is satisfied without looking. This asks the line
instead, using the map `scripts/figure_lines.py` derives from each figure's own published key path.

For each figure: `git blame -L <line>,<line>` on its owner names the commit that last touched the
computing line; that commit's parent holds the value before it; the file holds the value now. If the line
moved and the value did not, that is the fault and it is named with the commit, the line, and both
values. If the value moved, the figure was re-rendered and `render_figures --check` already holds it.

    figures stale: <name> is computed from <owner>:<line>, which <sha> (<subject>) changed, and the
    published value did not move (<before> both before and after)

Exit: 0 every mapped figure agrees, 1 a figure is stale, 3 this clone cannot answer - a shallow clone
does not hold the history the blame needs, and answering anyway would be a true number about a partial
history.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import figure_lines  # noqa: E402


def git(*args: str, cwd: str = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True)


def walk(data, keys: list):
    node = data
    for part in ".".join(keys).split("."):
        if part == "":
            continue
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def blame_commit(owner: str, line: int, cwd: str = ROOT) -> str:
    """The commit that last touched this line, or "" when git cannot say."""
    out = git("blame", "-L", "%d,%d" % (line, line), "--porcelain", owner, cwd=cwd)
    if out.returncode != 0:
        return ""
    first = out.stdout.splitlines()[0] if out.stdout else ""
    return first.split()[0] if first else ""


def value_at(owner: str, keys: list, commit: str, cwd: str = ROOT):
    """(value, why) for the owner's key path at a commit. value is None with a reason when unreadable."""
    shown = git("show", "%s:%s" % (commit, owner), cwd=cwd)
    if shown.returncode != 0:
        return None, "the owner is not in %s" % commit[:7]
    try:
        return walk(json.loads(shown.stdout), keys), ""
    except (ValueError, KeyError, IndexError):
        return None, "the key path is not in the owner at %s" % commit[:7]


def keys_by_name() -> dict:
    """Each figure's key path, read from the same record the page is rendered from."""
    with open(os.path.join(ROOT, "results", "figures.json"), encoding="utf-8") as fh:
        record = json.load(fh)
    return {figure["name"]: figure.get("keys") or [] for figure in record["figures"]}


def _scalar(text: str) -> str:
    """The value a JSON line carries, without its indentation, key or trailing comma."""
    body = text.strip().rstrip(",")
    if ":" in body:
        body = body.split(":", 1)[1]
    return body.strip().strip('"')


def scalar_at(owner: str, keys: list, commit: str, cwd: str = ROOT) -> str:
    """The value's own text on the line that carries it, at a commit. "" when it cannot be read."""
    shown = git("show", "%s:%s" % (commit, owner), cwd=cwd)
    if shown.returncode != 0:
        return ""
    path = tuple(int(part) if part.isdigit() else part for part in ".".join(keys).split(".") if part)
    line = figure_lines.positions(owner, text=shown.stdout).get(path)
    if not line:
        return ""
    lines = shown.stdout.splitlines()
    return _scalar(lines[line - 1]) if 0 < line <= len(lines) else ""


def cosmetic_only(sha: str, owner: str, line: int, keys: list, cwd: str = ROOT) -> bool:
    """Did that commit change the LINE without changing the VALUE's own text on it?

    The rule this narrows: "the computing line changed and the value did not move" fires on a reformat,
    and a reformat touches every line in the file. Commit ca68786 reindented bench/results/summary.json
    from one space to two, and the first version of this guard called 25 figures stale - the false
    positive docs/figures-staleness.md says decides whether the guard is worth having. So the question is
    not whether the line's bytes changed, but whether the value's text on it did.
    """
    before = scalar_at(owner, keys, sha + "^", cwd=cwd)
    after = scalar_at(owner, keys, sha, cwd=cwd)
    return bool(before) and before == after


def check(cwd: str = ROOT, mapping=None, keys=None) -> tuple:
    """(problems, examined, skipped)."""
    if mapping is None:
        mapping = figure_lines.mapping()
    if keys is None:
        keys = keys_by_name()
    rows, _unmapped = mapping
    problems, examined, skipped = [], 0, []
    for name, owner, line, _text in rows:
        sha = blame_commit(owner, line, cwd=cwd)
        if not sha:
            skipped.append("%s: git blame could not read %s:%d" % (name, owner, line))
            continue
        parent = git("rev-parse", "%s^" % sha, cwd=cwd)
        if parent.returncode != 0:
            # The commit that created the owner file: the computing line has never changed since, so
            # there is nothing to compare and nothing is wrong. Counted as examined - "untouched" is an
            # answer, and leaving it out of the count would make the guard's own number a lie.
            examined += 1
            continue
        figure_keys = keys.get(name) or []
        if cosmetic_only(sha, owner, line, figure_keys, cwd=cwd):
            # the line's bytes moved but the value's own text did not: a reformat, not a stale figure
            examined += 1
            continue
        before, why = value_at(owner, figure_keys, sha + "^", cwd=cwd)
        if before is None:
            skipped.append("%s: %s" % (name, why))
            continue
        after, why = value_at(owner, figure_keys, "HEAD", cwd=cwd)
        if after is None:
            skipped.append("%s: %s" % (name, why))
            continue
        examined += 1
        if before == after:
            subject = git("log", "-1", "--format=%s", sha, cwd=cwd).stdout.strip()
            problems.append(
                "figures stale: %s is computed from %s:%d, which %s (%s) changed, and the published "
                "value did not move (%s both before and after)"
                % (name, owner, line, sha[:7], subject[:60], after))
    return problems, examined, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=ROOT)
    args = parser.parse_args(argv)
    shallow = git("rev-parse", "--is-shallow-repository", cwd=args.root).stdout.strip()
    if shallow == "true":
        print("figures stale: cannot decide - this is a SHALLOW clone, so the commit that last touched a "
              "computing line may be outside it and a green line would be a true number about a partial "
              "history. Run `git fetch --unshallow origin`, or read this in a complete clone.")
        return 3
    problems, examined, skipped = check(cwd=args.root)
    for problem in problems:
        print(problem)
    if problems:
        print("figures stale: %d problem(s) across %d figure(s) examined" % (len(problems), examined))
        return 1
    if examined == 0:
        print("figures stale: examined no figures at all - this is not a pass", file=sys.stderr)
        return 1
    for reason in skipped:
        print("  not examined: %s" % reason)
    print("figures stale: %d figure(s) examined, each one's computing line either untouched or its "
          "value moved with it" % examined)
    return 0


if __name__ == "__main__":
    sys.exit(main())
