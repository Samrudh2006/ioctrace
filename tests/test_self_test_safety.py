"""The self-test may break a copy, never the repository.

`check_all.py --self-test` proves the guards can fail by breaking a figure. It used to
do that by writing a broken `index.html` into the working tree and restoring it in a
`finally` - which does not run when the process is killed. On 28 Dec a run killed by a
timeout left `index.html` with `079:26:35` for `07:26:35` and `README.md` claiming 113
tests; the next completed run treated that corrupted file as its "original" and
"restored" it, printing "page restored". The corruption reached a commit and was caught
only by check_all failing before the push.

Two things are checked here:

- the self-test opens nothing for writing (structurally: no `open(..., "w")` inside it),
  so an interrupted run cannot leave a tracked file changed;
- a page that carries one mangled copy of a claim next to the true one is rejected, which
  is the shape that half-restored page had and which the guard used to pass.
"""

import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_page  # noqa: E402

CHECK_ALL = os.path.join(ROOT, "scripts", "check_all.py")
PAGE = os.path.join(ROOT, "index.html")


def page_guard(path):
    return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_page.py"),
                           "--page", path], cwd=ROOT, capture_output=True, text=True)


class SelfTestWritesNothing(unittest.TestCase):
    def test_the_self_test_only_writes_a_temporary_copy(self):
        """A write inside the self-test must target a mkdtemp path, never a repo file."""
        with open(CHECK_ALL, encoding="utf-8") as fh:
            source = fh.read()
        tree = ast.parse(source)
        function = next((node for node in ast.walk(tree)
                         if isinstance(node, ast.FunctionDef) and node.name == "self_test"), None)
        self.assertIsNotNone(function, "self_test is gone; this guard no longer applies")

        targets = []
        for node in ast.walk(function):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name != "open" or len(node.args) < 2:
                continue
            mode = node.args[1]
            if isinstance(mode, ast.Constant) and isinstance(mode.value, str) and "w" in mode.value:
                targets.append(ast.get_source_segment(source, node.args[0]))

        self.assertTrue(targets, "the self-test no longer writes anything; this guard should go")
        for target in targets:
            self.assertEqual(target, "broken_path",
                             "the self-test writes to %r; the only safe target is a copy under a "
                             "temporary directory, because a killed run never runs a finally and "
                             "leaves a tracked file broken" % (target,))

        made = [node for node in ast.walk(function) if isinstance(node, ast.Call)
                and "mkdtemp" in ast.get_source_segment(source, node.func)]
        self.assertTrue(made, "broken_path is no longer made with tempfile.mkdtemp()")


class MangledCopyTests(unittest.TestCase):
    def broken(self, which):
        with open(PAGE, encoding="utf-8") as fh:
            original = fh.read()
        # The claim this test breaks is the one check_page_fields polices, so it is found by that shape
        # rather than by position. It was the FIRST "N of M" on the page until 1.1.415 put "75 of 75 saved
        # cases replay" in the hero, above it: the mangled copy then hit a sentence the guard does not
        # police, the guard passed, and this test went red for a page that was correct. A fixture that
        # depends on a number's position breaks the next time a sentence is added above it.
        match = re.search(r"\b(\d{1,6}) of (\d{1,6})\s*(?:<!--.*?-->\s*)*fields\b", original, re.S)
        self.assertIsNotNone(match, "the page carries no 'N of M fields' claim, so this test proves nothing")
        offset = match.start(1) + len(match.group(1)) if which == "numerator" \
            else match.start(2) + len(match.group(2))
        handle = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
        handle.write(original[:offset] + "9" + original[offset:])
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_the_committed_page_passes(self):
        self.assertEqual(page_guard(PAGE).returncode, 0, page_guard(PAGE).stderr)

    def test_a_broken_numerator_is_rejected(self):
        """The condition, not the sentence: the guard refuses a numerator no committed run produces.

        It has two ways to say so - "the bench produces N of M and the page does not show it" when the
        page understates, and "the page shows N of M, no committed run produces that" when it
        overstates - and which one fires depends on the number the mangling lands on. Pinning the
        phrase made this test fail when a fresh capture changed the figure, which said nothing about
        whether the guard works.
        """
        result = page_guard(self.broken("numerator"))
        self.assertEqual(result.returncode, 1, "a mangled copy of a claim passed")
        self.assertRegex(result.stderr,
                         r"the bench produces \d+ of \d+|no committed run produces that",
                         "the refusal does not say which number is unsupported: %s" % result.stderr)

    def test_a_broken_denominator_next_to_a_real_numerator_is_rejected(self):
        result = page_guard(self.broken("denominator"))
        self.assertEqual(result.returncode, 1,
                         "a mangled copy of a claim passed: %s" % (result.stdout or result.stderr))
        self.assertIn("is a committed run's numerator", result.stderr)


if __name__ == "__main__":
    unittest.main()
