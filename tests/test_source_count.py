"""A number inside a range is not a count claim, and a count claim still is.

The page's new limit says "it asks five to seven of them instead of one" - a sentence about
one run, in a list of limits, against twelve sources in the code. The guard read the upper
bound as a total and failed the committed page, which turned three CI jobs red. Teaching it
to skip a range must not stop it catching a real drift: "twelve keyless collectors" drifting
to seven is the fault it was written for.

So both directions are planted here, against a document written for the test rather than
the repository's own README.
"""

import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import check_source_count  # noqa: E402


def run_guard(document: str, collectors: int = 7, sources: int = 12) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        readme = os.path.join(tmp, "README.md")
        with open(readme, "w", encoding="utf-8") as handle:
            handle.write(document)
        # The guard reads the pages too; a document that states nothing is a document with
        # no copies in it, so the three page files exist and are empty.
        for name in ("index.html", "console.html", "FACTS.md"):
            open(os.path.join(tmp, name), "w", encoding="utf-8").close()
        with unittest.mock.patch.object(sys, "argv", ["check_source_count.py"]), \
                unittest.mock.patch.object(check_source_count, "README", readme), \
                unittest.mock.patch.object(check_source_count, "counts", lambda: (collectors, sources)), \
                unittest.mock.patch.object(check_source_count, "ROOT", tmp):
            return check_source_count.main()


class RangeTests(unittest.TestCase):
    BASE = "seven keyless collectors and twelve sources. "

    def test_a_range_upper_bound_is_not_a_count(self):
        self.assertEqual(run_guard(self.BASE + "A run asks five to seven sources instead of one\n"), 0)

    def test_a_hyphenated_range_is_not_a_count(self):
        self.assertEqual(run_guard(self.BASE + "A run asks 5-7 sources instead of one\n"), 0)

    def test_the_real_counts_still_pass(self):
        self.assertEqual(run_guard("seven keyless collectors and twelve sources\n"), 0)


class DriftTests(unittest.TestCase):
    def test_a_plain_wrong_count_still_fails(self):
        self.assertEqual(run_guard("seven keyless collectors and 7 sources. A run asks five to seven sources\n"), 1)

    def test_a_word_count_that_drifted_still_fails(self):
        self.assertEqual(run_guard("Twelve keyless collectors and twelve sources\n"), 1)

    def test_a_document_that_states_nothing_fails(self):
        self.assertEqual(run_guard("no counts here\n"), 1)


if __name__ == "__main__":
    unittest.main()
