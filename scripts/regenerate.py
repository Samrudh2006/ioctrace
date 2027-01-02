#!/usr/bin/env python3
"""Regenerate every generated artefact, in the order the generators depend on each other.

Twice on 31 December a landing went red because one generated artefact was left stale by a
change that moved its source: figures.json still published 39 bounds after bounds.json reached
41, and before that figures.json still said 1.1.350 after the version reached 1.1.351. Both
times the fix was the same and both times it was found in CI rather than here, because the
chain lived in a person's head.

    python3 scripts/regenerate.py            # run the chain
    python3 scripts/regenerate.py --check    # run every --check that exists, in the same order

The order is not arbitrary: the test count is written into the README, FACTS and the page before
those files are rendered; the figures are written before the page is stamped; the assets are
hashed after the page is written and the build stamp is taken last, because it hashes the page.

Exit: 0 everything regenerated and consistent, 1 a generator failed, 2 usage.
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (script, arguments). Order matters and is explained above.
CHAIN = (
    ("scripts/check_test_count.py", ["--write"]),
    ("scripts/check_test_delta.py", ["--write"]),
    ("scripts/stamp_assets.py", ["--write"]),
    ("scripts/render_page.py", ["--write"]),
    # The two-surface table is rendered from the guards that compare the two surfaces, so it is written
    # with the other generated documents rather than maintained beside them.
    ("scripts/render_two_surfaces.py", ["--write"]),
    ("scripts/render_header_svg.py", ["--write"]),
    ("scripts/render_figures.py", ["--write"]),
    ("scripts/render_bounds.py", ["--write"]),
    ("scripts/stamp_build.py", ["--write"]),
    ("bench/render_facts.py", ["--write"]),
    ("bench/render_readme.py", ["--write"]),
    ("scripts/stamp_assets.py", ["--write"]),
    ("scripts/stamp_build.py", ["--write"]),
    # The page's weight is measured on the page the stamps produce, so it comes last. Measured before them it
    # is the weight of a file that no longer exists - on 1 January the gate refused a tree on 204.5 KB that the
    # next step rewrote, and the number under the decision was not the served page's.
    ("scripts/check_page_weight.py", ["--write"]),
    # And the stamps again, because measuring the page writes its weight sentence into it, which changes
    # the bytes build.json hashes. The second pair writes nothing new - the tags and the line are already
    # right - so the chain converges here, and the number it measured is the number the served page carries.
    ("scripts/stamp_assets.py", ["--write"]),
    ("scripts/stamp_build.py", ["--write"]),
)

# The checks that answer "is every artefact the one its source would produce", run after.
CHECKS = (
    ("scripts/render_header_svg.py", ["--check"]),
    ("scripts/render_figures.py", ["--check"]),
    ("scripts/render_bounds.py", ["--check"]),
    ("scripts/render_page.py", ["--check"]),
    ("scripts/render_two_surfaces.py", ["--check"]),
    ("bench/render_facts.py", ["--check"]),
    ("bench/render_readme.py", ["--check"]),
    ("bench/derive.py", ["--check"]),
    ("scripts/check_bench_split.py", []),
    ("scripts/check_build.py", []),
    ("scripts/check_version.py", []),
    ("scripts/capture_samples.py", ["--check"]),
    ("scripts/check_test_count.py", []),
    ("scripts/check_test_delta.py", []),
    # These two were in the chain and not in the checks, which is how a branch run went red on 1 January:
    # stamp_build rewrote console.html and left its asset hashes behind, and nothing here compared them.
    # A generator in the chain and not in the checks is a generator whose drift is found by CI instead.
    ("scripts/stamp_assets.py", ["--check"]),
    ("scripts/stamp_build.py", ["--check"]),
    ("scripts/stamp_assets.py", ["--check"]),
    ("scripts/stamp_build.py", ["--check"]),
    ("scripts/check_page_weight.py", []),
)


def run(script: str, args: list) -> int:
    path = os.path.join(ROOT, script)
    if not os.path.exists(path):
        sys.stderr.write("missing: %s\n" % script)
        return 1
    out = subprocess.run([sys.executable, path] + args, cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        sys.stderr.write("%s %s failed:\n%s%s\n" % (script, " ".join(args), out.stdout, out.stderr))
    return out.returncode


def main(argv: list) -> int:
    if argv and argv[0] not in ("--check",):
        sys.stderr.write("usage: regenerate.py [--check]\n")
        return 2
    steps = CHECKS if argv else CHAIN
    failed = 0
    for script, args in steps:
        code = run(script, args)
        print("%-4s %s %s" % ("ok" if code == 0 else "FAIL", script, " ".join(args)))
        failed += 1 if code else 0
    if failed:
        sys.stderr.write("%d step(s) failed\n" % failed)
        return 1
    print("regenerate: %d step(s), every generated artefact is the one its source would produce" % len(steps))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
