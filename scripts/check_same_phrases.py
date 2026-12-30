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

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "app.js")
CLI = os.path.join(ROOT, "ioctrace", "cli.py")

# phrase name -> the pattern that finds it in each file. The page's helpers return the phrase from a
# ternary; the command line's return it directly.
PATTERNS = {
    "a missing band": (
        re.compile(r'return \(typeof v === "string" && v\) \? v : "([^"]+)"'),
        re.compile(r'return "([^"]+)"\s*\n'),
    ),
    "a missing score": (
        re.compile(r'return \(typeof v === "number" && isFinite\(v\)\) \? v \+ "/100" : "([^"]+)"'),
        re.compile(r'return "([^"]+)"\s*\n'),
    ),
}


def phrases(text: str, pattern: re.Pattern) -> list:
    return pattern.findall(text)


def main() -> int:
    if not os.path.exists(PAGE) or not os.path.exists(CLI):
        print("PHRASES: app.js or ioctrace/cli.py is missing, so nothing could be compared", file=sys.stderr)
        return 1
    page = open(PAGE, encoding="utf-8").read()
    cli = open(CLI, encoding="utf-8").read()
    # The command line's two returns sit inside said_score and said_band; take them in that order.
    said = cli[cli.index("def said_score"):cli.index("def replay(path: str) -> int:")]
    cli_returns = phrases(said, PATTERNS["a missing band"][1])
    if len(cli_returns) != 2:
        print("PHRASES: ioctrace/cli.py no longer has two sentences for a missing score and band (found %d)"
              % len(cli_returns), file=sys.stderr)
        return 1
    pairs = (
        ("a missing score", phrases(page, PATTERNS["a missing score"][0]), cli_returns[0]),
        ("a missing band", phrases(page, PATTERNS["a missing band"][0]), cli_returns[1]),
    )
    problems = []
    for name, page_hits, cli_phrase in pairs:
        if len(page_hits) != 1:
            problems.append("app.js no longer states %s in one place (found %d)" % (name, len(page_hits)))
            continue
        if page_hits[0] != cli_phrase:
            problems.append("%s reads %r in app.js and %r in ioctrace/cli.py"
                            % (name, page_hits[0], cli_phrase))
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("PHRASES: %d problem(s) across %d phrase(s)" % (len(problems), len(pairs)), file=sys.stderr)
        return 1
    print("phrases: %d phrase(s) compared across app.js and ioctrace/cli.py - a missing band and a missing "
          "score read the same words on the page and on the command line" % len(pairs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
