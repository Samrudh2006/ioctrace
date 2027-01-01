"""The theme guard still bites when a page ignores the stored choice.

check_theme seeds the stored value into the document under test, because on a file:// page the origin is opaque
and Chrome does not reliably carry storage between loads - the exhaustive job on 1 January read "a stored dark
with an OS light gave data-theme=None" while the same case passed three times on a workstation, on the same page.

Seeding a value is close enough to asserting it that the guard has to be proved able to fail anyway: if the seed
could satisfy the case on its own, the case would pass for a page that never reads storage. So this runs the
guard against a copy of the landing page whose head script ignores the stored choice, and requires the refusal,
with the message that names the case. It is the mutation that decided the argument, kept as a case.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_theme.py")
PAGE = os.path.join(ROOT, "index.html")
STORED_READ = 'try{var t=localStorage.getItem("theme");'


class StoredChoiceTest(unittest.TestCase):
    def test_a_page_that_ignores_the_stored_choice_is_refused(self):
        if not shutil.which("python3"):
            self.skipTest("no python3 on PATH")
        with open(PAGE, encoding="utf-8") as handle:
            page = handle.read()
        if STORED_READ not in page:
            self.skipTest("index.html no longer reads the stored theme in that shape, so this case cannot "
                          "build its mutation; the guard's own static half covers the head script")
        # The mutation keeps the literal the static half looks for and drops the value after reading it, so the
        # static check still passes and only the behaviour cases can catch it. A mutation that removed the read
        # was refused by the static half instead, and the case then proved the wrong half.
        broken = page.replace(STORED_READ, STORED_READ + 't=null;/* the stored choice is ignored */')
        # The copy lives beside the page it mutates: the guard loads the page's own stylesheets and scripts by
        # relative path, and a copy in a temp directory renders nothing and would fail for the wrong reason.
        planted = os.path.join(ROOT, "index-stored-choice-case.html")
        try:
            with open(planted, "w", encoding="utf-8") as handle:
                handle.write(broken)
            done = subprocess.run([sys.executable, GUARD, "--page", planted],
                                  capture_output=True, text=True, cwd=ROOT)
            output = (done.stdout or "") + (done.stderr or "")
            if done.returncode == 3:
                # The guard says "cannot decide" where headless Chrome is absent, and that is not a page that
                # ignores the stored choice - the cli legs of CI have no browser, and a red there would be the
                # same fault as a guard that goes red for an environment reason.
                self.skipTest("the guard could not decide in this environment, so the mutation was not put "
                              "through it: %s" % (output.strip().splitlines() or [""])[-1])
            self.assertEqual(done.returncode, 1,
                             "a page that ignores the stored choice was not refused:\n" + output[-800:])
            self.assertIn("a stored dark with an OS light gave data-theme=None", output,
                          "the refusal does not name the stored-choice case:\n" + output[-800:])
        finally:
            if os.path.exists(planted):
                os.unlink(planted)

    def test_the_seed_is_removed_after_each_case(self):
        """A case that asserts "nothing stored" must not read a leftover seed from the case before it."""
        with open(GUARD, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("Page.addScriptToEvaluateOnNewDocument", text)
        self.assertIn("Page.removeScriptToEvaluateOnNewDocument", text,
                      "the guard seeds a stored value and never removes the seed")
        added = text.index("Page.addScriptToEvaluateOnNewDocument")
        removed = text.index("Page.removeScriptToEvaluateOnNewDocument")
        self.assertLess(added, removed, "the seed is removed before it is added, which cannot be right")


if __name__ == "__main__":
    unittest.main()
