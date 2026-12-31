#!/usr/bin/env python3
"""A guard that says it cannot decide must leave with 3, not 2.

The exit-code contract this fleet runs on is four numbers: 0 verified, 1 the thing is wrong, 2 a usage
error and nothing but argparse, 3 cannot decide. Callers retry on 3 only, and a caller that sees 2 has
been told to fix its own command line.

On 1 January, with the browser hidden, sixteen guards that drive headless Chrome and check_js_tests.py
all printed "cannot decide - headless Chrome ... is not available here, so nothing was measured" and
returned 2. Both halves of that are wrong together: the sentence says the guard could not decide, and
the status says the caller mistyped something. A runner that retries on 3 never retried them, and a
runner that treats 2 as "bad arguments" blamed itself for a missing browser. check_no_silent_skips held
them to *non-zero*, which 2 satisfies, so nothing in the gate asked for the right number.

So this runs each of those guards with no browser and no node on PATH, and requires the exit status to
be 3 and the message to name what was missing. A guard that finds the tool absent and exits 2 fails
here, and so does one that exits 3 without saying which dependency it could not find - the next reader
would go looking for the wrong thing.

    python3 scripts/check_cannot_decide.py

Exit: 0 every guard refused with 3 and named what was missing, 1 one of them left with another status,
3 this guard could not run or found no guard to run.
"""

from __future__ import annotations

import glob
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
SELF = os.path.basename(__file__)

# Guards that need a tool other than the browser, and the name each must put in its message.
OTHER_TOOLS = {"check_js_tests.py": "node"}


def browser_guards() -> list:
    """Every guard whose source looks for the browser, plus the named non-browser ones."""
    found = []
    for path in sorted(glob.glob(os.path.join(SCRIPTS, "check_*.py"))):
        name = os.path.basename(path)
        if name == SELF:
            continue
        source = open(path, encoding="utf-8").read()
        # Both halves are the test: a guard that merely mentions the browser (check_no_silent_skips
        # names it while running the other guards) does not launch one, and only a guard that launches
        # has a cannot-decide path to hold to 3.
        if "google-chrome" in source and "--remote-debugging-port" in source:
            found.append(path)
    for name in OTHER_TOOLS:
        path = os.path.join(SCRIPTS, name)
        if os.path.exists(path) and path not in found:
            found.append(path)
    return found


def run_hidden(path: str, environment: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, path], cwd=ROOT, capture_output=True, text=True,
                          env=environment, timeout=120)


def main() -> int:
    guards = browser_guards()
    if not guards:
        print("exit codes: no guard that looks for a browser or node was found, so nothing was run and "
              "this is not a pass", file=sys.stderr)
        return 3

    problems, ran = [], 0
    with tempfile.TemporaryDirectory() as empty:
        # An empty directory as the whole PATH: no browser, no node, and nothing else a guard could
        # reach for instead of the tool whose absence this is measuring.
        environment = dict(os.environ, PATH=empty)
        for path in guards:
            name = os.path.relpath(path, ROOT)
            expected = OTHER_TOOLS.get(os.path.basename(path), "Chrome")
            try:
                result = run_hidden(path, environment)
            except subprocess.TimeoutExpired:
                problems.append("%s did not finish within 120s with its tools hidden, so its exit "
                                "status is unknown" % name)
                continue
            ran += 1
            said = (result.stdout or "") + (result.stderr or "")
            if result.returncode != 3:
                problems.append("%s left with %d, not 3: 2 is a usage error and a caller retries on 3, "
                                "so this refusal is read as a mistyped command line"
                                % (name, result.returncode))
            elif expected not in said:
                problems.append("%s left with 3 without naming %s, so the next reader looks for the "
                                "wrong dependency" % (name, expected))

    if problems:
        for problem in problems:
            print("EXIT CODE: %s" % problem, file=sys.stderr)
        print("EXIT CODE: %d problem(s) across %d guard(s) run with no browser and no node on PATH"
              % (len(problems), ran), file=sys.stderr)
        return 1
    if ran == 0:
        print("exit codes: 0 guard(s) were run, so this examined nothing and is not a pass",
              file=sys.stderr)
        return 3
    print("exit codes: %d guard(s) run with no browser and no node on PATH; every one left with 3 and "
          "named the tool it could not find, so a caller retries them instead of blaming its own "
          "command line" % ran)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
