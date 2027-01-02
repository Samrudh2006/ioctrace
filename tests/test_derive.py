"""The split, the source health and the capture interval, checked on rows this test owns.

The committed numbers are checked against `bench/results/rows.csv` by
`scripts/check_bench_split.py`. These check the arithmetic itself, so a change that
quietly counts the wrong group fails here rather than after a re-capture.
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "bench"))

import derive  # noqa: E402


def rows(*pairs):
    return [{"indicator": "i%d" % n, "seconds": str(seconds), "source_errors": str(errors)}
            for n, (seconds, errors) in enumerate(pairs)]


class SplitTests(unittest.TestCase):
    def test_the_two_groups_are_split_by_source_state(self):
        block = derive.latency_by_source_state(rows((1.0, 0), (2.0, 0), (9.0, 1), (11.0, 3)))
        # Nearest rank, so at two values p95 is the larger one. This test used to assert 1.0 for the
        # first group - the smaller value - which is the defect it was written under: the page then
        # published "median 1.5 s, p95 1.0 s" and a reader was right to distrust both numbers.
        self.assertEqual(block["every_source_answered"], {"indicators": 2, "median": 1.5, "p95": 2.0})
        self.assertEqual(block["a_source_failed_or_refused"], {"indicators": 2, "median": 10.0, "p95": 11.0})

    def test_a_percentile_cannot_sit_below_the_median_beside_it(self):
        for values in ([5.0], [1.0, 2.0], [1.0, 2.0, 3.0], [3.0, 1.0, 2.0, 9.0]):
            with self.subTest(values=values):
                self.assertGreaterEqual(derive.p95(values), derive.median(values),
                                        "p95 %r is below the median of %r" % (derive.p95(values), values))

    def test_an_empty_group_reports_zero_instead_of_failing(self):
        block = derive.latency_by_source_state(rows((1.0, 0), (2.0, 0)))
        self.assertEqual(block["a_source_failed_or_refused"], {"indicators": 0, "median": 0, "p95": 0})

    def test_a_missing_error_count_counts_as_no_error(self):
        block = derive.latency_by_source_state([{"seconds": "1.0", "source_errors": ""}])
        self.assertEqual(block["every_source_answered"]["indicators"], 1)

    def test_availability_counts_indicators_and_attempts_separately(self):
        block = derive.source_availability(rows((1.0, 0), (2.0, 2), (3.0, 1)))
        self.assertEqual(block["indicators_total"], 3)
        self.assertEqual(block["indicators_with_an_error"], 2)
        self.assertEqual(block["source_errors"], 3)


class CaptureIntervalTests(unittest.TestCase):
    def setUp(self):
        self.dir = mkcase()

    def write(self, name, stamp):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"generated_at": stamp}, fh)

    def test_the_previous_capture_is_the_newest_older_one(self):
        self.write("summary-2026-12-24.json", "2026-12-24T07:33:06Z")
        self.write("summary-2026-12-26.json", "2026-12-26T07:00:00Z")
        self.write("summary.json", "2026-12-27T06:18:50Z")
        self.assertEqual(derive.previous_capture("2026-12-27T06:18:50Z", self.dir), "2026-12-26T07:00:00Z")

    def test_the_interval_is_in_hours_and_rounded(self):
        self.assertEqual(derive.capture("2026-12-27T06:18:50Z", "2026-12-24T07:33:06Z")["hours_since_previous"], 70.8)

    def test_the_first_capture_says_none_rather_than_inventing_one(self):
        block = derive.capture("2026-12-24T07:33:06Z", "")
        self.assertEqual(block["previous_capture_at"], "")
        self.assertNotIn("hours_since_previous", block)

    def test_a_capture_is_not_its_own_predecessor(self):
        self.write("summary.json", "2026-12-27T06:18:50Z")
        self.assertEqual(derive.previous_capture("2026-12-27T06:18:50Z", self.dir), "")


class AttemptLogTests(unittest.TestCase):
    """Every run asks the free sources again, so every run is logged."""

    def setUp(self):
        self.dir = mkcase()

    def write(self, name, stamp):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as fh:
            json.dump({"generated_at": stamp}, fh)

    def test_an_attempt_is_logged_once(self):
        derive.record_attempt("2026-12-28T20:15:00Z", self.dir)
        derive.record_attempt("2026-12-28T20:15:00Z", self.dir)
        derive.record_attempt("2026-12-28T20:18:00Z", self.dir)
        self.assertEqual([e["at"] for e in derive.read_attempts(self.dir)],
                         ["2026-12-28T20:15:00Z", "2026-12-28T20:18:00Z"])

    def test_the_capture_attempt_is_not_its_own_predecessor(self):
        derive.record_attempt("2026-12-28T20:15:00Z", self.dir)
        derive.record_attempt("2026-12-28T20:18:00Z", self.dir)
        derive.mark_capture("2026-12-28T20:18:00Z", "2026-12-28T20:19:59Z", self.dir)
        self.assertEqual(derive.previous_attempt("2026-12-28T20:19:59Z", self.dir),
                         "2026-12-28T20:15:00Z")

    def test_an_attempt_after_the_capture_is_not_the_previous_one(self):
        derive.record_attempt("2026-12-28T20:15:00Z", self.dir)
        derive.mark_capture("2026-12-28T20:15:00Z", "2026-12-28T20:19:59Z", self.dir)
        derive.record_attempt("2026-12-28T21:30:00Z", self.dir)
        self.assertEqual(derive.previous_attempt("2026-12-28T20:19:59Z", self.dir), "")

    def test_the_replaced_capture_is_archived_so_the_next_one_can_name_it(self):
        self.write("summary.json", "2026-12-27T06:18:50Z")
        target = derive.archive_capture(self.dir)
        self.assertTrue(os.path.exists(target))
        self.assertTrue(target.endswith("summary-2026-12-27.json"))
        self.assertEqual(derive.previous_capture("2026-12-28T20:49:59Z", self.dir),
                         "2026-12-27T06:18:50Z")

    def test_a_second_capture_in_one_day_replaces_the_days_file(self):
        """The day's file holds that day's newest capture, not its first.

        A capture that is not archived is a capture the next one cannot name: on
        2026-12-29 the previous capture was reported as the 28th's 20:49 run when the
        23:24 one was the one it actually replaced.
        """
        self.write("summary.json", "2026-12-28T20:49:59Z")
        derive.archive_capture(self.dir)
        self.write("summary.json", "2026-12-28T23:24:14Z")
        derive.archive_capture(self.dir)
        with open(os.path.join(self.dir, "summary-2026-12-28.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["generated_at"], "2026-12-28T23:24:14Z")

    def test_a_plan_run_in_chunks_is_one_capture_not_several_attempts(self):
        """Every chunk of a plan asks the sources again, and all of them made this capture."""
        derive.record_attempt("2026-12-28T23:23:15Z", self.dir)
        derive.record_attempt("2026-12-29T02:46:49Z", self.dir)
        derive.record_attempt("2026-12-29T02:48:13Z", self.dir)
        derive.record_attempt("2026-12-29T02:49:37Z", self.dir)
        derive.record_attempt("2026-12-29T02:51:01Z", self.dir)
        derive.mark_capture("2026-12-29T02:51:01Z", "2026-12-29T02:51:09Z", self.dir,
                            plan_start="2026-12-29T02:46:49Z")
        self.assertEqual(derive.previous_attempt("2026-12-29T02:51:09Z", self.dir),
                         "2026-12-28T23:23:15Z")
        self.assertEqual(derive.plan_attempts("2026-12-29T02:51:09Z", self.dir),
                         ["2026-12-29T02:46:49Z", "2026-12-29T02:48:13Z",
                          "2026-12-29T02:49:37Z", "2026-12-29T02:51:01Z"])

    def test_archiving_twice_keeps_one_file(self):
        self.write("summary.json", "2026-12-27T06:18:50Z")
        first = derive.archive_capture(self.dir)
        second = derive.archive_capture(self.dir)
        self.assertEqual(first, second)
        self.assertEqual(sorted(f for f in os.listdir(self.dir) if f.startswith("summary-")),
                         ["summary-2026-12-27.json"])


class SourceReliabilityTests(unittest.TestCase):
    """Per-source rates are counted from the case files, where they can be recounted."""

    @staticmethod
    def case(fields=(), errors=()):
        return {"evidence": {
            "fields": [{"key": "k%d" % n, "source": source} for n, source in enumerate(fields)],
            "errors": [{"source": source} for source in errors]}}

    def rates(self, *cases):
        block = derive.source_reliability(list(cases))
        return {item["source"]: item for item in block["sources"]}

    def test_a_source_counts_once_per_case_however_many_fields_it_produced(self):
        rates = self.rates(self.case(fields=["DNS", "DNS", "DNS"]), self.case(fields=["DNS"]))
        self.assertEqual(rates["DNS"]["answered"], 2)
        self.assertEqual(rates["DNS"]["asked"], 2)
        self.assertEqual(rates["DNS"]["answer_rate"], 1.0)

    def test_answering_and_then_refusing_in_one_case_is_one_case_asked(self):
        rates = self.rates(self.case(fields=["CT"], errors=["CT"]))
        self.assertEqual(rates["CT"]["asked"], 1)
        self.assertEqual(rates["CT"]["answer_rate"], 1.0)

    def test_a_source_that_was_never_asked_is_not_charged_a_failure(self):
        rates = self.rates(self.case(fields=["DNS"]), self.case(fields=["DNS"]))
        self.assertEqual(set(rates), {"DNS"})

    def test_a_source_that_only_ever_failed_reports_zero(self):
        rates = self.rates(self.case(errors=["RDAP"]), self.case(errors=["RDAP"]))
        self.assertEqual(rates["RDAP"]["answer_rate"], 0.0)
        self.assertEqual(rates["RDAP"]["asked"], 2)

    def test_the_worst_source_sorts_first_among_equals(self):
        block = derive.source_reliability([
            self.case(fields=["A"], errors=["B"]),
            self.case(fields=["A"], errors=["B"]),
        ])
        self.assertEqual([item["source"] for item in block["sources"]], ["B", "A"])


if __name__ == "__main__":
    unittest.main()
