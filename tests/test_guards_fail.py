"""The harness that proves guards can fail must itself be seen failing.

`scripts/check_guards_fail.py` copies the tracked tree, checks the guard passes it, mutates one file,
and checks the guard rejects it. A harness that reported success without doing that would be the same
defect it exists to find - so these cases give it a guard that cannot fail and a guard that fails
before the mutation, and require it to name both.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "scripts", "check_guards_fail.py")

PAGE = "<!doctype html>\n<html>\n<body>\n</body>\n</html>\n"


def tree(guards: dict, files: dict | None = None) -> str:
    root = tempfile.mkdtemp(prefix="guards-fail-")
    os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
    for name, body in guards.items():
        with open(os.path.join(root, "scripts", name), "w", encoding="utf-8") as fh:
            fh.write(body)
    for name, body in (files or {"index.html": PAGE}).items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
            fh.write(body)
    subprocess.run(["git", "init", "-q"], cwd=root, check=False)
    subprocess.run(["git", "add", "-A"], cwd=root, capture_output=True)
    return root


def run(root: str, floor: int | None = None) -> subprocess.CompletedProcess:
    args = [sys.executable, HARNESS, "--root", root]
    if floor is not None:
        args += ["--floor", str(floor)]
    return subprocess.run(args, capture_output=True, text=True)


class GuardsFailHarnessTest(unittest.TestCase):
    def test_a_guard_that_always_passes_is_reported(self):
        # The exact fault this harness exists to find: a guard that exits 0 whatever the tree says.
        root = tree({"check_page_complete.py": "import sys\nprint('page complete: fine')\nsys.exit(0)\n"})
        result = run(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("passed a tree it should reject", result.stderr)

    def test_a_guard_that_fails_before_the_mutation_is_reported(self):
        # If the clean copy fails, its rejection of the mutation proves nothing about the mutation.
        root = tree({"check_page_complete.py": "import sys\nsys.exit(3)\n"})
        result = run(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("fails on an unmodified copy", result.stderr)

    def test_a_guard_that_rejects_its_mutation_passes_and_the_ratchet_is_printed(self):
        # A guard that reads the page and rejects a page missing </html>: the honest case.
        honest = ("import sys, os\n"
                  "text = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"
                  " 'index.html'), encoding='utf-8').read()\n"
                  "if '</html>' not in text:\n"
                  "    print('FAIL index.html does not end with </html>', file=sys.stderr)\n"
                  "    sys.exit(1)\n"
                  "print('page complete: 1 page')\n")
        root = tree({"check_page_complete.py": honest})
        result = run(root, floor=1)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("have a case", result.stdout)


if __name__ == "__main__":
    unittest.main()
