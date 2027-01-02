"""The CI profile cannot shrink without saying so.

CI invoked 21 of this repository's 65 guards while the local runner invoked all 65, so a green build
covered a third of the suite and nothing measured the gap. The profile is the fix, and its three
failure modes are what this holds: an exclusion naming a guard that does not exist, an exclusion
without a reason and a route, and a profile name that is not in the config.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_all  # noqa: E402
from temp_root import mkcase  # noqa: E402


class CiProfileTest(unittest.TestCase):
    def setUp(self):
        self.saved = check_all.CONFIG
        self.dir = mkcase(prefix="ci-profile-")
        self.config = os.path.join(self.dir, "check_all.json")
        check_all.CONFIG = self.config

    def tearDown(self):
        check_all.CONFIG = self.saved
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, payload):
        with open(self.config, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def guards(self):
        return [(os.path.join(ROOT, "scripts", "check_page.py"), []),
                (os.path.join(ROOT, "scripts", "check_build.py"), [])]

    def test_a_profile_with_no_exclusions_runs_every_guard(self):
        self.write({"guard_floor": 1, "profiles": {"ci": {"exclude": []}}})
        kept = check_all.apply_profile("ci", self.guards())
        self.assertEqual(len(kept), 2)

    def test_an_exclusion_naming_an_unknown_guard_fails(self):
        self.write({"guard_floor": 1, "profiles": {"ci": {"exclude": [
            {"guard": "scripts/check_gone.py", "reason": "no longer runs in the build at all",
             "route": "nightly"}]}}})
        with self.assertRaises(SystemExit) as caught:
            check_all.apply_profile("ci", self.guards())
        self.assertIn("not one of this runner's guards", str(caught.exception))

    def test_an_exclusion_without_a_reason_or_route_fails(self):
        self.write({"guard_floor": 1, "profiles": {"ci": {"exclude": [
            {"guard": "scripts/check_page.py", "reason": "", "route": ""}]}}})
        with self.assertRaises(SystemExit) as caught:
            check_all.apply_profile("ci", self.guards())
        self.assertIn("without a reason and a route", str(caught.exception))

    def test_a_named_exclusion_is_removed_and_the_rest_kept(self):
        self.write({"guard_floor": 1, "profiles": {"ci": {"exclude": [
            {"guard": "scripts/check_page.py", "reason": "needs the deployed site, not the checkout",
             "route": "the post-deploy workflow"}]}}})
        kept = check_all.apply_profile("ci", self.guards())
        self.assertEqual([os.path.basename(p) for p, _ in kept], ["check_build.py"])

    def test_an_unknown_profile_fails(self):
        self.write({"guard_floor": 1, "profiles": {"ci": {"exclude": []}}})
        with self.assertRaises(SystemExit) as caught:
            check_all.apply_profile("nightly", self.guards())
        self.assertIn("no profile", str(caught.exception))


if __name__ == "__main__":
    unittest.main()


class FloorTest(unittest.TestCase):
    """The floor guards the guard set, not what a profile leaves behind.

    The first CI profile run went red with "only 65 guard(s) are enumerated and the floor is 66"
    beside its own line "65 of 66 run here, 1 excluded by name": an exclusion read to the floor as a
    deleted guard. Both directions are held here.
    """

    def test_an_exclusion_does_not_trip_the_floor(self):
        self.assertEqual(check_all.floor_problem(66, 66), "")
        self.assertEqual(check_all.floor_problem(66, 65), "")

    def test_a_deleted_guard_trips_the_floor(self):
        message = check_all.floor_problem(65, 66)
        self.assertIn("only 65 guard(s) are enumerated and the floor is 66", message)
        self.assertIn("deleted or", message)
