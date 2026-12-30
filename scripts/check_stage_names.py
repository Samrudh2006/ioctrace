#!/usr/bin/env python3
"""The landing page names the code's own words for its five stages, and every one of them is real.

The mechanisms figure says "The code's own names for the five, in this order, are enrich, provenance, weight,
not_checked and replay". That sentence used to read "The stage names are the ones the code uses", which was
not true: the figure's stages are labelled collect, attribute, weigh, say what was not checked and replay, and
only two of those five are words the code uses. A reader who went looking for "attribute" would not find it.

This checks the sentence it now carries: five names, each of which appears in the code, so the page cannot
name a word the tool does not use, and cannot quietly lose the sentence that says which words it does.

    python3 scripts/check_stage_names.py
"""

from __future__ import annotations

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
CODE = (sorted(glob.glob(os.path.join(ROOT, "ioctrace", "*.py")))
        + [os.path.join(ROOT, name) for name in ("app.js", "score.js", "collect.js", "batch.js",
                                                 "extract.js")]
        )
SENTENCE = re.compile(r"The code's own names for the five[^.]*?\bare\s+(.+?)\.", re.S)


def code_text() -> str:
    parts = []
    for path in CODE:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            parts.append(fh.read())
    return "\n".join(parts)


def decide() -> int:
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    match = SENTENCE.search(re.sub(r"<[^>]+>", "", page))
    if not match:
        print("STAGE NAMES: the page no longer says which of the code's own words name its five stages",
              file=sys.stderr)
        return 1
    raw = re.sub(r"\s+", " ", match.group(1))
    names = [name.strip() for name in re.split(r",\s*|\s+and\s+", raw) if name.strip()]
    if len(names) != 5:
        print("STAGE NAMES: the page names %d words (%s); the pipeline has five stages"
              % (len(names), ", ".join(names)), file=sys.stderr)
        return 1
    code = code_text()
    missing = [name for name in names if not re.search(r"\b%s\b" % re.escape(name), code)]
    if missing:
        for name in missing:
            print("STAGE NAMES: the page says the code calls a stage %r, and no file in the tool uses "
                  "that word" % name, file=sys.stderr)
        print("STAGE NAMES: %d of %d named word(s) are not in the code" % (len(missing), len(names)),
              file=sys.stderr)
        return 1
    print("stage names: the page names %d stage(s) - %s - and every one of those words is in the code"
          % (len(names), ", ".join(names)))
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
