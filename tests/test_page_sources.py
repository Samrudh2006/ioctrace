"""The page-source guard counts the same sources the rest of the build counts.

`scripts/check_page_sources.py` finds the command line's sources by parsing the source
modules, and so does `scripts/render_figures.py`, whose count `scripts/check_source_count.py`
compares the artefact against. Two parsers over the same files is two chances to undercount: the first run of the new guard found eleven sources because
its blocklist pattern had no digits in it and the feed id `feodo_c2` is not all letters.
A guard that quietly checks eleven of twelve sources passes for the wrong reason, so the
two counts are compared here.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_page_sources  # noqa: E402
import render_figures  # noqa: E402


class PageSourcesTest(unittest.TestCase):
    def test_the_two_parsers_count_the_same_sources(self):
        _, counted = render_figures.source_counts()
        self.assertEqual(counted, len(check_page_sources.command_line_sources()))

    def test_every_source_is_read_or_named(self):
        self.assertEqual(0, check_page_sources.main())

    def test_every_page_source_is_a_real_source(self):
        cli = set(check_page_sources.command_line_sources())
        for source in check_page_sources.page_sources():
            self.assertIn(source, cli)


if __name__ == "__main__":
    unittest.main()
