"""A guard that answers cannot-decide for a commit that is pushed is a false red.

check_pushed.py asks whether HEAD is on the remote. When the remote has moved on, its tip is not in
this clone, and the guard has to fetch it before it can answer the ancestry question. Until 1.1.385
that fetch was gated on `rev-parse --is-shallow-repository` being true, which is false in the case
that actually happened: the exhaustive job on 77be9f8 checks out with fetch-depth 0, and the remote
moved to 63be865 while the job was queued. The guard never fetched, and answered cannot-decide for a
commit that was published - a false red on a green commit.

What nothing else would catch: the guard's own message said "fetch more history to answer", which
reads as a remedy and is not a command. The fixture here is two local repositories and a bare remote,
so the case is reproduced without the network: a complete clone whose remote is ahead of it.

    python3 -m unittest tests.test_check_pushed_fetch
"""

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
GUARD = os.path.join(ROOT, "scripts", "check_pushed.py")


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True)


class RemoteMovedOnTests(unittest.TestCase):
    """A complete clone at an older commit, with a remote that has one more commit."""

    @classmethod
    def setUpClass(cls):
        cls.work = mkcase(prefix="pushed-fetch-")
        cls.remote = os.path.join(cls.work, "remote.git")
        subprocess.run(["git", "init", "--quiet", "--bare", cls.remote], check=True)
        cls.author = os.path.join(cls.work, "author")
        subprocess.run(["git", "clone", "--quiet", cls.remote, cls.author], check=True,
                       capture_output=True)
        git(cls.author, "config", "user.name", "Test")
        git(cls.author, "config", "user.email", "test@example.invalid")
        git(cls.author, "checkout", "--quiet", "-b", "main")
        with open(os.path.join(cls.author, "a.txt"), "w", encoding="utf-8") as handle:
            handle.write("a\n")
        git(cls.author, "add", "a.txt")
        git(cls.author, "commit", "--quiet", "-m", "first")
        git(cls.author, "push", "--quiet", "origin", "HEAD:main")
        git(cls.remote, "symbolic-ref", "HEAD", "refs/heads/main")
        # The clone is taken HERE, so it holds the first commit and not the second.
        cls.clone = os.path.join(cls.work, "clone")
        subprocess.run(["git", "clone", "--quiet", "-b", "main", cls.remote, cls.clone], check=True)
        with open(os.path.join(cls.author, "b.txt"), "w", encoding="utf-8") as handle:
            handle.write("b\n")
        git(cls.author, "add", "b.txt")
        git(cls.author, "commit", "--quiet", "-m", "second")
        git(cls.author, "push", "--quiet", "origin", "HEAD:main")
        os.makedirs(os.path.join(cls.clone, "scripts"))
        shutil.copy(GUARD, os.path.join(cls.clone, "scripts", "check_pushed.py"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def run_guard(self):
        return subprocess.run([sys.executable, os.path.join(self.clone, "scripts", "check_pushed.py"),
                               "--remote", self.remote, "--branch", "main"],
                              cwd=self.clone, capture_output=True, text=True)

    def test_a_complete_clone_behind_a_moved_remote_is_decided_not_refused(self):
        self.assertEqual(git(self.clone, "rev-parse", "--is-shallow-repository").stdout.strip(), "false")
        done = self.run_guard()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("is published", done.stdout)

    def test_a_local_commit_the_remote_does_not_have_still_fails(self):
        # The other direction, so the fetch cannot be what makes every answer a pass: one commit made
        # here and never pushed is exactly the state this guard exists to name.
        with open(os.path.join(self.clone, "local.txt"), "w", encoding="utf-8") as handle:
            handle.write("local\n")
        git(self.clone, "config", "user.name", "Test")
        git(self.clone, "config", "user.email", "test@example.invalid")
        git(self.clone, "add", "local.txt")
        git(self.clone, "commit", "--quiet", "-m", "local only")
        try:
            done = self.run_guard()
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("work nobody else has", done.stdout)
        finally:
            git(self.clone, "reset", "--quiet", "--hard", "HEAD~1")

    def test_an_unreachable_remote_cannot_decide_and_names_what_failed(self):
        done = subprocess.run([sys.executable, os.path.join(self.clone, "scripts", "check_pushed.py"),
                               "--remote", os.path.join(self.work, "nope.git"), "--branch", "main"],
                              cwd=self.clone, capture_output=True, text=True)
        self.assertEqual(done.returncode, 3)
        self.assertIn("could not ask", done.stdout)


if __name__ == "__main__":
    unittest.main()
