"""A branch that cannot decide must not exit 0, whatever word it prints.

vajra found the shape on 31 Dec: a guard that hunted this fault by matching the literal "unverified:"
walked past a branch that printed "skip repo: bad ref" and returned 0. The word was the author's choice,
not the shape. Two of this repository's own branches had it or were one number away from it:
`check_readme_row_numbers.py` caught a SystemExit and returned 0 with "skip", and `check_pushed.py`
returned 2 for "cannot decide" - a usage-error code, so a caller testing for a usage error would have
read a missing remote as a bad flag.

The settled table: 0 verified, 1 the thing is wrong, 2 a usage error, 3 could not decide.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_pushed  # noqa: E402


class PushedCannotDecideTests(unittest.TestCase):
    def test_no_head_is_could_not_decide(self):
        with mock.patch.object(check_pushed, "local_head", lambda: ""):
            self.assertEqual(check_pushed.main([]), 3)

    def test_a_remote_that_does_not_answer_is_could_not_decide(self):
        with mock.patch.object(check_pushed, "local_head", lambda: "a" * 40):
            with mock.patch.object(check_pushed, "remote_head", lambda *a: ("", "the remote did not answer")):
                self.assertEqual(check_pushed.main([]), 3)


class RowNumbersCannotDecideTests(unittest.TestCase):
    def test_a_ref_that_does_not_exist_is_could_not_decide(self):
        repo = tempfile.mkdtemp(prefix="row-badref-")
        subprocess.run(["git", "init", "-q", "."], cwd=repo, check=True)
        with open(os.path.join(repo, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Heading\n")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"],
                       cwd=repo, check=True)
        done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_readme_row_numbers.py"),
                               "--repo", repo, "--ref", "nosuchref"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("not a pass", done.stdout)


if __name__ == "__main__":
    unittest.main()
