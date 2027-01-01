"""A planted fault comes back out even when the run does not finish.

The sandbox caps a command at two minutes and this selftest runs three full gate passes, so a kill is not a
hypothetical here: it is the ordinary way a half ends. A `finally` covers an exception and does not cover a
signal, and a killed run leaves a planted test or a stale BOUNDS.md in the tree for the next run to inherit -
whose first failure is then a red nobody can attribute. So: bytes recorded before the write, SIGTERM and SIGINT
restore, and every planted file carries a marker the next run refuses on. See soc-suite's
docs/check-script-rules.md clause 12.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import land_selftest  # noqa: E402


class RestoreTest(unittest.TestCase):
    def test_an_edited_file_is_put_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "note.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("the original\n")
            land_selftest.plant(path, "planted by scripts/land_selftest.py\n")
            with open(path, encoding="utf-8") as handle:
                self.assertIn("planted", handle.read())
            land_selftest.restore_all()
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "the original\n")

    def test_a_created_file_is_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "planted.py")
            land_selftest.plant(path, "# planted by scripts/land_selftest.py\n")
            self.assertTrue(os.path.exists(path))
            land_selftest.restore_all()
            self.assertFalse(os.path.exists(path))

    @unittest.skipUnless(os.name == "posix", "on Windows os.kill(SIGTERM) ends the process without running a "
                                             "handler, so the handler is proved directly by the next case")
    def test_a_signal_puts_the_bytes_back(self):
        """The case a finally block does not cover: the run is killed while the fault is planted."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "note.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("the original\n")
            program = (
                "import os, signal, sys\n"
                "sys.path.insert(0, %r)\n"
                "import land_selftest\n"
                "for s in (signal.SIGTERM, signal.SIGINT):\n"
                "    signal.signal(s, land_selftest._on_signal)\n"
                "land_selftest.plant(%r, 'planted by scripts/land_selftest.py\\n')\n"
                "os.kill(os.getpid(), signal.SIGTERM)\n" % (os.path.join(ROOT, "scripts"), path))
            done = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True)
            self.assertNotEqual(done.returncode, 0, "the run was not killed, so this proves nothing")
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "the original\n",
                                 "a killed run left its planted bytes in the tree")

    def test_the_handler_restores_and_exits(self):
        """What the handler does, on every platform: the process ends non-zero and the bytes are back."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "note.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("the original\n")
            land_selftest.plant(path, "planted by scripts/land_selftest.py\n")
            with self.assertRaises(SystemExit) as raised:
                land_selftest._on_signal(signal.SIGTERM, None)
            self.assertEqual(raised.exception.code, 128 + signal.SIGTERM)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "the original\n")

    def test_a_leftover_is_refused_before_anything_is_planted(self):
        """A run killed with kill -9 has no handler; the marker is what the next run sees."""
        planted = os.path.join(ROOT, "tests", "test_land_selftest_break.py")
        self.assertFalse(os.path.exists(planted), "a planted file was already in the tree")
        try:
            with open(planted, "w", encoding="utf-8") as handle:
                handle.write("# planted by scripts/land_selftest.py\n")
            done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "land_selftest.py"),
                                   "--only", "suite"], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(done.returncode, 3, "a leftover did not stop the run: %s%s"
                             % (done.stdout, done.stderr))
            self.assertIn("test_land_selftest_break.py", done.stderr)
            self.assertIn("git checkout --", done.stderr, "the refusal does not say how to clear it")
        finally:
            if os.path.exists(planted):
                os.unlink(planted)

    def test_the_real_tree_has_no_leftover(self):
        self.assertEqual(land_selftest.leftover(), [], "this tree carries a marker from a killed selftest run")


if __name__ == "__main__":
    unittest.main()
