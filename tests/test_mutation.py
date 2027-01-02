"""One place breaks a file for a test, and it cannot be used without proving the break.

The rule these hold: a mutation harness that does not confirm its mutation is present tests the
unmodified code and reports the pass as if the guard had caught something. Both directions are
proved here - a real mutation reaches the file and is restored, and a transform that changes nothing
raises instead of running the guard on bytes it did not break.
"""

from __future__ import annotations

import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import mutation  # noqa: E402
from temp_root import mkcase  # noqa: E402


class MutationTest(unittest.TestCase):
    def setUp(self):
        self.folder = mkcase(prefix="mutation-test-")
        self.path = os.path.join(self.folder, "artefact.txt")
        self.original = "the guard reads 308 tests here\n"
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(self.original)

    def read(self):
        with open(self.path, encoding="utf-8") as fh:
            return fh.read()

    def test_the_block_sees_the_mutated_bytes(self):
        with mutation.mutated(self.path, lambda text: text.replace("308", "999")) as target:
            self.assertEqual(target, self.path)
            self.assertIn("999", self.read())

    def test_the_file_is_restored_byte_for_byte_afterwards(self):
        with mutation.mutated(self.path, lambda text: text.replace("308", "999")):
            pass
        self.assertEqual(self.read(), self.original)

    def test_an_exception_inside_the_block_still_restores(self):
        with self.assertRaises(RuntimeError):
            with mutation.mutated(self.path, lambda text: text.replace("308", "999")):
                raise RuntimeError("the guard blew up")
        self.assertEqual(self.read(), self.original)

    def test_a_transform_that_changes_nothing_is_refused(self):
        with self.assertRaises(mutation.MutationNotApplied):
            with mutation.mutated(self.path, lambda text: text.replace("does not appear", "x")):
                self.fail("the block must not run when the mutation was never applied")
        self.assertEqual(self.read(), self.original)

    def test_the_refusal_names_the_file_it_could_not_break(self):
        with self.assertRaises(mutation.MutationNotApplied) as caught:
            with mutation.mutated(self.path, lambda text: text):
                pass
        self.assertIn(self.path, str(caught.exception))

    def test_a_missing_file_is_refused_unless_the_case_is_about_adding_one(self):
        missing = os.path.join(self.folder, "not-there.txt")
        with self.assertRaises(mutation.MutationNotApplied):
            with mutation.mutated(missing, lambda text: text + "x"):
                pass
        self.assertFalse(os.path.exists(missing))

    def test_a_case_that_adds_a_file_removes_it_again(self):
        added = os.path.join(self.folder, "added.json")
        with mutation.mutated(added, lambda text: '{"added": true}\n', missing_ok=True):
            self.assertTrue(os.path.exists(added))
        self.assertFalse(os.path.exists(added))

    def test_a_transform_that_returns_no_text_is_refused(self):
        with self.assertRaises(mutation.MutationNotApplied):
            with mutation.mutated(self.path, lambda text: None):
                pass
        self.assertEqual(self.read(), self.original)


if __name__ == "__main__":
    unittest.main()


class MutationWiringTest(unittest.TestCase):
    """The two checks that read the file back must be wired, not just written.

    Both are unobservable through a normal write: a text-mode write on this filesystem lands as
    written, and a restore that runs cannot fail on its own. So each is proved by making the read
    lie, which is the only way to see the branch that refuses.
    """

    def setUp(self):
        self.folder = mkcase(prefix="mutation-wiring-")
        self.path = os.path.join(self.folder, "artefact.txt")
        self.original = b"the guard reads 308 tests here\n"
        with open(self.path, "wb") as fh:
            fh.write(self.original)

    def test_a_write_that_does_not_land_is_refused_and_the_original_put_back(self):
        calls = []

        def lying_read(path):
            calls.append(path)
            if len(calls) == 1:
                return self.original
            return b"something else entirely"

        with unittest.mock.patch.object(mutation, "_read", lying_read):
            with self.assertRaises(mutation.MutationNotApplied) as caught:
                with mutation.mutated(self.path, lambda text: text.replace("308", "999")):
                    pass
        self.assertIn("not the text the transform produced", str(caught.exception))
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), self.original)

    def test_a_restore_that_did_not_hold_is_loud(self):
        calls = []

        mutated_bytes = b"the guard reads 999 tests here\n"

        def lying_read(path):
            calls.append(path)
            if len(calls) == 1:
                return self.original
            if len(calls) == 2:
                return mutated_bytes
            return b"left mutated"

        with unittest.mock.patch.object(mutation, "_read", lying_read):
            with self.assertRaises(SystemExit) as caught:
                with mutation.mutated(self.path, lambda text: text.replace("308", "999")):
                    pass
        self.assertIn("was not restored", str(caught.exception))
