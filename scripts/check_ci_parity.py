#!/usr/bin/env python3
"""Fail when CI runs a check that nothing local runs.

The bug this exists for: scripts/check_all.py enumerated guards by filename -
every check_*.py, every render_*.py that answers --check - while the workflows
also ran build_console.py --check, build_docs.py --check, build_coverage.py
--check, build_readme_assets.py --check, build_reports.py --check and
sync_figures.py --check. Six checks CI ran were never enumerated locally, so a
local run printed "all guards pass" and meant twenty-one of twenty-seven. That is
worse than a skip: a skip appears in the output, a check that was never enumerated
does not.

What counts as coverage, and why each rule is here:

* the runner itself runs it - a check_*.py, or a builder the runner names;
* a check_*.py guard runs it with --check, because the runner runs the guards;
* a test runs it with --check, because the runner runs the suite. Loghawk's lane
  found six of ten reported gaps covered exactly this way, every one invisible to
  a scan that only read filenames and globs;
* a script naming its own --check flag in its own argparse is not evidence of
  anything, so a file never counts as evidence for itself.

Anything left is either declared in scripts/check_all.json under
ci_parity_exceptions with a reason, or it fails. A declaration that goes stale -
because the check now runs locally - fails too. And a check that is only ever
invoked with a different flag (`--check-local` is not `--check`) is reported as
UNPROVEN rather than decided either way: the guard asks the lane which it is and
what would settle it, because guessing on the lane's behalf is how a waiver
becomes permanent.

    python3 scripts/check_ci_parity.py            # fail on anything unaccounted
    python3 scripts/check_ci_parity.py --json     # the same, as data
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_all  # noqa: E402  - the runner is the thing being compared

ROOT = check_all.ROOT
CONFIG = os.path.join(ROOT, "scripts", "check_all.json")
EXECUTABLE = ("tests", "scripts")
INVOCATION = re.compile(r"python3?\s+(scripts/([A-Za-z0-9_]+)\.py)([^\n\"']*)")
MENTION = re.compile(r"([A-Za-z0-9_]+)\.py\"?\s*,?\s*([^\n]*)")
EXEC_HINT = re.compile(r"subprocess|sys\.executable|Popen|check_output|\"python|'python")
# A file that breaks an artefact on purpose proves a check can fail; it does not
# prove the committed artefact is current. It counts as a mention, not coverage.
SUSPECT = re.compile(r"can_fail|self_test|mutation|break_")


def ci_checks() -> dict:
    """Every check the workflows run, mapped to the workflows that run it."""
    found: dict = {}
    for path in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.y*ml"))):
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                for match in INVOCATION.finditer(line):
                    name, rest = match.group(2), match.group(3)
                    # check_all is the runner itself: a step that invokes it with a profile runs
                    # every guard that profile keeps, so it is not a check alongside them and
                    # counting it as one would report the runner as unaccounted for its own work.
                    if name.startswith("check_all"):
                        continue
                    if "--check" in rest or name.startswith("check_"):
                        found.setdefault(name, set()).add(os.path.basename(path))
    return {name: sorted(where) for name, where in found.items()}


def local_checks() -> set:
    """Guards the runner executes itself."""
    return {os.path.basename(path)[:-3] for path, _ in check_all.guards()}


def mentions() -> dict:
    """Which scripts the tests and guards run, with which flag, and where."""
    seen: dict = {}
    for folder in EXECUTABLE:
        base = os.path.join(ROOT, folder)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, names in os.walk(base):
            for name in names:
                if not name.endswith(".py") or name.startswith("check_all"):
                    continue
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, ROOT)
                try:
                    with open(path, encoding="utf-8", errors="replace") as handle:
                        lines = handle.read().splitlines()
                except OSError:
                    continue
                for number, line in enumerate(lines, 1):
                    for match in MENTION.finditer(line):
                        script, rest = match.group(1), match.group(2)
                        if rel == os.path.join("scripts", script + ".py"):
                            continue      # a script is not evidence for itself
                        flags = re.findall(r"--check[A-Za-z-]*", rest)
                        if not flags:
                            continue
                        seen.setdefault(script, []).append({
                            "where": "%s:%d" % (rel, number),
                            "flags": sorted(set(flags)),
                            "executes": bool(EXEC_HINT.search(line)),
                            "suspect": bool(SUSPECT.search(rel)),
                        })
    return seen


def exceptions() -> tuple:
    """(declarations, why-not) - the exceptions in scripts/check_all.json, or why they cannot be read.

    This used to swallow OSError and ValueError and return an empty dict, so a missing or malformed
    registry read as "nothing is declared" and the guard printed a pass: the same shape as a source
    that was never asked being counted as a source that answered. Deleting scripts/check_all.json and
    running the guard printed "21 check(s) ... 0 declared; 0 unproven", exit 0 - with the file gone,
    the one place a check can be declared unable to run locally had vanished and nothing said so.
    """
    if not os.path.exists(CONFIG):
        return {}, "scripts/check_all.json is not in this tree"
    try:
        with open(CONFIG, encoding="utf-8") as handle:
            data = json.load(handle)
    except ValueError as problem:
        return {}, "scripts/check_all.json is not valid JSON (%s)" % problem
    if "ci_parity_exceptions" not in data:
        return {}, ("scripts/check_all.json carries no ci_parity_exceptions block, so a check CI runs "
                    "could be declared unable to run locally and this guard would read that as none")
    return data["ci_parity_exceptions"] or {}, ""


def classify(ci: dict, local: set, declared: dict, seen: dict) -> dict:
    covered_by_guard, covered_by_test, unproven = [], [], []
    for name in sorted(ci):
        if name in local or name in declared:
            continue
        uses = [u for u in seen.get(name, []) if u["executes"] and not u["suspect"]]
        plain = [u for u in uses if "--check" in u["flags"]]
        if plain:
            where = plain[0]["where"]
            if where.startswith("scripts/"):
                covered_by_guard.append(name)
            else:
                covered_by_test.append(name)
        elif seen.get(name):
            unproven.append(name)
    unaccounted = sorted(name for name in ci
                         if name not in local and name not in declared
                         and name not in covered_by_guard and name not in covered_by_test
                         and name not in unproven)
    return {"covered_by_guard": covered_by_guard, "covered_by_test": covered_by_test,
            "unproven": unproven, "unaccounted": unaccounted}


# The slices are matrix entries in the workflow, so the ranges are read from the matrix rather
# than from the run line: the run line carries ${{ matrix.from }}, not a number.
SLICE = re.compile(r"--from\s+(\d+)\s+--count\s+(\d+)")
MATRIX = re.compile(r"from:\s*(\d+)\s*\n\s*count:\s*(\d+)")
# The derived shape: a step that runs the planner, a matrix that takes the plan, and a run
# line that takes its range from the matrix. Any one of the three missing leaves a list that
# nobody keeps in step with the cases.
PLANNED = re.compile(r"check_generators_fail\.py\s+--plan\b[^\n]*")
SHARD = re.compile(r"--shard-size\s+(\d+)")
DERIVED = re.compile(r"fromJson\(\s*needs\.[A-Za-z0-9_.-]+\.outputs\.slices\s*\)")
MATRIX_RUN = re.compile(r"--from\s+\$\{\{\s*matrix\.slice\.from\s*\}\}\s+--count\s+"
                        r"\$\{\{\s*matrix\.slice\.count\s*\}\}")


def slice_coverage() -> list:
    """The generator cases the workflows run, checked against the cases the guard has.

    Two shapes are read, because the fault is the same in both: a list of slices that is not the list
    of cases. Typed by hand in the matrix, a slice that stops one case short - or a job deleted
    altogether - makes a green run cover cases nobody ran, and it does not appear as a skip, it
    appears as nothing. That is how case 45 was missed on 2 January: the matrix ended at 33-44 and a
    case had been added. The derived shape is the fix: the workflow runs
    `check_generators_fail.py --plan`, its matrix is `fromJson(needs.<job>.outputs.slices)` and its
    run line takes --from and --count from matrix.slice. Here the plan is computed from the guard's
    own CASES and compared with the cases, so there is no second list for a person to forget - and a
    workflow that plans and then runs a range of its own is reported, because that is the same gap
    wearing the fix's clothes.
    """
    import check_generators_fail  # the cases, from the guard that runs them

    total = len(check_generators_fail.CASES)
    if total < 1:
        return ["check_generators_fail lists no cases, so there is no set for the workflow's slices to "
                "cover and a green run would mean nothing was broken on purpose"]
    covered, where, problems = [], [], []
    for path in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.y*ml"))):
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        if "check_generators_fail.py" not in text:
            continue
        name = os.path.basename(path)
        planned = PLANNED.search(text)
        typed = list(MATRIX.finditer(text)) + list(SLICE.finditer(text))
        if planned:
            if not DERIVED.search(text):
                problems.append("%s runs the planner and its matrix does not take the slices from it "
                                "(no fromJson(needs.<job>.outputs.slices)), so the plan and the jobs are "
                                "two lists that drift apart" % name)
            if not MATRIX_RUN.search(text):
                problems.append("%s plans its slices and then runs a range of its own: the run line does "
                                "not take --from and --count from matrix.slice, so the plan covers cases "
                                "the job never runs" % name)
            shard_found = SHARD.search(planned.group(0))
            shard = int(shard_found.group(1)) if shard_found else check_generators_fail.DEFAULT_SHARD
            plan = check_generators_fail.plan_slices(shard=shard)
            covered.extend(number for one in plan["slices"]
                           for number in range(one["from"], one["from"] + one["count"]))
            where.append("%s: %d slice(s) of %d planned from the guard's own case list"
                         % (name, len(plan["slices"]), shard))
            if typed:
                problems.append("%s both plans its slices and types %d of them, so one of the two is "
                                "drift" % (name, len(typed)))
            continue
        for match in typed:
            start, count = int(match.group(1)), int(match.group(2))
            covered.extend(range(start, start + count))
            where.append("%s: %d-%d" % (name, start, start + count - 1))
    if not where and not problems:
        problems.append("no workflow runs scripts/check_generators_fail.py, so CI never proves that "
                        "any guard can fail")
        return problems
    expected = list(range(1, total + 1))
    missing = sorted(set(expected) - set(covered))
    twice = sorted(number for number in set(covered) if covered.count(number) > 1)
    beyond = sorted(number for number in set(covered) if number > total)
    if missing:
        problems.append("the workflow slices (%s) never run case(s) %s of %d, so CI is green over "
                        "cases nobody ran" % (", ".join(where), ", ".join(map(str, missing)), total))
    if twice:
        problems.append("the workflow slices (%s) run case(s) %s more than once, so the ranges are not "
                        "the set they claim to be" % (", ".join(where), ", ".join(map(str, twice))))
    if beyond:
        problems.append("the workflow slices (%s) name case(s) %s and the guard has %d, so the ranges "
                        "are stale" % (", ".join(where), ", ".join(map(str, beyond)), total))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    ci = ci_checks()
    local = local_checks()
    declared, unreadable = exceptions()
    if unreadable:
        print("ci parity: cannot decide - %s. Restore it with `git checkout scripts/check_all.json` and "
              "run this again; without it this guard cannot tell an undeclared check from a declared one."
              % unreadable)
        return 3
    seen = mentions()
    states = classify(ci, local, declared, seen)

    slices = slice_coverage()
    stale = sorted(name for name in declared
                   if name in local or name in states["covered_by_guard"]
                   or name in states["covered_by_test"])
    thin = sorted(name for name, why in declared.items() if len(str(why).strip()) < 20)

    report = {
        "ci_checks": len(ci),
        "run_by_the_runner": len([n for n in ci if n in local]),
        "covered_by_a_guard": states["covered_by_guard"],
        "covered_by_a_test": states["covered_by_test"],
        "unproven": states["unproven"],
        "declared": sorted(n for n in declared if n not in stale),
        "unaccounted": states["unaccounted"],
        "stale_declarations": stale,
        "declarations_without_a_reason": thin,
    }
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        print("CI runs %d check(s); the runner runs %d itself, %d through a guard, %d through a "
              "test; %d declared; %d unproven"
              % (report["ci_checks"], report["run_by_the_runner"],
                 len(report["covered_by_a_guard"]), len(report["covered_by_a_test"]),
                 len(report["declared"]), len(report["unproven"])))
        for name in report["covered_by_a_test"]:
            print("ok-by-test %s  run with --check from %s" % (name, seen[name][0]["where"]))
        for name in states["unproven"]:
            where = seen[name][0]
            print("UNPROVEN %s  invoked at %s with %s, not the --check CI runs; say whether it "
                  "is wired, or waived with the reason and what would settle it"
                  % (name, where["where"], ", ".join(where["flags"])), file=sys.stderr)
        for name in states["unaccounted"]:
            print("UNACCOUNTED %s  run by %s, not by scripts/check_all.py and not declared"
                  % (name, ", ".join(ci[name])), file=sys.stderr)
        for name in stale:
            print("STALE %s  is declared as unable to run locally, but something local runs it now"
                  % name, file=sys.stderr)
        for name in thin:
            print("THIN %s  is declared without a reason; a declaration that does not say what "
                  "is missing is the same as none" % name, file=sys.stderr)
    for problem in slices:
        print("SLICES %s" % problem, file=sys.stderr)
    return 1 if (states["unaccounted"] or states["unproven"] or stale or thin or slices) else 0


if __name__ == "__main__":
    raise SystemExit(main())
