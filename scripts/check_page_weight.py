#!/usr/bin/env python3
"""What the landing page actually costs a visitor, and a budget it may not cross.

Every number on this page is generated from a file that owns it. The page's own weight was the one number
nobody had: the tool's latency is measured, benchmarked and published, and the page that publishes it had
never been weighed at all.

The budget covers the page's own code - the markup, its inline CSS, the scripts and stylesheets it links - and
not the pictures or the font files. Pictures are content: they are chosen, they are lazily loaded, and a
budget on them would be a budget on the artwork. The fonts are the same: `fonts/fonts.css` declares 70 faces
and a browser picks the two or three it needs, so summing them offline would measure the catalogue rather
than the download.

What the budget does cover is the part that grows a line at a time in commits about something else, and that
is what it is for: the page's markup is 87 KB today, most of it inline CSS, and nothing was watching it.

Bytes here are bytes on disk: the size of each file in the repository, which is what the deploy serves. It is
not a transfer size - GitHub Pages compresses text on the wire - so the budget is deliberately loose.

    python3 scripts/check_page_weight.py
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDGET_FILE = os.path.join(ROOT, "scripts", "page_weight.json")
PAGE = "index.html"

REF = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)


def local(path: str) -> str | None:
    """The repository path a reference names, or None when it is not a local asset."""
    if not path or path.startswith(("#", "http://", "https://", "//", "mailto:", "data:")):
        return None
    path = path.split("?")[0].split("#")[0]
    if not path or path.endswith(".html") or path.endswith(".xml") or path.endswith(".md"):
        # A link to another page is a navigation, not part of this page's weight.
        return None
    if path.startswith("./"):
        path = path[2:]
    return path


CODE = (".html", ".js", ".css", ".svg")


def weight() -> tuple:
    """(files, missing, code_bytes) for everything the landing page loads.

    Pictures are collected too, so the pass line can say what they weigh, but they are not counted
    against the budget: see the module docstring for why.
    """
    files, missing = {}, []
    with open(os.path.join(ROOT, PAGE), encoding="utf-8") as fh:
        page = fh.read()
    files[PAGE] = os.path.getsize(os.path.join(ROOT, PAGE))
    pending = [name for name in (local(ref) for ref in REF.findall(page)) if name]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        full = os.path.join(ROOT, name)
        if not os.path.exists(full):
            missing.append(name)
            continue
        files[name] = os.path.getsize(full)
        if name.endswith(".css"):
            with open(full, encoding="utf-8") as fh:
                for ref in CSS_URL.findall(fh.read()):
                    target = local(ref)
                    if not target or not target.endswith(CODE):
                        # The font files a stylesheet declares are the catalogue, not the download.
                        continue
                    pending.append(os.path.normpath(os.path.join(os.path.dirname(name), target)))
    code = sum(size for name, size in files.items() if name.endswith(CODE))
    return files, missing, code


def decide() -> int:
    with open(BUDGET_FILE, encoding="utf-8") as fh:
        budget = json.load(fh)
    limit = int(budget["budget_bytes"])
    files, missing, total = weight()
    if missing:
        for name in missing:
            print("PAGE WEIGHT: the landing page loads %s, which is not in the repository" % name,
                  file=sys.stderr)
        print("PAGE WEIGHT: %d referenced file(s) missing" % len(missing), file=sys.stderr)
        return 1
    pictures = {name: size for name, size in files.items() if not name.endswith(CODE)}
    largest = max(files.items(), key=lambda item: item[1])
    print("page weight: %.1f KB of code in %d file(s) (budget %.1f KB), plus %.1f KB of pictures in "
          "%d file(s); largest file %s at %.1f KB"
          % (total / 1024.0, len([n for n in files if n.endswith(CODE)]), limit / 1024.0,
             sum(pictures.values()) / 1024.0, len(pictures), largest[0], largest[1] / 1024.0))
    if total > limit:
        print("PAGE WEIGHT: the landing page is %.1f KB, over its %.1f KB budget by %.1f KB - either "
              "take something out or raise the budget in scripts/page_weight.json and say why in the "
              "commit" % (total / 1024.0, limit / 1024.0, (total - limit) / 1024.0), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
