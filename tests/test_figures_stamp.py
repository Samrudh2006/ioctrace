"""The figures file's stamp is derived, reproducible, and refuses to be ignored.

`results/figures.json` carries `measurement_generated`, and every build re-renders it. Two properties
have to hold or the stamp is decoration:

* it is derived from the measurement the figures describe, never from the wall clock, so two renders of
  one tree are byte-identical - the test sleeps between them, because two builds inside the same second
  would match by accident under a clock stamp;
* `SOURCE_DATE_EPOCH`, when set, is honoured, and a malformed value is refused rather than ignored: a
  build that says "be reproducible" and is silently stamped from somewhere else is worse than one that
  never offered.

Nothing here writes the real file; it compares what the builder would write.
"""

import hashlib
import json
import os
import sys
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import render_figures  # noqa: E402


def digest(payload: dict) -> str:
    return hashlib.sha256((json.dumps(payload, indent=1) + "\n").encode("utf-8")).hexdigest()


class FiguresStampTests(unittest.TestCase):
    def setUp(self):
        patched = mock.patch.dict(os.environ, {}, clear=False)
        patched.start()
        self.addCleanup(patched.stop)
        os.environ.pop("SOURCE_DATE_EPOCH", None)

    def test_two_renders_a_second_apart_are_byte_identical(self):
        first = digest(render_figures.build())
        time.sleep(1.1)
        second = digest(render_figures.build())
        self.assertEqual(first, second,
                         "the stamp is not derived: two renders of one tree hashed differently")

    def test_the_stamp_is_the_captures_time_not_the_renders(self):
        summary = render_figures._load(render_figures.SUMMARY)
        self.assertEqual(render_figures.build()["measurement_generated"], summary["generated_at"])

    def test_source_date_epoch_is_honoured_when_it_is_set(self):
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1767225600"}):
            built = render_figures.build()
        self.assertEqual(built["measurement_generated"], "2026-01-01T00:00:00Z")

    def test_a_malformed_source_date_epoch_is_refused_rather_than_ignored(self):
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "yesterday"}):
            with self.assertRaises(SystemExit) as raised:
                render_figures.build()
        self.assertIn("SOURCE_DATE_EPOCH", str(raised.exception))
        self.assertIn("yesterday", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
