"""The landing page's "Use now" has to land on a run, not on a button.

Measured: the console opened from the landing page and watched for nine seconds said
READY with an empty indicator box and no result. It produced a real result when its own
button was pressed - but that is a second press, and "Use now" is the promise that the
click was the request.

Three things have to agree for that to hold, and each is read here: the landing page's
entry points carry `run=1`, the console reads it on arrival, and the asset stamper keeps
a page's own query parameters instead of rebuilding the URL from its path (which would
have silently dropped `run=1` on the next stamp).
"""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

sys.path.insert(0, os.path.join(ROOT, "scripts"))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class UseNowTests(unittest.TestCase):
    def test_the_entry_points_ask_for_a_run(self):
        page = read("index.html")
        for label, pattern in (
            ("Use now", r'<a class="btn" href="(\./console\.html\?run=1[^"]*)">Use now</a>'),
            ("open", r'href="(\./console\.html\?run=1[^"]*)"[^>]*>open'),
        ):
            found = re.search(pattern, page)
            self.assertIsNotNone(found, "%s does not carry run=1" % label)
            # and the click lands on a run of the landing page's own example, so the
            # visitor sees a result rather than a box waiting to be filled
            self.assertIn("i=8.8.8.8", found.group(1), "%s does not name what to run" % label)

    def test_the_console_runs_on_arrival(self):
        script = read("app.js")
        self.assertIn("BATCH.entryRun(location.search)", script,
                      "app.js does not read the entry point")
        self.assertIn('$("indicator").value = entry;', script,
                      "the entry indicator is not put in the box")
        self.assertIn("run(entry);", script, "the console does not start a run on arrival")

    def test_the_stamper_keeps_a_pages_own_parameters(self):
        import stamp_assets
        source = read(os.path.join("scripts", "stamp_assets.py"))
        self.assertIn('part.startswith("v=")', source,
                      "the stamper no longer preserves the parameters a page carries")
        # The token it writes is still a hash of the file it points at.
        self.assertRegex(source, r'stamped = path \+ "\?" \+ "&"\.join\(keep \+ \["v=" \+ token\(target\)\]\)')

    def test_the_console_is_not_left_waiting_in_the_markup(self):
        page = read("console.html")
        self.assertNotIn('id="indicator" value="', page,
                         "a prefilled box would make the entry point's ?i= the second source of truth")


if __name__ == "__main__":
    unittest.main()
