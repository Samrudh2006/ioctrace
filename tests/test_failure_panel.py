"""The page's failure panel says the same three things the evidence carries.

Found on 2026-12-28 reading the panel against the evidence it renders: every error in the
bundle has a `source_url` and a `fetched_at`, the panel showed only the source and the
reason, and the no-answer note pointed the reader at "What failed" - a heading the page
does not have, because the section is called "Source errors". A reader with one failed
source could not tell which request failed or when, and the note sent them to a heading
that does not exist.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.js")
PAGE = os.path.join(ROOT, "console.html")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class FailurePanelTests(unittest.TestCase):
    def setUp(self):
        self.app = read(APP)
        self.page = read(PAGE)

    def test_the_no_answer_note_names_a_heading_the_page_has(self):
        found = re.search(r'the failures are listed under \\"([^"\\]+)\\"', self.app)
        self.assertIsNotNone(found, "the no-answer note no longer names a section")
        heading = found.group(1)
        self.assertIn("<h2>%s</h2>" % heading, self.page,
                      "the note points at %r, which is not a heading on the page" % heading)

    def test_the_panel_renders_through_the_shared_failure_shape(self):
        # The shape lives in batch.js, where the JS test reaches it. Building the line here
        # again is how the URL went missing the first time.
        self.assertIn("BATCH.failureParts(", self.app,
                      "the failure panel builds its own line instead of using BATCH.failureParts")
        block = self.app.split('$("errors").innerHTML', 1)
        self.assertEqual(len(block), 2, "the failure panel is no longer wired to #errors")
        self.assertIn("BATCH.failureParts(", block[1].split(".join(", 1)[0])

    def test_the_panel_has_both_lists_the_note_promises(self):
        self.assertIn('id="errors"', self.page)
        self.assertIn('id="no-errors"', self.page)


if __name__ == "__main__":
    unittest.main()
