"""A workflow step that reads a status must survive `bash -e`.

`python3 scripts/check_live.py; rc=$?` ends the step on the non-zero exit before rc is read, so a retry
loop written that way runs once and gives up. It happened in post-deploy.yml on its first real run and
in nightly.yml an hour earlier. These hold both shapes and both repairs.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_workflow_steps as guard  # noqa: E402

HEAD = "jobs:\n  a:\n    steps:\n      - name: x\n        run: |\n"


def workflow(body: str) -> str:
    return HEAD + "".join("          " + line + "\n" for line in body.splitlines())


class WorkflowStepsTest(unittest.TestCase):
    def test_the_bare_command_then_rc_shape_is_a_problem(self):
        problems, examined = guard.examine(workflow("python3 scripts/check_live.py; rc=$?"), "w.yml")
        self.assertEqual(examined, 1)
        self.assertTrue(any("ends the step before rc is read" in p for p in problems), problems)

    def test_a_bare_rc_on_its_own_line_is_a_problem(self):
        problems, _examined = guard.examine(
            workflow("python3 scripts/check_live.py\nrc=$?"), "w.yml")
        self.assertTrue(any("ended the step first" in p for p in problems), problems)

    def test_the_or_rc_repair_is_clean(self):
        problems, _examined = guard.examine(
            workflow("rc=0\npython3 scripts/check_live.py || rc=$?"), "w.yml")
        self.assertEqual(problems, [])

    def test_a_status_read_after_an_if_is_clean(self):
        problems, _examined = guard.examine(
            workflow("if python3 scripts/check_live.py; then echo ok; fi"), "w.yml")
        self.assertEqual(problems, [])

    def test_a_block_with_no_status_read_is_clean(self):
        problems, _examined = guard.examine(workflow("python3 scripts/check_all.py"), "w.yml")
        self.assertEqual(problems, [])

    def test_only_the_run_blocks_are_read(self):
        text = "name: w\non: push\n# python3 x.py; rc=$?\n" + workflow("echo hi")
        problems, examined = guard.examine(text, "w.yml")
        self.assertEqual(problems, [])
        self.assertEqual(examined, 1)

    def test_the_real_workflows_pass(self):
        self.assertEqual(guard.main(), 0)

    def test_a_missing_workflow_folder_cannot_decide(self):
        with open(os.path.join(ROOT, "scripts", "check_workflow_steps.py"), encoding="utf-8") as fh:
            self.assertIn("is not a pass", fh.read())


if __name__ == "__main__":
    unittest.main()
