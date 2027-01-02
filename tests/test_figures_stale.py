"""The rule docs/figures-staleness.md asks for, with both cases it demands.

The timestamp rule ("the owner is newer than the stamp") fires on every commit that touches the file, so
it is satisfied without looking. This asks whether the commit touched the LINE the figure is computed
from and left the value alone. The false-positive case is the one that decides whether the guard is worth
having: a change to a line outside the computation must stay quiet, or the rule is the timestamp rule
wearing a line number.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_figures_stale as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)


class StaleFigureTests(unittest.TestCase):
    def setUp(self):
        self.repo = mkcase(prefix="figures-stale-")
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "user.name", "t")
        self.owner = os.path.join(self.repo, "owner.json")
        self.write({"a": 1, "b": 2})
        self.commit("first")

    def write(self, record):
        with open(self.owner, "w", encoding="utf-8") as fh:
            fh.write('{\n  "a": %s,\n  "b": %s\n}\n' % (record["a"], record["b"]))

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", message)

    def line_of_a(self):
        with open(self.owner, encoding="utf-8") as fh:
            for number, text in enumerate(fh, start=1):
                if '"a"' in text:
                    return number
        raise AssertionError("the fixture has no line for a")

    def run_check(self):
        rows = [("a figure", "owner.json", self.line_of_a(), '"a": 1')]
        return guard.check(cwd=self.repo, mapping=(rows, []), keys={"a figure": ["a"]})

    def test_a_comment_or_another_line_that_changes_stays_quiet(self):
        # The false positive: b changes, a's line does not. A rule that fires here is the timestamp rule.
        self.write({"a": 1, "b": 3})
        self.commit("change b")
        problems, examined, _skipped = self.run_check()
        self.assertEqual(problems, [], "a change outside the computing line fired the guard")
        self.assertEqual(examined, 1, "the figure was not examined, so the case proves nothing")

    def test_a_computing_line_that_changes_without_moving_the_value_is_named(self):
        # The true positive: a's line is rewritten - same value, different bytes - and the published
        # value does not move. The guard must name the commit, the line and the value.
        with open(self.owner, "w", encoding="utf-8") as fh:
            fh.write('{\n  "a": 1.0,\n  "b": 2\n}\n')
        self.commit("rewrite a's line, same value")
        problems, examined, _skipped = self.run_check()
        self.assertEqual(examined, 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is computed from owner.json:", problems[0])
        self.assertIn("and the published value did not move", problems[0])
        self.assertIn("both before and after", problems[0])

    def test_a_value_that_moved_with_its_line_is_not_stale(self):
        self.write({"a": 9, "b": 2})
        self.commit("a moves to 9")
        problems, examined, _skipped = self.run_check()
        self.assertEqual(examined, 1)
        self.assertEqual(problems, [], "a value that moved with its line was called stale")


if __name__ == "__main__":
    unittest.main()
