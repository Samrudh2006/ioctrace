"""A bench run that stopped early is not a measurement, and must not overwrite one.

`bench/measure.py` stops starting new indicators after `--budget` seconds and resumes from
`progress.json` on the next run. What it did with the numbers it had was the fault: a run
that reached 28 of 75 indicators wrote `summary.json` anyway, and every renderer reads
that file - so a partial run would have replaced the 75-indicator measurement behind the
README with whatever it happened to reach.

Found by running it: a budgeted run wrote a summary with `benign_total: 0` (the benign
sample had not started) and 28 replay cases, which the README would then have quoted.
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from bench import measure  # noqa: E402


class BenchPartialTests(unittest.TestCase):
    def test_a_complete_run_writes_the_artefacts_the_renderers_read(self):
        summary, rows = measure.output_paths(True)
        self.assertTrue(summary.endswith(os.path.join("results", "summary.json")), summary)
        self.assertTrue(rows.endswith(os.path.join("results", "rows.csv")), rows)

    def test_a_partial_run_never_writes_the_measured_files(self):
        summary, rows = measure.output_paths(False)
        self.assertNotEqual(os.path.basename(summary), "summary.json",
                            "a partial run would replace the measurement")
        self.assertNotEqual(os.path.basename(rows), "rows.csv")
        self.assertIn("partial", os.path.basename(summary))
        self.assertIn("partial", os.path.basename(rows))

    def test_the_run_marks_itself_partial_in_the_file_it_writes(self):
        with open(os.path.join(ROOT, "bench", "measure.py"), encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn("complete = len(rows) == len(plan)", source,
                      "measure.py no longer decides whether the plan was finished")
        self.assertIn('summary["partial"]', source,
                      "a partial run does not mark itself partial in what it writes")
        self.assertIn("it did not replace summary.json", source)

    def test_progress_whose_case_is_gone_is_re_evaluated_not_fatal(self):
        """A resumed run used to die on FileNotFoundError at the replay step."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "cases"), exist_ok=True)
            with open(os.path.join(tmp, "cases", "present.json"), "w", encoding="utf-8") as fh:
                fh.write("{}")
            progress = {
                "kept.example": {"case": "cases/present.json"},
                "gone.example": {"case": "cases/missing.json"},
                "errored.example": {"case": ""},
            }
            kept = measure.usable_progress(progress, root=tmp)
            self.assertIn("kept.example", kept)
            self.assertNotIn("gone.example", kept, "an entry with no case on disk would crash the replay")
            self.assertIn("errored.example", kept, "an entry with nothing to replay is not a missing file")

    def test_the_committed_summary_is_not_a_partial_one(self):
        with open(os.path.join(ROOT, "bench", "results", "summary.json"), encoding="utf-8") as fh:
            summary = json.load(fh)
        self.assertNotIn("partial", summary,
                         "the committed summary is from a budgeted run; re-run the bench to completion")


if __name__ == "__main__":
    unittest.main()
