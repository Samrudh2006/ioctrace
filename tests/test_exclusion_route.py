"""An exclusion's route must be a workflow that exists and runs the guard.

The check_live exclusion read "the local runner and the deploy verification after each push" while
nothing in the repository ran it after a deploy: cross-platform.yml runs check_all with --profile ci,
the profile that excludes it. The sentence described a habit that sounded like a mechanism. These
tests hold both directions: a route that names a workflow running the guard passes, and a route whose
workflow is missing, or exists and does not run the guard, fails naming which.
"""

from __future__ import annotations

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_exclusion_route as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402


def tree(files: dict) -> str:
    root = mkcase(prefix="exclusion-route-")
    for name, text in files.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def config(route: str, reason: str = "it cannot run in the build", guard_name: str = "scripts/check_x.py"):
    return {"profiles": {"ci": {"exclude": [{"guard": guard_name, "reason": reason,
                                             "route": route}]}}}


ROUTE = "post-deploy.yml" if False else ".github/workflows/post-deploy.yml runs it after a deploy"
WORKFLOW = "run: python3 scripts/check_x.py\n"


class ExclusionRouteTest(unittest.TestCase):
    def test_the_real_repository_passes(self):
        with open(os.path.join(ROOT, "scripts", "check_all.json"), encoding="utf-8") as fh:
            real = json.load(fh)
        problems, examined = guard.examine(real, ROOT)
        # The number of exclusions is read out of the config, not written here: a fixture that names a
        # count that grows stops testing anything the first time a second exclusion is added, and this
        # one did exactly that when the generator guard left the ci profile on 31 Dec.
        declared = sum(len(profile.get("exclude") or []) for profile in real["profiles"].values())
        self.assertEqual(problems, [])
        self.assertEqual(examined, declared)
        self.assertGreater(declared, 0)

    def test_the_route_and_the_workflow_agree(self):
        root = tree({"scripts/check_x.py": "", ".github/workflows/post-deploy.yml": WORKFLOW})
        problems, examined = guard.examine(config(ROUTE), root)
        self.assertEqual(problems, [])
        self.assertEqual(examined, 1)

    def test_a_route_naming_a_workflow_that_is_gone_fails(self):
        root = tree({"scripts/check_x.py": ""})
        problems, _examined = guard.examine(config(ROUTE), root)
        self.assertTrue(any("does not exist" in p for p in problems), problems)

    def test_a_workflow_that_stops_running_the_guard_fails(self):
        root = tree({"scripts/check_x.py": "", ".github/workflows/post-deploy.yml": "run: echo hi\n"})
        problems, _examined = guard.examine(config(ROUTE), root)
        self.assertTrue(any("it does not run this guard" in p for p in problems), problems)

    def test_a_route_naming_two_workflows_fails_if_one_of_them_does_not_run_the_guard(self):
        root = tree({"scripts/check_x.py": "",
                     ".github/workflows/post-deploy.yml": WORKFLOW,
                     ".github/workflows/nightly.yml": "run: python3 scripts/check_all.py\n"})
        problems, _examined = guard.examine(
            config(".github/workflows/post-deploy.yml and .github/workflows/nightly.yml run it"), root)
        self.assertTrue(any("nightly.yml and it does not run this guard" in p for p in problems),
                        problems)

    def test_the_nightly_workflow_runs_the_whole_gate_with_no_profile(self):
        """A cron that ran the CI profile would exclude the same guard and promise nothing."""
        path = os.path.join(ROOT, ".github", "workflows", "nightly.yml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("python3 scripts/check_all.py", text)
        self.assertNotIn("check_all.py --profile", text)

    def test_a_route_naming_no_workflow_is_a_habit_not_a_mechanism(self):
        root = tree({"scripts/check_x.py": ""})
        problems, _examined = guard.examine(
            config("the local runner and the deploy verification after each push"), root)
        self.assertTrue(any("habit rather than a mechanism" in p for p in problems), problems)

    def test_an_exclusion_with_no_reason_fails(self):
        root = tree({"scripts/check_x.py": "", ".github/workflows/post-deploy.yml": WORKFLOW})
        problems, _examined = guard.examine(config(ROUTE, reason="   "), root)
        self.assertTrue(any("no reason" in p for p in problems), problems)

    def test_an_exclusion_for_a_guard_that_is_not_there_fails(self):
        root = tree({".github/workflows/post-deploy.yml": WORKFLOW})
        problems, _examined = guard.examine(config(ROUTE), root)
        self.assertTrue(any("does not have" in p for p in problems), problems)

    def test_no_profiles_at_all_cannot_decide(self):
        problems, examined = guard.examine({}, ROOT)
        self.assertEqual(examined, 0)
        self.assertTrue(any("not a pass" in p for p in problems), problems)

    def test_the_scheduled_workflow_this_guard_names_is_in_the_tree(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, ".github", "workflows", "post-deploy.yml")))

    def test_a_misspelled_exclude_key_is_named_rather_than_passed_vacuously(self):
        # On 30 Dec a probe renamed "exclude" to "excluded" in check_all.json: the guard examined no
        # exclusion, checked no route, and printed a pass line saying "0 exclusion(s), each with a
        # reason". An unknown key is a typo, and a typo here silently disables the check.
        problems, examined = guard.examine({"profiles": {"ci": {"excluded": []}}}, ROOT)
        self.assertEqual(examined, 0)
        self.assertEqual(len(problems), 1)
        self.assertIn("'excluded' is not a key this guard reads", problems[0])

    def test_the_keys_the_guard_reads_are_accepted(self):
        problems, _ = guard.examine({"profiles": {"ci": {"exclude": [], "note": "why"}}}, ROOT)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
