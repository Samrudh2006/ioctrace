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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import temp_root  # noqa: E402

try:  # a copy of this script in a temp directory has no sibling module; the clone config is the backstop
    import quiet_git

    quiet_git.install()
except ImportError:
    pass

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


def _shard_bounds(count: int, index: int, of: int) -> tuple:
    """The guards this shard runs, and the reason the shards cover every guard exactly once.

    A single command here is capped at about two minutes, and this gate takes several, so it has to be
    run in pieces in that environment. Pieces are only honest if their union is the whole gate, so the
    split is defined here once, printed by every shard, and asserted before a shard runs anything.
    """
    if of < 1 or not 1 <= index <= of:
        raise SystemExit("check_all: --shard %d/%d is not a shard of a run: index must be 1..%d"
                         % (index, of, of))
    bounds = []
    for k in range(of):
        lo = count * k // of
        hi = count * (k + 1) // of
        bounds.append((lo, hi))
    covered = [i for lo, hi in bounds for i in range(lo, hi)]
    if covered != list(range(count)):
        raise SystemExit("check_all: the shards cover %d of %d guard(s), not every guard exactly once"
                         % (len(set(covered)), count))
    return bounds[index - 1], bounds


def _profile(name: str) -> dict:
    """A named subset of the guards, with every exclusion named and its route given.

    CI invoked 21 of this repository's 65 guards while this runner invoked all 65, so a green build
    covered a third of the suite and nothing said so. A profile is the fix: it runs the enumerated
    guards minus an exclusion list held in check_all.json, prints each excluded guard by name with
    the reason and the route it runs by instead, counts them in the verdict line, and fails when an
    exclusion names a guard that does not exist - an exclusion that has outlived its guard is how a
    profile quietly shrinks.
    """
    try:
        with open(CONFIG, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        raise SystemExit("check_all: cannot read %s, so profile %r cannot be applied" % (CONFIG, name))
    profiles = payload.get("profiles") or {}
    if name not in profiles:
        raise SystemExit("check_all: no profile %r in %s; it holds %s"
                         % (name, CONFIG, ", ".join(sorted(profiles)) or "none"))
    return profiles[name]


def apply_profile(name: str, enumerated: list) -> list:
    profile = _profile(name)
    # Paths are compared with forward slashes on every platform: os.path.relpath returns
    # backslashes on Windows, so a config naming "scripts/check_page.py" matched nothing there and
    # the Windows unit suite went red on 30 December with "not one of this runner's guards".
    known = {os.path.relpath(path, ROOT).replace(os.sep, "/") for path, _extra in enumerated}
    excluded, kept = [], []
    for entry in profile.get("exclude") or []:
        guard = str(entry.get("guard") or "").replace("\\", "/")
        if guard not in known:
            raise SystemExit("check_all: profile %r excludes %r, which is not one of this runner's "
                             "guards - an exclusion that outlives its guard shrinks the profile "
                             "silently" % (name, guard))
        if len(str(entry.get("reason") or "")) < 20 or len(str(entry.get("route") or "")) < 5:
            raise SystemExit("check_all: profile %r excludes %r without a reason and a route; an "
                             "exclusion has to say why and where the guard does run"
                             % (name, guard))
        excluded.append((guard, entry["reason"], entry["route"]))
    names = {guard for guard, _r, _t in excluded}
    for path, extra in enumerated:
        if os.path.relpath(path, ROOT).replace(os.sep, "/") in names:
            continue
        kept.append((path, extra))
    for guard, reason, route in excluded:
        print("profile %s: excluded %s - %s; runs by %s" % (name, guard, reason, route))
    print("profile %s: %d of %d guard(s) run here, %d excluded by name above (floor %d)"
          % (name, len(kept), len(enumerated), len(excluded), _guard_floor()))
    return kept


def verdict(failures: int, undecided: int) -> int:
    """The aggregate's own exit code, inherited from what it aggregated rather than flattened.

    A known fault outranks an unknown one: if anything failed the answer is 1. If nothing failed but
    something could not decide, the answer is 3, so a wrapper can retry it. 0 only when every guard
    decided and agreed. A gate that is red for a known, honest reason on every push - a shallow clone,
    a deploy a minute behind - teaches people to ignore red, and that is how a real failure gets waved
    through.
    """
    if failures:
        return 1
    if undecided:
        return 3
    return 0


def floor_problem(in_tree: int, floor: int) -> str:
    """The message when the tree holds fewer guards than the floor, or "" when it does not.

    Kept as its own function so both directions can be tested without running 66 guards: an
    exclusion named in a profile must not trip this, and a guard deleted from the tree must.
    """
    if in_tree >= floor:
        return ""
    return ("only %d guard(s) are enumerated and the floor is %d: a guard that is deleted or "
            "renamed stops being run, and the summary line would still say every guard passed"
            % (in_tree, floor))


def run_all(verbose: bool = True, shard: int | None = None, of: int | None = None,
            profile: str | None = None, failed_file: str | None = None,
            undecided_file: str | None = None) -> int:
    failures = 0
    before = _tree_state()
    enumerated = guards()
    # The floor guards the repository's guard set, so it is compared against what the tree holds -
    # never against what a profile leaves after its exclusions. The first profile run went red with
    # "only 65 guard(s) are enumerated and the floor is 66" beside its own line "65 of 66 run here,
    # 1 excluded by name", because naming a guard as excluded from the build read to the floor as
    # having deleted it. An exclusion is a named decision about where a guard runs; a deleted guard
    # is a gap in the set, and only the second should fail here.
    enumerated_all = enumerated
    floor = _guard_floor()
    if profile:
        enumerated = apply_profile(profile, enumerated)
    bounds = None
    if shard is not None or of is not None:
        (lo, hi), bounds = _shard_bounds(len(enumerated), int(shard), int(of))
        enumerated = enumerated[lo:hi]
        print("shard %d of %d: guards %d-%d of %d enumerated (floor %d); every shard prints its range and "
              "the shards cover every guard exactly once"
              % (shard, of, lo + 1, hi, len(guards()), floor))
    if bounds is None or int(of) == 1:
        problem = floor_problem(len(enumerated_all), floor)
        if problem:
            failures += 1
            print("FAIL " + problem, file=sys.stderr)
    undecided = []
    failed = []
    decided = 0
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
        if result.returncode == 3:
            # 3 is "could not decide", not a fault. A gate that is red for a known, honest reason on
            # every push - a shallow clone, a deploy a minute behind - teaches people to ignore red,
            # and that is how a real failure gets waved through. Counted and named separately, and it
            # makes the aggregate exit 3 rather than 1.
            undecided.append(name)
            last = (result.stdout or result.stderr).strip().splitlines()
            print("cannot decide %s  %s" % (name, last[-1] if last else ""))
            continue
        if result.returncode != 0:
            failures += 1
            failed.append(name)
            # A guard that raised did not compare anything: its verdict is a traceback, not a finding about the
            # tree. On 1 January check_figures_stale died with an IndexError and the job read as a red in the
            # tree - the wrong thing to go looking at. Named as a raise, so the reader starts in the right place.
            raised = "Traceback (most recent call last)" in (result.stdout + result.stderr)
            if raised:
                last = (result.stderr or result.stdout).strip().splitlines()[-1:]
                print("FAIL %s  the guard raised, so nothing was compared: %s"
                      % (name, last[0] if last else ""), file=sys.stderr)
            else:
                print("FAIL %s" % name, file=sys.stderr)
            for line in (result.stdout + result.stderr).strip().splitlines()[-6:]:
                print("     " + line, file=sys.stderr)
        else:
            decided += 1
            if verbose:
                tail = (result.stdout or result.stderr).strip().splitlines()
                print("ok   %s%s" % (name, ("  " + tail[-1]) if tail else ""))
    run_tests = bounds is None or int(shard) == int(of)
    tests = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                           cwd=ROOT, capture_output=True, text=True) if run_tests else None
    if tests is None:
        print("shard %d of %d: the test suite runs in shard %d of %d" % (shard, of, of, of))

    if tests is not None and tests.returncode != 0:
        failures += 1
        failed.append("the test suite")
        print("FAIL the test suite", file=sys.stderr)
        for line in (tests.stderr or tests.stdout).strip().splitlines()[-8:]:
            print("     " + line, file=sys.stderr)
    elif verbose and tests is not None:
        ran = re.search(r"Ran (\d+) test", tests.stderr or "")
        print("ok   the test suite  %s tests" % (ran.group(1) if ran else ""))
    after = _tree_state()
    if after != before:
        changed = sorted({line[3:] for line in after.splitlines()} -
                         {line[3:] for line in before.splitlines()})
        print("\nnote: running the guards rewrote %d file(s): %s"
              % (len(changed), ", ".join(changed[:5])), file=sys.stderr)
    # The landing gate reads these files instead of parsing this runner's prose: a name recovered by
    # splitting a sentence is a name that will one day be the wrong word, and on 2027-01-01 a gate took
    # "the test suite" for "the" and deferred a failing suite because of it.
    for path, names in ((failed_file, failed), (undecided_file, undecided)):
        if path:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("".join(name + "\n" for name in names))
    code = verdict(failures, len(undecided))
    if failures:
        print("\n%d guard(s) failed, %d could not decide, %d decided"
              % (failures, len(undecided), decided), file=sys.stderr)
        if undecided:
            print("could not decide: %s" % ", ".join(undecided[:8]), file=sys.stderr)
        return code
    if undecided:
        print("\nno guard failed, but %d could not decide and %d decided: %s"
              % (len(undecided), decided, ", ".join(undecided[:8])), file=sys.stderr)
        return code
    if bounds is None:
        print("\nall %d guard(s) decided and passed (%d guards enumerated, floor %d)"
              % (decided, len(enumerated), floor))
    else:
        print("\nshard %d of %d passes (%d of %d guard(s) in this shard, floor %d over the repository)"
              % (shard, of, len(enumerated), len(guards()), floor))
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
        broken_path = os.path.join(tempfile.mkdtemp(prefix="selftest-", dir=temp_root.run_root()), "index.html")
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
    parser.add_argument("--profile", metavar="NAME",
                        help="run the guards minus the named profile's exclusions from "
                             "scripts/check_all.json, printing each exclusion with its route")
    parser.add_argument("--failed-file", metavar="PATH",
                        help="write the guards that failed, one name per line, for a landing gate to "
                             "read instead of parsing this runner's prose")
    parser.add_argument("--undecided-file", metavar="PATH",
                        help="write the guards that could not decide, one name per line")
    parser.add_argument("--shard", metavar="K/N",
                        help="run shard K of N of the guards (the test suite runs in the last shard); "
                             "the shards cover every guard exactly once and each prints its range")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    shard = of = None
    if args.shard:
        try:
            shard, of = (int(part) for part in args.shard.split("/", 1))
        except ValueError:
            parser.error("--shard takes K/N, e.g. --shard 2/4")
    return run_all(verbose=not args.quiet, shard=shard, of=of, profile=args.profile,
                   failed_file=args.failed_file, undecided_file=args.undecided_file)


if __name__ == "__main__":
    sys.exit(main())
