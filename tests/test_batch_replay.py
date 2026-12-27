"""The page's hero sentence, checked as a test.

"the verdict replays from the saved evidence" is the claim the whole tool rests
on, so it is a test rather than a paragraph: a committed batch file - the same
JSON the page downloads - is replayed through the same scorer, and any score,
band or ordered signal list that differs fails the suite.

The scorer is JavaScript, so this runs it with node and skips where node is not
installed. The tool itself needs no node; only this check does.
"""

import os
import shutil
import subprocess
import unittest


class BatchReplayTests(unittest.TestCase):
    def test_a_saved_batch_replays_to_the_verdicts_it_stored(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here, so the JavaScript scorer cannot be run")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run(
            [node, os.path.join(root, "bench", "replay_batch.js"),
             os.path.join(root, "cases", "batch-example.json")],
            cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("recomputed to the identical score, band and signal list", result.stdout)


if __name__ == "__main__":
    unittest.main()
