"""Keep the test count in the README true.

The README states how many tests this repository has. This collects them the way
CI runs them - `python3 -m unittest discover -s tests`, which is the command the
README itself prints - and fails when the two disagree. It deliberately does not
use pytest: a guard that collects with a different runner than CI uses fails on
a difference that is not drift.

    python3 scripts/check_test_count.py           # check
    python3 scripts/check_test_count.py --write   # update the README
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import atomic_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
FACTS = os.path.join(ROOT, "FACTS.md")
RAN = re.compile(r"Ran (\d+) tests?")
# The number only: the lookarounds pin where it sits, so a match is the digits
# and --write replaces exactly those digits and nothing around them.
PATTERN = re.compile(r'''(?<=# )\d+(?= tests, no network)''')


# Every place the README states the count, not one of them: a second mention added
# in prose is exactly how the number drifts while a presence check keeps passing.
EVERY_COPY = re.compile(r"\b(\d+) tests\b")

# The badge at the top states the same number twice - in its alt text and in its image
# URL - and neither is prose, so neither was checked. On 28 Dec it read "tests: 24"
# while the suite ran 116: the first thing a reader sees, ten releases out of date, with
# no guard looking at it.
BADGE_ALT = re.compile(r'(?<=alt="tests: )\d+(?=")')
BADGE_URL = re.compile(r"(?<=badge/tests-)\d+(?=-)")

# The landing page's rebuild card states the same count in a tag beside the command that
# runs the suite: "rebuild every number offline tests: 20" over a block whose last line is
# `python3 -m unittest discover -s tests -v`. It said 20 while the suite ran 255 - the
# number a visitor reads before running anything, wrong by 235, on the page that is the
# project's front door. The badge above was the same defect one release earlier.
PAGE = os.path.join(ROOT, "index.html")
PAGE_TAG = re.compile(r"(?<=offline tests: )\d+")


def page_is_stale(page_text: str, count: int) -> bool:
    """Whether the landing page still states a count other than the one the suite runs.

    Until 30 Dec the `--write` path asked this question with `.group(1)` on a lookbehind pattern
    that has no capture group, so the branch that verifies the rewriter's own output raised
    IndexError the first time the page was actually stale - the verification had never run. The
    question is one expression with one definition now, and a test calls it with a stale page.
    """
    found = PAGE_TAG.search(page_text)
    return bool(found) and int(found.group(0)) != count


def copies(text: str) -> list:
    return ([int(n) for n in EVERY_COPY.findall(text)]
            + [int(n) for n in BADGE_ALT.findall(text)]
            + [int(n) for n in BADGE_URL.findall(text)])


COUNTS = os.path.join(ROOT, "results", "test_counts.json")


def source_hash() -> str:
    """A hash of everything that decides which tests are collected, so the suite can be skipped.

    What it covers, so the next person can tell whether it still holds: every `.py` file under `tests/`,
    by relative path and bytes - the whole tree, not a list of known files, because a cache that names
    its inputs is a cache that misses the file a lane adds - plus the files that change discovery
    (`pyproject.toml`, `setup.cfg`, `tox.ini`, `pytest.ini`, `conftest.py` at the root), plus the
    interpreter's major.minor.

    What it leaves out, and why: `tests/browser/*.html`, which `scripts/stamp_assets.py` rewrites on
    every landing. Those are fixtures the guards load, not modules discovery collects, so they cannot
    change the count - and hashing them made the record miss on every landing, which is the fault this
    whole change exists to remove, wearing the fix's clothes. The interpreter is in there because a test defined inside a version
    check collects on one leg of the matrix and not another, and a number recorded on 3.10 must not be
    trusted on 3.13.

    What it does not cover, and what would make it wrong: a test whose count depends on an environment
    variable, a file outside `tests/` that a test imports to decide what to define, or a package that
    is installed differently between legs. None of those is true today; the day one is, this hash has
    to cover it rather than be trusted.
    """
    digest = hashlib.sha256()
    digest.update(("python %d.%d\n" % sys.version_info[:2]).encode())
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "tests")):
        dirnames[:] = sorted(name for name in dirnames if name != "__pycache__")
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, ROOT)
            if not name.endswith(".py") or rel.startswith(os.path.join("tests", "browser") + os.sep):
                continue
            digest.update(rel.encode() + b"\0")
            with open(path, "rb") as handle:
                digest.update(hashlib.sha256(handle.read()).digest())
    for name in ("pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini", "conftest.py"):
        path = os.path.join(ROOT, name)
        if os.path.exists(path):
            digest.update(name.encode() + b"\0")
            with open(path, "rb") as handle:
                digest.update(hashlib.sha256(handle.read()).digest())
    return digest.hexdigest()


def recorded_count() -> int | None:
    """The count recorded with the hash of the tree it was collected from, or None."""
    try:
        with open(COUNTS, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    block = payload.get("collected") if isinstance(payload, dict) else None
    if not isinstance(block, dict) or block.get("source_hash") != source_hash():
        return None
    count = block.get("count")
    return count if isinstance(count, int) else None


def record(count: int) -> None:
    """Write the count and the hash of the tree it was collected from, if they are not already there."""
    try:
        with open(COUNTS, encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            payload = {}
    except (OSError, ValueError):
        payload = {}
    payload["collected"] = {"count": count, "source_hash": source_hash()}
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if os.path.exists(COUNTS):
        with open(COUNTS, encoding="utf-8") as handle:
            if handle.read() == text:
                return
    atomic_io.write_text(COUNTS, text)


def counted_by_running() -> int:
    """How many tests the runner runs - the authority the loader's number is checked against.

    This is the number CI's own suite produces, read from the runner's own line, and it costs the whole
    suite: 100 seconds and more on this box. Nothing on the fast path calls it. `--ran` does, and the
    nightly workflow runs `--ran`, so the equivalence is proved on the suite that keeps changing rather
    than only on the two-test fixture the test builds.
    """
    run = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT, capture_output=True, text=True)
    match = RAN.search(run.stderr) or RAN.search(run.stdout)
    if not match:
        sys.stderr.write(run.stdout[-2000:] + run.stderr[-2000:])
        raise SystemExit("could not read a test count from unittest discover")
    return int(match.group(1))


def counted_by_loading() -> int:
    """How many tests discovery collects, without running one of them.

    The runner executes 744 tests to print the number; the loader imports the same modules, applies the
    same `test*.py` rule and returns the same number without executing a test. Measured on 2 January:
    the runner did not finish inside a 100-second window, the loader answered in 0 to 33 seconds
    depending on the page cache, and both said 744.

    Its limit is the thing to keep in view, and it is why the words in the pass line are "collects":
    this is a property of discovery, not of execution. A test file that discovery stops seeing takes both
    numbers quiet together, so this can say "744 collected" and cannot say "744 ran". `--ran` is what
    says the second thing.
    """
    code = ("import unittest\n"
            "print(unittest.TestLoader().discover('tests').countTestCases())\n")
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    lines = (run.stdout or "").strip().splitlines()
    if run.returncode != 0 or not lines or not lines[-1].strip().isdigit():
        sys.stderr.write(run.stdout[-2000:] + run.stderr[-2000:])
        raise SystemExit("could not read a collected test count from unittest's loader")
    return int(lines[-1])


def verify_ran() -> int:
    """Run the suite and require the runner's number to be the loader's number.

    Two counts that disagree mean one of them is wrong about what the suite is, and either way the
    published number is not trustworthy until someone looks. It is deliberately not part of the gate: it
    costs the whole suite, and the nightly job is where that belongs.
    """
    running = counted_by_running()
    loading = counted_by_loading()
    if running != loading:
        print("test count: the runner ran %d test(s) and discovery collected %d, so the number this "
              "repository publishes is not one both agree on" % (running, loading), file=sys.stderr)
        return 1
    print("test count: the runner ran %d test(s) and discovery collected %d, and they are the same number"
          % (running, loading))
    return 0


def collected(refresh: bool = False) -> int:
    """The number of tests the suite runs, from the record when the tests cannot have changed.

    Running the suite costs over 100 seconds here and the whole rest of the regeneration chain costs
    under 2, so a landing spent almost all of its gate re-measuring a number that moves only when the
    tests do. The record is used only when the hash of the tree it was collected from still matches, and
    a miss is answered by counting with the loader rather than by running the suite: the number is a
    property of discovery, and discovery answers without executing a test. `--ran` runs the suite and
    requires the two numbers to be equal, and the nightly job runs `--ran`, so the equivalence is proved
    on the suite that keeps changing.

    **The skip is safe only because CI does not use it.** The guards job in
    .github/workflows/cross-platform.yml runs the whole suite on every push, with no record in front of
    it, so a record that is wrong is caught by the run that ignores the record. That is the condition,
    not an incidental fact: if anyone ever makes CI read this cache to save those 50 seconds, this
    guard is gone - a record that can skip the thing that would have caught it is the shape of every
    defect this repository has had to fix, and this note is what stops the next person from doing it.
    """
    if not refresh:
        remembered = recorded_count()
        if remembered is not None:
            return remembered
    # A miss is a tree whose tests changed - every landing that adds or edits one. Counting by loading
    # answers that in a fraction of the time, and `--ran` is what proves the two agree.
    return counted_by_loading()


def write_all(count: int) -> tuple[list, list]:
    """Rewrite every place this guard reads, then read each one back.

    Returns `(changed, stale)`: the files whose bytes moved, and the files that still state a number
    other than `count`. This lived inline in `main()` until 30 Dec, which meant no test could reach it
    without running the whole suite - so the remedy that 1.1.246 added here, reading its own writes
    back, had never executed under a test either. `main()` prints; this decides.
    """
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    written = PATTERN.sub(str(count), text)
    for pattern in (BADGE_ALT, BADGE_URL):
        written = pattern.sub(str(count), written)
    with open(FACTS, encoding="utf-8") as fh:
        facts_text = fh.read()
    page_text = ""
    if os.path.exists(PAGE):
        with open(PAGE, encoding="utf-8") as fh:
            page_text = fh.read()
    page_wrong = [int(n) for n in PAGE_TAG.findall(page_text)]
    if page_wrong:
        atomic_io.write_text(PAGE, PAGE_TAG.sub(str(count), page_text))
    atomic_io.write_text(README, written)
    # FACTS.md states the same count in the same sentence, and until 30 Dec this remedy left it
    # behind: --write fixed the README, the guard failed again on FACTS.md, and running --write a
    # second time printed "[] -> 274" while the count never moved. The remedy has to fix every file
    # the guard reads, or it is a remedy for one of them.
    atomic_io.write_text(FACTS, PATTERN.sub(str(count), facts_text))
    changed: list = []
    stale: list = []
    for path, before in ((README, text), (FACTS, facts_text)):
        with open(path, encoding="utf-8") as fh:
            after = fh.read()
        if after != before:
            changed.append(os.path.relpath(path, ROOT))
        if any(n != count for n in copies(after)):
            stale.append(os.path.relpath(path, ROOT))
    if page_wrong:
        with open(PAGE, encoding="utf-8") as fh:
            page_after = fh.read()
        if page_after != page_text:
            changed.append(os.path.relpath(PAGE, ROOT))
        if page_is_stale(page_after, count):
            stale.append(os.path.relpath(PAGE, ROOT))
    return changed, stale


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ran", action="store_true",
                        help="run the whole suite and require the runner's count to be the loader's")
    args = parser.parse_args()

    missing = [path for path in (README, FACTS) if not os.path.exists(path)]
    if missing:
        # 3, not 2: a missing document is a question this guard cannot answer, not a mistyped command
        # line. The fleet rule is 0 verified, 1 the thing is wrong, 2 usage and nothing but argparse,
        # 3 cannot decide - and a caller that retries tests for 3.
        print("test count: cannot decide - %s is not here, so no count was read and this is not a pass. "
              "Restore it with `git checkout README.md FACTS.md` and run this again."
              % ", ".join(os.path.relpath(path, ROOT) for path in missing), file=sys.stderr)
        return 3
    if args.ran:
        return verify_ran()
    count = collected()
    if args.write:
        record(count)
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    stated = copies(text)
    with open(FACTS, encoding="utf-8") as fh:
        facts_stated = copies(fh.read())
    page_text = ""
    if os.path.exists(PAGE):
        with open(PAGE, encoding="utf-8") as fh:
            page_text = fh.read()
    page_stated = [int(n) for n in PAGE_TAG.findall(page_text)]
    if os.path.exists(PAGE) and not page_stated:
        raise SystemExit("the landing page no longer states a test count (expected the tag "
                         "'offline tests: N' beside the rebuild commands)")
    if not stated:
        raise SystemExit("README states no test count for this guard to check")
    wrong = sorted({n for n in stated if n != count})
    facts_wrong = sorted({n for n in facts_stated if n != count})
    page_wrong = sorted({n for n in page_stated if n != count})
    if not facts_stated:
        raise SystemExit("FACTS.md states no test count for this guard to check")
    if not wrong and not facts_wrong and not page_wrong:
        print("README states %d tests in %d place(s), FACTS.md in %d, the landing page in %d, "
              "and discovery collects %d"
              % (count, len(stated), len(facts_stated), len(page_stated), count))
        return 0
    if args.write:
        changed, stale = write_all(count)
        print("written: %s" % (", ".join(changed) if changed else "nothing was stale"))
        if stale:
            print("STILL STALE after --write: %s - the rewriter did not reach every place this guard "
                  "reads, so its own remedy is incomplete" % ", ".join(stale), file=sys.stderr)
            return 1
        print("README updated: %s -> %d tests in the guard's own sentence"
              % (wrong or "already %d" % count, count))
        return 0
    if page_wrong:
        print("index.html says %s tests, the suite runs %d; run scripts/check_test_count.py --write"
              % (page_wrong, count))
    if wrong or facts_wrong:
        print("README says %s tests, FACTS.md says %s, the suite runs %d; run "
              "scripts/check_test_count.py --write" % (wrong, facts_wrong, count))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
