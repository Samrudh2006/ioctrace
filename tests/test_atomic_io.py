"""A write either lands whole or leaves the old file.

A plain `open(path, "w")` truncates first: a run killed between the truncate and the fill leaves a prefix
of the new text, which for a page is a file that still draws its header and has lost its footer and its
script. These hold the three things that matter: the new text lands, a failure leaves the old file
untouched, and no temporary file is left behind either way.
"""

from __future__ import annotations

import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import atomic_io  # noqa: E402
from temp_root import mkcase  # noqa: E402


class AtomicIoTest(unittest.TestCase):
    def setUp(self):
        self.folder = mkcase(prefix="atomic-io-")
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

    def test_a_directory_that_cannot_be_opened_still_leaves_the_new_text(self):
        # The directory fsync is best effort: a filesystem that will not give a handle for the folder
        # must not turn a landed write into a failure. That branch had never run either.
        real_open = os.open

        def fake_open(path, flags, *args, **kwargs):
            if os.path.isdir(path):
                raise OSError("no directory handle")
            return real_open(path, flags, *args, **kwargs)

        with unittest.mock.patch.object(atomic_io.os, "open", side_effect=fake_open):
            atomic_io.write_text(self.path, "<html>new</html>\n")
        self.assertEqual(self.read(), "<html>new</html>\n")

    def test_a_cleanup_that_cannot_remove_the_temporary_still_raises_the_real_error(self):
        # If removing the temporary file also fails, the error the caller sees must still be the one
        # that stopped the write, not the cleanup's.
        with unittest.mock.patch.object(atomic_io.os, "replace", side_effect=OSError("killed")):
            with unittest.mock.patch.object(atomic_io.os, "remove", side_effect=OSError("cannot remove")):
                with self.assertRaises(OSError) as caught:
                    atomic_io.write_text(self.path, "x")
        self.assertIn("killed", str(caught.exception))
        self.assertEqual(self.read(), "<html>old</html>\n")

    def test_the_newline_choice_is_applied_to_the_bytes(self):
        atomic_io.write_text(self.path, "a\nb\n", newline="\n")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), b"a\nb\n")

    def test_an_empty_newline_is_refused_rather_than_deleting_every_newline(self):
        # newline="" reads as "leave them alone" and means "replace each one with nothing". The
        # CSV writer asked for it and committed a file that was one line; it is a ValueError now.
        with self.assertRaises(ValueError) as caught:
            atomic_io.write_text(self.path, "a\nb\n", newline="")
        self.assertIn("newline", str(caught.exception))
        self.assertEqual(self.read(), "<html>old</html>\n")


if __name__ == "__main__":
    unittest.main()
