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
sys.path.insert(0, ROOT)

from bench.case_builds import distribution, sentence  # noqa: E402


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class CaseBuildTests(unittest.TestCase):
    def test_the_distribution_is_read_from_the_files(self):
        counts = distribution()
        self.assertTrue(counts, "no case files found")
        self.assertEqual(sum(counts.values()), 291,
                         "the committed case count changed; the README and FACTS numbers move with it")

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


if __name__ == "__main__":
    unittest.main()
