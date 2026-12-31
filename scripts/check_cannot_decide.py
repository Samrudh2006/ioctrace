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
be 3 and the message to name what was missing. The runtime probe can only hide a tool it knows how to
hide, so the other half reads the source: a print in any guard's main() that says it did not decide must
be followed by return 3, which is how the same fault in check_bounds, check_hero_current,
check_history_window, check_no_credentials, check_page_complete, check_workflow_steps,
check_case_value_types, check_cited_sources and check_cli_page_parity was found and fixed. A guard that finds the tool absent and exits 2 fails
here, and so does one that exits 3 without saying which dependency it could not find - the next reader
would go looking for the wrong thing.

    python3 scripts/check_cannot_decide.py

Exit: 0 every guard refused with 3 and named what was missing, 1 one of them left with another status,
3 this guard could not run or found no guard to run.
"""

from __future__ import annotations

import ast
import glob
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
SELF = os.path.basename(__file__)
sys.path.insert(0, SCRIPTS)

# Guards that need a tool other than the browser, and the name each must put in its message.
OTHER_TOOLS = {"check_js_tests.py": "node"}


def _is_print(statement: ast.AST) -> bool:
    return (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
            and getattr(statement.value.func, "id", getattr(statement.value.func, "attr", "")) == "print")


def _status_of(statement: ast.AST):
    """The constant a return or exit leaves with, or "expression" when it is computed."""
    if isinstance(statement, ast.Return):
        if statement.value is None:
            return 0
        return statement.value.value if isinstance(statement.value, ast.Constant) else "expression"
    call = statement.value
    if not call.args:
        return 0
    first = call.args[0]
    return first.value if isinstance(first, ast.Constant) else "expression"


def source_problems() -> tuple:
    """Every print in a guard's main() that says it did not decide must be followed by return 3.

    The runtime half of this guard measures the seventeen guards that look for a browser or node. The
    same fault lived in guards that look for something else - a page, a workflow folder, a case file, a
    git checkout - where no probe can hide the thing they look for, and there the source is the only
    place the status is visible. This reads each guard's main() and pairs a did-not-decide print with the
    return that follows it in the same block. A print with no return after it is an aggregate line in a
    loop that keeps going, which is a different shape and not this rule's business.

    Only main() is read. A helper returning None is data, not a status: check_theme's page function
    returns (None, {}, None) when the browser never answered and its caller decides the exit code.
    """
    import check_no_silent_skips as skips

    problems, paired = [], 0
    for path in sorted(glob.glob(os.path.join(SCRIPTS, "check_*.py"))):
        try:
            name = os.path.relpath(path, ROOT)
        except ValueError:
            # Windows: a directory on another drive than the repository has no relative path, and a test
            # that points SCRIPTS at a temp directory does exactly that. The absolute path names it.
            name = path
        try:
            tree = ast.parse(open(path, encoding="utf-8").read(), path)
        except SyntaxError as exc:
            problems.append("%s could not be parsed (%s), so whether its refusals use 3 is unknown"
                            % (name, exc))
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef) or node.name != "main":
                continue
            for block in skips.blocks(node):
                for index, statement in enumerate(block):
                    if not _is_print(statement) or not skips.said(statement):
                        continue
                    after = [s for s in block[index + 1:]
                             if isinstance(s, ast.Return) or (isinstance(s, ast.Expr)
                                                              and isinstance(s.value, ast.Call)
                                                              and getattr(s.value.func, "attr",
                                                                          getattr(s.value.func, "id", ""))
                                                              in ("exit", "_exit"))]
                    if not after:
                        continue
                    paired += 1
                    status = _status_of(after[0])
                    if status != 3:
                        problems.append("%s:%d says it did not decide and leaves with %r: 2 is a usage "
                                        "error and a caller retries on 3, so this refusal is read as a "
                                        "mistyped command line" % (name, statement.lineno, status))
    return paired, problems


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
    paired, source = source_problems()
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

    problems = source + problems
    if problems:
        for problem in problems:
            print("EXIT CODE: %s" % problem, file=sys.stderr)
        print("EXIT CODE: %d problem(s) - %d source pair(s) read in main() and %d guard(s) run with no "
              "browser and no node on PATH" % (len(problems), paired, ran), file=sys.stderr)
        return 1
    if ran == 0:
        print("exit codes: 0 guard(s) were run, so this examined nothing and is not a pass",
              file=sys.stderr)
        return 3
    print("exit codes: %d did-not-decide print(s) in main() paired with return 3 across the tree, and %d "
          "guard(s) run with no browser and no node on PATH left with 3 naming the tool they could not "
          "find, so a caller retries them instead of blaming its own command line" % (paired, ran))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
