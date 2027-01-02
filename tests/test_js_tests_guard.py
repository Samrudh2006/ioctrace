"""The JavaScript tests are run, and this guard fails when one of them fails.

scripts/check_js_tests.py exists because seven test files sat in tests/ that nothing executed. A
runner for them is worth having only if a failing file fails it, so this runs it against a directory
built to fail.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
GUARD = os.path.join(ROOT, "scripts", "check_js_tests.py")


def tree(*bodies) -> str:
    folder = mkcase(prefix="js-tests-")
    for index, body in enumerate(bodies, 1):
        with open(os.path.join(folder, "%d_test.js" % index), "w", encoding="utf-8") as fh:
            fh.write(body)
    return folder


class JsTestsGuardTest(unittest.TestCase):
    def run_guard(self, folder):
        return subprocess.run([sys.executable, GUARD, "--tests", folder],
                              capture_output=True, text=True)

    def test_a_passing_file_passes(self):
        done = self.run_guard(tree("console.log('ok');\n"))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("1 file(s) run, every one exited 0", done.stdout)

    def test_a_failing_file_fails_the_guard(self):
        done = self.run_guard(tree("console.log('ok');\n", "console.error('bad'); process.exit(1);\n"))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("2_test.js exited 1", done.stderr,
                      "a failing JavaScript test did not fail the guard, so the runner would report "
                      "a green over a red file")

    def test_a_directory_with_no_test_fails_rather_than_passing_on_nothing(self):
        empty = mkcase(prefix="js-tests-empty-")
        done = self.run_guard(empty)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("a pass would mean nothing", done.stderr)


if __name__ == "__main__":
    unittest.main()
