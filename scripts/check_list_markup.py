#!/usr/bin/env python3
"""Every list in the shipped pages contains only list items.

Lighthouse scored the landing page 96 for accessibility on build 1.1.162 and named the cause: "Lists do not
contain only `<li>` elements and script supporting elements". The mechanisms list held a bare `<figure>` as
a direct child, put there by the page renderer, so every release carried the defect and nothing here
measured accessibility at all - the score in docs/SCORES.md said 100 and had not been re-run since the
figure was added.

This reads the served pages as text and checks the direct children of every `<ol>` and `<ul>`. It needs no
browser, so it runs everywhere the rest of the suite does.

    python3 scripts/check_list_markup.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("index.html", "console.html")

TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
        "source", "track", "wbr"}
# Inside a list, these are the only things that may sit at the top level. <script> and <template> are
# allowed by the HTML spec and by Lighthouse; nothing else is.
ALLOWED = {"li", "script", "template"}


def children(block: str) -> list:
    """The direct children of a list's inner markup, as (tag, offset) pairs."""
    depth = 0
    found = []
    for match in TAG.finditer(block):
        closing, name = match.group(1), match.group(2).lower()
        if name in VOID:
            if depth == 0:
                found.append((name, match.start()))
            continue
        if not closing:
            if depth == 0:
                found.append((name, match.start()))
            depth += 1
        else:
            depth = max(0, depth - 1)
    return found


def problems_for(text: str, page: str) -> list:
    out = []
    for match in re.finditer(r"<(ol|ul)\b[^>]*>", text):
        tag = match.group(1)
        start = match.end()
        # The matching close tag: count nesting of the same tag name.
        depth = 1
        cursor = start
        while depth and cursor < len(text):
            nxt = re.search(r"<(/?)%s\b[^>]*>" % tag, text[cursor:])
            if not nxt:
                break
            cursor += nxt.end()
            depth += -1 if nxt.group(1) else 1
        block = text[start:cursor - (len(tag) + 3) if depth == 0 else len(text)]
        bad = [(name, offset) for name, offset in children(block) if name not in ALLOWED]
        if bad:
            line = text.count("\n", 0, start) + 1
            for name, _offset in bad[:3]:
                out.append("%s line %d: a <%s> inside <%s> is a direct child of the list, and a list may "
                           "only contain <li> (Lighthouse scores this as an accessibility failure)"
                           % (page, line, name, tag))
    return out


def main() -> int:
    problems = []
    read = 0
    lists = 0
    for page in PAGES:
        path = os.path.join(ROOT, page)
        if not os.path.exists(path):
            problems.append("%s is not in the repository" % page)
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        read += 1
        lists += len(re.findall(r"<(?:ol|ul)\b", text))
        problems += problems_for(text, page)
    if not read:
        print("LISTS: no page was read, so this guard examined nothing", file=sys.stderr)
        return 1
    if lists == 0:
        print("LISTS: %d page(s) read and no list found in any of them, so this guard examined nothing"
              % read, file=sys.stderr)
        return 1
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("LISTS: %d problem(s) across %d list(s) in %d page(s)" % (len(problems), lists, read),
              file=sys.stderr)
        return 1
    print("lists: %d page(s) read, %d list(s) examined, and every direct child of every list is an <li>"
          % (read, lists))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
