#!/usr/bin/env python3
"""Every limit the README states names the test or guard that makes it true.

The README's limits were prose and nothing behind them. Each now names its evidence, and this fails if a
named test stops existing or a named script is deleted - which is how a limit quietly becomes an assertion
again. Adapted from chainfish's check_limits_backed.py (7ecdc50) for this repository: the suite is a
directory rather than one file, the evidence may be a guard script as well as a test, and one limit is
stated as untested with what a test would have to do. Accepting a guard script is a fact about this
repository - most of its claims are held by a guard that drives the page in a browser, and a unit test that
does not drive the page would be the weaker thing - and it is not a general rule: where the tests are the
evidence, a script in the Held-by cell is a name that proves less than a test would.

    python3 scripts/check_limits_backed.py
    python3 scripts/check_limits_backed.py --self-test

What it does not do: it proves the named test exists, not that the test asserts anything. A test can exist,
be named correctly and pass vacuously. Naming the narrowest test and reading its assertion when the row is
added is a human step, and this says so rather than pretending otherwise.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
SUITE = os.path.join(ROOT, "tests")

HEADING = "## Honest limits"
TABLE_LEAD = "**How each of these is checked.**"
UNTESTED = "untested"
# adoption 2026-12-30: one limit has no test and says what a test would have to do. Each one that lands
# lowers this number by a commit, so the direction is on the record rather than in someone's intent.
MAX_UNTESTED = 1

BACKTICK = re.compile(r"`([^`]+)`")


def suite_text() -> str:
    parts = []
    for path in sorted(glob.glob(os.path.join(SUITE, "*.py"))):
        with open(path, encoding="utf-8") as fh:
            parts.append(fh.read())
    return "\n".join(parts)


def section(readme: str) -> tuple:
    """The bullets under the heading, and the table rows under the lead sentence."""
    if HEADING not in readme:
        return None, None
    body = readme.split(HEADING, 1)[1]
    body = body.split("\n## ", 1)[0]
    bullets = [line for line in body.splitlines() if line.strip().startswith("- ")]
    if TABLE_LEAD not in body:
        return bullets, None
    after = body.split(TABLE_LEAD, 1)[1]
    rows = []
    for line in after.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            if rows:
                break
            continue
        if set(stripped) <= set("|-: "):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2 or cells[0].lower() == "limit":
            continue
        rows.append((cells[0], cells[1]))
    return bullets, rows


def problems(readme: str, suite: str) -> list:
    bullets, rows = section(readme)
    if bullets is None:
        return ["the README has no %r section, so no limit is mapped to anything" % HEADING.strip("# ")]
    if not bullets:
        return ["%r states no limit, so there is nothing this check could hold" % HEADING.strip("# ")]
    if rows is None:
        return ["the limits section has no %r table, so no limit names its evidence" % TABLE_LEAD.strip("*")]
    out = []
    if len(rows) < len(bullets):
        out.append("%d limit(s) and %d row(s) in the table: a limit with no row is a sentence with nothing "
                   "behind it" % (len(bullets), len(rows)))
    for limit, held in rows:
        names = BACKTICK.findall(held)
        if held.lower().startswith(UNTESTED):
            if names:
                out.append("%r is marked untested and also names %s: it is one or the other"
                           % (limit, ", ".join(names)))
            continue
        if not names:
            out.append("%r names no test and no script; the cell reads %r" % (limit, held[:80]))
            continue
        for name in names:
            if name.endswith(".py"):
                if not os.path.exists(os.path.join(ROOT, name)):
                    out.append("%r names %s, which is not in this repository" % (limit, name))
            elif name.startswith("test_"):
                if not re.search(r"def %s\s*\(" % re.escape(name), suite):
                    out.append("%r names the test %s, which no file in tests/ defines" % (limit, name))
            else:
                out.append("%r names %r, which is neither a test nor a script path" % (limit, name))
    return out


def counts(readme: str) -> tuple:
    _bullets, rows = section(readme)
    rows = rows or []
    untested = sum(1 for _limit, held in rows if held.lower().startswith(UNTESTED))
    return len(rows), len(rows) - untested, untested


def self_test() -> int:
    with open(README, encoding="utf-8") as fh:
        readme = fh.read()
    suite = suite_text()
    found = problems(readme, suite)
    if found:
        for problem in found:
            print("FAIL " + problem, file=sys.stderr)
        print("self-test: the committed mapping does not pass, so there is nothing to mutate", file=sys.stderr)
        return 1
    _rows, _held, untested = counts(readme)
    if untested > MAX_UNTESTED:
        print("self-test: %d untested limit(s) and the ceiling is %d" % (untested, MAX_UNTESTED),
              file=sys.stderr)
        return 1
    rejected = 0
    for label, mutated, needle in (
            ("a test that does not exist",
             readme.replace("`test_field_requires_source`", "`test_a_test_that_does_not_exist`", 1),
             "test_a_test_that_does_not_exist"),
            ("a script that does not exist",
             # The cell as the table writes it, not the first mention of that script in the README:
             # the first attempt replaced a prose mention and the table kept the real name, so the
             # mutation changed nothing the check reads and the self-test reported a false acceptance.
             readme.replace("| `scripts/check_bounds.py` |",
                            "| `scripts/check_a_script_that_does_not_exist.py` |", 1),
             "check_a_script_that_does_not_exist.py")):
        if mutated == readme:
            print("self-test: the mutation %s changed nothing, so the case proves nothing" % label,
                  file=sys.stderr)
            return 1
        reasons = problems(mutated, suite)
        if not reasons:
            print("self-test: the check ACCEPTED %s, so a name can stop existing unnoticed" % label,
                  file=sys.stderr)
            return 1
        if not any(needle in reason for reason in reasons):
            print("self-test: the check rejected %s but did not name %s; it failed for another reason: %s"
                  % (label, needle, reasons[0]), file=sys.stderr)
            return 1
        rejected += 1
    print("self-test: the committed mapping passes, and %d mutation(s) - a missing test and a missing "
          "script - are rejected naming the missing name" % rejected)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true",
                        help="require the committed mapping to pass and two mutations to be rejected")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    with open(README, encoding="utf-8") as fh:
        readme = fh.read()
    found = problems(readme, suite_text())
    rows, held, untested = counts(readme)
    if found:
        for problem in found:
            print("FAIL " + problem, file=sys.stderr)
        print("LIMITS: %d problem(s) across %d row(s)" % (len(found), rows), file=sys.stderr)
        return 1
    if untested > MAX_UNTESTED:
        print("FAIL %d limit(s) are untested and the ceiling is %d; either write the test or reword the "
              "limit to what is true" % (untested, MAX_UNTESTED), file=sys.stderr)
        return 1
    print("limits: %d claim(s), %d held, %d untested (max %d) - every named test is defined in tests/ and "
          "every named script is on disk" % (rows, held, untested, MAX_UNTESTED))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
