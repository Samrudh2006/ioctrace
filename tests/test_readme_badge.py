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

import contextlib
import io
import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_test_count  # noqa: E402
from temp_root import mkcase  # noqa: E402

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


    def _stale_tree(self, extra_readme=""):
        import tempfile
        root = mkcase(prefix="test-count-")
        readme = ("# ioctrace\n\n<img alt=\"tests: 24\" src=\"https://img.shields.io/badge/tests-24-1d4ed8\">\n"
                  "# 24 tests, no network\n" + extra_readme)
        facts = "# 24 tests, no network\n"
        page = "<span>offline tests: 24</span>\n"
        paths = {}
        for name, body in (("README.md", readme), ("FACTS.md", facts), ("index.html", page)):
            path = os.path.join(root, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(body)
            paths[name] = path
        return root, paths

    def test_write_all_reaches_every_place_and_reads_them_back(self):
        # The remedy 1.1.246 added - rewrite every place, then read each back - lived inline in
        # main(), so no test could reach it without running the whole suite. It is write_all() now.
        root, paths = self._stale_tree()
        with unittest.mock.patch.multiple(check_test_count, ROOT=root, README=paths["README.md"],
                                          FACTS=paths["FACTS.md"], PAGE=paths["index.html"]):
            changed, stale = check_test_count.write_all(999)
        self.assertEqual(sorted(changed), ["FACTS.md", "README.md", "index.html"])
        self.assertEqual(stale, [], "the rewriter left a place it read still stale")
        for name, path in paths.items():
            text = open(path, encoding="utf-8").read()
            self.assertIn("999", text, "%s was not rewritten" % name)

    def test_write_all_names_a_place_it_could_not_fix(self):
        # A second prose mention is not the sentence this guard owns, so --write must not rewrite it
        # and must not claim success either: it names the file and exits non-zero.
        root, paths = self._stale_tree(extra_readme="It has 24 tests in total.\n")
        with unittest.mock.patch.multiple(check_test_count, ROOT=root, README=paths["README.md"],
                                          FACTS=paths["FACTS.md"], PAGE=paths["index.html"]):
            changed, stale = check_test_count.write_all(999)
        self.assertIn("README.md", stale, "a place left stale was not named")
        self.assertNotIn("FACTS.md", stale)


    def test_main_write_returns_zero_and_says_what_it_wrote(self):
        root, paths = self._stale_tree()
        with unittest.mock.patch.multiple(check_test_count, ROOT=root, README=paths["README.md"],
                                          FACTS=paths["FACTS.md"], PAGE=paths["index.html"],
                                          collected=lambda: 999), \
             unittest.mock.patch.object(sys, "argv", ["check_test_count.py", "--write"]), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            code = check_test_count.main()
        self.assertEqual(code, 0)
        self.assertIn("written: ", out.getvalue())

    def test_main_write_exits_non_zero_when_a_place_stays_stale(self):
        # The verdict itself, not just the function under it: with `if stale:` changed to
        # `if False:` this test is the only thing that notices, and before it existed nothing did.
        root, paths = self._stale_tree(extra_readme="It has 24 tests in total.\n")
        with unittest.mock.patch.multiple(check_test_count, ROOT=root, README=paths["README.md"],
                                          FACTS=paths["FACTS.md"], PAGE=paths["index.html"],
                                          collected=lambda: 999), \
             unittest.mock.patch.object(sys, "argv", ["check_test_count.py", "--write"]), \
             contextlib.redirect_stderr(io.StringIO()) as err:
            code = check_test_count.main()
        self.assertEqual(code, 1, "a place left stale did not fail the writer")
        self.assertIn("STILL STALE", err.getvalue())


    def test_a_missing_readme_cannot_decide_rather_than_raising(self):
        # In the guards-fail harness a copy lost its README mid-run and this guard raised
        # FileNotFoundError instead of saying it could not look - cross-platform went red on 31 Dec for
        # exactly that. A missing subject is "I could not look", not a traceback.
        root, paths = self._stale_tree()
        os.remove(paths["README.md"])
        with unittest.mock.patch.multiple(check_test_count, ROOT=root, README=paths["README.md"],
                                          FACTS=paths["FACTS.md"], PAGE=paths["index.html"]), \
             unittest.mock.patch.object(sys, "argv", ["check_test_count.py"]), \
             contextlib.redirect_stderr(io.StringIO()) as err:
            code = check_test_count.main()
        # 3, not 2: 1.1.388 moved this branch off the usage-error code, because a missing document is a
        # question the guard cannot answer and a caller that retries tests for 3.
        self.assertEqual(code, 3)
        self.assertIn("cannot decide", err.getvalue())


if __name__ == "__main__":
    unittest.main()
