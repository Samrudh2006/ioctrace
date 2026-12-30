"""The tests badge states the same number as the sentence, and both are read.

The badge at the top of the README read "tests: 24" while the suite ran 116 and the
sentence further down said 116. `check_test_count.py` read the sentence and nothing else,
so the first number a reader sees was ten releases out of date.

Three things are pinned here:

- the guard reads the badge as well as the sentence, so a hand-edited badge fails it;
- the badge and the sentence in the committed README agree with each other;
- `--write` replaces only the digits. The first version of this fix replaced the whole
  match, and rewrote the image tag into `<img 116 src="https://img.shields.io/1161d4ed8">`
  - a broken badge and a guard that then passed, because it could no longer find a number.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_test_count  # noqa: E402

README = os.path.join(ROOT, "README.md")


class BadgeTests(unittest.TestCase):
    def setUp(self):
        with open(README, encoding="utf-8") as fh:
            self.text = fh.read()

    def test_the_guard_reads_the_badge_in_both_places(self):
        found = check_test_count.copies(
            '<img alt="tests: 41" src="https://img.shields.io/badge/tests-41-1d4ed8">\n'
            "python3 -m unittest discover -s tests -v     # 41 tests, no network\n")
        self.assertEqual(sorted(found), [41, 41, 41])

    def test_the_committed_badge_and_sentence_agree(self):
        badge = [int(n) for n in check_test_count.BADGE_ALT.findall(self.text)]
        url = [int(n) for n in check_test_count.BADGE_URL.findall(self.text)]
        prose = [int(n) for n in check_test_count.EVERY_COPY.findall(self.text)]
        self.assertTrue(badge and url and prose, "the README lost one of its three copies")
        self.assertEqual(len(set(badge + url + prose)), 1,
                         "the README states %s in its badge and %s in prose" % (badge + url, prose))

    def test_write_replaces_only_the_digits(self):
        tag = '<img alt="tests: 24" src="https://img.shields.io/badge/tests-24-1d4ed8">'
        written = check_test_count.BADGE_ALT.sub("116", check_test_count.BADGE_URL.sub("116", tag))
        self.assertEqual(written,
                         '<img alt="tests: 116" src="https://img.shields.io/badge/tests-116-1d4ed8">')

    def test_the_write_verification_notices_a_stale_page(self):
        # The branch that checks --write's own output on the landing page had never been executed:
        # it asked `.group(1)` of a lookbehind pattern, so it raised IndexError the first time the
        # page was genuinely stale. Plant a stale number and ask the same question the guard asks.
        stale = '<span class="stat">offline tests: 409</span>'
        fresh = check_test_count.PAGE_TAG.sub("414", stale)
        self.assertIn("414", fresh)
        self.assertTrue(check_test_count.page_is_stale(stale, 414))
        self.assertFalse(check_test_count.page_is_stale(fresh, 414))

    def test_the_write_verification_can_say_nothing_is_stated(self):
        # No tag at all is not "stale": --write must not report a rewrite it never made.
        self.assertFalse(check_test_count.page_is_stale("<p>no count here</p>", 414))


if __name__ == "__main__":
    unittest.main()
