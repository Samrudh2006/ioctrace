"""The page's sources leave a trace for every kind of input, run in node with fetch stubbed.

The static guard (`scripts/check_page_sources.py`) checks what the page says it cannot
read. This runs the page and checks what it did: for every indicator kind, each source
the page names leaves a field, an error, or a named skip, and a source taken offline is
named as failing rather than going quiet.
"""

import os
import shutil
import subprocess
import unittest


class PageSourcesRuntimeTests(unittest.TestCase):
    def test_every_source_leaves_a_trace_for_every_kind(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "page_sources_runtime_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("every one leaving a trace", result.stdout)


if __name__ == "__main__":
    unittest.main()
