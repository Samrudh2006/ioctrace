"""The figure-to-line map is derived from the owner's own text, never typed.

`docs/figures-staleness.md` asks for the line a figure is computed from. That line has to come out of
the file, because a typed line number is the next thing to go stale - this repository already had a
typed "126.5 KB" break a mutation within the hour. These tests hold the two properties that matter: the
line is the one the value is actually on, and a key path that is not in the file is reported as missing
rather than guessed at.
"""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import figure_lines  # noqa: E402


class FigureLineTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.owner = os.path.join(self.folder.name, "owner.json")
        with open(self.owner, "w", encoding="utf-8") as fh:
            json.dump({"top": {"inner": {"deep": 7}},
                       "list": [{"answer_rate": 0.08}, {"answer_rate": 0.9}],
                       "same": 7}, fh, indent=2, sort_keys=True)

    def line_of(self, needle):
        with open(self.owner, encoding="utf-8") as fh:
            for number, text in enumerate(fh, start=1):
                if needle in text:
                    return number
        raise AssertionError("%r is not in the fixture" % needle)

    def positions(self):
        with mock.patch.object(figure_lines, "ROOT", self.folder.name):
            return figure_lines.positions("owner.json")

    def test_a_nested_value_maps_to_its_own_line(self):
        found = self.positions()
        self.assertEqual(found[("top", "inner", "deep")], self.line_of('"deep"'),
                         "a nested value was not mapped to the line it is on")

    def test_an_array_member_maps_to_its_own_line(self):
        found = self.positions()
        self.assertEqual(found[("list", 1, "answer_rate")], self.line_of('"answer_rate": 0.9'),
                         "an array member was not mapped to the line it is on")

    def test_a_repeated_value_is_not_confused_with_its_twin(self):
        # "same": 7 sits at the top level and "deep": 7 is nested; a mapping by value alone would
        # put them on the same line, which is the fault this reader exists to avoid.
        found = self.positions()
        self.assertNotEqual(found[("same",)], found[("top", "inner", "deep")])

    def test_a_key_path_that_is_not_in_the_file_is_reported_missing(self):
        with mock.patch.object(figure_lines, "ROOT", self.folder.name):
            with mock.patch.object(figure_lines, "FIGURES", os.path.join(self.folder.name, "f.json")):
                with open(os.path.join(self.folder.name, "f.json"), "w", encoding="utf-8") as fh:
                    json.dump({"figures": [{"name": "a figure", "file": "owner.json",
                                            "keys": ["top.absent"]}]}, fh)
                mapped, unmapped = figure_lines.mapping()
        self.assertEqual(mapped, [])
        self.assertEqual(len(unmapped), 1)
        self.assertIn("is not in the owner's text", unmapped[0][2])


if __name__ == "__main__":
    unittest.main()
