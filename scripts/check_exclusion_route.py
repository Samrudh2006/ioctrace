#!/usr/bin/env python3
"""Every guard excluded from a profile runs somewhere, and the route names the workflow that runs it.

An exclusion in `scripts/check_all.json` says a guard cannot run in the build and names the route it
runs by instead. A route is prose, and prose can describe a habit that sounds like a mechanism: the
check_live exclusion read "the local runner and the deploy verification after each push" while nothing
in the repository ran it after a deploy at all - cross-platform.yml runs `check_all --profile ci`,
which is the profile that excludes it. The sentence was true of what a person intended to do and false
of what the repository does.

So a route has to name a workflow file, that file has to exist, and it has to run the guard. This
check fails when the workflow is deleted or stops naming the guard, which makes the exclusion prove
itself on every run instead of promising something on the day it was written.

    python3 scripts/check_exclusion_route.py
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "scripts", "check_all.json")
WORKFLOW_FOLDER = os.path.join(".github", "workflows")
WORKFLOW = re.compile(r"\.github/workflows/([\w.-]+\.ya?ml)")


def read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def examine(config: dict, root: str) -> tuple[list[str], int]:
    """Problems with the exclusion routes, and how many exclusions were examined."""
    problems: list[str] = []
    profiles = config.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        return (["scripts/check_all.json declares no profiles, so no exclusion route can be checked "
                 "and this is not a pass"], 0)
    examined = 0
    for profile_name, profile in sorted(profiles.items()):
        # A profile that misspells "exclude" used to pass this guard with nothing examined: the
        # exclusions vanished, no route was checked, and the pass line said "0 exclusion(s), each with
        # a reason". A probe on 30 Dec renamed the key and got exactly that. An unknown key is a
        # problem, because the only thing this file can mean by a key it does not read is a typo.
        unknown = sorted(set(profile or {}) - {"exclude", "note"})
        if unknown:
            problems.append("profile %r: %s %s not a key this guard reads, so anything meant by it is "
                            "not being checked"
                            % (profile_name, ", ".join(repr(k) for k in unknown),
                               "is" if len(unknown) == 1 else "are"))
        exclusions = (profile or {}).get("exclude") or []
        if not isinstance(exclusions, list):
            problems.append("profile %r: exclude is %s, not a list" % (profile_name,
                                                                       type(exclusions).__name__))
            continue
        for entry in exclusions:
            examined += 1
            guard = (entry or {}).get("guard") or ""
            label = "%s: %s" % (profile_name, guard or "(no guard named)")
            if not guard:
                problems.append("%s - the exclusion names no guard" % label)
                continue
            if not os.path.exists(os.path.join(root, guard)):
                problems.append("%s - the exclusion names a guard the tree does not have" % label)
            reason = ((entry or {}).get("reason") or "").strip()
            if not reason:
                problems.append("%s - the exclusion gives no reason, so nobody can judge it" % label)
            route = ((entry or {}).get("route") or "").strip()
            if not route:
                problems.append("%s - the exclusion names no route" % label)
                continue
            named = WORKFLOW.findall(route)
            if not named:
                problems.append("%s - the route names no workflow under %s, so it is a habit rather "
                                "than a mechanism" % (label, WORKFLOW_FOLDER))
                continue
            # Every workflow the route names has to exist and has to run the guard. A route that
            # names two and only one of them runs it is a route with a stale half: delete the half
            # that works and the other is still there to read as coverage.
            for workflow in named:
                text = read(os.path.join(root, WORKFLOW_FOLDER, workflow))
                if text is None:
                    problems.append("%s - the route names %s and that workflow does not exist"
                                    % (label, workflow))
                    continue
                if not (os.path.basename(guard) in text or guard in text):
                    problems.append("%s - the route names %s and it does not run this guard"
                                    % (label, workflow))
    return problems, examined


def main() -> int:
    raw = read(CONFIG)
    if raw is None:
        # 3, not 2: 2 is a usage error and nothing but argparse, and a missing registry is not a
        # mistyped command line - it is a question this guard cannot answer. The fleet rule is
        # 0 verified, 1 the thing is wrong, 2 usage, 3 cannot decide, and a caller that retries tests
        # for 3.
        print("exclusion routes: cannot decide - scripts/check_all.json is missing, so no exclusion "
              "route can be checked and this is not a pass. Restore it with `git checkout "
              "scripts/check_all.json` and run this again.", file=sys.stderr)
        return 3
    try:
        config = json.loads(raw)
    except ValueError as exc:
        print("exclusion routes: cannot decide - scripts/check_all.json is not JSON: %s. Restore it "
              "with `git checkout scripts/check_all.json` and run this again." % exc, file=sys.stderr)
        return 3
    problems, examined = examine(config, ROOT)
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("EXCLUSION ROUTES: %d problem(s) across %d exclusion(s)" % (len(problems), examined),
              file=sys.stderr)
        return 1
    profiles = config.get("profiles") or {}
    print("exclusion routes: %d exclusion(s) in %d profile(s), each with a reason and a workflow under "
          "%s that exists and runs the guard" % (examined, len(profiles), WORKFLOW_FOLDER))
    return 0


if __name__ == "__main__":
    sys.exit(main())
