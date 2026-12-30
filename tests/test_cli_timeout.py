"""--timeout is refused when the tool cannot honour it, rather than quietly lowered.

The command line capped every request at REQUEST_TIMEOUT (6 s) because each collector is
abandoned after COLLECTOR_DEADLINE (8 s), and said nothing about it: `--timeout 30` was
accepted, ran at 6 s, and the reader had no way to tell. `--timeout 0` was worse - every
request failed before it was sent and the case was a page of source errors with no line
saying the flag had done it. Found on 2026-12-28 reading the bound table against the code.
"""

import contextlib
import io
import os
import sys
import unittest
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402


class TimeoutFlagTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_the_ceiling_and_the_floor_are_the_numbers_in_the_code(self):
        # The sentences carry the constants, so a changed constant cannot leave a stale
        # number in the refusal.
        self.assertIn(str(cli.REQUEST_TIMEOUT), cli._timeout_problem(cli.REQUEST_TIMEOUT + 1))
        self.assertIn("%.0f" % cli.COLLECTOR_DEADLINE,
                      cli._timeout_problem(cli.REQUEST_TIMEOUT + 1))

    def test_every_value_it_can_honour_is_accepted(self):
        for value in range(1, cli.REQUEST_TIMEOUT + 1):
            self.assertIsNone(cli._timeout_problem(value), value)

    def test_above_the_ceiling_is_refused_by_name(self):
        code, out, err = self.run_cli(["--timeout", "30", "example.com"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("above the 6 s ceiling", err)
        self.assertIn("could never answer", err)

    def test_zero_is_refused_before_any_request(self):
        code, out, err = self.run_cli(["--timeout", "0", "example.com"])
        self.assertEqual(code, 2)
        self.assertIn("below the 1 s minimum", err)

    def test_a_replay_is_refused_a_timeout_it_cannot_use_too(self):
        # --replay queries nothing, so the flag would be read and ignored - the same
        # silent substitution in another place.
        # The file is never opened - the timeout ceiling is refused first - so its name only has to be a
        # path that exists on every platform CI runs.
        code, out, err = self.run_cli(["--replay", os.path.join(tempfile.gettempdir(), "does-not-matter.json"),
                                       "--timeout", "30"])
        self.assertEqual(code, 2)
        self.assertIn("ceiling", err)

    def test_the_help_states_the_range(self):
        text = cli.build_parser().format_help()
        self.assertIn("1 to 6", text)
        self.assertIn("refused rather than quietly lowered", text)


if __name__ == "__main__":
    unittest.main()
