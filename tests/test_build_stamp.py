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

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import stamp_build  # noqa: E402
from temp_root import mkcase  # noqa: E402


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
        if inside.returncode != 0:
            # Three answers: in the history; absent because this clone is shallow, which is
            # unverifiable here; absent in a complete clone, which is a failure. CI checks this
            # repository out with fetch-depth: 1 in the test jobs, and fed371b is not in that clone.
            if self.shallow():
                self.skipTest("this clone is shallow and does not hold %s, so its ancestry is "
                              "unverifiable here" % sha[:12])
            self.fail("the recorded commit %s is not in this history" % sha[:12])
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

    def test_a_shallow_clone_does_not_refuse_a_sane_epoch(self):
        # On 2 January the ubuntu, windows and macos legs went red on the next test: their checkout is
        # one commit deep, so first_commit_date() answered with HEAD's own date, and the epoch guard
        # refused a sane SOURCE_DATE_EPOCH as earlier than the "first" commit. The same tree was then
        # stamped with two different dates depending on how deep the clone was.
        first = stamp_build.first_commit_date()
        if first:
            self.skipTest("this clone is not shallow, so the refusal it is about cannot be built here")
        sha = stamp_build.published_commit()
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1798761600"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertEqual(stamp, "2027-01-01T00:00:00Z")
        self.assertEqual(source, "SOURCE_DATE_EPOCH")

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
        if not first:
            # A shallow clone has no first commit to refuse an epoch against, and 1.1.478 made that
            # explicit rather than answering with HEAD's date. Asserting the date was read turned a
            # clone's depth into a red build; the refusal itself is covered where history exists.
            self.skipTest("this clone is shallow, so it has no first commit date to refuse an epoch "
                          "against - covered where history is available")
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1641013200"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertNotIn("2022", stamp)
        self.assertIn(sha[:12], source)
        self.assertGreaterEqual(stamp[:10], first)

    def test_the_first_commit_date_and_the_build_date_are_read_in_one_timezone(self):
        """A commit landed between 00:00 and 05:30 IST is two different dates in two timezones.

        `first_commit_date` read the author date in the author's own +0530 while `build_stamp` reads the
        commit time converted to UTC, so one commit was 2027-01-01 on one side and 2026-12-31 on the
        other. Five CI jobs went red at 00:43 IST on 1 January and would have gone green again at 05:30
        with nothing changed - a test red for five hours a day. This pins the boundary in a throwaway
        repository rather than waiting for the clock: one commit at 00:30 IST, and both sides must say
        2026-12-31.
        """
        work = mkcase(prefix="stamp-tz-")
        self.addCleanup(shutil.rmtree, work, True)
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                   GIT_AUTHOR_DATE="2027-01-01T00:30:00+05:30",
                   GIT_COMMITTER_DATE="2027-01-01T00:30:00+05:30")
        subprocess.run(["git", "init", "-q", work], check=True, env=env)
        with open(os.path.join(work, "a.txt"), "w", encoding="utf-8") as fh:
            fh.write("a\n")
        subprocess.run(["git", "-C", work, "add", "a.txt"], check=True, env=env)
        subprocess.run(["git", "-C", work, "commit", "-q", "-m", "one"], check=True, env=env)
        sha = subprocess.run(["git", "-C", work, "rev-parse", "HEAD"], capture_output=True, text=True,
                             env=env).stdout.strip()
        self.assertEqual(len(sha), 40, "the throwaway repository made no commit, so this proves nothing")
        with mock.patch.object(stamp_build, "ROOT", work):
            first = stamp_build.first_commit_date()
            with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1641013200"}):
                stamp, source = stamp_build.build_stamp(sha)
        self.assertEqual(first, "2026-12-31", "the first commit date is not the UTC date of that commit")
        self.assertEqual(stamp[:10], "2026-12-31", "the build date is not the UTC date of that commit")
        self.assertIn(sha[:12], source)

    def test_a_malformed_epoch_is_refused_and_the_next_source_used(self):
        sha = stamp_build.published_commit()
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "yesterday"}):
            stamp, source = stamp_build.build_stamp(sha)
        self.assertIn(sha[:12], source)
        self.assertRegex(stamp, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_the_record_says_which_source_dated_it(self):
        self.assertIn("generated_from", self.record)
        self.assertTrue(self.record["generated_from"].strip())

    def shallow(self):
        out = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                             capture_output=True, text=True).stdout.strip()
        return out == "true"

    def test_a_commit_that_is_not_in_the_repository_is_named_or_reported_unverifiable(self):
        # soc-suite's planted-sha case: a record and pages that AGREE on a commit nobody has. Comparing
        # them with each other cannot catch that, so the commit itself has to be looked up - and there
        # are three answers, never two. In a complete clone an absent commit is the failure and it is
        # named; in a shallow clone it is unverifiable and the run says so instead of going red for a
        # commit this clone was never given.
        import io
        from contextlib import redirect_stdout, redirect_stderr
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = self.check_with(commit="0" * 40, short="0" * 12)
        text = out.getvalue() + err.getvalue()
        if self.shallow():
            self.assertIn("unverifiable here rather than wrong", text,
                          "a shallow clone did not say the absence was unverifiable")
        else:
            self.assertEqual(code, 1, "a commit that is not in this repository was accepted")
            self.assertIn("not in this repository", text)

    def test_a_crlf_checkout_is_named_and_is_not_a_broken_page(self):
        # A Windows checkout writes CRLF into a file whose blob holds LF. The page is right; the bytes
        # on disk are the checkout's. The guard has to say that rather than call the page wrong - the
        # Windows job went red on exactly this on 31 Dec, blaming index.html for git's line endings.
        with open(os.path.join(ROOT, "index.html"), "rb") as fh:
            lf = fh.read().replace(b"\r\n", b"\n")
        crlf = lf.replace(b"\n", b"\r\n")
        self.assertNotEqual(lf, crlf, "the fixture did not change the line endings, so it tests nothing")
        record = dict(self.record)
        record["html_sha256"] = hashlib.sha256(lf).hexdigest()
        path = os.path.join(self.folder.name, "build.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2, sort_keys=True)
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with mock.patch.object(stamp_build, "BUILD", path), \
             mock.patch.object(stamp_build, "page_bytes", lambda: crlf), \
             redirect_stdout(out):
            code = stamp_build.check()
        text = out.getvalue()
        self.assertIn("CRLF line endings", text,
                      "a CRLF checkout was not named, so the page was blamed for it")
        self.assertEqual(code, 0, "a CRLF checkout failed the page: %s" % text[-300:])
        # and the same bytes with a hash that matches neither form is still a failure
        record["html_sha256"] = "0" * 64
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2, sort_keys=True)
        out = io.StringIO()
        with mock.patch.object(stamp_build, "BUILD", path), \
             mock.patch.object(stamp_build, "page_bytes", lambda: crlf), \
             redirect_stdout(out):
            self.assertEqual(stamp_build.check(), 1, "a page that matches no recorded hash passed")

    def test_a_wrong_hash_for_one_served_file_is_named(self):
        # The other half of the planted-sha test: the per-file entries are what a reader compares their
        # own bytes against, so tampering with one must fail and name the file.
        record = dict(self.record)
        record["files"] = dict(record["files"])
        record["files"]["app.js"] = "0" * 64
        path = os.path.join(self.folder.name, "build.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2, sort_keys=True)
        import io
        from contextlib import redirect_stderr
        err = io.StringIO()
        with mock.patch.object(stamp_build, "BUILD", path), redirect_stderr(err):
            code = stamp_build.check()
        self.assertEqual(code, 1)
        self.assertIn("app.js", err.getvalue())


if __name__ == "__main__":
    unittest.main()
