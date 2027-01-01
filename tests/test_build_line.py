"""The page names its own build, and the line is the record's numbers rather than its own.

build.json proves the served files are the record's, and scripts/check_build.py proves the record matches the
tree. Neither can see the page: on ganana the record passed its check while the page rendered "build  generated
undefined, undefined files hashed", because the writer and the reader disagreed on key names. The reader check
(tools/build_reader_check.js) closes that by running the page's scripts against a stub DOM; this test closes the
half a run cannot: the record spells the date the standard's way, the page has somewhere to put the line, and
the line reads the record's keys instead of formatting something of its own.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "build_reader_check.js")


class BuildLineTest(unittest.TestCase):
    def test_the_record_spells_the_date_the_standard_spells_it(self):
        with open(os.path.join(ROOT, "build.json"), encoding="utf-8") as handle:
            record = json.load(handle)
        self.assertIn("generated", record,
                      "build.json does not carry `generated`, so a reader reading every lane uniformly reads "
                      "nothing here")
        self.assertNotIn("generated_at", record,
                         "build.json carries two spellings of the date; the standard names one")
        self.assertIn("files", record, "build.json does not carry the file hashes the line counts")
        self.assertTrue(record.get("commit"), "build.json does not name a commit")

    def test_the_page_has_somewhere_to_put_the_line(self):
        with open(os.path.join(ROOT, "console.html"), encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn('id="build-line"', page,
                      "the page the analyser runs on has no element for the build line, so app.js renders it "
                      "nowhere and a visitor meets a version and no commit")
        with open(os.path.join(ROOT, "app.js"), encoding="utf-8") as handle:
            script = handle.read()
        for key in ("record.generated", "record.files", "record.short"):
            self.assertIn(key, script, "app.js does not read %s, so the line is not the record's" % key)


    def test_the_landing_page_names_the_build_for_a_reader_who_runs_no_scripts(self):
        """The published page is the one a stranger meets first, and it must name its build without running
        anything: the console renders the line from build.json in the browser, and index.html carries the
        sentence written by the stamp that wrote the record, so the two cannot disagree."""
        import re
        with open(os.path.join(ROOT, "build.json"), encoding="utf-8") as handle:
            record = json.load(handle)
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as handle:
            page = handle.read()
        found = re.search(r'<span id="build-line">([^<]*)</span>', page)
        self.assertIsNotNone(found, "index.html carries no build line, so a visitor who runs no scripts meets "
                                    "a page that cannot say which build it is")
        line = found.group(1)
        self.assertIn(record["commit"][:12], line, "the line does not carry the commit build.json names")
        self.assertIn(record["generated"], line, "the line does not carry the date build.json names")
        self.assertIn("%d files hashed" % len(record["files"]), line,
                      "the line does not carry the file count build.json records")


    def test_the_reader_check_runs_the_page_and_finds_it_clean(self):
        if not shutil.which("node"):
            self.skipTest("no node on PATH here, so the page could not be rendered; the CI job runs it")
        self.assertTrue(os.path.exists(TOOL), "tools/build_reader_check.js is not in the tree")
        done = subprocess.run(["node", TOOL], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0,
                         "the page does not meet its build record:\n%s%s" % (done.stdout, done.stderr))


if __name__ == "__main__":
    unittest.main()
