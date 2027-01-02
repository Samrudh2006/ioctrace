#!/usr/bin/env python3
"""The page and the command line read a token the same way, or say why they do not.

`extract.js` and `ioctrace/indicator.py` both answer one question: what is this string, and what should
be looked up for it. They are two implementations because one runs in a browser and one on a machine.
On 2 January a corpus of 59 awkward tokens through both front doors found five disagreements, and two of
them were the README being wrong about the tool rather than the code being wrong about itself:

  * `app.log` and `bundle.js`: the page sets them aside as file names; the command line called both
    domains and would query them. The README says such names "are not treated as indicators".
  * `::ffff:8.8.8.8` and `::ffff:808:808`: the page reads the IPv4 inside and queries 8.8.8.8; the
    command line kept the IPv6 form and asked RDAP for ::ffff:808:808. The README states the page's rule.

So this guard compares the two answers token by token - kind and normalised value - over a corpus that
is deliberately awkward, and it compares the two file-extension lists, because a rule that lives in two
lists drifts one list at a time. A token the two surfaces answer differently is named with both answers.

    python3 scripts/check_token_parity.py

Exit 0 the two surfaces agree on every token, 1 they do not, 3 node is missing so the page's reader
could not be run and nothing was compared.
"""

from __future__ import annotations

ANSWERS = (
    ("the kind a token is read as", "ioctrace/indicator.py:classify", "extract.js:classifyToken",
     "compared on its own"),
    ("which file extensions a token is read from", "ioctrace/indicator.py:classify",
     "extract.js:classifyToken", "compared on its own"),
)


import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.indicator import FILE_EXTENSIONS, IndicatorError, classify  # noqa: E402

EXTRACT_JS = os.path.join(ROOT, "extract.js")

# The corpus: every shape the two surfaces have disagreed on, plus the ordinary ones that must keep
# agreeing. Not a fuzz corpus - each line is here because a reader could paste it.
CORPUS = [
    "example.com", "EXAMPLE.COM", "example.com.", "www.example.com", "sub.example.co.uk",
    "1.2.3.4", "0.0.0.0", "255.255.255.255", "999.1.1.1", "1.2.3", "1.2.3.4.",
    "::1", "2001:db8::1", "2001:0db8:0000:0000:0000:0000:0000:0001", "fe80::1",
    "::ffff:8.8.8.8", "::ffff:808:808", "::ffff:192.168.1.1",
    "http://example.com/x", "https://example.com", "HTTPS://EXAMPLE.COM", "http://1.2.3.4/",
    "http://[2001:db8::1]/", "http://[::ffff:8.8.8.8]/", "ftp://example.com/x",
    "d41d8cd98f00b204e9800998ecf8427e", "D41D8CD98F00B204E9800998ECF8427E",
    "da39a3ee5e6b4b0d3255bfef95601890afd80709",
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "app.log", "bundle.js", "notes.txt", "index.html", "archive.tar.gz", "script.py",
    "user@example.com", "localhost", "com", "deadbeef", "1e10", "3.5e9",
]

DRIVER = r"""
const fs = require("fs");
const extract = require(process.env.IOCTRACE_EXTRACT_JS);
const tokens = JSON.parse(fs.readFileSync(process.env.IOCTRACE_TOKEN_CORPUS, "utf8"));
const out = {};
for (const token of tokens) {
  const found = extract.classifyToken(token);
  out[token] = found ? {kind: found.kind, value: found.value} : {kind: "refused", value: ""};
}
process.stdout.write(JSON.stringify(out));
"""


def python_answer(token: str) -> dict:
    try:
        found = classify(token)
    except IndicatorError:
        return {"kind": "refused", "value": ""}
    return {"kind": found.kind, "value": found.value}


def page_answers(tokens: list) -> dict:
    if not shutil.which("node"):
        raise SystemExit("node is not on PATH, so the page's reader could not be run and nothing was "
                         "compared")
    tree = mkcase()
    try:
        corpus = os.path.join(tree, "corpus.json")
        with open(corpus, "w", encoding="utf-8") as handle:
            json.dump(tokens, handle)
        env = dict(os.environ, IOCTRACE_EXTRACT_JS=EXTRACT_JS, IOCTRACE_TOKEN_CORPUS=corpus)
        done = subprocess.run(["node", "-e", DRIVER], cwd=ROOT, env=env, capture_output=True,
                              text=True, timeout=120)
    finally:
        shutil.rmtree(tree, ignore_errors=True)
    if done.returncode != 0:
        raise SystemExit("node exited %d running extract.js, so nothing was compared:\n%s"
                         % (done.returncode, (done.stderr or done.stdout).strip()[:2000]))
    return json.loads(done.stdout)


def page_extensions() -> list:
    """The page's file-extension list, read out of extract.js rather than typed here again."""
    with open(EXTRACT_JS, encoding="utf-8") as handle:
        text = handle.read()
    found = re.search(r"var FILE_EXTENSIONS = \((.*?)\)\.split\(\" \"\);", text, re.S)
    if not found:
        raise SystemExit("extract.js states no FILE_EXTENSIONS list, so the two lists could not be "
                         "compared")
    # The list is written as several adjacent string literals, so every quoted fragment inside the
    # parentheses is one run of extensions separated by spaces.
    words = []
    for fragment in re.findall(r'"([^"]*)"', found.group(1)):
        words.extend(fragment.split())
    return words


def main() -> int:
    answers = page_answers(CORPUS)
    problems = []
    for token in CORPUS:
        mine = python_answer(token)
        theirs = answers.get(token)
        if theirs is None:
            problems.append("%r: the page returned no answer at all" % token)
        elif (mine["kind"], mine["value"]) != (theirs["kind"], theirs["value"]):
            problems.append("%r: the command line says %s %r and the page says %s %r"
                            % (token, mine["kind"], mine["value"], theirs["kind"], theirs["value"]))
    page_list = page_extensions()
    if sorted(page_list) != sorted(FILE_EXTENSIONS):
        only_page = sorted(set(page_list) - set(FILE_EXTENSIONS))
        only_cli = sorted(set(FILE_EXTENSIONS) - set(page_list))
        problems.append("the file-extension lists differ: only the page has %s; only the command line "
                        "has %s" % (only_page or "nothing", only_cli or "nothing"))
    if problems:
        for problem in problems[:10]:
            print("FAIL " + problem, file=sys.stderr)
        print("TOKEN PARITY: %d of %d token(s) and the extension list disagree, so the page and the "
              "command line do not read the same string the same way"
              % (len(problems), len(CORPUS) + 1), file=sys.stderr)
        return 1
    print("TOKEN PARITY: %d token(s) read to the same kind and the same value by the page and by the "
          "command line, and the two file-extension lists are the same %d entries"
          % (len(CORPUS), len(FILE_EXTENSIONS)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
