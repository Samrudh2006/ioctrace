#!/usr/bin/env python3
"""The same sentence, in two languages, has to be the same sentence.

The page says "no band in the file" when a case file carries no band, and the command line says it too. They
are two implementations because one is JavaScript served to a browser and one is Python run on a machine, and
neither can import the other. On 30 Dec the page said "undefined" in that place, then the command line said
"None", then the page's batch note said "undefined" again - three surfaces, one fault, found one at a time.

A test on each side keeps each side honest; nothing kept the two sides saying the same words. This does: it
reads the phrase out of both files and fails when they differ, naming both.

    python3 scripts/check_same_phrases.py
"""

from __future__ import annotations

ANSWERS = (
    ("the sentence for a missing band and a missing score", "ioctrace/score.py:statement",
     "score.js:statement", "compared on its own"),
)


import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "app.js")
CLI = os.path.join(ROOT, "ioctrace", "cli.py")

# The sentences are found, not listed. A list inside this checker would cover exactly the phrases somebody
# remembered to add: a third "no ... in the file" sentence in app.js would be compared with nothing and pass.
# So every string literal of that shape in either file is collected, and the two sets must be the same.
SHAPE = re.compile(r'"((?:no )[a-z ]+ in the file)"')


def phrases(text: str) -> set:
    return set(SHAPE.findall(text))


def main() -> int:
    if not os.path.exists(PAGE) or not os.path.exists(CLI):
        print("PHRASES: app.js or ioctrace/cli.py is missing, so nothing could be compared", file=sys.stderr)
        return 1
    page = phrases(open(PAGE, encoding="utf-8").read())
    cli = phrases(open(CLI, encoding="utf-8").read())
    problems = []
    if not page and not cli:
        problems.append("neither file states a sentence of the shape \"no ... in the file\", so this check "
                        "examined nothing")
    only_page = sorted(page - cli)
    only_cli = sorted(cli - page)
    for phrase in only_page:
        problems.append("app.js says %r and ioctrace/cli.py does not, so one surface names a missing thing "
                        "the other leaves out" % phrase)
    for phrase in only_cli:
        problems.append("ioctrace/cli.py says %r and app.js does not" % phrase)
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("PHRASES: %d problem(s); app.js states %d, ioctrace/cli.py states %d"
              % (len(problems), len(page), len(cli)), file=sys.stderr)
        return 1
    print("phrases: %d sentence(s) found in both app.js and ioctrace/cli.py - %s - and each reads the same "
          "words on the page and on the command line" % (len(page), ", ".join(repr(p) for p in sorted(page))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
