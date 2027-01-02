"""The hero guard's pictures are read from the page, not typed into the guard.

A hand-typed list is a list that goes stale the day a picture is renamed or a third is added: the
page names a file nobody checks and the guard keeps passing on the ones it remembers. These hold the
derivation in both directions - the pictures the page names are the ones examined, a picture the page
names and that is missing fails, and a page that names none fails instead of passing with nothing.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_hero_stamp as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402

COLLECTED = "2026-12-30T06:38:40Z"


def block(src, srcset=None, alt="a card with collection time %s" % COLLECTED):
    source = '<source media="(max-width:700px)" srcset="%s">' % srcset if srcset else ""
    return '<picture>%s<img src="%s" alt="%s"></picture>' % (source, src, alt)


class HeroPicturesTest(unittest.TestCase):
    def setUp(self):
        self.root = mkcase(prefix="hero-pictures-")
        os.makedirs(os.path.join(self.root, "docs", "img"))
        for name in ("a.png", "a-390.png"):
            with open(os.path.join(self.root, "docs", "img", name), "wb") as fh:
                fh.write(b"\x89PNG\r\n\x1a\n")

    def test_the_real_page_names_two_pictures_and_both_exist(self):
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        pictures = guard.pictures_named_by(page, ROOT)
        self.assertEqual(len(pictures), 2)
        for path in pictures:
            self.assertTrue(os.path.exists(path), path)

    def test_both_the_src_and_the_srcset_are_picked_up(self):
        page = block("./docs/img/a.png", srcset="./docs/img/a-390.png")
        self.assertEqual(sorted(guard.pictures_named_by(page, self.root)),
                         sorted([os.path.join(self.root, "docs", "img", "a.png"),
                                 os.path.join(self.root, "docs", "img", "a-390.png")]))

    def test_a_third_picture_added_to_the_card_is_checked_without_editing_the_guard(self):
        page = block("./docs/img/a.png", srcset="./docs/img/a-390.png, ./docs/img/a-2x.png")
        self.assertIn(os.path.join(self.root, "docs", "img", "a-2x.png"),
                      guard.pictures_named_by(page, self.root))

    def test_a_picture_the_page_names_and_that_is_missing_is_a_problem(self):
        page = block("./docs/img/gone.png")
        problems, examined = guard.examine(page, self.root, COLLECTED)
        self.assertTrue(any("gone.png" in p and "missing" in p for p in problems), problems)
        self.assertEqual(examined, 3)

    def test_a_page_that_names_no_picture_fails_instead_of_passing_with_nothing(self):
        page = '<html><body><p>a real run captured %s</p></body></html>' % COLLECTED
        problems, _examined = guard.examine(page, self.root, COLLECTED)
        self.assertTrue(any("names no picture" in p for p in problems), problems)

    def test_a_collection_time_without_a_timestamp_is_not_this_claim(self):
        page = block("./docs/img/a.png", alt="the hash card and its collection time")
        self.assertEqual(guard.pictures_named_by(page, self.root), [])

    def test_the_real_page_passes(self):
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        problems, examined = guard.examine(page, ROOT, COLLECTED)
        self.assertEqual(problems, [])
        self.assertEqual(examined, 4)


if __name__ == "__main__":
    unittest.main()
