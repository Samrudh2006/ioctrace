"""The terminal's FIELDS table has to line up, whatever the values are.

Reading `python3 -m ioctrace example.com` on 30 Dec showed the source column starting at thirteen
different x positions: the value column was padded to 50 characters while `_short` allows 72, so
every value between the two pushed the rest of the row right. Measured on that run, the field rows
were 122 to 163 characters wide; nothing compared them, because the table had only ever been read by
eye and the eye forgives a ragged column.

These tests build the rows directly, so they need no network and no captured case: what is held here
is the layout, not the data.
"""

from __future__ import annotations

import unittest

from ioctrace.evidence import Evidence
from ioctrace.render import FIELD_WIDTH, markdown, terminal

VERDICT = {"score": 0, "band": "no_signal", "band_meaning": "nothing matched", "signals": [],
           "basis": {"fields": 0, "sources_failed": 0, "signals_fired": 0, "sources_answered": 1,
                     "fields_with_provenance": 0}}


def evidence(fields: list) -> Evidence:
    ev = Evidence(indicator="example.com", kind="domain", host="example.com",
                  collected_at="2026-12-30T07:04:18Z")
    for index, (value, source) in enumerate(fields):
        ev.add("field.%d" % index, value, source,
               "https://dns.google/resolve?name=example.com&type=A", "2026-12-30T07:04:18Z")
    return ev


def rendered(fields: list) -> list:
    ev = evidence(fields)
    text = terminal(ev, dict(VERDICT, basis={"fields": len(fields), "sources_failed": 0,
                                            "signals_fired": 0, "sources_answered": 1,
                                            "fields_with_provenance": len(fields)}))
    return [line for line in text.splitlines()
            if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith("Z")]


class TerminalTableTest(unittest.TestCase):
    def test_every_field_row_is_the_same_width(self):
        rows = rendered([("NOERROR", "Google Public DNS (DoH)"),
                         (["172.66.147.243", "104.20.23.154"], "Google Public DNS (DoH)"),
                         (True, "RDAP (rdap.org bootstrap)")])
        self.assertEqual(len(rows), 3, "the table did not render three rows")
        self.assertEqual(len({len(row) for row in rows}), 1,
                         "the field rows are ragged: %r" % [len(row) for row in rows])

    def test_a_value_at_the_truncation_width_keeps_the_columns_aligned(self):
        # 50 to 72 characters was the range that used to push the source column right.
        for width in (49, 50, 51, 60, FIELD_WIDTH - 1, FIELD_WIDTH, FIELD_WIDTH + 5):
            rows = rendered([("x" * width, "Google Public DNS (DoH)"), ("short", "Google Public DNS (DoH)")])
            self.assertEqual(len(rows), 2)
            self.assertEqual(len({len(row) for row in rows}), 1,
                             "a %d-character value made the rows ragged: %r"
                             % (width, [len(row) for row in rows]))

    def test_source_names_of_different_lengths_keep_the_fetch_times_aligned(self):
        rows = rendered([("1", "Direct HTTP request (socket)"),
                         ("2", "OpenPhish community feed (public download)")])
        self.assertEqual(len({len(row) for row in rows}), 1,
                         "two source names of different lengths made the rows ragged: %r"
                         % [len(row) for row in rows])


class BandLabelTest(unittest.TestCase):
    def test_the_terminal_calls_the_band_what_the_page_calls_it(self):
        ev = evidence([("1", "Google Public DNS (DoH)")])
        text = terminal(ev, dict(VERDICT, band="no_signal",
                                 basis={"fields": 1, "sources_failed": 0, "signals_fired": 0,
                                        "sources_answered": 1, "fields_with_provenance": 1}))
        self.assertIn("band: NO SIGNAL", text,
                      "the terminal still renders the enum rather than the page's label: %r"
                      % [line for line in text.splitlines() if line.startswith("VERDICT")])


class MarkdownCellTest(unittest.TestCase):
    def test_a_pipe_anywhere_in_a_row_does_not_add_a_cell(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com",
                      collected_at="2026-12-30T07:04:18Z")
        ev.add("web.title", "Example | Domain", "Direct | HTTP request",
               "https://example.com/?a=1|2", "2026-12-30T07:04:18Z")
        verdict = dict(VERDICT, band="no_signal",
                       basis={"fields": 1, "sources_failed": 0, "signals_fired": 0,
                              "sources_answered": 1, "fields_with_provenance": 1})
        text = markdown(ev, verdict)
        rows = [line for line in text.splitlines()
                if line.startswith("| `web.title`")]
        self.assertEqual(len(rows), 1, "the field row was not rendered")
        # Five columns: the row must carry six pipes for five cells, and the escaped pipes must
        # not count as separators.
        unescaped = rows[0].replace("\\|", "")
        self.assertEqual(unescaped.count("|"), 6,
                         "a pipe inside a value split the row into extra cells: %r" % rows[0])


if __name__ == "__main__":
    unittest.main()
