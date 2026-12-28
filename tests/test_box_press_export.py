"""Pressing "Analyse list" after a big file has been chosen reads the box, and the box
holds only the first 20,000 characters of that file. The page says so in a note; the
note does not travel with the downloaded CSV or JSON, so the press has to hand the cut
to the run as well.

This is a source-level check on purpose. The page's own script has no unit harness -
what it does is wired in `app.js` - so the wiring is what is read here: the press builds
a cut, the cut reaches `runBatch`, and the run's sentence uses the press's own wording
rather than the file-read one. The behaviour of the cut itself is pinned in
`tests/extract_test.js`, which runs under node.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class BoxPressExportTests(unittest.TestCase):
    def test_the_press_builds_a_cut_and_hands_it_to_the_run(self):
        script = read("app.js")
        self.assertIn("BATCH.displayCut(boxCutFrom, text)", script,
                      "the press no longer records that it read the box, not the file")
        self.assertRegex(script, r"runBatch\(text, sourceName, 0, cut, enc\)",
                         "the press builds a cut but does not pass it to the run")

    def test_the_run_says_the_press_read_the_box(self):
        script = read("app.js")
        self.assertIn('cut.edge === "display"', script,
                      "app.js does not tell a press cut apart from a file-read cut")
        self.assertIn("BATCH.displayCutPhrase(cut)", script,
                      "the press cut has no sentence of its own")
        batch = read("batch.js")
        self.assertIn("displayCut: displayCut", batch, "batch.js does not export displayCut")
        self.assertIn("displayCutPhrase: displayCutPhrase", batch,
                      "batch.js does not export displayCutPhrase")

    def test_the_csv_column_is_the_one_that_carries_it(self):
        batch = read("batch.js")
        header = re.search(r'var header = \[(.*?)\];', batch, re.S)
        self.assertIsNotNone(header, "batch.js no longer builds the CSV header")
        self.assertIn('"input"', header.group(1),
                      "the CSV lost the column that says how complete the input was")
        self.assertIn("s.cut && s.cut.total_chars", batch,
                      "inputCompleteness no longer reads the cut it is given")


if __name__ == "__main__":
    unittest.main()
