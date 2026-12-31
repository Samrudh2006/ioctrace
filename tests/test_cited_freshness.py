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
