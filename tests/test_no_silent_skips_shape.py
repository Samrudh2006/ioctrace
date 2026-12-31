"""A did-not-decide message is a shape, not a list of sentences.

`check_no_silent_skips.py` held a tuple of phrasings and looked for those. On 30 December the new
"cannot decide" message in `check_bounds` said "nothing was decided", which is not in the tuple, so a
guard printing it and exiting 0 would have passed the check that exists to catch exactly that. A list of
phrasings always misses the next wording; the shape is what has to be matched.

The shape must not swallow success messages either: `check_test_count` prints "nothing was stale" when
its rewrite found nothing to do, which is a pass.
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_no_silent_skips  # noqa: E402


def statement(text: str) -> ast.AST:
    return ast.parse(text).body[0]


class ShapeTest(unittest.TestCase):
    def test_a_wording_outside_the_list_is_still_recognised(self):
        self.assertTrue(check_no_silent_skips.said(statement('print("nothing was decided")')))
        self.assertTrue(check_no_silent_skips.said(statement('print("nothing was examined")')))

    def test_the_sentences_the_list_carries_still_work(self):
        self.assertTrue(check_no_silent_skips.said(statement('print("cannot decide")')))

    def test_a_success_message_is_not_a_did_not_decide_message(self):
        self.assertFalse(check_no_silent_skips.said(statement('print("nothing was stale")')))
        self.assertFalse(check_no_silent_skips.said(statement('print("nothing was found missing")')))

    def test_every_script_that_says_it_did_not_decide_exits_non_zero(self):
        # The rule itself, over the real tree: no script prints one of these shapes and leaves with 0.
        problems = []
        scripts = sorted(os.listdir(os.path.join(ROOT, "scripts")))
        read = 0
        for name in scripts:
            if not name.endswith(".py"):
                continue
            path = os.path.join(ROOT, "scripts", name)
            messages, silent = check_no_silent_skips.scan(path)
            read += messages
            problems.extend(silent)
        self.assertEqual(problems, [], problems)
        self.assertGreater(read, 0, "no did-not-decide message was read, so this proves nothing")


class ProbePreconditionTest(unittest.TestCase):
    """The runtime probe depends on a browser, so it has to check for one before it measures.

    On 1 January this guard ran its package-absent half on a machine with no browser: every guard named
    Chrome where the probe expected websocket-client, so sixteen honest guards were reported as problems
    and the guard exited 1 over a fault nobody had. A probe that depends on a tool must say it could not
    decide when the tool is missing - exit 3, naming the tool - instead of turning the absence into
    evidence against the guards.
    """

    def test_with_no_browser_on_path_the_probe_refuses_and_names_it(self):
        if not any(shutil.which(name) for name in ("google-chrome", "chromium", "chromium-browser")):
            self.skipTest("this machine has no browser, so the with-a-browser half cannot be compared")
        with tempfile.TemporaryDirectory() as empty:
            environment = dict(os.environ, PATH=empty)
            done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts",
                                                                 "check_no_silent_skips.py")],
                                  capture_output=True, text=True, env=environment, timeout=120)
        said = (done.stdout or "") + (done.stderr or "")
        self.assertEqual(done.returncode, 3,
                         "with no browser the probe left with %d, not 3: %r"
                         % (done.returncode, said[-400:]))
        self.assertIn("Chrome", said, "it did not name the browser it could not find: %r" % said[-400:])
        self.assertNotIn("problem(s) across", said,
                         "it reported the guards as problems instead of refusing: %r" % said[-400:])


if __name__ == "__main__":
    unittest.main()


class FirstWordTests(unittest.TestCase):
    """The other half of the class: a branch that OPENS with "skip", "cannot" or "unverified".

    vajra found a guard that hunted this fault by matching one literal ("unverified:") and walked past a
    branch printing "skip repo: bad ref" and returning 0. This repository's guard matched a list of
    phrasings and the "nothing was ..." shape, and could not see "skip" either. Widening it to the first
    word found 11 more did-not-decide messages in the same 79 scripts - 75 before, 86 after - and none of
    them exits 0.
    """

    def said(self, text):
        import check_no_silent_skips as guard
        return guard.said(ast.parse("print(%r)" % text).body[0])

    def test_a_branch_that_opens_with_skip_is_a_did_not_decide(self):
        self.assertTrue(self.said("skip  foo: the ref is not there"))

    def test_a_branch_that_opens_with_unverified_is_a_did_not_decide(self):
        self.assertTrue(self.said("unverified: no deployment to read"))

    def test_a_branch_that_opens_with_could_not_is_a_did_not_decide(self):
        self.assertTrue(self.said("could not fetch the page"))

    def test_a_missing_prerequisite_is_a_did_not_decide(self):
        self.assertTrue(self.said("no token in the environment"))

    def test_a_pass_line_is_not_a_did_not_decide(self):
        self.assertFalse(self.said("all guards pass"))
        self.assertFalse(self.said("nothing was stale"))
