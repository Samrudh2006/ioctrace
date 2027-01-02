"""When GitHub's API will not answer, the bytes can still be compared.

On 2026-12-28 the unauthenticated deployment lookup was rate-limited and this guard said
only "could not read the deployment" six times in a row. That is true and useless: the
question a reader has is whether the site is serving this checkout, and the byte
comparison answers it without the API.

So the fallback is checked here against a local server, with the API patched to fail:

- bytes identical -> it says the deploy sha is unknown but the served bytes are this
  checkout's, and exits 0 (unverified, not failed);
- one file different -> it stays unverified and names the file, because a deploy that is
  behind looks exactly like that and is not a defect.

The server serves `git show HEAD:<file>` bytes rather than the working tree. A CRLF
checkout has different bytes on disk from the blob, and the guard compares against the
blob - the first version of this test served the working tree and failed in the
`core.autocrlf=true` clone for exactly that reason. Nothing here writes to the repository.
"""

import http.server
import io
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_live  # noqa: E402


def blob(name: str) -> bytes:
    out = subprocess.run(["git", "-C", ROOT, "show", "HEAD:" + name], capture_output=True)
    if out.returncode != 0:
        with open(os.path.join(ROOT, name), "rb") as fh:
            return fh.read()
    return out.stdout


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server:
    def __init__(self, directory):
        handler = lambda *a, **k: Quiet(*a, directory=directory, **k)
        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d/" % self.httpd.server_address[1]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.site_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.site_dir.cleanup)
        for name in check_live.FILES:
            with open(os.path.join(self.site_dir.name, name), "wb") as fh:
                fh.write(blob(name))
        self.site = Server(self.site_dir.name)
        self.addCleanup(self.site.close)

    def run_guard(self):
        out = io.StringIO()
        argv = sys.argv
        sys.argv = ["check_live.py", "--base", self.site.url]
        try:
            with mock.patch.object(check_live, "deployed",
                                   side_effect=urllib.error.URLError("HTTP Error 403: rate limit exceeded")):
                with redirect_stdout(out):
                    code = check_live.main()
        finally:
            sys.argv = argv
        return code, out.getvalue()

    def test_identical_bytes_are_reported_even_without_a_deploy_sha(self):
        code, text = self.run_guard()
        # 3, not 0: the bytes match, but this run could not read the deployment, and a caller that
        # reads only the exit status must not see "verified" for a question this run did not answer.
        # 3 and not 2: 2 is a usage error, and a caller testing for "could not decide" would confuse them.
        self.assertEqual(code, 3, text)
        self.assertIn("unverified deploy sha", text)
        self.assertIn("the served bytes are this checkout's", text)
        self.assertIn("%d files identical" % len(check_live.FILES), text)

    def test_a_different_file_is_named_and_stays_unverified(self):
        with open(os.path.join(self.site_dir.name, "style.css"), "ab") as fh:
            fh.write(b"\n/* a served copy that is not this checkout's */\n")
        code, text = self.run_guard()
        self.assertEqual(code, 3, text)
        self.assertIn("unverified", text)
        self.assertIn("style.css", text)
        self.assertIn("what a deploy that is behind looks like", text)

    def older_commit(self):
        """HEAD~1, or a skip that says why - never a silent pass.

        CI checks this repository out with `fetch-depth: 1`, so `HEAD~1` does not exist there. The first
        version of these two tests assumed it did, and the cross-platform run went red on 31 Dec with
        the guard correctly answering "that commit is not in this clone". The guard was right and the
        tests were wrong: a test that cannot build its subject must say so, not pass.
        """
        found = subprocess.run(["git", "-C", ROOT, "rev-parse", "--verify", "HEAD~1"],
                               capture_output=True, text=True)
        sha = found.stdout.strip()
        if found.returncode != 0 or not sha:
            self.skipTest("this clone has no HEAD~1 (a shallow checkout), so the deployed-commit "
                          "branch cannot be built here - it is covered where history is available")
        return sha

    def serve(self, sha):
        """A server holding the files as `sha` has them."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        for name in check_live.FILES:
            out = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (sha, name)],
                                 capture_output=True)
            with open(os.path.join(directory.name, name), "wb") as fh:
                fh.write(out.stdout)
        site = Server(directory.name)
        self.addCleanup(site.close)
        return site

    def run_against(self, url, sha):
        out = io.StringIO()
        argv = sys.argv
        sys.argv = ["check_live.py", "--base", url, "--assume-deployed", sha]
        try:
            with redirect_stdout(out):
                code = check_live.main()
        finally:
            sys.argv = argv
        return code, out.getvalue()

    def test_a_deploy_that_moved_past_this_checkout_is_verified_against_its_own_commit(self):
        # The nightly's fault on 31 Dec: it started on one commit, a later one deployed while it ran,
        # and the old reading called that unverified and took the whole run red for a deploy doing
        # exactly what it should. The subject is the deployed commit, so when the clone holds it the
        # answer is a verdict about that commit.
        older = self.older_commit()
        site = self.serve(older)
        code, text = self.run_against(site.url, older)
        self.assertEqual(code, 0, text)
        self.assertIn("the served site is the deployed commit", text)
        self.assertIn(older[:7], text)
        self.assertIn("%d files identical" % len(check_live.FILES), text)

    def test_a_deploy_whose_commit_is_not_this_checkout_but_serves_another_is_a_contradiction(self):
        # The other side of the same branch: the deployment claims a commit and serves something else,
        # with this checkout on a third one. That is a real contradiction and it fails, naming the file.
        older = self.older_commit()
        with open(os.path.join(self.site_dir.name, "style.css"), "ab") as fh:
            fh.write(b"\n/* served bytes from neither commit */\n")
        code, text = self.run_against(self.site.url, older)
        self.assertEqual(code, 1, text)
        self.assertIn(older[:7], text)

    def test_a_deployed_commit_this_clone_does_not_hold_is_decided_from_the_served_bytes(self):
        # This asserted 3 until 2 January, on the rule that a commit absent from the clone has no files
        # to read. That rule made the guard unable to answer in the normal shape of a CI checkout - one
        # commit deep - and the post-deploy job died on it at 1bde363 while the site was already serving
        # the push. The bytes and the build record the site serves answer the question without history,
        # so the rule is now: decide from them, and say what the deployment list still claims.
        code, text = self.run_against(self.site.url, "0" * 40)
        self.assertEqual(code, 0, text)
        self.assertIn("the deployment list still names", text)
        self.assertIn("the served site is this checkout", text)


if __name__ == "__main__":
    unittest.main()


class LineEndingTests(unittest.TestCase):
    """A Windows checkout must not make the served bytes look like a different page.

    On 31 Dec the Windows runner failed this guard's own verifier: the local server served the working
    tree (CRLF) and the commit held LF, so every file "differed" and the guard reported a page that is
    not the commit's. The content is the same; only the checkout's line endings differ.
    """

    def test_crlf_served_against_lf_committed_is_the_same_content(self):
        import check_live as guard
        lf = b"<html>\n<body>\n</body>\n</html>\n"
        crlf = lf.replace(b"\n", b"\r\n")
        self.assertTrue(guard.same_content(crlf, lf), "a CRLF copy was called a different page")
        self.assertTrue(guard.same_content(lf, crlf))

    def test_a_real_difference_is_still_a_difference(self):
        import check_live as guard
        self.assertFalse(guard.same_content(b"<html>\n</html>\n", b"<html>\n<p>x</p>\n</html>\n"))

    def test_a_binary_file_is_compared_as_bytes(self):
        import check_live as guard
        self.assertFalse(guard.same_content(b"\x89PNG\r\n\x1a\nA", b"\x89PNG\n\x1a\nA"),
                         "a binary file was normalised, which changes the bytes a reader downloads")


class DeploymentListBehindTests(unittest.TestCase):
    """The site is this push and the deployment list has not caught up.

    On 2 January the post-deploy job went red at 1bde363: its checkout was one commit deep, the
    deployment list still named d424685, and all fifteen attempts said "that commit is not in this
    clone, so its files cannot be compared" before the job died on exit 3 - while the site was
    already serving the push. A shallow clone is the normal shape of a CI checkout, so the guard has
    to decide from what it can fetch.
    """

    def setUp(self):
        self.site_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.site_dir.cleanup)
        for name in check_live.FILES + ["build.json"]:
            with open(os.path.join(self.site_dir.name, name), "wb") as fh:
                fh.write(blob(name))
        self.site = Server(self.site_dir.name)
        self.addCleanup(self.site.close)

    def run_against_a_commit_this_clone_does_not_have(self):
        out = io.StringIO()
        argv = sys.argv
        sys.argv = ["check_live.py", "--base", self.site.url]
        try:
            with mock.patch.object(check_live, "deployed",
                                   return_value={"head_sha": "0" * 40, "conclusion": "success",
                                                 "created_at": "2027-01-02T00:01:23Z"}):
                with redirect_stdout(out):
                    code = check_live.main()
        finally:
            sys.argv = argv
        return code, out.getvalue()

    def test_the_served_bytes_decide_when_the_deployed_commit_is_absent(self):
        code, text = self.run_against_a_commit_this_clone_does_not_have()
        self.assertEqual(code, 0, text)
        self.assertIn("the deployment list still names", text)
        self.assertIn("the served site is this checkout", text)
        self.assertIn("%d files identical" % len(check_live.FILES), text)

    def test_a_served_page_that_is_not_this_checkouts_stays_unverified(self):
        with open(os.path.join(self.site_dir.name, "style.css"), "ab") as fh:
            fh.write(b"\n/* a served copy that is not this checkout's */\n")
        code, text = self.run_against_a_commit_this_clone_does_not_have()
        self.assertEqual(code, 3, text)
        self.assertIn("style.css", text)
        self.assertIn("what a deploy that is behind looks like", text)

    def test_a_site_naming_another_release_is_not_this_checkout(self):
        path = os.path.join(self.site_dir.name, "build.json")
        with open(path, encoding="utf-8") as fh:
            record = json.load(fh)
        record["version"] = "0.0.1"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh)
        code, text = self.run_against_a_commit_this_clone_does_not_have()
        self.assertEqual(code, 3, text)
        self.assertIn("the site names release 0.0.1", text)
