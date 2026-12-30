"""A tampered case must actually differ from the one it came from.

`tampered()` raises a case's stored score by five. A case already at 100 cannot be raised, so the
"tampered" copy would be the original, and the guard would be asked to notice a change that was never
made - which reads as a guard that caught something when it was handed nothing to catch.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_replay_claim as guard  # noqa: E402


def case(score: int) -> str:
    folder = tempfile.mkdtemp(prefix="tamper-test-")
    path = os.path.join(folder, "case.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"schema": "ioctrace.case/1", "verdict": {"score": score, "band": "no_signal"}}, fh)
    return path


class ReplayTamperTest(unittest.TestCase):
    def test_a_case_that_can_be_raised_is_raised_by_five(self):
        out = guard.tampered(case(0))
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["verdict"]["score"], 5)

    def test_a_case_at_the_ceiling_is_refused_rather_than_copied_unchanged(self):
        with self.assertRaises(SystemExit) as caught:
            guard.tampered(case(100))
        self.assertIn("cannot be raised", str(caught.exception))

    def test_a_case_one_below_the_ceiling_is_raised_to_the_ceiling(self):
        out = guard.tampered(case(98))
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["verdict"]["score"], 100)

    def test_a_batch_row_at_the_ceiling_is_skipped_for_one_that_can_be_raised(self):
        payload = {"rows": [{"status": "done", "evidence": {"a": 1}, "verdict": {"score": 100}},
                            {"status": "done", "evidence": {"a": 2}, "verdict": {"score": 0}}]}
        folder = tempfile.mkdtemp(prefix="tamper-batch-")
        path = os.path.join(folder, "batch.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        out, row = guard.tampered_batch(path)
        self.assertEqual(row["verdict"]["score"], 5, "the row that could be raised was not the one taken")
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["rows"][1]["verdict"]["score"], 5)

    def test_a_batch_where_every_row_scores_100_is_refused(self):
        payload = {"rows": [{"status": "done", "evidence": {"a": 1}, "verdict": {"score": 100}}]}
        folder = tempfile.mkdtemp(prefix="tamper-batch-all-")
        path = os.path.join(folder, "batch.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        with self.assertRaises(SystemExit) as caught:
            guard.tampered_batch(path)
        self.assertIn("prove nothing", str(caught.exception))

    def test_the_real_committed_case_is_tamperable(self):
        real = os.path.join(ROOT, "bench", "results", "cases", "live-8.8.8.8.json")
        out = guard.tampered(real)
        self.assertTrue(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
