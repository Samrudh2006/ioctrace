"""A write either lands whole or leaves the old file.

A plain `open(path, "w")` truncates first: a run killed between the truncate and the fill leaves a prefix
of the new text, which for a page is a file that still draws its header and has lost its footer and its
script. These hold the three things that matter: the new text lands, a failure leaves the old file
untouched, and no temporary file is left behind either way.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import atomic_io  # noqa: E402


class AtomicIoTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="atomic-io-")
        self.path = os.path.join(self.folder, "page.html")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("<html>old</html>\n")

    def read(self):
        with open(self.path, encoding="utf-8") as fh:
            return fh.read()

    def leftovers(self):
        return [n for n in os.listdir(self.folder) if n != "page.html"]

    def test_the_new_text_lands(self):
        atomic_io.write_text(self.path, "<html>new</html>\n")
        self.assertEqual(self.read(), "<html>new</html>\n")

    def test_a_failure_before_the_replace_leaves_the_old_file(self):
        with unittest.mock.patch.object(atomic_io.os, "replace", side_effect=OSError("killed")):
            with self.assertRaises(OSError):
                atomic_io.write_text(self.path, "<html>new</html>\n")
        self.assertEqual(self.read(), "<html>old</html>\n", "the target was modified by a failed write")

    def test_a_failure_leaves_no_temporary_file_behind(self):
        with unittest.mock.patch.object(atomic_io.os, "replace", side_effect=OSError("killed")):
            with self.assertRaises(OSError):
                atomic_io.write_text(self.path, "x")
        self.assertEqual(self.leftovers(), [])

    def test_no_temporary_file_survives_a_successful_write(self):
        atomic_io.write_text(self.path, "x")
        self.assertEqual(self.leftovers(), [])

    def test_a_new_folder_is_created(self):
        target = os.path.join(self.folder, "nested", "deeper", "page.html")
        atomic_io.write_text(target, "y")
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "y")

    def test_the_newline_choice_is_applied_to_the_bytes(self):
        atomic_io.write_text(self.path, "a\nb\n", newline="\n")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), b"a\nb\n")


if __name__ == "__main__":
    unittest.main()
