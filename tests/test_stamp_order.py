"""One writer for the pages, because the second one used to erase the first.

The pages carry two kinds of stamp in the same bytes: the asset tokens (`?v=<hash>` on every script,
stylesheet and iframe page) and the build meta plus build line. They were two writers. stamp_assets wrote
the tokens, stamp_build rewrote the page after it, and the tokens were stale in the committed file - twice
in one evening, 1.1.492 and 1.1.493, both caught by check_asset_versions after CI was already reading the
artefact. Order is a convention; one writer cannot get the order wrong.

The case that would have failed before: after stamp_build writes a page, stamping its assets again must
change nothing. With two writers it changed every page whose asset had been stamped after the build meta.
"""

from __future__ import annotations

import os
import shutil
import sys
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import stamp_assets  # noqa: E402
import stamp_build  # noqa: E402
from temp_root import mkcase  # noqa: E402

PAGES = ("index.html", "console.html", "tests/browser/batch.html", "tests/browser/console_drive.html")
ASSETS = ("app.js", "score.js", "style.css", "extract.js")


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class OneWriterTest(unittest.TestCase):
    def tree(self) -> str:
        root = mkcase(prefix="stamp-order-")
        for name in PAGES + ASSETS:
            target = os.path.join(root, name)
            os.makedirs(os.path.dirname(target) or root, exist_ok=True)
            shutil.copy2(os.path.join(ROOT, name), target)
        return root

    def stamp(self, root: str) -> None:
        served = list(PAGES) + list(ASSETS)
        with mock.patch.multiple(stamp_build, ROOT=root, PAGES=("index.html", "console.html"),
                                 BUILD=os.path.join(root, "build.json")), \
             mock.patch.multiple(stamp_assets, ROOT=root, PAGES=list(PAGES)), \
             mock.patch.object(stamp_build, "published_commit", lambda: "0" * 40), \
             mock.patch.object(stamp_build, "build_stamp",
                               lambda sha: ("2027-01-02T00:00:00Z", "a test")), \
             mock.patch.object(stamp_build, "version", lambda: "1.1.494"), \
             mock.patch.object(stamp_build, "served_files", lambda: served):
            stamp_build.write()

    def test_the_build_stamp_leaves_every_asset_token_current(self):
        root = self.tree()
        self.stamp(root)
        for page in PAGES:
            text = read(os.path.join(root, page))
            with mock.patch.multiple(stamp_assets, ROOT=root):
                self.assertEqual(stamp_assets.stamp_text(page, text), text,
                                 "%s carries an asset token the build stamp erased" % page)

    def test_the_page_still_carries_the_build_meta_after_the_assets_are_stamped(self):
        root = self.tree()
        self.stamp(root)
        for page in ("index.html", "console.html"):
            text = read(os.path.join(root, page))
            self.assertIn('content="ioctrace 1.1.494"', text, "%s lost its build meta" % page)
            self.assertIn('name="ioctrace-commit"', text, "%s lost its commit meta" % page)

    def test_a_second_run_changes_nothing(self):
        """A writer that is not a fixed point would move the pages every time it ran."""
        root = self.tree()
        self.stamp(root)
        before = {page: read(os.path.join(root, page)) for page in PAGES}
        self.stamp(root)
        after = {page: read(os.path.join(root, page)) for page in PAGES}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
