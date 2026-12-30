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
import sys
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


if __name__ == "__main__":
    unittest.main()
