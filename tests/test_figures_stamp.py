"""The figures file's stamp is derived, reproducible, and refuses to be ignored.

`results/figures.json` carries `measurement_generated`, and every build re-renders it. Two properties
have to hold or the stamp is decoration:

* it is derived from the measurement the figures describe, never from the wall clock, so two renders of
  one tree are byte-identical - the test sleeps between them, because two builds inside the same second
  would match by accident under a clock stamp;
* `SOURCE_DATE_EPOCH` does NOT touch it. This file is a measurement artefact: its numbers describe a
  capture taken at a moment, and a build variable cannot know that moment. The first version of this
  code honoured the epoch "for reproducibility", and the sandbox's own `SOURCE_DATE_EPOCH=1641013200`
  put a December 2026 capture's file into two commits dated 2022-01-01.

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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def capture_date() -> str:
    """The capture this repository's figures were made from, read rather than named.

    These tests used to pin 2026-12-29T02:51:09Z, which was true until the next measurement and
    then went red for the right reason about the wrong thing: the date moves with every capture and
    belongs to the artefact, not to the test.
    """
    with open(os.path.join(ROOT, "bench", "results", "summary.json"), encoding="utf-8") as handle:
        return json.load(handle)["capture"]["captured_at"]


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

    def test_source_date_epoch_does_not_override_a_measurement_date(self):
        # The sandbox's own value, and a value that looks plausible: neither may touch this stamp.
        for epoch in ("1641013200", "1767225600"):
            with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": epoch}):
                built = render_figures.build()
            self.assertEqual(built["measurement_generated"], capture_date(),
                             "SOURCE_DATE_EPOCH=%s overrode the measurement's own date" % epoch)

    def test_a_malformed_source_date_epoch_does_not_stop_a_measurement_stamp(self):
        # It is not consulted at all, so a broken value cannot break this artefact - and it cannot
        # silently change it either.
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "yesterday"}):
            built = render_figures.build()
        self.assertEqual(built["measurement_generated"], capture_date())


if __name__ == "__main__":
    unittest.main()
