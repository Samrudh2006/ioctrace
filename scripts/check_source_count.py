"""Keep the two counts the README states true: collectors and sources.

The README says "seven keyless collectors" in one place and "twelve keyless
sources" in another, and both were right: seven modules, twelve feeds and
endpoints inside them. Two numbers wearing the same word is how one of them
becomes wrong later, so this counts both from the code and fails when the README
stops matching either.

    python3 scripts/check_source_count.py           # check
    python3 scripts/check_source_count.py --write   # update the README
"""

from __future__ import annotations

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_DIR = os.path.join(ROOT, "ioctrace", "sources")
README = os.path.join(ROOT, "README.md")
COLLECTORS = re.compile(r"(?<=seven keyless collectors: )\d+|(?<=\*\*)\d+(?= keyless collectors)")
SENTENCE = re.compile(r"(\*\*)?Twelve keyless sources(\*\*)?|(?<=from )\d+(?= keyless)")


def counts() -> tuple[int, int]:
    collectors, sources = 0, set()
    for name in sorted(os.listdir(SOURCES_DIR)):
        if not name.endswith(".py") or name in ("__init__.py", "base.py"):
            continue
        collectors += 1
        text = open(os.path.join(SOURCES_DIR, name), encoding="utf-8").read()
        sources.update(re.findall(r'^[A-Z_]*SOURCE = "([^"]+)"', text, re.M))
        # blocklists.py names one source per feed rather than a single constant
        sources.update(re.findall(r'"((?:OpenPhish|Phishing Army|Spamhaus|Feodo|Tor exit)[^"]*)"', text))
    return collectors, len(sources)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    collectors, sources = counts()
    text = open(README, encoding="utf-8").read()
    problems = []
    if not re.search(r"\b%s keyless collectors\b" % collectors, text):
        problems.append("README does not state %d keyless collectors" % collectors)
    if not re.search(r"\b%s keyless sources\b" % sources, text):
        problems.append("README does not state %d keyless sources" % sources)
    if not problems:
        print("README says %d collectors and %d sources; the code has %d and %d"
              % (collectors, sources, collectors, sources))
        return 0
    for problem in problems:
        sys.stderr.write(problem + "\n")
    if not args.write:
        sys.stderr.write("run scripts/check_source_count.py --write after checking the sentence by hand\n")
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
