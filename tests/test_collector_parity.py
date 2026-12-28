"""The page and the command line collect the same fields from the same answers.

Two copies of the same logic drift, and this repository watched it happen twice in
one night: the DNS negative answer, and four wrong-shape readings. Each time the
fix had to be made twice, and only because someone remembered the other copy.
`bench/parity_collectors.py` runs both over one scenario of canned answers and
compares what they recorded; this is that comparison in the suite.
"""

import copy
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bench"))

import parity_collectors  # noqa: E402


class CollectorParityTests(unittest.TestCase):
    def test_the_page_and_the_command_line_record_the_same_fields(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed here, so the page's collectors cannot be run")
        result = subprocess.run(["python3", os.path.join("bench", "parity_collectors.py")],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("parity:", result.stdout)


class CaptureTests(unittest.TestCase):
    """A case that says it came from a live source must still match that capture."""

    def setUp(self):
        with open(os.path.join(ROOT, "bench", "scenario-collectors.json"), encoding="utf-8") as fh:
            self.scenario = json.load(fh)

    def test_the_committed_scenario_matches_its_captures(self):
        self.assertEqual(parity_collectors.check_captures(self.scenario), [])

    def test_a_case_whose_body_drifted_from_its_capture_is_flagged(self):
        scenario = copy.deepcopy(self.scenario)
        for case in scenario["cases"]:
            if case.get("capture"):
                for route in case["routes"]:
                    if route.get("status", 200) >= 400:
                        route["body"] = {"code": "invented", "message": "not what the source said"}
        problems = parity_collectors.check_captures(scenario)
        self.assertTrue(problems)
        self.assertIn("not the captured body", problems[0])

    def test_no_committed_route_is_shadowed(self):
        self.assertEqual(parity_collectors.check_routes(self.scenario), [])

    def test_a_route_shadowed_by_an_earlier_one_is_flagged(self):
        scenario = copy.deepcopy(self.scenario)
        case = next(c for c in scenario["cases"] if c["indicator"] == "example.com")
        case["routes"] = [{"match": "type=A", "body": {"Status": 0, "Answer": [{"data": "93.184.216.34"}]}},
                          {"match": "type=AAAA", "body": {"Status": 0, "Answer": [{"data": "2606:2800:220::1"}]}}]
        problems = parity_collectors.check_routes(scenario)
        self.assertTrue(problems)
        self.assertIn("can never be reached", problems[0])

    def test_a_case_without_a_shape_is_flagged(self):
        scenario = copy.deepcopy(self.scenario)
        for case in scenario["cases"]:
            case.pop("shape", None)
        problems = parity_collectors.check_captures(scenario)
        self.assertTrue(problems)
        self.assertIn("does not say whether it is captured or invented", problems[0])

    def test_an_invented_case_may_not_name_a_capture(self):
        scenario = copy.deepcopy(self.scenario)
        for case in scenario["cases"]:
            if case.get("shape") == "invented":
                case["capture"] = "bench/captures/certspotter-403-long-name.json"
                break
        problems = parity_collectors.check_captures(scenario)
        self.assertTrue(problems)
        self.assertIn("an invented case names a capture file", problems[0])

    def test_a_case_that_names_a_missing_capture_is_flagged(self):
        scenario = copy.deepcopy(self.scenario)
        for case in scenario["cases"]:
            if case.get("capture"):
                case["capture"] = "bench/captures/does-not-exist.json"
        problems = parity_collectors.check_captures(scenario)
        self.assertTrue(problems)
        self.assertIn("does not exist", problems[0])


if __name__ == "__main__":
    unittest.main()
