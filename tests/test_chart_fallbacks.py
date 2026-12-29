"""Two representations of one dataset have to agree.

Every chart on the landing page exists twice: as an SVG drawing for wide screens and as a
text fallback for phone widths, where the drawing's labels would paint at 4-6px. Both are
generated from `bench/results/summary.json` by `scripts/render_page.py`, so they can drift -
a row added to the drawing and not to the list is a page that tells two readers different
things about the same capture.

This compares them: the number of row labels in the drawing against the number of lines in
the fallback, chart by chart, and for the replay matrix (which has cells rather than rows)
the count in the drawing against the numbers the fallback states.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def figures(page: str):
    """Every figure.chart in the page, as (svg or None, fallback list items, whole figure)."""
    out = []
    for match in re.finditer(r'<figure class="chart"[^>]*>(.*?)</figure>', page, re.S):
        body = match.group(1)
        svg = re.search(r"<svg.*?</svg>", body, re.S)
        fallback = re.search(r'<ul class="chart-fallback">(.*?)</ul>', body, re.S)
        items = re.findall(r"<li>(.*?)</li>", fallback.group(1), re.S) if fallback else []
        out.append((svg.group(0) if svg else None, items, body))
    return out


class ChartFallbackTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as fh:
            self.page = fh.read()
        self.figures = figures(self.page)

    def test_every_drawing_that_needs_a_fallback_has_one(self):
        # The limits section shows a capture, not a drawing, so it has no fallback and does
        # not need one: its image is re-shot at phone width instead.
        drawings = [f for f in self.figures if f[0] is not None]
        self.assertGreaterEqual(len(drawings), 4, "the page has fewer drawings than expected")
        for svg, items, _ in drawings:
            self.assertTrue(items, "a drawing has no text fallback: %s..." % svg[:80])

    def test_the_fallback_has_one_line_per_drawn_row(self):
        checked = 0
        for svg, items, _ in self.figures:
            if svg is None or not items:
                continue
            labels = len(re.findall(r'class="lbl"', svg))
            if labels == 0:
                continue  # the replay matrix: cells, not rows - covered by the next test
            self.assertEqual(labels, len(items),
                             "the drawing has %d row labels and the fallback %d lines"
                             % (labels, len(items)))
            checked += 1
        # Two charts carry class="lbl" rows: the per-source bars and the latency split. The
        # pipeline diagram's labels are hand-written beside a hand-written drawing, and its
        # five stages are compared by the stage count in the next test.
        self.assertGreaterEqual(checked, 2, "too few row charts were compared to be a check")

    def test_the_replay_fallback_states_the_same_count_as_the_matrix(self):
        for svg, items, body in self.figures:
            if svg is None or not items:
                continue
            cells = len(re.findall(r'class="cell', svg))
            if cells == 0:
                continue
            text = " ".join(items)
            self.assertIn("%d of %d" % (cells, cells), text,
                          "the matrix draws %d cells and the fallback says: %s" % (cells, text))
            return
        self.fail("no replay matrix with cells was found")

    def test_the_pipeline_fallback_has_one_line_per_stage(self):
        for svg, items, body in self.figures:
            if svg is None or not items or 'class="lbl"' in svg:
                continue
            if "collect" not in svg:
                continue
            stages = len(re.findall(r">\d (?:collect|attribute|weigh|say what was skipped|replay)<", svg))
            self.assertEqual(5, stages, "the diagram no longer draws five stages")
            self.assertEqual(stages, len(items),
                             "the diagram draws %d stages and the fallback has %d lines"
                             % (stages, len(items)))
            return
        self.fail("no pipeline diagram was found")

    def test_the_phone_rule_hides_the_drawing_and_shows_the_list(self):
        self.assertIn("@media (max-width:1199px){\n  .chart svg{display:none}", self.page)
        # the drawings that stay above the phone width do so only to their own measured point
        self.assertIn('@media (min-width:880px) and (max-width:1199px)', self.page)
        self.assertIn(".chart-fallback{display:block}", self.page)


if __name__ == "__main__":
    unittest.main()
