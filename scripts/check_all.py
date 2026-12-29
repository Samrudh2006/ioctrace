#!/usr/bin/env python3
"""One command that runs every guard this repository actually has.

Enumerated, not listed: any scripts/check_*.py is run, any scripts/render_*.py
that knows a --check mode is run in it, and the test suite is run. A guard added
tomorrow is picked up without touching this file.

    python3 scripts/check_all.py            # run everything, exit non-zero on drift
    python3 scripts/check_all.py --self-test  # prove each guard fails on a broken number

The self-test matters more than the run: a guard that cannot fail is a script
that prints OK. It copies the page, breaks a number in the copy, and requires the
guard to reject it.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "scripts", "check_all.json")
GUARD_DIRS = [d for d in ("scripts", "bench") if os.path.isdir(os.path.join(ROOT, d))]


def _python_files(pattern: str) -> list:
    found = []
    for folder in GUARD_DIRS:
        found += glob.glob(os.path.join(ROOT, folder, pattern))
    return sorted(found)


def _run(path: str, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, path] + list(extra), cwd=ROOT,
                          capture_output=True, text=True)


def _supports(path: str, flag: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            return flag in fh.read()
    except OSError:
        return False


def guards() -> list:
    """Every check script, plus every renderer that can verify without writing."""
    found = [(p, []) for p in _python_files("check_*.py") if not p.endswith("check_all.py")]
    # A builder that answers --check is a check, wherever it lives and whatever it is
    # called: soc-suite's lane found six CI checks that ran build_*.py --check while the
    # runner enumerated only render_*.py, so a local run printed "all guards pass" and
    # meant twenty-one of twenty-seven. scripts/check_ci_parity.py compares the two lists.
    for pattern in ("render_*.py", "build_*.py"):
        for path in _python_files(pattern):
            if _supports(path, "--check"):
                found.append((path, ["--check"]))
    return found


# Guards that cannot run in a bare sweep, and why. Naming them is the point: a guard that is
# enumerated but never runs must say so, or the green line reads as coverage of something
# nobody ran.
SKIP_WITH_REASON = {
    "scripts/check_staged.py":
        "a pre-commit hook, not a sweep: it compares every file a commit would carry against "
        "HEAD's blob, so on a clean tree it has nothing to compare and says so. It runs from "
        ".githooks/pre-commit (enable with: git config core.hooksPath .githooks), and by hand "
        "as scripts/check_staged.py --intends-all.",
}


def _floor() -> int:
    """The number of broken figures the self-test must reject in this repository.

    Written down rather than assumed: a guard that narrows quietly would otherwise
    keep printing a ratio nobody reads. Widening a guard is rewarded, narrowing it
    turns the self-test red.
    """
    try:
        with open(CONFIG, encoding="utf-8") as fh:
            return int(json.load(fh).get("self_test_floor", 1))
    except (OSError, ValueError):
        return 1


def _tree_state() -> str:
    try:
        return subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                              capture_output=True, text=True).stdout
    except OSError:
        return ""


def _guard_floor() -> int:
    """How many guards must be enumerated for a green run.

    check_all finds guards by glob, which is how a guard added tomorrow is picked up
    without touching this file - and also how a guard that is deleted or renamed
    stops running while "all guards pass" still prints. The floor is the other half:
    raising it is welcome, lowering it is a red build.
    """
    try:
        with open(CONFIG, encoding="utf-8") as fh:
            return int(json.load(fh).get("guard_floor", 1))
    except (OSError, ValueError):
        return 1


def run_all(verbose: bool = True) -> int:
    failures = 0
    before = _tree_state()
    enumerated = guards()
    floor = _guard_floor()
    if len(enumerated) < floor:
        failures += 1
        print("FAIL only %d guard(s) are enumerated and the floor is %d: a guard that is deleted or "
              "renamed stops being run, and the summary line would still say every guard passed"
              % (len(enumerated), floor), file=sys.stderr)
    for path, extra in enumerated:
        name = os.path.relpath(path, ROOT)
        if name in SKIP_WITH_REASON:
            print("skip %s  %s" % (name, SKIP_WITH_REASON[name]))
            continue
        result = _run(path, *extra)
        if result.returncode != 0 and "the following arguments are required" in result.stderr:
            # a guard that needs a fixture or a run directory cannot be called
            # blind; say so instead of pretending it passed or failed
            print("skip %s  needs arguments of its own" % name)
            continue
        if result.returncode != 0:
            failures += 1
            print("FAIL %s" % name, file=sys.stderr)
            for line in (result.stdout + result.stderr).strip().splitlines()[-6:]:
                print("     " + line, file=sys.stderr)
        elif verbose:
            tail = (result.stdout or result.stderr).strip().splitlines()
            print("ok   %s%s" % (name, ("  " + tail[-1]) if tail else ""))
    tests = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                           cwd=ROOT, capture_output=True, text=True)
    if tests.returncode != 0:
        failures += 1
        print("FAIL the test suite", file=sys.stderr)
        for line in (tests.stderr or tests.stdout).strip().splitlines()[-8:]:
            print("     " + line, file=sys.stderr)
    elif verbose:
        ran = re.search(r"Ran (\d+) test", tests.stderr or "")
        print("ok   the test suite  %s tests" % (ran.group(1) if ran else ""))
    after = _tree_state()
    if after != before:
        changed = sorted({line[3:] for line in after.splitlines()} -
                         {line[3:] for line in before.splitlines()})
        print("\nnote: running the guards rewrote %d file(s): %s"
              % (len(changed), ", ".join(changed[:5])), file=sys.stderr)
    if failures:
        print("\n%d guard(s) failed" % failures, file=sys.stderr)
        return 1
    print("\nall guards pass (%d guards enumerated, floor %d)" % (len(enumerated), floor))
    return 0


def _visible_numbers(page: str, limit: int = 8) -> list:
    text = re.sub(r"<script\b.*?</script>", " ", page, flags=re.S | re.I)
    text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    seen, out = set(), []
    for match in re.finditer(r"(?<![\w.])(\d{1,4})(?![\w])", text):
        figure = match.group(1)
        if figure in seen:
            continue
        seen.add(figure)
        out.append(figure)
        if len(out) >= limit:
            break
    return out


def _checked_figures(page: str, limit: int = 8) -> list:
    """Where a page guard's figures are written: the two halves of every "N of M".

    _visible_numbers is the wrong list for the copy route. It takes the first eight
    distinct numbers in the visible text, which are mostly values the page displays but
    no guard checks - a fetch time, an ASN, an HTTP status - so breaking them proves
    nothing and the run reports "0 of 8 broken numbers rejected".

    These are offsets, not values: the same number can appear in a table cell and in the
    claim a guard reads, and breaking the first textual occurrence of a value broke a
    cell instead of the claim. Each offset is the end of one half of one "N of M", which
    is the place a guard is responsible for.
    """
    out = []
    for match in re.finditer(r"\b(\d{1,6}) of (\d{1,6})\b", page):
        out.append(match.start(1) + len(match.group(1)))
        out.append(match.start(2) + len(match.group(2)))
        if len(out) >= limit:
            break
    return out[:limit]


def _break_at(page: str, offset: int) -> str:
    """Append a digit at the end of the number that ends at `offset`."""
    return page[:offset] + "9" + page[offset:]


def _break(page: str, figure: str) -> str:
    """Append a digit to the first place that figure is written in the markup."""
    at = page.find(">" + figure)
    insert = at + 1 + len(figure) if at != -1 else page.find(figure) + len(figure)
    return page[:insert] + "9" + page[insert:]


def self_test() -> int:
    """Prove the guards can fail: break a number, and require at least one to reject it.

    Two routes. A guard that takes --page is pointed at a broken copy. A repository
    whose guard reads the page at its own path is tested by breaking the real page
    for the length of one run and putting it back in a finally block.
    """
    page = os.path.join(ROOT, "docs", "index.html")
    if not os.path.exists(page):
        page = os.path.join(ROOT, "index.html")
    if not os.path.exists(page):
        print("no page to break", file=sys.stderr)
        return 1
    with open(page, encoding="utf-8") as fh:
        original = fh.read()
    _tree_state_before_self_test = _tree_state()
    figures = _checked_figures(original)
    if not figures:
        figures = _visible_numbers(original)
    if not figures:
        print("no number in the visible text to break", file=sys.stderr)
        return 1

    page_guards = [p for p, _ in guards() if _supports(p, "--page")]
    if not page_guards:
        # There used to be a fallback here: break the real page, run the guards, put it
        # back in a finally. It corrupted this repository's working tree when the run was
        # interrupted - SIGTERM does not run a finally - leaving index.html with a
        # mangled figure and README with a wrong test count, and a later completed run
        # then treated that corrupted file as its own "original" and restored it, saying
        # "page restored". Breaking a tracked file to prove a guard can fail is not worth
        # a page that can be published wrong, so the fallback is gone: a guard that can
        # be pointed at a copy is required, and if there is none the self-test says so.
        print("FAIL no guard accepts --page, so there is nothing the self-test can break "
              "without writing to a tracked file", file=sys.stderr)
        return 1

    caught = 0
    for figure in figures:
        broken_path = os.path.join(tempfile.mkdtemp(), "index.html")
        with open(broken_path, "w", encoding="utf-8") as fh:
            fh.write(_break_at(original, figure))
        rejected = any(_run(p, "--page", broken_path).returncode != 0 for p in page_guards)
        shutil.rmtree(os.path.dirname(broken_path), ignore_errors=True)
        if rejected:
            caught += 1
    floor = _floor()
    print("%s %d of %d broken numbers rejected by a page guard (floor %d)"
          % ("ok  " if caught >= floor else "FAIL", caught, len(figures), floor))
    if caught < floor:
        return 1
    if _tree_state() != _tree_state_before_self_test:
        print("FAIL the self-test changed the working tree: it must only ever break a copy",
              file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true",
                        help="prove every page guard fails when a number is broken")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    return run_all(verbose=not args.quiet)


if __name__ == "__main__":
    sys.exit(main())
