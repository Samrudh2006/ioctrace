"""A list value is its items joined, not a Python repr.

The terminal and the Markdown report printed `['140.82.114.4']` where the page printed
`140.82.114.4`, so the surface an analyst pastes into a ticket carried brackets that are not part
of the value. scripts/check_value_rendering.py holds that across the surfaces on a real case; this
holds the rule itself, so a change to the helper fails fast and says which shape broke.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.render import _as_text  # noqa: E402


class ValueTextTest(unittest.TestCase):
    def test_a_list_is_its_items_joined(self):
        self.assertEqual(_as_text(["140.82.114.4"]), "140.82.114.4")
        self.assertEqual(_as_text(["a", "b", "c"]), "a, b, c")

    def test_a_nested_list_is_joined_at_every_level(self):
        self.assertEqual(_as_text([["a", "b"], "c"]), "a, b, c")

    def test_a_string_is_itself_and_a_bool_reads_as_it_always_did(self):
        self.assertEqual(_as_text("already text"), "already text")
        self.assertEqual(_as_text(True), "True")

    def test_no_value_carries_the_brackets_of_a_repr(self):
        for value in (["x"], ["x", "y"], [1, 2]):
            self.assertNotIn("[", _as_text(value))


if __name__ == "__main__":
    unittest.main()


class EmptyValueTest(unittest.TestCase):
    """An empty value says so; it does not leave a blank or a Python word."""

    def test_an_empty_list_says_none_rather_than_nothing(self):
        self.assertEqual(_as_text([]), "(none)")

    def test_a_null_says_none_rather_than_the_python_word(self):
        self.assertEqual(_as_text(None), "(none)")

    def test_a_list_with_items_is_still_joined(self):
        self.assertEqual(_as_text(["a"]), "a")


class ObjectValueTest(unittest.TestCase):
    """An object is JSON, not Python source."""

    def test_an_object_is_json(self):
        self.assertEqual(_as_text({"listed": True, "matched": None}),
                         '{"listed": true, "matched": null}')

    def test_an_object_has_no_python_single_quotes(self):
        self.assertNotIn("'", _as_text({"a": "b"}))
