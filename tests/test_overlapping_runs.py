"""Two runs can overlap: choosing a file starts one, and a second file chosen while the
first is still querying starts another. Both finish, and the older run's rows must not be
appended to the newer batch - rows from one file under the other file's name, with line
numbers that do not exist in it.

The behaviour of a stopped run is pinned in `tests/extract_test.js`, which runs it under
node. What is read here is the page's wiring, which has no unit harness of its own: each
run takes a ticket, the run is told to stop when its ticket is no longer the newest, and
the state, the progress line and the button all belong to the newest run.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class OverlappingRunTests(unittest.TestCase):
    def test_a_run_takes_a_ticket_and_can_be_stopped(self):
        script = read("app.js")
        self.assertIn("var ticket = ++runTicket;", script,
                      "runBatch no longer takes a ticket, so a stale run can write")
        self.assertRegex(script, r"shouldStop: function \(\) \{ return !mine\(\); \}",
                         "the page never tells a run it is no longer wanted")
        batch = read("batch.js")
        self.assertIn("opts.shouldStop", batch, "batch.run ignores a stop condition")

    def test_a_stale_run_writes_nothing(self):
        script = read("app.js")
        self.assertRegex(script, r"if \(!mine\(\)\) return;",
                         "a stale run's rows still reach the batch state")
        # three places: the progress line, the throttle countdown, and after the run
        # resolves - each one is a way a stale run could still speak
        self.assertGreaterEqual(script.count("if (!mine()) return;"), 3,
                                "a stale run can still overwrite the status line or the batch")

    def test_the_newest_run_owns_the_button(self):
        script = read("app.js")
        tail = script[script.index("async function runBatch"):]
        self.assertIn("if (mine()) button.disabled = false;", tail,
                      "a stale run finishing first can re-enable the button mid-run")


if __name__ == "__main__":
    unittest.main()
