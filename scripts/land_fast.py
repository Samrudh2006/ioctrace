#!/usr/bin/env python3
"""The cheap half of the landing gate: what can be answered before a branch is pushed.

This sandbox caps one command at two minutes and the full ci profile takes about eight, with two guards that
each exceed the cap on their own. So the landing path is two gates rather than one that lies about its coverage:

* this one, before a push: the unittest suite, and a count of the guards it does not run, so the number is
  something a reader sees rather than a gap nobody mentions;
* the exhaustive CI job, on the pushed branch, which runs every guard. Main only moves when that run is green.

    python3 scripts/land_fast.py

Exit 0 the suite passed, 1 it failed, 3 it could not be run.
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--failed-file", default="")
    parser.add_argument("--undecided-file", default="")
    args = parser.parse_args(argv)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sys.path.insert(0, ROOT)
    import check_all

    guards = [os.path.relpath(path, check_all.ROOT) for path, _ in check_all.guards()]
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                          cwd=ROOT, capture_output=True, text=True)
    tail = (done.stderr or done.stdout).strip().splitlines()
    print("fast gate: %s" % (tail[-1] if tail else "the suite said nothing"))
    if done.returncode != 0:
        if args.failed_file:
            with open(args.failed_file, "w", encoding="utf-8") as handle:
                handle.write("the test suite\n")
        for line in tail[-8:]:
            print("  " + line, file=sys.stderr)
        print("REFUSED: the test suite failed, so nothing was pushed", file=sys.stderr)
        return 1
    # Every generated file is regenerated or refused here, before a push. On 1 January three tests were added
    # without the count regenerated, and CI caught it as "index.html says [654] tests, the suite runs 657" -
    # the fourth generator-not-run red across the fleet in a few hours. If a file is generated, the landing
    # path runs the generator's own --check form and refuses on the drift, so the number cannot be committed
    # stale. These are fast because they compare, they do not render.
    # check_test_count counts the suite itself, so it has no --check flag and takes half a minute; the three
    # renderers compare rather than render. Each gets its own timeout so a slow one says so instead of hanging.
    generators = [["scripts/check_test_count.py"],
                  ["scripts/render_figures.py", "--check"],
                  ["scripts/render_bounds.py", "--check"],
                  ["scripts/render_page.py", "--check"],
                  # The four above were the whole list until a branch run went red on a fifth: the build
                  # stamp rewrote console.html and left its asset hashes behind, which check_asset_versions
                  # caught in CI and this gate would have waved through. If a file is generated, the
                  # landing path runs the generator's --check form - all of them, not the four that were
                  # convenient.
                  ["scripts/stamp_build.py", "--check"],
                  ["scripts/check_asset_versions.py"],
                  ["bench/render_facts.py", "--check"],
                  ["bench/render_readme.py", "--check"]]
    stale = []
    for command in generators:
        name = " ".join(command)
        try:
            done = subprocess.run([sys.executable] + command, cwd=ROOT, capture_output=True, text=True,
                                  timeout=90)
        except subprocess.TimeoutExpired:
            stale.append((name, "did not finish in 90 s, so whether it is stale was not decided"))
            continue
        if done.returncode != 0:
            said = ((done.stderr or done.stdout).strip().splitlines() or [""])[-1]
            stale.append((name, said))
    if stale:
        for name, said in stale:
            print("STALE: %s: %s" % (name, said), file=sys.stderr)
        if args.failed_file:
            # One name per generator rather than one sentence for all four. The refusal then says
            # which generator is stale; "the generated files" sent the reader back to re-run the
            # gate to find out, and a name that covers four things names none of them.
            with open(args.failed_file, "w", encoding="utf-8") as handle:
                for name, _ in stale:
                    handle.write(name + "\n")
        print("REFUSED: a generated file is stale, so nothing was pushed", file=sys.stderr)
        return 1
    print("fast gate: %d generator(s) checked and none is stale" % len(generators))
    ran = {os.path.basename(command[0]) for command in generators}
    covered = [guard for guard in guards if os.path.basename(guard) not in ran]
    print("fast gate: this gate covers the suite and %d of the %d guard(s) here (%s); the other %d run in the "
          "exhaustive CI job on the pushed branch, and main moves only when that run is green"
          % (len(guards) - len(covered), len(guards),
             ", ".join(sorted(guard for guard in guards if os.path.basename(guard) in ran)) or "none",
             len(covered)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
