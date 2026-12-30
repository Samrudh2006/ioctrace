"""A malformed bounds registry is judged, not crashed on.

On 30 December a probe removed one entry's `id` from `bounds.json` and `check_bounds.py` died with
`KeyError: 'id'`. A guard that raises on the file it was meant to judge decides nothing, and the
traceback names neither the entry nor what is wrong with it.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_bounds  # noqa: E402


class MalformedRegistryTest(unittest.TestCase):
    def test_a_whole_entry_is_accepted(self):
        self.assertEqual(check_bounds.malformed([{"id": "x", "claims": []}]), [])

    def test_an_entry_without_an_id_is_named_by_position(self):
        problems = check_bounds.malformed([{"id": "x", "claims": []}, {"claims": []}])
        self.assertEqual(len(problems), 1)
        self.assertIn("entry 1 has no id", problems[0])

    def test_a_claim_without_a_file_or_a_match_is_named(self):
        problems = check_bounds.malformed([{"id": "x", "claims": [{"file": "a"}]}])
        self.assertIn("needs both file and match", problems[0])

    def test_a_registry_that_is_not_a_list_says_what_it_is(self):
        self.assertIn("where the list of bounds belongs", check_bounds.malformed("nope")[0])


if __name__ == "__main__":
    unittest.main()
