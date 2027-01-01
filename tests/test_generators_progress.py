"""A killed generator run must still name the case it died in.

On 30 December a slice of eleven cases was killed at the 118-second limit twice, and a slice of one
case - a mutation to app.js whose rejecting guard drives a browser - was killed on its own. Every
kill left a bare exit: the per-case line printed on completion, so the run could not say where it
stopped. This checks the fix end to end, on a real case rather than on the helper, because the
helper working and the loop calling it are two different facts.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_generators_fail.py")
CASE = 9                      # the ninth case in the guard's list; it runs in about a second
ARTEFACT = ".github/workflows/cross-platform.yml"


class GeneratorsProgressTest(unittest.TestCase):
    def test_a_slice_names_its_case_before_it_runs_it(self):
        path = os.path.join(tempfile.gettempdir(), "ioctrace-generators-current-%d-%d.txt" % (CASE, CASE))
        if os.path.exists(path):
            os.unlink(path)
        done = subprocess.run([sys.executable, GUARD, "--from", str(CASE), "--count", "1"],
                              capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        # The total is read from the run itself, not typed: adding a case to the guard must not turn
        # this test red for a count it does not care about. What it cares about is that the case and
        # the artefact it is breaking are named before it runs.
        total = re.search(r"(\d+)/(\d+) %s\s+running" % re.escape(ARTEFACT), done.stderr)
        self.assertIsNotNone(total, "the run never named the case it was starting: " + done.stderr[-300:])
        running = total.group(0).rstrip()
        self.assertIn(running, done.stderr,
                      "the run never said which case it was starting, so a kill inside it would "
                      "leave a bare exit and nothing to name")
        finished = re.search(r"%d/\d+ %s\s+\d+\.\ds" % (CASE, re.escape(ARTEFACT)), done.stderr)
        self.assertIsNotNone(finished, "the case never printed a completion line: " + done.stderr[-300:])
        self.assertLess(done.stderr.index(running), finished.start(),
                        "the case was named only after it finished, which is the fault this fixes")
        self.assertTrue(os.path.exists(path),
                        "the run left no record at %s, so a kill that also loses the last line of "
                        "stderr would leave nothing behind" % path)
        with open(path, encoding="utf-8") as fh:
            recorded = fh.read().strip()
        # The total is not typed here: adding a case to the guard must not turn this test red for a
        # count it does not care about. What it cares about is that the record names this case and
        # the artefact it was breaking.
        self.assertRegex(recorded, r"^%d/\d+ %s$" % (CASE, re.escape(ARTEFACT)),
                         "the record does not name the case the run was on: %r" % recorded)
        self.assertIn(path, done.stdout,
                      "the pass line does not say where a killed run's case is recorded")


if __name__ == "__main__":
    unittest.main()
