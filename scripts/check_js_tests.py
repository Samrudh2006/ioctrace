#!/usr/bin/env python3
"""Every JavaScript test file is run, and a failure is the build's failure.

On 30 December the repository held seven test files under tests/*.js and nothing ran them: the
runner executes the Python suite with `unittest discover`, which does not see a .js file, and no
workflow step named one either. They all passed when run by hand, which is the dangerous version of
this fault - a green nobody sees is one bad merge away from a red nobody sees.

    python3 scripts/check_js_tests.py              # run every tests/*.js
    python3 scripts/check_js_tests.py --tests DIR  # run another directory, for this guard's own test
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tests", default=os.path.join(ROOT, "tests"),
                        help="directory holding the .js tests (default: tests/)")
    args = parser.parse_args()
    folder = os.path.abspath(args.tests)

    files = sorted(glob.glob(os.path.join(folder, "*.js")))
    if not files:
        # The path is shown as given when it cannot be made relative: on Windows a test directory
        # under %TEMP% sits on a different drive from the checkout, and os.path.relpath raises
        # rather than returning something - the Windows suite went red on 30 December because this
        # message crashed instead of saying the directory held no test.
        try:
            where = os.path.relpath(folder, ROOT)
        except ValueError:
            where = folder
        print("js tests: %s holds no .js test file, so nothing was run and a pass would mean "
              "nothing" % where, file=sys.stderr)
        return 1
    node = shutil.which("node")
    if not node:
        print("js tests: cannot decide - node is not on PATH, so none of the %d JavaScript test "
              "file(s) could be run" % len(files), file=sys.stderr)
        return 2

    failures = []
    for path in files:
        done = subprocess.run([node, path], capture_output=True, text=True, cwd=os.path.dirname(path))
        if done.returncode != 0:
            tail = (done.stderr or done.stdout or "").strip().splitlines()
            failures.append("%s exited %d: %s"
                            % (os.path.basename(path), done.returncode,
                               tail[-1][:160] if tail else "(no output)"))

    if failures:
        for failure in failures:
            print("js tests: " + failure, file=sys.stderr)
        print("js tests: %d file(s) run, %d failed" % (len(files), len(failures)), file=sys.stderr)
        return 1

    print("js tests: %d file(s) run, every one exited 0" % len(files))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
