"""A page that lost its tail fails, and a writer that writes in place fails.

A plain `open(path, "w")` truncates first, so a run killed between the truncate and the fill leaves a
prefix of the new text: a page that still draws its header and has lost its footer and its script. These
hold both halves of the guard - the page shape and the writer rule - in both directions.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_page_complete as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402

PAGE = "<!doctype html>\n<html>\n<body>" + ("x" * 3000) + "\n</body>\n</html>\n"


def tree(files: dict) -> str:
    root = mkcase(prefix="page-complete-")
    for name, text in files.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


class PageCompleteTest(unittest.TestCase):
    def test_a_whole_page_passes(self):
        root = tree({"index.html": PAGE})
        self.assertEqual(guard.examine_page(root, "index.html"), [])

    def test_a_page_cut_at_sixty_percent_fails_and_says_what_it_ends_with(self):
        root = tree({"index.html": PAGE[: int(len(PAGE) * 0.6)]})
        problems = guard.examine_page(root, "index.html")
        self.assertTrue(any("does not end with </html>" in p for p in problems), problems)

    def test_an_empty_page_fails_the_size_floor(self):
        root = tree({"index.html": ""})
        problems = guard.examine_page(root, "index.html")
        self.assertTrue(any("under the" in p and "floor" in p for p in problems), problems)

    def test_a_page_without_a_trailing_newline_fails(self):
        root = tree({"index.html": PAGE.rstrip("\n")})
        problems = guard.examine_page(root, "index.html")
        self.assertTrue(any("does not end with a newline" in p for p in problems), problems)

    def test_a_writer_that_writes_in_place_fails(self):
        root = tree({"w.py": 'with open("index.html", "w", encoding="utf-8") as fh:\n    fh.write("x")\n'})
        problems = guard.examine_writer(root, "w.py")
        self.assertTrue(any("writes in place" in p for p in problems), problems)

    def test_a_writer_without_atomic_io_fails(self):
        root = tree({"w.py": "import json\n"})
        problems = guard.examine_writer(root, "w.py")
        self.assertTrue(any("does not import atomic_io" in p for p in problems), problems)

    def test_a_binary_write_to_a_cache_is_not_this_fault(self):
        root = tree({"w.py": 'import atomic_io\nwith archive.open(name) as fh, open(cache, "wb") as out:\n    out.write(fh.read())\n'})
        self.assertEqual(guard.examine_writer(root, "w.py"), [])

    def test_a_listed_writer_that_is_gone_fails(self):
        root = tree({"keep.txt": "x"})
        problems = guard.examine_writer(root, "missing.py")
        self.assertTrue(any("not in the tree" in p for p in problems), problems)

    def test_the_real_tree_passes(self):
        self.assertEqual(guard.main(), 0)

    def test_a_tree_with_no_page_cannot_decide_and_is_not_a_pass(self):
        # Every test above holds a function. The verdicts are main()'s, and until 30 Dec no test had
        # ever made main() fail: a guard whose "cannot decide" and "found problems" branches have
        # never executed is a guard whose wiring is unproven, however right its functions are.
        empty = tree({"notes.txt": "x"})
        with unittest.mock.patch.object(guard, "ROOT", empty):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = guard.main()
        self.assertEqual(code, 3, "a guard that examined no page reported success")
        text = err.getvalue()
        self.assertIn("cannot decide", text)
        self.assertIn("not a pass", text)

    def test_a_cut_page_makes_main_exit_non_zero_and_name_the_page(self):
        root = tree({"index.html": PAGE[: int(len(PAGE) * 0.6)]})
        for writer in guard.WRITERS:
            path = os.path.join(root, writer)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("import atomic_io\n")
        with unittest.mock.patch.object(guard, "ROOT", root):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = guard.main()
        self.assertEqual(code, 1, "a cut page did not make the guard fail")
        text = err.getvalue()
        self.assertIn("FAIL index.html does not end with </html>", text)
        self.assertIn("PAGE COMPLETE: ", text)


if __name__ == "__main__":
    unittest.main()
