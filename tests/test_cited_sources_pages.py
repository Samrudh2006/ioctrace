"""The citation check reads every page a reader can open, and its exceptions prove themselves.

The page list was typed - index.html and README.md - so console.html was never read: a result path
cited only there could be absent from the repository with nothing to say so. And the three paths
excused as "generated" had outlived the sentences that cited them, which is an excuse that hides the
next untracked citation rather than covering a real one.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_cited_sources as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402


def make_repo(pages: dict) -> str:
    root = mkcase(prefix="cited-pages-")
    subprocess.run(["git", "init", "-q", root], check=True)
    for name, text in pages.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    subprocess.run(["git", "-C", root, "add", "-A"], check=True)
    return root


class CitedSourcesPagesTest(unittest.TestCase):
    def test_the_console_page_is_read_now(self):
        self.assertIn("console.html", guard.pages(ROOT))

    def test_history_is_not_read_as_a_page(self):
        self.assertNotIn("CHANGELOG.md", guard.pages(ROOT))

    def test_the_real_repository_passes(self):
        self.assertEqual(guard.main.__module__, "check_cited_sources")
        root = os.path.abspath(ROOT)
        cited = {}
        for rel in guard.pages(root):
            with open(os.path.join(root, rel), encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    for match in guard.PATH.findall(line):
                        if any(k in match.lower() for k in guard.RESULTISH):
                            cited[match] = rel
        for path in cited:
            self.assertTrue(guard.tracked(root, path), "%s is cited by %s and not tracked"
                            % (path, cited[path]))

    def test_a_page_added_to_the_tree_is_read(self):
        root = make_repo({"index.html": "nothing here\n", "new-page.html": "see results/x.json\n"})
        self.assertIn("new-page.html", guard.pages(root))

    def test_an_excuse_that_no_page_cites_any_more_fails(self):
        root = make_repo({"index.html": "see results/x.json\n", "results/x.json": "{}\n"})
        with unittest.mock.patch.object(guard, "GENERATED", ("results/gone.json",)):
            with unittest.mock.patch.object(sys, "argv", ["check", "--root", root]):
                self.assertEqual(guard.main(), 1)

    def test_an_excuse_for_a_tracked_file_fails(self):
        root = make_repo({"index.html": "see results/x.json\n", "results/x.json": "{}\n"})
        with unittest.mock.patch.object(guard, "GENERATED", ("results/x.json",)):
            with unittest.mock.patch.object(sys, "argv", ["check", "--root", root]):
                self.assertEqual(guard.main(), 1)

    def test_an_excuse_that_is_cited_and_untracked_is_accepted(self):
        root = make_repo({"index.html": "run this to make results/x.json\n"})
        with unittest.mock.patch.object(guard, "GENERATED", ("results/x.json",)):
            with unittest.mock.patch.object(sys, "argv", ["check", "--root", root]):
                self.assertEqual(guard.main(), 0)

    def test_main_reads_the_pages_the_tree_has_not_a_list_of_its_own(self):
        """A typed PAGES inside main() would leave pages() right and the check unchanged."""
        root = make_repo({"index.html": "nothing here\n", "README.md": "nothing here\n",
                          "new-page.html": "see results/x.json\n"})
        with unittest.mock.patch.object(sys, "argv", ["check", "--root", root]):
            self.assertEqual(guard.main(), 1)

    def test_a_tree_with_no_pages_fails_rather_than_passing_with_nothing(self):
        root = make_repo({"notes.txt": "nothing\n"})
        with unittest.mock.patch.object(sys, "argv", ["check", "--root", root]):
            # 3, not 1: no page was found, so the guard could not decide whether the citations hold.
            # A caller retries on 3 only, and an empty tree is not a fault in the pages.
            self.assertEqual(guard.main(), 3)


if __name__ == "__main__":
    unittest.main()
