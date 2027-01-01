"""A citation is judged on two dates, and absence of a date is not a pass.

The page quoted a comparison file's numbers for about forty minutes after the tool had changed
underneath it, and nothing in the repository could notice, because the number was cited rather
than computed. The guard compares the citing document's last commit with the cited file's own
measured date - never with today - and fails when the sentence is older than the file, when the
file cannot be dated, or when the document's date cannot be read at all.

These plant each of those three states, and the one that must stay quiet.
"""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_cited_freshness as fresh  # noqa: E402


def stamp(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def rows(document_time, source_time):
    return [("index.html", "bench/results/example.json", document_time, source_time, None)]


class FreshnessTests(unittest.TestCase):
    def test_a_document_older_than_its_source_fails(self):
        problems = fresh.judge(rows(stamp("2026-12-01T00:00:00Z"), stamp("2026-12-20T00:00:00Z")))
        self.assertEqual(len(problems), 1)
        self.assertIn("may have moved", problems[0])

    def test_a_document_newer_than_its_source_passes(self):
        self.assertEqual(fresh.judge(rows(stamp("2026-12-20T00:00:00Z"), stamp("2026-12-01T00:00:00Z"))), [])

    def test_a_cited_file_with_no_date_fails(self):
        problems = fresh.judge(rows(stamp("2026-12-20T00:00:00Z"), None))
        self.assertEqual(len(problems), 1)
        self.assertIn("no measured date", problems[0])

    def test_a_document_whose_date_cannot_be_read_fails(self):
        problems = fresh.judge(rows(None, stamp("2026-12-01T00:00:00Z")))
        self.assertEqual(len(problems), 1)
        self.assertIn("not checked", problems[0])

    def test_a_missing_cited_file_fails(self):
        problems = fresh.judge([("README.md", "bench/results/gone.json", None, None,
                                 "the cited file does not exist")])
        self.assertEqual(len(problems), 1)
        self.assertIn("does not exist", problems[0])

    def test_an_exception_with_a_reason_is_skipped(self):
        self.assertEqual(fresh.judge([("README.md", "results/figures.json", None, None, None)]), [])

    def test_every_exception_states_a_reason(self):
        for path, why in fresh.EXCEPTIONS.items():
            self.assertTrue(why.strip(), path)
            self.assertGreater(len(why), 30, path)


class ValueTests(unittest.TestCase):
    """The five false positives the first substring version reported are the specification."""

    def held(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cited.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(body, handle)
            return fresh.measured_numbers(path)

    def test_one_point_zero_zero_matches_one_point_zero(self):
        self.assertTrue(fresh._states_a_held_value("1.00", self.held({"ratio": 1.0})))

    def test_a_rounded_display_matches_the_precise_value(self):
        self.assertTrue(fresh._states_a_held_value("0.98", self.held({"answer_rate": 0.981})))

    def test_a_different_number_does_not_round_to_it(self):
        self.assertFalse(fresh._states_a_held_value("0.97", self.held({"answer_rate": 0.981})))

    def test_a_version_string_is_not_a_measurement(self):
        sentence = "75 by 1.1.91, 25 by 1.1.76, so a match is"
        self.assertEqual(fresh.decimals_in_sentence(sentence), [])

    def test_a_number_in_the_files_prose_is_not_a_value_it_holds(self):
        held = self.held({"seconds_min": 0.35, "note": "the first run recorded 0.18-7.96 s"})
        self.assertIn(0.35, held)
        self.assertNotIn(0.18, held, "a history note made the stale number look held")

    def test_a_planted_wrong_number_is_a_finding_and_a_true_one_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "bench", "results"))
            with open(os.path.join(tmp, "bench", "results", "comparison.json"), "w", encoding="utf-8") as handle:
                json.dump({"seconds_min": 0.35, "seconds_max": 4.92}, handle)
            with open(os.path.join(tmp, "index.html"), "w", encoding="utf-8") as handle:
                handle.write("<li>a run took 0.18-7.96 s <span>source: bench/results/comparison.json</span></li>")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(len(fresh.value_findings()), 2)
            with open(os.path.join(tmp, "index.html"), "w", encoding="utf-8") as handle:
                handle.write("<li>a run took 0.35-4.92 s <span>source: bench/results/comparison.json</span></li>")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.value_findings(), [])


class CoverageTests(unittest.TestCase):
    """A document that cites results and is in no list is a citation nobody is watching."""

    def test_a_document_that_cites_results_is_checked_without_being_listed(self):
        """The set is derived: citing a results file is what makes a document checked.

        This used to assert that an unlisted citing document was FOUND by a coverage check, and the
        fix each time was to add it to a list. Two new documents failed that way in one evening, so
        the list is gone: the same fixture now has to appear in the checked set without anyone
        naming it.
        """
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "notes.md"), "w", encoding="utf-8") as handle:
                handle.write("see bench/results/summary.json for the number\n")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.documents(), ["notes.md"])
                self.assertEqual(fresh.uncovered(), [])

    def test_a_document_that_cites_nothing_is_not_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "notes.md"), "w", encoding="utf-8") as handle:
                handle.write("no results file is named here\n")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.documents(), [])

    def test_a_history_document_is_exempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("index.html", "CHANGELOG.md"):
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as handle:
                    handle.write("see bench/results/summary.json\n")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.documents(), ["index.html"])
                self.assertEqual(fresh.uncovered(), [])

    def test_tests_and_bench_are_not_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "notes.md"), "w", encoding="utf-8") as handle:
                handle.write("see bench/results/summary.json\n")
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.uncovered(), [])

    def test_every_history_entry_states_a_reason(self):
        for name, why in fresh.HISTORY.items():
            self.assertGreater(len(why), 40, name)


class DateReadingTests(unittest.TestCase):
    def test_the_files_own_date_is_preferred_to_its_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "summary-2020-01-01.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"measured_at": "2026-12-29T02:51:09Z"}, handle)
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.cited_date("summary-2020-01-01.json"),
                                 stamp("2026-12-29T02:51:09Z"))

    def test_a_date_in_the_name_is_used_when_the_body_has_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "spot-check-2026-12-27.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"rows": []}, handle)
            with unittest.mock.patch.object(fresh, "ROOT", tmp):
                self.assertEqual(fresh.cited_date("spot-check-2026-12-27.json"),
                                 stamp("2026-12-27T00:00:00Z"))


if __name__ == "__main__":
    unittest.main()
