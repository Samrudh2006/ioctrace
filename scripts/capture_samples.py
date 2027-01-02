#!/usr/bin/env python3
"""The README's sample blocks are a capture of this build, and this writes them.

The README shows one real run and its replay, and each fence says which build made it. That label was typed, so a
version bump left it naming a build the tree is not: on 2027-01-01 the tree was 1.1.450 and both fences still said
1.1.436, and the exhaustive run went red on a record that had drifted from the build it described.

A claim about the build has to be derived from the build. So the capture writes the label, the transcript and the
quoted lines together, and --check reads the three without touching the network: a bump that leaves the fence stale
fails the chain rather than a CI leg.

    python3 scripts/capture_samples.py            # capture a real run and write the README blocks
    python3 scripts/capture_samples.py --check    # do the three agree? (no network)
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys

from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
OUT = "docs/sample-output.txt"
REPLAY = "docs/sample-replay.txt"
INDICATOR = "1.10.16.1"
OUT_LINES = 10
REPLAY_LINES = 5

FENCE = re.compile(r"```text captured with ioctrace (\d+\.\d+\.\d+) on (\d{4}-\d{2}-\d{2}); "
                   r"lines 1-(\d+) of (docs/[\w.-]+\.txt)\n(.*?)\n```", re.S)


def version() -> str:
    with open(os.path.join(ROOT, "ioctrace", "__init__.py"), encoding="utf-8") as fh:
        return re.search(r'__version__ = "([^"]+)"', fh.read()).group(1)


def run(*args: str, cwd: str | None = None) -> str:
    done = subprocess.run([sys.executable, "-m", "ioctrace"] + list(args), cwd=cwd or ROOT,
                          capture_output=True, text=True,
                          env=dict(os.environ, PYTHONPATH=ROOT))
    if done.returncode != 0:
        raise SystemExit("the capture run failed (%d): %s" % (done.returncode, done.stderr.strip()[:400]))
    return done.stdout


def blocks(text: str):
    """The README's captured fences, as (match, command line)."""
    out = []
    for match in FENCE.finditer(text):
        body = match.group(5).splitlines()
        command = body[0] if body and body[0].startswith("$ ") else ""
        out.append((match, command))
    return out


def write() -> int:
    stamp = version()
    day = datetime.date.today().isoformat()
    work = mkcase(prefix="samples-")
    try:
        printed = run(INDICATOR, "--save", os.path.join(work, "case.json"))
        replayed = run("--replay", "case.json", cwd=work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    with open(os.path.join(ROOT, OUT), "w", encoding="utf-8") as fh:
        fh.write(printed)
    with open(os.path.join(ROOT, REPLAY), "w", encoding="utf-8") as fh:
        fh.write(replayed)
    text = open(README, encoding="utf-8").read()
    for match, command in blocks(text):
        transcript = match.group(4)
        lines = match.group(3)
        source = printed if transcript == OUT else replayed
        head = source.splitlines()[:int(lines)]
        replacement = ("```text captured with ioctrace %s on %s; lines 1-%s of %s\n%s\n%s\n```"
                       % (stamp, day, lines, transcript, command or "$ ioctrace %s" % INDICATOR,
                          "\n".join(head)))
        text = text.replace(match.group(0), replacement, 1)
    open(README, "w", encoding="utf-8").write(text)
    print("captured %s and %s with ioctrace %s on %s" % (OUT, REPLAY, stamp, day))
    return 0


def check() -> int:
    text = open(README, encoding="utf-8").read()
    stamp = version()
    problems = []
    found = blocks(text)
    if not found:
        problems.append("the README shows no captured sample at all")
    for match, _command in found:
        named, day, lines, transcript = match.group(1), match.group(2), match.group(3), match.group(4)
        if named != stamp:
            problems.append("%s: the fence names build %s and this tree is %s" % (transcript, named, stamp))
        path = os.path.join(ROOT, transcript)
        if not os.path.exists(path):
            problems.append("%s: the transcript the fence names does not exist" % transcript)
            continue
        real = open(path, encoding="utf-8").read().splitlines()
        printed = match.group(5).splitlines()[1:]
        if printed != real[:len(printed)]:
            problems.append("%s: the quoted lines are not the head of the transcript" % transcript)
        if len(printed) > int(lines):
            problems.append("%s: the fence quotes %d lines and says %s" % (transcript, len(printed), lines))
    for problem in problems:
        print("SAMPLE: " + problem, file=sys.stderr)
    if problems:
        return 1
    print("ok   scripts/capture_samples.py --check (%d captured block(s) name build %s)" % (len(found), stamp))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raise SystemExit(check() if args.check else write())
