"""Keep the two counts the README states true: collectors and sources.

The README says "seven keyless collectors" in one place and "twelve keyless
sources" in another, and both were right: seven modules, twelve feeds and
endpoints inside them. Two numbers wearing the same word is how one of them
becomes wrong later, so this counts both from the code and fails when the README
stops matching either.

    python3 scripts/check_source_count.py           # check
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


CAPTURED = re.compile(r"^```[^\n]*captured[^\n]*\n.*?^```", re.S | re.M)


def _without_captured_blocks(text: str) -> str:
    """Drop fenced blocks that say they are captured output.

    A sample of what the tool prints is a record of one run, not a claim about what the code
    contains: this run asked 7 of the 12 sources, and reading that "7 ... sources" as the
    inventory failed the guard on its own README. A block marked `captured` is checked by
    tests/test_readme_sample_is_real.py instead - it has to be the head of a real transcript and
    to name the current build.
    """
    return CAPTURED.sub("", text)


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
    args = parser.parse_args()
    collectors, sources = counts()
    # The page carries the same counts, in the same two shapes, and one of its copies
    # said "Twelve keyless collectors" while the code had seven collectors reading
    # twelve sources: the two words are easy to swap and nothing read the page.
    # FACTS.md too: its "12 sources" sentence is generated from the code now, and a
    # generated sentence is only true while something compares it with the code. It was
    # the one published copy this check did not read.
    pages = [os.path.join(ROOT, "index.html"), os.path.join(ROOT, "console.html"),
             os.path.join(ROOT, "FACTS.md")]
    text = _without_captured_blocks(open(README, encoding="utf-8").read())
    for path in pages:
        if os.path.exists(path):
            text += "\n" + open(path, encoding="utf-8").read()
    # Every copy, not one of them. The README states each count in two places and in
    # two shapes ("from 7 keyless collectors (12 sources)", "12 keyless sources
    # across 7 collectors"), so a check that asks whether one expected string appears
    # passes while the other copy drifts. Enumerate the copies and compare each.
    problems = []
    found = {"collectors": [], "sources": []}
    # A number word is a copy too: the page said "Twelve keyless collectors" where the
    # code has seven, and a digit-only pattern read past it.
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
             "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
             "nineteen": 19, "twenty": 20}
    numeral = r"(\d+|%s)" % "|".join(words)

    def as_number(token: str) -> int:
        return int(token) if token.isdigit() else words[token.lower()]

    # The adjectives the documents put between the number and the noun are part of the copy, not
    # noise: the comparison table says "twelve public sources", and a pattern that allowed only
    # "keyless" read past it. Proved: with the page changed to "thirteen public sources" this check
    # used to pass, and now it fails.
    # A number inside a range is not a count claim. "It asks five to seven sources instead of one"
    # says how many sources one run asks, not how many the tool has, and reading the upper bound as
    # a total failed the committed page against twelve sources in the code. The lookbehinds skip a
    # number that follows "to " or a hyphen, which is what a range's upper bound follows; a plain
    # "7 sources" is still a claim and still fails.
    for label, pattern in (("collectors", r"(?<!to )(?<!-)\b%s (?:keyless |public )?collectors\b" % numeral),
                           ("sources", r"(?<!to )(?<!-)\b%s (?:keyless |public )?sources\b" % numeral)):
        found[label] = [as_number(n) for n in re.findall(pattern, text, re.IGNORECASE)]
    for label, want in (("collectors", collectors), ("sources", sources)):
        if not found[label]:
            problems.append("README does not state the number of %s (the code has %d)" % (label, want))
        for number in found[label]:
            if number != want:
                problems.append("a published document says %d %s and the code has %d" % (number, label, want))
    if not problems:
        print("README states %d collectors and %d sources in %d place(s), and every copy agrees with the code"
              % (collectors, sources, len(found["collectors"]) + len(found["sources"])))
        return 0
    for problem in problems:
        sys.stderr.write(problem + "\n")
    # There is no --write here, and there was one until 30 Dec: the flag was accepted, the failure told
    # the operator to run it, and running it changed nothing and failed again. The copies live in prose
    # in four documents and the fix is to edit the sentence, so the message says that instead of naming a
    # remedy that does not exist.
    sys.stderr.write("edit the sentence named above in the document that carries it; this guard reads "
                     "prose it does not own and has no --write\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
