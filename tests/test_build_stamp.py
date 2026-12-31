"""The build stamp is two claims that check each other, not one claim trusted alone.

`build.json` now carries `commit`, `short` and `html_sha256`, and both pages carry
`<meta name="ioctrace-commit" content="<sha>">`. A reader can then confirm the page they downloaded is
the page the record describes with two fetches and a hash, and a page naming a commit the record does
not is the same fault as a page naming a version the record does not.

The commit is the newest commit that changed a PUBLISHED file, with the stamp's own files left out
(index.html, console.html, build.json) - a meta tag cannot name the commit that contains it, and a
stamp that included itself could only ever name itself.

These tests read the real tree and patch only the record, so nothing here writes to the repository.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import stamp_build  # noqa: E402


class BuildStampTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "build.json"), encoding="utf-8") as fh:
            self.record = json.load(fh)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def check_with(self, **changes):
        record = dict(self.record)
        record.update(changes)
        path = os.path.join(self.folder.name, "build.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2, sort_keys=True)
        with mock.patch.object(stamp_build, "BUILD", path):
            return stamp_build.check()

    def test_the_committed_record_passes(self):
        self.assertEqual(self.check_with(), 0)

    def test_a_page_that_does_not_match_the_recorded_hash_fails(self):
        code = self.check_with(html_sha256="0" * 64)
        self.assertEqual(code, 1)
        # and it says which two hashes disagree, so a reader can see the page is not the record's page

    def test_a_record_naming_no_commit_fails(self):
        record = dict(self.record)
        record.pop("commit", None)
        path = os.path.join(self.folder.name, "build.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2, sort_keys=True)
        with mock.patch.object(stamp_build, "BUILD", path):
            self.assertEqual(stamp_build.check(), 1)

    def test_the_recorded_commit_is_a_commit_that_changed_a_published_file(self):
        # NOT an equality with published_commit(): that value moves the moment the landing commits, so
        # asserting it holds only before the commit - which is how this test passed locally and failed
        # on all four platforms of `d8dfdf6`. The property that holds on both sides of the commit is
        # that the recorded sha is in this history and changed a published file that is not one of the
        # stamp's own.
        sha = self.record.get("commit", "")
        self.assertRegex(sha, r"^[0-9a-f]{40}$")
        self.assertEqual(self.record.get("short"), sha[:12])
        inside = subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", sha, "HEAD"])
        self.assertEqual(inside.returncode, 0,
                         "the recorded commit %s is not in this history" % sha[:12])
        changed = subprocess.run(["git", "-C", ROOT, "show", "--name-only", "--format=", sha],
                                 capture_output=True, text=True).stdout.split()
        published = [name for name in changed
                     if name in set(stamp_build.served_files())
                     and name not in stamp_build.STAMP_FILES]
        self.assertTrue(published, "the recorded commit %s changed no published file outside the "
                                   "stamp's own; it touched %r" % (sha[:12], changed[:6]))

    def test_the_commit_meta_is_in_both_pages_and_matches_the_record(self):
        for page in stamp_build.PAGES:
            with open(os.path.join(ROOT, page), encoding="utf-8") as fh:
                text = fh.read()
            found = stamp_build.COMMIT_META.search(text)
            self.assertIsNotNone(found, "%s carries no commit meta tag" % page)
            self.assertIn(self.record["commit"], found.group(0))

    def test_a_sane_epoch_dates_the_build_and_says_so(self):
        sha = stamp_build.published_commit()
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1798761600"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertEqual(stamp, "2027-01-01T00:00:00Z")
        self.assertEqual(source, "SOURCE_DATE_EPOCH")

    def test_an_epoch_earlier_than_the_first_commit_is_refused_and_the_next_source_used(self):
        # This sandbox exports 1641013200 (2022-01-01) and the repository starts 2026-12-28: that is an
        # environment leak, not a build date. It must be refused with both dates named, and the build
        # must still be dated - by the commit time.
        sha = stamp_build.published_commit()
        first = stamp_build.first_commit_date()
        self.assertTrue(first, "the first commit date was not read, so this test proves nothing")
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1641013200"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertNotIn("2022", stamp)
        self.assertIn(sha[:12], source)
        self.assertGreaterEqual(stamp[:10], first)

    def test_a_malformed_epoch_is_refused_and_the_next_source_used(self):
        sha = stamp_build.published_commit()
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "yesterday"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertIn(sha[:12], source)
        self.assertRegex(stamp, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_the_record_says_which_source_dated_it(self):
        self.assertIn("generated_from", self.record)
        self.assertTrue(self.record["generated_from"].strip())


if __name__ == "__main__":
    unittest.main()
