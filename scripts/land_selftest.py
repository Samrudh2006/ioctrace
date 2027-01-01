#!/usr/bin/env python3
"""Prove this lane's landing gate can refuse what it is responsible for.

A gate nobody has seen refuse is a gate nobody knows works. This script breaks a test on
purpose and requires scripts/land.py to refuse - and to name what it refused as "the test
suite", not as a word from the middle of the sentence, which is the fault that let a red suite
land in PhishScope on 2027-01-01. The first version of this file planted a plain function,
which unittest discovery never collects, and the gate passed with the "failing" test in the
tree: the case that catches a check measuring nothing was itself measuring nothing.

    python3 scripts/land_selftest.py                 # all three halves, about two minutes
    python3 scripts/land_selftest.py --only stale    # one half, for a sandbox command's cap

This lane's gate is scripts/land_fast.py - the unittest suite and the generator checks - because the ci profile
cannot answer inside one sandbox command; the full profile is answered by the exhaustive CI job on the pushed
branch, and main moves only on that run. So the halves this file proves are the three the gate owns: a red suite
refuses the landing, a stale generated file refuses it, and the generator stage runs and says how many checks it
made. The reference's browser and cannot-decide halves need a
gate that runs the sweep, which this lane's gate does not, and a selftest that proves a mechanism the lane does not
have would be the fault the whole gate exists to catch.

Nothing is pushed: every run passes --dry-run.

A planted fault is a corrupted tree if the run does not finish, so the restore path does not depend on that: the
bytes are recorded before the write, SIGTERM and SIGINT restore and exit, and every planted file carries a marker
so a run that was killed outright (kill -9, or the sandbox's command cap) is refused at startup by the next run
rather than read as somebody's edit. The marker, not a diff against HEAD, is what identifies a leftover: a lane
may have uncommitted work, and "this differs from HEAD" proves nothing while "this carries the sentence this
script writes" proves exactly one thing. See soc-suite's docs/check-script-rules.md clause 12.

Exit 0 every fault was caught, 1 one was not, 3 a leftover from a killed run is in the tree.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BREAK = os.path.join(ROOT, "tests", "test_land_selftest_break.py")
BOUNDS = os.path.join(ROOT, "BOUNDS.md")
MARKER = "planted by scripts/land_selftest.py"
_PLANTED = {}


def plant(path: str, text: str) -> None:
    """Write a planted file, recording what was there first."""
    if path not in _PLANTED:
        _PLANTED[path] = open(path, "rb").read() if os.path.exists(path) else None
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def restore_all() -> None:
    for path, original in list(_PLANTED.items()):
        if original is None:
            if os.path.exists(path):
                os.unlink(path)
        else:
            with open(path, "wb") as handle:
                handle.write(original)
        _PLANTED.pop(path, None)


def _on_signal(signum, frame):
    restore_all()
    sys.stderr.write("land selftest: killed by signal %d, so every planted fault was put back\n" % signum)
    raise SystemExit(128 + signum)


def leftover() -> list:
    """Files in the tree that carry this script's marker - a planted fault whose run never finished."""
    found = []
    for path in (BREAK, BOUNDS):
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            if MARKER in handle.read():
                found.append(os.path.relpath(path, ROOT))
    return found


def run(*extra):
    done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "land.py")]
                          + list(extra) + ["--dry-run", "selftest", "README.md"],
                          cwd=ROOT, capture_output=True, text=True)
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def suite_half() -> list:
    problems = []
    # A plain function is invisible to unittest discovery: the first version of this file planted one and the
    # gate passed, which is the fault the file exists to catch. It has to be a TestCase.
    plant(BREAK, '"""%s; removed when the run finishes."""\n\n'
                 'import unittest\n\n\n'
                 'class LandSelftestBreak(unittest.TestCase):\n'
                 '    def test_the_landing_gate_refuses_a_red_suite(self):\n'
                 '        self.fail("planted by land_selftest")\n' % MARKER)
    try:
        code, output = run()
    finally:
        restore_all()
    if code != 1:
        problems.append("a failing suite did not stop the landing: land.py exited %d" % code)
    match = re.search(r"REFUSED: \d+ guard\(s\) failed: (.+)", output)
    if not match:
        problems.append("the refusal named no guard: %r" % output.strip().splitlines()[-3:])
    else:
        named = [part.strip() for part in match.group(1).split(",")]
        if "the test suite" not in named:
            problems.append("the refusal named %r, and the suite is 'the test suite'" % named)
    if "gate run in" not in output:
        problems.append("the gate did not say which environment it ran in: %r"
                        % output.strip().splitlines()[:3])
    if not problems:
        print("ok   a planted failing test stops the landing, and the refusal names 'the test suite'")
    return problems


def stale_half() -> list:
    """A tree with a stale generated file must not reach a push.

    The red this lane took on 1 January was three tests added and the count left at 654, which CI caught as
    "index.html says [654] tests, the suite runs 657". This plants the same class of fault - a line in BOUNDS.md that
    its generator does not produce - and requires the gate to refuse. Which stage refuses is reported rather than
    assumed: in this tree the build stamp test reads every generated document, so a dirty artefact usually meets the
    suite first, and claiming the generator caught it would be the kind of claim this lane exists to stop making.
    """
    problems = []
    original = open(BOUNDS, encoding="utf-8").read()
    try:
        plant(BOUNDS, original + "\nThis line is stale: it is in the file and not in its source. (%s)\n"
              % MARKER)
        code, output = run()
    finally:
        restore_all()
    if code != 1:
        problems.append("a stale generated file did not stop the landing: land.py exited %d" % code)
    refused = [line for line in output.splitlines() if line.startswith("REFUSED") or line.startswith("STALE")]
    if not refused:
        problems.append("the gate refused without saying what it found: %r" % output.strip().splitlines()[-3:])
    if not problems:
        print("ok   a stale generated file stops the landing, and the refusal says: %s" % refused[0])
    return problems


def generator_half() -> list:
    """The gate's generator stage runs, and says how many checks it made.

    The stale half cannot prove this stage on its own: a dirty artefact meets the suite first here. So the stage is
    proved the way it announces itself - on a clean tree, the fast gate prints the number of generator checks it
    ran. A gate that silently ran none would print nothing, and a number typed into a doc cannot show that.
    """
    problems = []
    done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "land_fast.py")],
                          cwd=ROOT, capture_output=True, text=True)
    output = (done.stdout or "") + (done.stderr or "")
    match = re.search(r"(\d+) generator check\(s\), none stale", output)
    if done.returncode != 0:
        problems.append("the fast gate is not green on the committed tree: exit %d, %r"
                        % (done.returncode, output.strip().splitlines()[-3:]))
    elif not match:
        problems.append("the fast gate ran without saying how many generator checks it made: %r"
                        % output.strip().splitlines()[-3:])
    elif int(match.group(1)) < 8:
        problems.append("the fast gate checked %s generator step(s), fewer than the eight the chain had when "
                        "this case was written" % match.group(1))
    if not problems:
        print("ok   the fast gate ran %s generator checks and none was stale" % match.group(1))
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--full", action="store_true",
                        help="accepted for the reference's shape; this lane's gate has no browser half of its own")
    parser.add_argument("--only", choices=("suite", "stale", "generator"), default=None,
                        help="run one half; each half is a full gate run, and the sandbox caps a command at 120 s")
    args = parser.parse_args()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, _on_signal)
    stale_plants = leftover()
    if stale_plants:
        for path in stale_plants:
            print("land selftest: %s carries this script's marker, so a run was killed before it could put the "
                  "file back. Clear it with: git checkout -- %s" % (path, path), file=sys.stderr)
        return 3
    halves = {"suite": suite_half, "stale": stale_half, "generator": generator_half}
    problems = []
    for name in ([args.only] if args.only else ["suite", "stale", "generator"]):
        problems += halves[name]()
    for problem in problems:
        print("FAIL " + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
