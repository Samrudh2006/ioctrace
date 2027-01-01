#!/usr/bin/env python3
"""Fail when a check says it did not decide and still exits 0.

The fault this exists for: five guards that drive headless Chrome looked for the
websocket-client package on a GitHub runner, did not find it, printed "cannot
decide - ... nothing was measured", and returned 0. Every green run reported them
as passing while they had measured nothing. Supplying the package (1.1.188) fixed
that run; nothing stopped the next runner image, a renamed module or a missing
browser from turning them decorative again.

Exit 0 must mean "measured and found nothing wrong". It must never mean "could
not measure". So the rule is mechanical: a script that prints that it did not
decide must leave through a non-zero status. This guard reads the source of every
script that can decide something and fails on the shape "said it could not
decide, then exited 0", and it runs one real guard with the package hidden to
prove the runtime half, because a source rule alone cannot see a guard that skips
through a path this scan does not model.

The convention a guard has to follow, written here because this is the file that
enforces it and the next guard's author will meet it here:

  * the cannot-decide line goes to STDOUT, because this guard reads result.stdout
    and nothing else - a sentence on stderr is a sentence nothing reads, which is
    worse than no sentence, because the author believes it is there;
  * it opens with "cannot decide", which is the phrase the source scan looks for;
  * it names the absent thing in THIS guard's vocabulary - "headless Chrome",
    "websocket-client" - not in a synonym. "The browser is unavailable" is true
    and still fails, because this guard looks for "Chrome".

On 2027-01-01 a new guard wrote "headless Chrome (or the websocket client it is
driven with) is not available here" to stderr and exited 3, and failed this guard
twice: once for the stream, once for the wording.

    python3 scripts/check_no_silent_skips.py
"""

from __future__ import annotations

import ast
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")

# The sentences a check uses when it did not decide. A message that says one of these and
# leaves with status 0 is the fault; the list is the class, not a set of known offenders.
SAYS = ("cannot decide", "nothing was measured", "nothing was compared", "nothing was pressed",
        "nothing was driven", "nothing was checked", "nothing was read", "no cell was read")
# The list above is a set of phrasings, and a set always misses the next wording: on 30 December the
# "cannot decide" message added to check_bounds said "nothing was decided", which is not in it, so a
# guard that printed it and exited 0 would have passed this check. The shape is the class - "nothing
# was ..." - so the shape is what is matched now, and the list stays as the cases that are not that
# shape.
# The verbs are the ones that mean "I did not decide": not every "nothing was ..." is that shape -
# `check_test_count` prints "nothing was stale" when its rewrite found nothing to do, which is a pass.
NOTHING_SHAPE = re.compile(r"\bnothing (?:was|is|has been) (?:decided|measured|compared|pressed|driven|"
                           r"checked|read|examined|verified|counted)\b", re.IGNORECASE)

# The other half of the class, and the half a phrase list cannot reach: the FIRST WORD. vajra found a
# guard that hunted this fault by matching one literal ("unverified:") and walked past a branch printing
# "skip repo: bad ref" and returning 0. The words below are the first words that mean "I did not check
# this", matched at the start of the printed text rather than anywhere in it.
UNDECIDED_OPENERS = re.compile(
    r"^\s*(?:skip|cannot|can't|could not|unable|unverified|not checked|not measured|no token|no network|"
    r"no browser|no credential|no such)\b", re.IGNORECASE)


def said(statement: ast.AST) -> bool:
    """Whether this statement prints one of the did-not-decide sentences."""
    if not isinstance(statement, ast.Expr):
        return False
    for node in ast.walk(statement):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            lowered = node.value.lower()
            if any(sentence in lowered for sentence in SAYS):
                return True
            if NOTHING_SHAPE.search(lowered):
                return True
            if UNDECIDED_OPENERS.search(lowered):
                return True
    return False


def leaves_with_zero(statement: ast.AST) -> bool:
    """Whether this statement exits successfully: return 0, return, sys.exit(0), exit(0)."""
    if isinstance(statement, ast.Return):
        return statement.value is None or (
            isinstance(statement.value, ast.Constant) and statement.value.value in (0, None))
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
        call = statement.value
        name = ""
        if isinstance(call.func, ast.Attribute):
            name = call.func.attr
        elif isinstance(call.func, ast.Name):
            name = call.func.id
        if name in ("exit", "_exit") and call.args:
            first = call.args[0]
            if isinstance(first, ast.Constant) and first.value in (0, None):
                return True
    return False


def blocks(node: ast.AST):
    """Every statement list in the tree, so a nested branch is read too."""
    for child in ast.walk(node):
        for field in ("body", "orelse", "finalbody"):
            value = getattr(child, field, None)
            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                yield value


def scan(path: str) -> tuple[int, list[str]]:
    """Count the did-not-decide messages in one script and return the ones that exit 0."""
    source = open(path, encoding="utf-8").read()
    tree = ast.parse(source, path)
    found, problems = 0, []
    for block in blocks(tree):
        for index, statement in enumerate(block):
            if not said(statement):
                continue
            found += 1
            after = block[index + 1:]
            exit_statement = next((s for s in after if leaves_with_zero(s) or isinstance(s, ast.Return)
                                   or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                                       and getattr(s.value.func, "attr", getattr(s.value.func, "id", "")) == "exit")),
                                  None)
            if exit_statement is not None and leaves_with_zero(exit_statement):
                problems.append("%s:%d says it did not decide and then exits 0, so a run reports it "
                                "as passing without having measured anything"
                                % (os.path.relpath(path, ROOT), statement.lineno))
    return found, problems


def browser_guards() -> list:
    """Every script that both drives headless Chrome and speaks to it over a websocket."""
    found = []
    for path in sorted(glob.glob(os.path.join(SCRIPTS, "check_*.py"))):
        if os.path.abspath(path) == os.path.abspath(__file__):
            continue  # this guard drives the same browser; running it here would recurse
        source = open(path, encoding="utf-8").read()
        if "google-chrome" in source and "websocket" in source:
            found.append(path)
    return found


def run_hidden(path: str, environment: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, path], cwd=ROOT, capture_output=True, text=True,
                          env=environment, timeout=60)


BROWSER_NAMES = ("google-chrome", "chromium", "chromium-browser")


def browser_path() -> str:
    """The browser this machine has on PATH, or "" when it has none.

    The probe below runs each guard twice: once with the package stubbed out and the browser present,
    once with the browser absent and the package present. The first half needs a browser to exist - and
    on 1 January, on a machine without one, it ran anyway: every guard named Chrome where the probe
    expected websocket-client, so sixteen honest guards were reported as problems and the guard exited 1
    over a fault nobody had. A probe that depends on a tool has to check for the tool first and say it
    could not decide when it is missing, which is what this is for.
    """
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return ""


def runtime_probe(problems: list[str]) -> tuple:
    """Run every browser guard twice with the browser and then the package absent.

    A source rule cannot see a guard that skips silently through a path the scan does not model,
    so the absence itself is exercised: each guard that drives headless Chrome is run with
    websocket-client replaced by a module that refuses to import, and then with a PATH that holds
    no browser. Every one must leave non-zero and name what it could not find - if it exits 0 the
    run would report it as passing while it measured nothing, and if it names the wrong thing the
    next reader is sent looking for a dependency that was there all along.
    """
    guards = browser_guards()
    if not guards:
        problems.append("no script both drives headless Chrome and speaks to it over a websocket, so "
                        "the runtime half of this rule examined nothing")
        return 0, 0
    probes = 0
    browser = browser_path()
    undecided = [] if browser else [
        "headless Chrome (no google-chrome, chromium or chromium-browser on PATH) is not available here, "
        "so the package-absent half of this probe was not run: with no browser the guard names Chrome "
        "where the probe expects the package, and every honest guard would be reported as a problem"]
    with tempfile.TemporaryDirectory() as stub, tempfile.TemporaryDirectory() as empty:
        with open(os.path.join(stub, "websocket.py"), "w", encoding="utf-8") as fh:
            fh.write("raise ImportError('absent for this probe')\n")
        no_package = dict(os.environ, PYTHONPATH=stub)
        no_browser = dict(os.environ, PATH=empty)
        for guard in guards:
            name = os.path.relpath(guard, ROOT)
            rounds = [("websocket-client absent", no_package, "websocket-client")] if browser else []
            rounds.append(("headless Chrome absent", no_browser, "Chrome"))
            for label, environment, expected in rounds:
                result = run_hidden(guard, environment)
                probes += 1
                last = (result.stdout.strip().splitlines() or [""])[-1]
                if result.returncode == 0:
                    problems.append("%s exits 0 with %s, so a run reports it as passing without "
                                    "having measured anything: %r" % (name, label, last[:160]))
                elif expected not in result.stdout:
                    problems.append("%s fails with %s but does not name it, so the next reader looks "
                                    "for the wrong thing: %r" % (name, label, last[:160]))
    return probes, len(guards), undecided


def main() -> int:
    scripts = sorted(glob.glob(os.path.join(SCRIPTS, "*.py")))
    if not scripts:
        print("no silent skips: examined nothing, which is not a pass", file=sys.stderr)
        return 1
    problems, messages, read = [], 0, 0
    for path in scripts:
        if os.path.basename(path) == os.path.basename(__file__):
            continue
        try:
            found, found_problems = scan(path)
        except SyntaxError as exc:
            problems.append("%s could not be parsed (%s), so whether it can skip silently is unknown"
                            % (os.path.relpath(path, ROOT), exc))
            continue
        read += 1
        messages += found
        problems.extend(found_problems)
    if not messages:
        problems.append("no script says it cannot decide anywhere, so this rule examined nothing and "
                        "cannot say whether a check can skip silently")
    probes, guards, undecided = runtime_probe(problems)
    if problems:
        for problem in problems[:12]:
            print("SILENT SKIP: %s" % problem, file=sys.stderr)
        print("silent skips: %d problem(s) across %d script(s)" % (len(problems), read), file=sys.stderr)
        return 1
    if undecided:
        for line in undecided:
            print("silent skips: cannot decide - %s" % line, file=sys.stderr)
        print("silent skips: %d script(s) read and %d message(s) checked, but %d of the %d browser probe(s) "
              "could not run, so this is not a pass" % (read, messages, guards, 2 * guards),
              file=sys.stderr)
        return 3
    print("no silent skips: %d script(s) read, %d did-not-decide message(s), none of them exits 0, and "
          "%d browser guard(s) run %d time(s) with the package and then the browser absent - every one "
          "exits non-zero and names what it could not find" % (read, messages, guards, probes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
