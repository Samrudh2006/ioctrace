"""The hero guard watches every stylesheet the console loads.

The list was typed - style.css and console.html - so a second stylesheet could alter the verdict card
without the guard that keeps the hero pictures current ever looking at it. It is read from the page
now, and this holds both directions: the stylesheets the page names are watched, and a page with two
of them yields both.
"""

from __future__ import annotations

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_hero_current  # noqa: E402
from temp_root import mkcase  # noqa: E402


class HeroLayoutTest(unittest.TestCase):
    def test_the_real_page_yields_its_own_stylesheet(self):
        """The real page's stylesheets, whatever they are: a list typed here is the drift this test exists for.

        It said ["console.html", "style.css"] until the console gained theme.css, and then it failed on a change
        that was correct - the guard did watch the new file, which is the property that matters.
        """
        files = check_hero_current.layout_files()
        self.assertIn("console.html", files)
        self.assertIn("style.css", files)
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "console.html"), encoding="utf-8") as fh:
            page = fh.read()
        for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', page):
            local = href.split("?")[0].lstrip("./")
            if not local.startswith(("http://", "https://", "//")):
                self.assertIn(local, files, "%s is loaded by the console and the hero guard does not watch it"
                              % local)

    def test_a_second_stylesheet_is_watched(self):
        folder = mkcase(prefix="hero-layout-")
        page = os.path.join(folder, "console.html")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write('<link rel="stylesheet" href="style.css?v=abc123">\n'
                     '<link rel="stylesheet" href="./print.css">\n'
                     '<link rel="stylesheet" href="https://cdn.example/x.css">\n')
        self.assertEqual(check_hero_current.layout_files(page),
                         ["console.html", "print.css", "style.css"])

    def test_a_remote_stylesheet_is_not_treated_as_a_local_file(self):
        folder = mkcase(prefix="hero-layout-")
        page = os.path.join(folder, "console.html")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write('<link rel="stylesheet" href="https://cdn.example/x.css">\n')
        self.assertEqual(check_hero_current.layout_files(page), ["console.html"])


if __name__ == "__main__":
    unittest.main()
