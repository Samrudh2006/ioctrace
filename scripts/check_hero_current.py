#!/usr/bin/env python3
"""Fail when the console pictures are older than the layout they show.

The landing page's hero shows two pictures of the console's verdict card, and a picture is a claim
about what the page looks like. On 30 Dec the picture at 390 was found to show the signals card's
paragraph drawn over itself - a fault the live console no longer had, because the layout work of
1.1.181 to 1.1.184 fixed it and the picture, captured at 1.1.179, kept showing it. Nothing in the
repository compared the two, so the page's largest image contradicted the page.

This guard makes that comparison. The pictures must be at least as new as the layout they show:

* `style.css` and `console.html` decide how the verdict card is painted, so the commit that last
  changed either of them must be an ancestor of the commit that last changed the pictures;
* a layout file that differs from HEAD counts as newer than every commit, because the tree no
  longer holds the layout the picture was taken from.

It cannot decide - and says so, non-zero - when git cannot answer, when a picture is missing, or
when either path has no history at all.

    python3 scripts/check_hero_current.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# What decides how the verdict card is painted, and the pictures that claim to show it.
def layout_files(page_path: str | None = None) -> list:
    """The console page and every local stylesheet it loads, read from the page.

    The list used to be typed - style.css and console.html - so a second stylesheet would have
    altered the card without this guard watching it, and the pictures could go stale silently. The
    page is the source of truth for what it loads, the same derivation stamp_build.py uses for the
    files a build record hashes.
    """
    with open(page_path or os.path.join(ROOT, "console.html"), encoding="utf-8") as fh:
        page = fh.read()
    found = set()
    for href in re.findall(r'<link[^>]+href="([^"]+)"', page):
        clean = href.split("?")[0].split("#")[0].lstrip("./")
        if clean.endswith(".css") and not clean.startswith(("http://", "https://", "//")):
            found.add(clean)
    return sorted(found | {"console.html"})


LAYOUT = layout_files()
# A record that a layout change was looked at and does not alter the verdict card. It has to name the
# commit it was made against, so it goes stale exactly the way every other recorded number here does:
# the next layout change makes it name the wrong commit and the guard asks again.
RECORD = os.path.join("docs", "img", "hero-currency.json")
# A release rewrites console.html's asset references and both pages' build meta, and those lines say
# nothing about how the verdict card is painted. Counting them would demand a re-capture on every
# version bump, which is the fastest way to make a tripwire that people satisfy without looking.
# `ioctrace-commit` is the commit half of the same stamp 1.1.322 added: a meta tag in <head> that
# names the commit the build was made from. It says nothing about how the card is painted, exactly like
# the build tag beside it - and leaving it out made this tripwire fire on the release that added it,
# which is the fault this list already records once (30 December, a record one release old).
STAMP_LINE = re.compile(r"\?v=[0-9a-f]{8,}|ioctrace-build|ioctrace-commit|var VERSION = \"[\d.]+\"|"
                        r'"version": "[\d.]+"|stamp_assets|stamp_build')
PICTURES = ["docs/img/console-verdict-8.8.8.8.png", "docs/img/console-verdict-8.8.8.8-390.png"]


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)


def last_commit(paths: list, meaningful: bool = True) -> str:
    """The newest commit that changed one of these files, in the sense the caller asks about.

    For the layout that means a commit whose diff holds a line that could alter the card - the
    single definition of "could alter the card" that meaningful_changes() also uses. For the
    pictures it means any commit at all: a PNG's diff is the word "Binary", which is not a line
    the rule can read, and a picture's age is the commit that last wrote it.

    `git log -1 -- <paths>` counts every commit that touches a layout file, and a release stamps
    its version into console.html and its asset hashes into both - so a recorded no-change went
    stale on the very next release and the guard contradicted itself: it ignores stamp lines when
    it decides whether a change could alter the card, and counted them when it decided which commit
    the pictures are older than. Found on 30 December, when 1.1.208 failed generator case 44 for a
    record that was one release old.
    """
    listed = git("log", "--format=%H", "--", *paths)
    if listed.returncode != 0:
        return ""
    for commit in listed.stdout.split():
        if not meaningful:
            return commit
        shown = git("show", "--format=", "--unified=0", commit, "--", *paths)
        if shown.returncode != 0:
            continue
        for line in shown.stdout.splitlines():
            if line.startswith(("+++", "---")) or not line[:1] in "+-":
                continue
            if STAMP_LINE.search(line):
                continue
            return commit
    return ""


def dirty(paths: list) -> list:
    result = git("status", "--porcelain", "--", *paths)
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def meaningful_changes(base: str) -> list:
    """The changed lines between base and the tree that could alter how the card is painted."""
    result = git("diff", base, "--", *LAYOUT)
    if result.returncode != 0:
        return []
    lines = []
    for line in result.stdout.splitlines():
        if line.startswith(("+++", "---")) or not line[:1] in "+-":
            continue
        if STAMP_LINE.search(line):
            continue
        lines.append(line)
    return lines


def recorded() -> tuple:
    """The commit a deliberate no-change was recorded against, and the note that says why."""
    try:
        with open(os.path.join(ROOT, RECORD), encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        return ("", "")
    confirmed = payload.get("confirmed") or {}
    return (str(confirmed.get("layout_commit") or ""), str(confirmed.get("note") or ""))


def main() -> int:
    problems = []
    for path in LAYOUT + PICTURES:
        if not os.path.exists(os.path.join(ROOT, path)):
            problems.append("%s is not on disk, so there is nothing to compare" % path)
    if problems:
        for problem in problems:
            print("HERO CURRENT: %s" % problem, file=sys.stderr)
        return 2
    if git("rev-parse", "--git-dir").returncode != 0:
        print("HERO CURRENT: cannot decide - this is not a git checkout, so the picture's age "
              "against the layout's age is unknown", file=sys.stderr)
        return 3
    layout_commit = last_commit(LAYOUT)
    picture_commit = last_commit(PICTURES, meaningful=False)
    if not layout_commit or not picture_commit:
        print("HERO CURRENT: cannot decide - %s has no commit history, so the comparison would be "
              "between nothing and nothing" % ("the layout" if not layout_commit else "a picture"),
              file=sys.stderr)
        return 3
    confirmed_against, note = recorded()
    changed_lines = meaningful_changes(picture_commit)
    if changed_lines:
        if confirmed_against == layout_commit and len(note.strip()) >= 20:
            pass  # looked at, and the note says why the card is unchanged; the record names this commit
        elif confirmed_against:
            problems.append("the pictures are older than the last change to %s (%s), and %s records a "
                            "deliberate no-change against %s instead - re-capture the pictures, or "
                            "record the no-change against %s with a note saying why the card is "
                            "unchanged" % (" or ".join(LAYOUT), layout_commit[:7], RECORD,
                                           confirmed_against[:7] or "nothing", layout_commit[:7]))
        else:
            problems.append("the layout changed in %d line(s) since the pictures were committed (%s), "
                            "the last of them at %s - re-capture the pictures, or record a deliberate "
                            "no-change in %s against %s with a note saying why the card is unchanged"
                            % (len(changed_lines), picture_commit[:7], layout_commit[:7], RECORD,
                               layout_commit[:7]))
    uncommitted = [line for line in meaningful_changes("HEAD")]
    if uncommitted:
        problems.append("%s differ%s from HEAD in %d line(s) that could change the card, so the "
                        "pictures were taken from a layout this tree no longer holds - re-capture "
                        "them after the change settles"
                        % (" or ".join(LAYOUT), "s" if len(dirty(LAYOUT)) == 1 else "",
                           len(uncommitted)))
    if problems:
        for problem in problems[:6]:
            print("HERO CURRENT: %s" % problem, file=sys.stderr)
        print("hero current: %d problem(s) across %d layout file(s) and %d picture(s)"
              % (len(problems), len(LAYOUT), len(PICTURES)), file=sys.stderr)
        return 1
    print("hero current: %d layout file(s) and %d picture(s) - since the pictures were committed at %s, "
          "the layout has not changed in a line that could alter the card, and no layout file differs "
          "from HEAD%s"
          % (len(LAYOUT), len(PICTURES), picture_commit[:7],
             " (a deliberate no-change is recorded against %s)" % layout_commit[:7]
             if confirmed_against == layout_commit else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
