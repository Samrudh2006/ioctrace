"""The inventory is a figure with an owner, and prose is read only where it states the total.

Three times on 31 December this guard went red for a true sentence - a range ("five to seven
sources"), then the length of a list ("cite 4 sources: a, b, c, d"). Each fix narrowed the prose
pattern; the next true sentence found the gap. So the count now lives in results/figures.json, and the
guard compares the code with that recorded value first.

Both directions are planted here, against a document written for the test rather than the repository's
own README: a genuine drift must still fail, the artefact going stale or missing must be refused, and
the sentence that went red on 31 December must pass.
"""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import check_source_count  # noqa: E402

BASE = "seven keyless collectors and twelve sources. "


def run_guard(document: str, collectors: int = 7, sources: int = 12,
              recorded: dict = None, artefact: bool = True) -> int:
    """Run the guard over a throwaway tree holding one document and one artefact."""
    if recorded is None:
        recorded = {"Collectors": collectors, "Sources": sources}
    with tempfile.TemporaryDirectory() as tmp:
        readme = os.path.join(tmp, "README.md")
        with open(readme, "w", encoding="utf-8") as handle:
            handle.write(document)
        # The guard reads the pages too; a document that states nothing is a document with no copies
        # in it, so the other three exist and are empty.
        for name in ("index.html", "console.html", "FACTS.md"):
            open(os.path.join(tmp, name), "w", encoding="utf-8").close()
        os.makedirs(os.path.join(tmp, "results"))
        figures = {"figures": [{"name": name, "value": str(value), "computed": value}
                               for name, value in recorded.items()]}
        if artefact:
            with open(os.path.join(tmp, "results", "figures.json"), "w", encoding="utf-8") as handle:
                json.dump(figures, handle)
        with unittest.mock.patch.object(sys, "argv", ["check_source_count.py"]), \
                unittest.mock.patch.object(check_source_count, "ROOT", tmp), \
                unittest.mock.patch.object(check_source_count, "source_counts",
                                           lambda: (collectors, sources)):
            return check_source_count.main()


class TrueSentenceTests(unittest.TestCase):
    def test_the_list_length_that_went_red_passes(self):
        # index.html, 1.1.383: a per-capture count followed by the list it counts.
        sentence = ("The verdicts in this capture cite 4 sources: Phishing Army blocklist (50), "
                    "RDAP (61), OpenPhish community feed (23), Google Public DNS (9).\n")
        self.assertEqual(run_guard(BASE + sentence), 0)

    def test_a_range_upper_bound_is_not_a_count(self):
        self.assertEqual(run_guard(BASE + "A run asks five to seven sources instead of one\n"), 0)

    def test_a_hyphenated_range_is_not_a_count(self):
        self.assertEqual(run_guard(BASE + "A run asks 5-7 sources instead of one\n"), 0)

    def test_the_real_counts_still_pass(self):
        self.assertEqual(run_guard("seven keyless collectors and twelve sources\n"), 0)


class DriftTests(unittest.TestCase):
    def test_a_plain_wrong_count_still_fails(self):
        self.assertEqual(run_guard(BASE + "A run asks 7 sources\n"), 1)

    def test_a_word_count_that_drifted_still_fails(self):
        self.assertEqual(run_guard("Twelve keyless collectors and twelve sources\n"), 1)

    def test_a_subset_count_without_its_list_still_fails(self):
        # The limit, written down rather than discovered in CI: the one exclusion is a colon after
        # the noun. A sentence that counts a subset and omits the list it counts is read as a total.
        self.assertEqual(run_guard(BASE + "The verdicts cite 4 sources in this capture\n"), 1)


class SubjectTests(unittest.TestCase):
    def test_a_document_that_states_nothing_cannot_decide(self):
        self.assertEqual(run_guard("no counts here\n"), 3)

    def test_an_artefact_without_the_figure_cannot_decide(self):
        self.assertEqual(run_guard(BASE, recorded={"Collectors": 7}), 3)

    def test_an_artefact_that_is_not_there_cannot_decide(self):
        self.assertEqual(run_guard(BASE, artefact=False), 3)

    def test_a_stale_artefact_fails(self):
        self.assertEqual(run_guard(BASE, recorded={"Collectors": 7, "Sources": 13}), 1)


if __name__ == "__main__":
    unittest.main()
