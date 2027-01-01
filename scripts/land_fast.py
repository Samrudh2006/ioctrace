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
import re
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
    import regenerate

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
    # The stage is one command: scripts/regenerate.py --check runs every generator's own check, in the order
    # the artefacts depend on each other, and prints how many steps it ran. A list typed here is a list that
    # goes stale - on 1 January it held four checks and the branch went red on the fifth, then on the sixth,
    # because a generator was added to the chain and not to this list. The class is closed in
    # tests/test_generator_inventory.py: a script that offers --write is in that chain or exempt with a reason.
    generators = [["scripts/regenerate.py", "--check"]]
    stale = []
    output = ""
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
            # regenerate names the step that failed above its own summary line, so the refusal carries the
            # generator, not just "the generated files".
            steps = [line.strip() for line in (done.stdout or "").splitlines() if line.startswith("FAIL")]
            stale.append((steps[0] if steps else name, said))
        output = (done.stdout or "") + (done.stderr or "")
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
    steps = re.search(r"regenerate: (\d+) step\(s\)", output)
    print("fast gate: %s generator check(s), none stale" % (steps.group(1) if steps else "?"))
    # The guards the chain itself runs, read from the chain rather than typed here: the line said "0 of 82"
    # for a moment, because the gate now names one command and the guard names live inside it.
    ran = {os.path.basename(path) for path, _ in regenerate.CHECKS} | {"regenerate.py"}
    covered = [guard for guard in guards if os.path.basename(guard) not in ran]
    print("fast gate: this gate covers the suite and %d of the %d guard(s) here (%s); the other %d run in the "
          "exhaustive CI job on the pushed branch, and main moves only when that run is green"
          % (len(guards) - len(covered), len(guards),
             ", ".join(sorted(guard for guard in guards if os.path.basename(guard) in ran)) or "none",
             len(covered)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
