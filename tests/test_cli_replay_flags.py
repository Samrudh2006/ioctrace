"""An output flag with --replay is refused, not silently ignored.

`--replay case.json --md report.md` exited 0 and wrote no file. The reader was left holding a path to
nothing, and a script that asked for `--json` got the comparison's prose - and the first time this was
noticed, the file on disk was a stale report from an earlier run, so the flag looked like it worked.
A replay collects nothing, so there is no fresh case to write; the flag is refused with what to do
instead, the same way `--timeout` is refused when it cannot be honoured.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402

CASE = os.path.join(ROOT, "bench", "results", "cases", "live-8.8.8.8.json")


class ReplayOutputFlagTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_md_with_replay_is_refused_and_names_the_flag(self):
        folder = mkcase(prefix="replay-md-")
        target = os.path.join(folder, "report.md")
        code, _out, err = self.run_cli(["--replay", CASE, "--md", target])
        self.assertEqual(code, 2)
        self.assertIn("--md", err)
        self.assertIn("ignored", err)
        self.assertFalse(os.path.exists(target), "the refused run wrote a file anyway")

    def test_save_with_replay_is_refused(self):
        folder = mkcase(prefix="replay-save-")
        target = os.path.join(folder, "case.json")
        code, _out, err = self.run_cli(["--replay", CASE, "--save", target])
        self.assertEqual(code, 2)
        self.assertIn("--save", err)
        self.assertFalse(os.path.exists(target))

    def test_json_with_replay_is_refused(self):
        code, out, err = self.run_cli(["--replay", CASE, "--json"])
        self.assertEqual(code, 2)
        self.assertIn("--json", err)
        self.assertNotIn("{", out, "the refused run printed something that looks like JSON")

    def test_a_plain_replay_still_runs(self):
        code, out, _err = self.run_cli(["--replay", CASE])
        self.assertEqual(code, 0)
        self.assertIn("MATCH", out)

    def test_the_refusal_is_one_decision_used_by_main(self):
        """A second copy of the check inside main() could disagree with this one."""
        with open(os.path.join(ROOT, "ioctrace", "cli.py"), encoding="utf-8") as fh:
            source = fh.read()
        body = source.split("def main(argv=None) -> int:")[1]
        self.assertIn("_replay_output_problem(args)", body)
        self.assertNotIn('if args.md and args.replay', body)


if __name__ == "__main__":
    unittest.main()
