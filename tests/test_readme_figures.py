"""The README's hand-stated figures are read, not only its test count.

The badge said "tests: 24" while the suite ran 116, and nothing looked at it. This covers
what is left after `check_test_count.py` took the badge: the header image's alt text,
which repeats the headline claims where nobody reads them, and any "N of M" in prose whose
denominator is one a committed run produces.

One sentence is exempt on purpose: the README explains the check that caught a stale copy
by quoting the wrong figure it caught. The exemption is the phrase "copies of" on the same
line, not the pair itself, because exempting the pair would also exempt the header alt -
the place a stale claim actually hides.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_readme_figures  # noqa: E402

ALT = ('<img alt="IOCTrace: 50 of 50 listed indicators flagged, 0 of 25 popular domains '
       'flagged, p95 8.978 s per indicator">')


class FigureTests(unittest.TestCase):
    def test_the_committed_readme_passes(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            problems, checked = check_readme_figures.check(fh.read())
        self.assertEqual(problems, [])
        self.assertGreaterEqual(checked, 6, "the guard is checking almost nothing")

    def test_a_drifted_header_alt_is_a_problem(self):
        problems, _ = check_readme_figures.check(ALT.replace("50 of 50", "51 of 50"))
        self.assertTrue(problems)
        self.assertIn("51 of 50", problems[0])

    def test_a_drifted_latency_is_a_problem(self):
        problems, _ = check_readme_figures.check(ALT.replace("8.978", "9.100"))
        self.assertTrue(problems)
        self.assertIn("p95", problems[0])

    def test_a_quoted_wrong_figure_in_the_explanation_is_exempt(self):
        text = 'changing one of the four copies of "50 of 50" to "51 of 50" passed'
        problems, checked = check_readme_figures.check(text)
        self.assertEqual(problems, [])
        self.assertEqual(checked, 0)

    def test_a_figure_that_is_not_a_committed_claim_is_ignored(self):
        problems, checked = check_readme_figures.check("2 of 2 scored rows recomputed")
        self.assertEqual((problems, checked), ([], 0))


if __name__ == "__main__":
    unittest.main()
