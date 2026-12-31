#!/usr/bin/env python3
"""Create a test file, and refuse if one is already there.

On 31 December `cat > tests/test_redirect_policy.py` overwrote a file that already existed
and deleted thirteen tests of the fetch boundary. The shell does not ask; this does.

    python3 scripts/new_test.py tests/test_what_it_covers.py --about "one sentence"

Exit: 0 written, 1 the path already exists, 2 usage. There is no --force: a file you meant to
replace is a file you should read first.
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMPLATE = '''"""{about}

What it would catch that nothing else does: <the fault, and why no existing test sees it>.
"""

import unittest


class {klass}(unittest.TestCase):
    def test_something(self):
        self.fail("write the assertion before the code that satisfies it")


if __name__ == "__main__":
    unittest.main()
'''


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", help="where to write the test, e.g. tests/test_what_it_covers.py")
    parser.add_argument("--about", required=True, help="one sentence saying what the file covers")
    args = parser.parse_args(argv)

    target = os.path.join(ROOT, args.path) if not os.path.isabs(args.path) else args.path
    base = os.path.basename(target)
    if not base.startswith("test_") or not base.endswith(".py"):
        sys.stderr.write("refused: %s is not named test_*.py, so unittest discover will not run it\n" % args.path)
        return 2
    klass = "".join(part.capitalize() for part in base[:-3].split("_")) + "Tests"
    try:
        # "x" is the whole guard: the open fails rather than truncating what is there.
        with open(target, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(TEMPLATE.format(about=args.about, klass=klass))
    except FileExistsError:
        with open(target, encoding="utf-8") as handle:
            existing = len([line for line in handle if line.lstrip().startswith("def test_")])
        sys.stderr.write("refused: %s already exists with %d test(s); read it, or pick another name\n"
                         % (args.path, existing))
        return 1
    except OSError as exc:
        sys.stderr.write("cannot decide: %s could not be written (%s)\n" % (args.path, exc))
        return 1
    print("wrote %s" % args.path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
