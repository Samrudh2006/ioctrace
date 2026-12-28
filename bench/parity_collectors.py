#!/usr/bin/env python3
"""The page and the command line collect the same fields from the same answers.

The page carries its own copy of every collector that can run in a browser, in
collect.js. Two copies of the same logic drift, and this repository has watched it
happen twice in one night: the DNS collector's negative answer, and the four
wrong-shape readings. Each time the fix had to be made twice, and only because
somebody remembered the other copy existed.

This runs both copies over one scenario file - a list of canned HTTP answers - and
compares what they recorded. A field only one side records, or the same field with
two different values, fails.

    python3 bench/parity_collectors.py [scenario.json]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SCENARIO = os.path.join(ROOT, "bench", "scenario-collectors.json")


def run(cmd) -> list:
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("snapshot failed: %s\n%s\n%s" % (" ".join(cmd), out.stdout[-2000:], out.stderr[-2000:]))
    return json.loads(out.stdout)


SHAPES = ("captured", "invented")


def check_routes(scenario: dict) -> list:
    """No route may be shadowed by an earlier one.

    A case's answers are matched by substring, in order, so a route whose match *contains*
    an earlier route's match can never be reached: the earlier route catches every URL the
    later one would. (The other direction is fine - "type=AAAA" does not contain "type=A"
    as a URL does.) This is not hypothetical:
    the SERVFAIL case first listed "type=A" before "type=AAAA", so the AAAA query was
    answered by the A route, the AAAA answer was never read, and both copies agreed on the
    wrong body - parity reported success on a case that was not testing what it said.
    """
    problems = []
    for case in scenario.get("cases", []):
        routes = case.get("routes", [])
        for index, route in enumerate(routes):
            match = route.get("match", "")
            for earlier in routes[:index]:
                if earlier.get("match") and earlier["match"] in match:
                    problems.append(
                        "%s: the route %r can never be reached, because the earlier route %r "
                        "matches every URL it would" % (case["indicator"], match, earlier.get("match")))
                    break
    return problems


def check_captures(scenario: dict) -> list:
    """Every case says whether it is an observation or an invention, and is held to it.

    A canned body is an invention; a captured one is an observation, and the difference
    matters when someone reads a green run as evidence about real traffic. So each case
    declares its shape: "captured" cases must match the capture file they name, and
    "invented" ones must say what they model and must not name a capture. A case with no
    shape at all is a problem, because an unlabelled case reads as whichever the reader
    assumes.
    """
    problems = []
    for case in scenario.get("cases", []):
        shape = case.get("shape")
        if shape not in SHAPES:
            problems.append("%s: the case does not say whether it is captured or invented"
                            % case["indicator"])
            continue
        if shape == "invented":
            if case.get("capture"):
                problems.append("%s: an invented case names a capture file" % case["indicator"])
            if not case.get("models"):
                problems.append("%s: an invented case does not say what it models" % case["indicator"])
            continue
        where = case.get("capture")
        if not where:
            problems.append("%s: a captured case names no capture file" % case["indicator"])
            continue
        path = os.path.join(ROOT, where)
        try:
            with open(path, encoding="utf-8") as fh:
                capture = json.load(fh)
        except OSError:
            problems.append("%s: the case names a capture that does not exist: %s" % (case["indicator"], where))
            continue
        if case["indicator"] not in capture.get("source_url", ""):
            problems.append("%s: the capture was taken for a different name" % case["indicator"])
        if not case.get("capture"):
            continue
        routes = [r for r in case.get("routes", []) if r.get("status", 200) >= 400]
        if not routes:
            problems.append("%s: the case claims a capture but has no refusing route" % case["indicator"])
        for route in routes:
            if route.get("status") != capture.get("status"):
                problems.append("%s: the case says HTTP %s and the capture says %s"
                                % (case["indicator"], route.get("status"), capture.get("status")))
            if route.get("body") != capture.get("body"):
                problems.append("%s: the case's body is not the captured body" % case["indicator"])
    for case in scenario.get("cases", []):
        for source, where in (case.get("captures") or {}).items():
            path = os.path.join(ROOT, where)
            try:
                with open(path, encoding="utf-8") as fh:
                    capture = json.load(fh)
            except OSError:
                problems.append("%s: %s names a capture that does not exist: %s"
                                % (case["indicator"], source, where))
                continue
            for captured in capture.get("responses", {}).values():
                url = captured.get("url", "")
                candidates = [r for r in case.get("routes", []) if r.get("match", "\0") in url]
                # The longest match wins, the same rule the case's own lookup uses: "type=A"
                # is a substring of "type=AAAA", so first-match would compare the A answer
                # against the AAAA capture and call a correct case wrong.
                route = max(candidates, key=lambda r: len(r["match"])) if candidates else None
                if route is None:
                    problems.append("%s: the capture has an answer for %s that the case does not route"
                                    % (case["indicator"], captured.get("url")))
                elif route.get("body") != captured.get("body") or route.get("status", 200) != captured.get("status", 200):
                    problems.append("%s: the case's %s route is not the captured answer"
                                    % (case["indicator"], source))
    return problems


def compare(py: list, js: list, scenario: dict) -> list:
    problems = check_routes(scenario) + check_captures(scenario)
    by_indicator_js = {case["indicator"]: case for case in js}
    expected = {case["indicator"]: case.get("expect_fields", []) for case in scenario.get("cases", [])}
    expected_errors = {case["indicator"]: case.get("expect_errors", []) for case in scenario.get("cases", [])}
    for case in py:
        other = by_indicator_js.get(case["indicator"])
        if other is None:
            problems.append("%s: the page recorded nothing for this indicator" % case["indicator"])
            continue
        where = case["indicator"]
        for key in sorted(set(case["fields"]) | set(other["fields"])):
            if key not in other["fields"]:
                problems.append("%s: %s is recorded by the command line only (%r)"
                                % (where, key, case["fields"][key]))
            elif key not in case["fields"]:
                problems.append("%s: %s is recorded by the page only (%r)"
                                % (where, key, other["fields"][key]))
            elif case["fields"][key] != other["fields"][key]:
                problems.append("%s: %s differs - command line %r, page %r"
                                % (where, key, case["fields"][key], other["fields"][key]))
        # A scenario that quietly stopped exercising a collector would pass this
        # comparison on nothing: both sides would agree because both recorded
        # nothing. Every case names the fields it must produce, and they have to be
        # there on both sides.
        for key in expected.get(where, []):
            if key not in case["fields"]:
                problems.append("%s: the scenario expects %s and the command line did not record it"
                                % (where, key))
            if key not in other["fields"]:
                problems.append("%s: the scenario expects %s and the page did not record it"
                                % (where, key))
        for source in expected_errors.get(where, []):
            if source not in case["errors"]:
                problems.append("%s: the scenario expects %s to fail and the command line did not record it"
                                % (where, source))
            if source not in other["errors"]:
                problems.append("%s: the scenario expects %s to fail and the page did not record it"
                                % (where, source))
        for source in sorted(set(case.get("error_text", {})) & set(other.get("error_text", {}))):
            if case["error_text"][source] != other["error_text"][source]:
                problems.append("%s: %s fails with different words - command line %r, page %r"
                                % (where, source, case["error_text"][source],
                                   other["error_text"][source]))
        if case["errors"] != other["errors"]:
            problems.append("%s: the failed sources differ - command line %s, page %s"
                            % (where, case["errors"], other["errors"]))
    for case in js:
        if case["indicator"] not in {c["indicator"] for c in py}:
            problems.append("%s: the command line recorded nothing for this indicator" % case["indicator"])
    return problems


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SCENARIO
    with open(path, encoding="utf-8") as fh:
        scenario = json.load(fh)
    py = run([sys.executable, os.path.join("bench", "collect_snapshot.py"), path])
    js = run(["node", os.path.join("bench", "collect_snapshot.js"), path])
    problems = compare(py, js, scenario)
    for problem in problems:
        print("DIVERGES %s" % problem)
    total = sum(len(case["fields"]) for case in py)
    if problems:
        print("%d divergence(s) across %d cases and %d command line fields" % (len(problems), len(py), total))
        return 1
    print("parity: %d cases, %d fields, identical in the page and the command line" % (len(py), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
