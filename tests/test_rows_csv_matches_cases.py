"""The committed rows.csv is one line per indicator, and every row agrees with its own case file.

What it would catch that nothing else does: on 31 December `bench/measure.py` wrote this file
with `atomic_io.write_text(..., newline="")`, which deletes every newline instead of leaving them
alone. The committed rows.csv became one 12 KB line: the header's last column glued onto the first
indicator, and a reader that split it by lines saw a single row. The arithmetic guards did not see
it because they parse the field stream, and `derive.py` read zero indicators rather than complaining
about the shape - the red only arrived in CI's generator harness. These assertions are about the
shape first: a header of the columns the harness writes, one line per indicator, and the count the
summary states, derived rather than pinned. Then each row is read back against the case file it
names, so a column that slips by one cannot pass as data.
"""

import csv
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROWS = os.path.join(ROOT, "bench", "results", "rows.csv")
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")

COLUMNS = ["indicator", "label", "label_source", "kind", "score", "band", "flagged", "signals",
           "fields", "fields_with_provenance", "source_errors", "skipped", "seconds", "case", "error"]


def load():
    with open(ROWS, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8")
    rows = list(csv.reader(text.splitlines()))
    return raw, rows[0], rows[1:]


class ShapeTests(unittest.TestCase):
    def test_the_file_is_one_line_per_indicator(self):
        raw, header, data = load()
        self.assertTrue(raw.endswith(b"\r\n"), "rows.csv does not end with a line terminator")
        self.assertEqual(raw.count(b"\n"), len(data) + 1,
                         "rows.csv does not have one line per row plus the header")
        self.assertEqual(len(data), len(raw.splitlines()) - 1)

    def test_the_header_is_the_columns_the_harness_writes(self):
        _, header, _ = load()
        self.assertEqual(header, COLUMNS)

    def test_every_row_has_every_column(self):
        _, _, data = load()
        short = [(n, len(r)) for n, r in enumerate(data) if len(r) != len(COLUMNS)]
        self.assertEqual(short, [], "a row does not have %d columns" % len(COLUMNS))

    def test_the_row_count_is_the_one_the_summary_states(self):
        _, _, data = load()
        with open(SUMMARY) as fh:
            stated = json.load(fh)["source_availability"]["indicators_total"]
        self.assertEqual(len(data), stated)


class AgainstTheCaseFilesTests(unittest.TestCase):
    def test_every_row_is_the_case_file_it_names(self):
        _, _, data = load()
        wrong = []
        for row in data:
            path = os.path.join(ROOT, row[13])
            self.assertTrue(os.path.exists(path), "%s names a case file that is not there: %s"
                            % (row[0], row[13]))
            with open(path) as fh:
                case = json.load(fh)
            evidence, verdict = case["evidence"], case["verdict"]
            # The row keeps the indicator as it was asked, so a www host the collector followed to
            # its registrable name differs by that prefix alone - which is the hop, not a slip.
            asked = row[0][4:] if row[0].startswith("www.") else row[0]
            if asked != evidence.get("indicator"):
                wrong.append((row[0], "indicator", evidence.get("indicator")))
            if row[3] != evidence.get("kind"):
                wrong.append((row[0], "kind", evidence.get("kind"), row[3]))
            if row[4] != str(verdict.get("score")):
                wrong.append((row[0], "score", verdict.get("score"), row[4]))
            if row[5] != str(verdict.get("band")):
                wrong.append((row[0], "band", verdict.get("band"), row[5]))
            signals = ",".join(s["id"] for s in verdict.get("signals", []))
            if row[7] != signals:
                wrong.append((row[0], "signals", signals, row[7]))
            if row[8] != str(len(evidence.get("fields") or {})):
                wrong.append((row[0], "fields", len(evidence.get("fields") or {}), row[8]))
            if row[10] != str(len(evidence.get("errors") or [])):
                wrong.append((row[0], "source_errors", len(evidence.get("errors") or []), row[10]))
        self.assertEqual(wrong, [], "rows disagree with the case files they name")

    def test_the_seconds_column_is_a_number(self):
        _, _, data = load()
        bad = [row[0] for row in data if not row[12].replace(".", "", 1).isdigit()]
        self.assertEqual(bad, [], "a row has a wall clock that is not a number")


if __name__ == "__main__":
    unittest.main()
