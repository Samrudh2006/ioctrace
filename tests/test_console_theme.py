"""The console carries the same theme control as the landing page, and it is measured there too.

The landing page shipped a dark palette only a devtools user could reach; it got a control and a guard. The
console had neither a control nor a dark ground, so a visitor who chose dark on the landing page and clicked
through met a white page - the choice stuck in storage and the console never read it. The palette now lives in
theme.css, which both pages load, and this case puts the console through the same guard the landing page gets:
five behaviour cases, contrast in both themes, and no dark surface above the luminance the guard allows.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "scripts", "check_theme.py")
CONSOLE = os.path.join(ROOT, "console.html")


class ConsoleThemeTest(unittest.TestCase):
    def test_the_console_passes_the_same_guard(self):
        self.assertTrue(os.path.exists(CONSOLE), "console.html is not in the tree")
        done = subprocess.run([sys.executable, GUARD, "--page", CONSOLE],
                              capture_output=True, text=True, cwd=ROOT)
        output = (done.stdout or "") + (done.stderr or "")
        if done.returncode == 3:
            self.skipTest("the guard could not decide in this environment (no headless Chrome): %s"
                          % (output.strip().splitlines() or [""])[-1])
        self.assertEqual(done.returncode, 0, "the console does not pass the theme guard:\n" + output[-900:])

    def test_both_pages_load_the_one_palette(self):
        for page in ("index.html", "console.html"):
            with open(os.path.join(ROOT, page), encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("theme.css", text,
                          "%s does not load theme.css, so its dark palette is a copy that will drift" % page)
            self.assertIn('id="theme-toggle"', text,
                          "%s has no theme control, so a visitor cannot choose the theme there" % page)


if __name__ == "__main__":
    unittest.main()
