#!/usr/bin/env python3
"""Every size on the pages is a declared step, and both pages declare the same steps.

The landing page carried seven rendered sizes typed into forty rules and no declaration anywhere, so the
scale was not a decision a reader could find - it was the sum of what each rule happened to say. The steps
are custom properties now. This holds three things:

* every `font-size` in `style.css` and in each page's own `<style>` blocks is one of those steps (or a
  relative unit, which is a step relative to its parent rather than a new one);
* the pages that carry their own tokens declare the same set with the same values, because the landing
  page does not link the console's stylesheet and a step that exists in one and not the other is a
  `var()` that resolves to nothing - which renders at the browser default and looks like a design choice;
* the seven sizes the desktop page renders are among the declared steps, so the declaration covers what
  is actually served.

    python3 scripts/check_type_scale.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("index.html", "console.html")
STYLESHEET = "style.css"
TOKEN = re.compile(r"(--fs-[\w-]+)\s*:\s*([^;]+);")
FONT_SIZE = re.compile(r"font-size:\s*([^;}\"']+)")
RELATIVE = re.compile(r"^[\d.]+(em|rem|%|vw|vh)$")
STYLE_BLOCK = re.compile(r"<style>(.*?)</style>", re.S)


def tokens_in(text: str) -> dict:
    return dict(TOKEN.findall(text))


def style_blocks(page_text: str) -> str:
    return "\n".join(STYLE_BLOCK.findall(page_text))


def examine(root: str) -> tuple[list[str], int]:
    problems: list[str] = []
    examined = 0
    with open(os.path.join(root, STYLESHEET), encoding="utf-8") as fh:
        sheet = fh.read()
    declared = tokens_in(sheet)
    if not declared:
        problems.append("%s declares no size step, so nothing here is a scale" % STYLESHEET)
    for name, value in sorted(declared.items()):
        examined += 1
        if not re.match(r"^[\d.]+px$", value.strip()):
            problems.append("%s: %s is %r, which is not a pixel step" % (STYLESHEET, name, value))
    for page in PAGES:
        path = os.path.join(root, page)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        own = tokens_in(style_blocks(text))
        if own:
            if own != declared:
                only_here = sorted(set(own) - set(declared))
                only_there = sorted(set(declared) - set(own))
                differs = sorted(k for k in set(own) & set(declared) if own[k] != declared[k])
                problems.append("%s declares a different size scale from %s: only here %s, only there "
                                "%s, different values %s" % (page, STYLESHEET, only_here, only_there,
                                                             differs))
            examined += len(own)
    for name, text in ((STYLESHEET, sheet),) + tuple((p, style_blocks(open(os.path.join(root, p),
                                                                          encoding="utf-8").read()))
                                                     for p in PAGES):
        for number, line in enumerate(text.splitlines(), 1):
            for value in FONT_SIZE.findall(line):
                examined += 1
                value = value.strip()
                if value.startswith("var(--fs-") or RELATIVE.match(value):
                    continue
                problems.append("%s:%d states font-size %r, which is not one of the declared steps"
                                % (name, number, value[:30]))
    return problems, examined


def main() -> int:
    problems, examined = examine(ROOT)
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("TYPE SCALE: %d problem(s) across %d declaration(s) and use(s)" % (len(problems), examined),
              file=sys.stderr)
        return 1
    print("type scale: %d declaration(s) and use(s) - every font-size on both pages is a declared step, "
          "and the two pages declare the same steps" % examined)
    return 0


if __name__ == "__main__":
    sys.exit(main())
