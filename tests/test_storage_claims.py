"""The page stores one thing, and only when the visitor asks. Three files have to
agree about it, so this compares all three instead of trusting one:

- batch.js states the cap (`REMEMBER_LIMIT`);
- console.html states the same number to the visitor, and offers the control;
- privacy.html says what is stored, where, and how to delete it, and no longer
  claims the page stores nothing.

A copy of a figure that is only checked in one place is how a page ends up telling
a visitor 100,000 while the code enforces 200,000. That is why every copy is read.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class StorageClaimTests(unittest.TestCase):
    def test_the_cap_in_the_page_is_the_cap_in_the_code(self):
        code = read("batch.js")
        match = re.search(r"REMEMBER_LIMIT\s*=\s*(\d+)", code)
        self.assertIsNotNone(match, "batch.js no longer states REMEMBER_LIMIT")
        cap = int(match.group(1))
        page = read("console.html")
        stated = {int(n.replace(",", "")) for n in re.findall(r"([\d,]{4,})\s*characters", page)}
        self.assertIn(cap, stated,
                      "console.html states %s characters, batch.js caps at %d" % (sorted(stated), cap))
        self.assertEqual({n for n in stated if n != cap}, set(),
                         "console.html states a second character figure %s that is not the cap %d"
                         % (sorted(stated - {cap}), cap))

    def test_the_page_offers_the_control_it_talks_about(self):
        page = read("console.html")
        self.assertIn('id="batch-remember"', page, "the checkbox the hint describes is missing")
        self.assertIn('id="batch-remember-note"', page, "the line storage outcomes are reported in is missing")
        script = read("app.js")
        for handler in ("BATCH.rememberSave", "BATCH.rememberLoad", "BATCH.rememberForget"):
            self.assertIn(handler, script, "app.js never calls %s" % handler)
        self.assertIn('"batch-remember"', script,
                      "app.js does not require the remember control, so an old cached page would not be named")

    def test_the_privacy_page_matches_what_the_code_does(self):
        script = read("app.js")
        privacy = read("privacy.html")
        if "localStorage" not in script:
            return  # nothing is stored, so the privacy page's promise is the simple one
        self.assertNotIn("stores nothing", privacy,
                         "app.js stores the list on request, so privacy.html cannot say it stores nothing")
        self.assertIn("localStorage", privacy,
                      "privacy.html has to name the storage the page uses")
        for word in ("opt-in", "Unticking", "deletes"):
            self.assertIn(word, privacy,
                          "privacy.html does not say how the stored list is removed (%s)" % word)


if __name__ == "__main__":
    unittest.main()
