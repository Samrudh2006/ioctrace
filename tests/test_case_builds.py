"""The replay number says which build collected the files it replays.

"75 of 75 cases replay to the identical verdict" is true and narrower than it reads: the
scorer turns the saved fields back into the stored verdict, which says nothing about
whether today's collectors would collect those same fields. Every case file records the
build that collected it, and all of the committed ones were saved by 1.0.0.

So the sentence beside the number is generated from the files rather than written by
hand, and this reads it back: the count and the build in README.md and FACTS.md are the
ones the files actually hold, and the sentence changes when the files do.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
sys.path.insert(0, ROOT)

from bench.case_builds import distribution, sentence  # noqa: E402


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class CaseBuildTests(unittest.TestCase):
    def test_the_distribution_is_read_from_the_files(self):
        counts = distribution()
        self.assertTrue(counts, "no case files found")
        # The count is derived from the files rather than pinned: it moved from 292 to 342 when the
        # 31 December capture wrote its own cases, and a literal here only ever encodes the day the
        # test was written. What matters is that the two documents carry the sentence these files
        # produce, which the next test checks.
        self.assertGreater(sum(counts.values()), 0, "no case files found")

    def test_both_documents_carry_the_sentence_the_files_produce(self):
        expected = sentence()
        for name in ("README.md", "FACTS.md"):
            self.assertIn(expected, read(name),
                          "%s does not carry the sentence the case files produce" % name)

    def test_the_sentence_names_every_build_it_found(self):
        counts = distribution()
        line = sentence(counts)
        for build in counts:
            if build in ("none", "unreadable"):
                continue
            self.assertIn(build, line, "the sentence does not name build %s" % build)

    def test_the_sentence_is_computed_not_hardcoded(self):
        one = sentence({"1.0.0": 10})
        two = sentence({"1.1.64": 10})
        self.assertNotEqual(one, two, "the sentence does not follow the files")
        self.assertIn("1.0.0", one)
        self.assertIn("1.1.64", two)
        mixed = sentence({"1.0.0": 8, "1.1.64": 2})
        self.assertIn("8 by 1.0.0", mixed)
        self.assertIn("2 by 1.1.64", mixed)
        self.assertIn("not about what today's collectors would collect", mixed)

    def test_an_empty_directory_says_so_rather_than_claiming_a_replay(self):
        self.assertIn("nothing to replay", sentence({}))


    def test_a_binary_file_is_hashed_as_the_bytes_the_server_sends(self):
        # build.json's whole job is to let a stranger check what they downloaded. A PNG in the manifest
        # was hashed after line-ending normalisation - 4 CRLF pairs and 214 lone CRs in that file, 218
        # bytes that are not what the server sends - and check_build passed because it normalises the
        # same way, so the check agreed with itself. Text is still normalised; a file with a NUL in its
        # first 8 KB is not.
        import hashlib
        import tempfile

        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import stamp_build

        root = mkcase(prefix="digest-")
        binary = b"\x89PNG\r\n\x1a\n\x00\x00\r\n\r"
        text = b"a\r\nb\r"
        with open(os.path.join(root, "bin.png"), "wb") as fh:
            fh.write(binary)
        with open(os.path.join(root, "text.txt"), "wb") as fh:
            fh.write(text)
        was = stamp_build.ROOT
        stamp_build.ROOT = root
        try:
            self.assertEqual(stamp_build.digest("bin.png"), hashlib.sha256(binary).hexdigest())
            self.assertEqual(stamp_build.digest("text.txt"), hashlib.sha256(b"a\nb\n").hexdigest())
        finally:
            stamp_build.ROOT = was

    def test_a_recorded_hash_for_a_binary_that_is_not_its_bytes_fails_the_check(self):
        # The writer and the checker share one implementation, so a wrong rule in it was invisible to
        # both until 1.1.295 - the PNG's hash was normalised and check_build agreed. This holds the
        # assertion that does not need the writer to be right: for a file with a NUL in its first 8 KB,
        # the recorded hash must be the bytes themselves, whatever digest() decides to do.
        import hashlib
        import json
        import tempfile
        from unittest import mock

        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import stamp_build

        root = mkcase(prefix="build-binary-")
        raw = b"\x89PNG\r\n\x1a\n\x00\x00\r\n\r"
        with open(os.path.join(root, "bin.png"), "wb") as fh:
            fh.write(raw)
        normalised = hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()
        with open(os.path.join(root, "build.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": "9.9.9", "files": {"bin.png": normalised}}, fh)
        patches = (mock.patch.object(stamp_build, "ROOT", root),
                   mock.patch.object(stamp_build, "BUILD", os.path.join(root, "build.json")),
                   mock.patch.object(stamp_build, "PAGES", []),
                   mock.patch.object(stamp_build, "served_files", lambda: ["bin.png"]),
                   mock.patch.object(stamp_build, "version", lambda: "9.9.9"),
                   # the writer's own rule, deliberately wrong: normalise everything
                   mock.patch.object(stamp_build, "digest",
                                     lambda name: hashlib.sha256(
                                         open(os.path.join(root, name), "rb").read()
                                         .replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()))
        for patcher in patches:
            patcher.start()
        try:
            with mock.patch("sys.stderr"):
                self.assertEqual(stamp_build.check(), 1)
        finally:
            for patcher in reversed(patches):
                patcher.stop()

if __name__ == "__main__":
    unittest.main()
