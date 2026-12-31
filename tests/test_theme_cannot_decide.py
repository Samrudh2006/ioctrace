"""A theme guard that measured nothing must not report a pass.

`check_theme.py` decided the exit status in `decide()` while the "the browser never answered" sentence was
printed inside `cases()`, and `decide()` returned 0 when `cases()` gave it nothing. So a launch that did not
come up - the exact environment fault that turned other guards' builds red - made this one green without
operating the theme control at all. Nothing measured is cannot-decide: the fleet's table is 0 verified, 1 the
thing is wrong, 2 a usage error, 3 could not decide, and a caller retries on 3 only.

Found on 1 January while migrating the guard to `chrome_launch.retry`, by reading the return rather than by
watching a run: the launch had to fail on a machine that had a browser for it to show.
"""

from __future__ import annotations

import io
import os
import sys
import unittest
from unittest import mock
from contextlib import redirect_stderr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_theme  # noqa: E402


class NoBrowserAnswerTests(unittest.TestCase):
    def test_a_browser_that_never_answered_is_could_not_decide(self):
        with mock.patch.object(check_theme.shutil, "which", lambda name: "/usr/bin/" + name):
            with mock.patch.object(check_theme, "cases", lambda *a, **k: None):
                with mock.patch.dict(sys.modules, {"websocket": mock.MagicMock()}):
                    with redirect_stderr(io.StringIO()) as err:
                        code = check_theme.decide(os.path.join(ROOT, "index.html"))
        self.assertEqual(code, 3, "a guard that operated nothing reported %d, not 3" % code)
        text = err.getvalue()
        self.assertIn("cannot decide", text)
        self.assertIn("not a pass", text)

    def test_the_retry_is_the_shared_one(self):
        # The guard calls chrome_launch.retry and hands it the one-launch function, so a silent first
        # launch gets a second attempt on another port instead of the guard giving up.
        source = open(os.path.join(ROOT, "scripts", "check_theme.py"), encoding="utf-8").read()
        self.assertIn("chrome_launch.retry(", source)
        self.assertIn("_cases_once", source)


if __name__ == "__main__":
    unittest.main()
