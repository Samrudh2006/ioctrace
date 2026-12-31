"""check_pushed answers three different questions and must not answer the wrong one.

On 31 December the guards job for 14eae59 went red with "HEAD 14eae5966ece is not ... refs/heads/main,
which is 0ff2590a46e2 - a commit that exists only on this disk". The commit was published. The clone
was depth 1, so it did not hold the remote's newer commit, and `merge-base` failed for want of the
object rather than because HEAD was off the remote. A guard that cannot see the answer said "wrong"
instead of "cannot decide", which is the fault this repository keeps finding in its own checks.

Three cases, built as real repositories:

  HEAD is the remote tip                  -> 0
  HEAD is published, the remote moved on  -> 3 when the clone cannot see the newer commit
  HEAD is not on the remote               -> 1
"""

import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_pushed  # noqa: E402


def git(folder, *args):
    return subprocess.run(["git", "-C", folder] + list(args), capture_output=True, text=True)


def make_remote(tmp):
    remote = os.path.join(tmp, "remote")
    os.makedirs(remote)
    git(remote, "init", "-q")
    git(remote, "config", "user.email", "t@example.com")
    git(remote, "config", "user.name", "t")
    with open(os.path.join(remote, "f"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    git(remote, "add", "f")
    git(remote, "commit", "-qm", "one")
    return remote


def run(guard_root, remote):
    with unittest.mock.patch.object(check_pushed, "ROOT", guard_root), \
            unittest.mock.patch.object(sys, "argv", ["check_pushed.py"]):
        return check_pushed.main(["--remote", "file://" + remote, "--branch", "master"])


class PushedTests(unittest.TestCase):
    def test_head_at_the_remote_tip_is_pushed(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = make_remote(tmp)
            clone = os.path.join(tmp, "clone")
            git(tmp, "clone", "-q", "file://" + remote, clone)
            self.assertEqual(run(clone, remote), 0)

    def test_a_shallow_clone_cannot_decide_when_the_remote_moved_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = make_remote(tmp)
            shallow = os.path.join(tmp, "shallow")
            git(tmp, "clone", "-q", "--depth", "1", "file://" + remote, shallow)
            with open(os.path.join(remote, "f"), "w", encoding="utf-8") as handle:
                handle.write("two\n")
            git(remote, "commit", "-qam", "two")
            # The clone is shallow, but it can ask for the one commit it is missing: the answer is
            # then a verdict (HEAD is published, the remote moved on), not a cannot-decide. A clone
            # that cannot fetch still answers 3, which the next test covers.
            self.assertEqual(run(shallow, remote), 0)

    def test_a_clone_that_cannot_fetch_says_cannot_decide(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = make_remote(tmp)
            shallow = os.path.join(tmp, "shallow")
            git(tmp, "clone", "-q", "--depth", "1", "file://" + remote, shallow)
            with open(os.path.join(remote, "f"), "w", encoding="utf-8") as handle:
                handle.write("two\n")
            git(remote, "commit", "-qam", "two")
            # The remote is gone: the tip it named is not in the clone and cannot be fetched.
            os.rename(remote, remote + "-gone")
            self.assertEqual(run(shallow, remote), 3)

    def test_a_commit_that_is_not_on_the_remote_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = make_remote(tmp)
            clone = os.path.join(tmp, "clone")
            git(tmp, "clone", "-q", "file://" + remote, clone)
            git(clone, "config", "user.email", "t@example.com")
            git(clone, "config", "user.name", "t")
            with open(os.path.join(remote, "f"), "w", encoding="utf-8") as handle:
                handle.write("two\n")
            git(remote, "commit", "-qam", "two")
            # The clone holds the remote's new commit only after a fetch, so fetch it: the sha is
            # then known locally and the answer is a verdict rather than a cannot-decide.
            git(clone, "fetch", "-q", "origin")
            with open(os.path.join(clone, "g"), "w", encoding="utf-8") as handle:
                handle.write("local only\n")
            git(clone, "add", "g")
            git(clone, "commit", "-qm", "local only")
            self.assertEqual(run(clone, remote), 1)


if __name__ == "__main__":
    unittest.main()
