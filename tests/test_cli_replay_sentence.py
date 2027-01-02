"""The command line names what a case file holds, including what it does not hold.

A replay of a case with the stored band removed printed "stored 0/100 band None" - Python's own variable name
reaching the person reading the output. The page had the same fault in its own spelling ("undefined") until
1.1.172, and this is the other half of it.

These tests run the command line the way a reader does, on a real case file and on a copy of it with the band
taken out, and require the words a reader can act on.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest

from ioctrace import cli

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
CASE = os.path.join(ROOT, "bench", "results", "cases", "benign-6pm.com.json")


def replay_output(path: str) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.replay(path)
    return code, out.getvalue()


class MissingBandTests(unittest.TestCase):
    def bandless(self) -> str:
        with open(CASE, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["verdict"].pop("band", None)
        holder = mkcase(prefix="bandless-cli-")
        self.addCleanup(__import__("shutil").rmtree, holder, True)
        path = os.path.join(holder, "case.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        return path

    def test_a_missing_band_is_named_rather_than_printed_as_none(self):
        code, text = replay_output(self.bandless())
        self.assertIn("no band in the file", text)
        self.assertNotIn("None", text, "the output carries Python's own name for the missing value")
        self.assertNotEqual(code, 0, "a case that does not reproduce must exit non-zero")

    def test_a_present_band_is_printed_as_it_is(self):
        code, text = replay_output(CASE)
        self.assertIn("band no_signal", text)
        self.assertNotIn("no band in the file", text)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
