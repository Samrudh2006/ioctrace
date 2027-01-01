"""Every guard is run by something, and the suite says which ones it does not run.

On 1 January this repository had 654 tests green on a tree where scripts/check_figures_stale.py crashed with an
IndexError: the suite did not run that guard, and only the exhaustive CI job did. A check that runs in one place
is a check that is not running where you think it is, and the count of guards the suite does not run was a fact
nobody had written down.

This census requires every scripts/check_*.py to be named by the suite or listed in scripts/suite_skips.json with
a reason and the route that does run it, and it asserts that file's length - so a new guard that nothing runs is a
red build, and a guard deleted from the skip file's excuse list is noticed rather than inherited.
"""

from __future__ import annotations

import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIPS = os.path.join(ROOT, "scripts", "suite_skips.json")
# The number of guards the suite does not run. Changing it is a decision, not a side effect: it goes down when a
# guard is brought into the suite and up only with a reason in suite_skips.json.
EXPECTED_SKIPS = 26


def guards() -> list:
    return sorted(name for name in os.listdir(os.path.join(ROOT, "scripts"))
                  if name.startswith("check_") and name.endswith(".py"))


def suite_text() -> str:
    folder = os.path.join(ROOT, "tests")
    return "".join(open(os.path.join(folder, name), encoding="utf-8").read()
                   for name in sorted(os.listdir(folder)) if name.endswith(".py"))


class GuardCensusTests(unittest.TestCase):
    def test_every_guard_is_run_by_the_suite_or_named_with_a_reason(self):
        with open(SKIPS, encoding="utf-8") as fh:
            skips = {name: why for name, why in json.load(fh).items() if not name.startswith("_")}
        text = suite_text()
        missing = [name for name in guards()
                   if name not in text and name[:-3] not in text and name not in skips]
        self.assertEqual(missing, [], "these guards are run by neither the suite nor a named route: %s"
                         % ", ".join(missing))

    def test_the_skip_list_names_only_guards_that_exist_and_says_why(self):
        with open(SKIPS, encoding="utf-8") as fh:
            skips = {name: why for name, why in json.load(fh).items() if not name.startswith("_")}
        known = set(guards())
        self.assertEqual(sorted(set(skips) - known), [],
                         "the skip list excuses guards that are not in this tree, so it can outlive them")
        thin = [name for name, why in skips.items() if len(why) < 30 or "runs it" not in why]
        self.assertEqual(thin, [], "a skip has to say why and where the guard does run: %s" % ", ".join(thin))

    def test_the_number_the_suite_does_not_run_is_the_number_asserted(self):
        with open(SKIPS, encoding="utf-8") as fh:
            skips = {name: why for name, why in json.load(fh).items() if not name.startswith("_")}
        self.assertEqual(len(skips), EXPECTED_SKIPS,
                         "the count of guards the suite does not run changed: %d now, %d asserted - a guard "
                         "brought into the suite lowers it, a new guard raises it only with a reason"
                         % (len(skips), EXPECTED_SKIPS))
