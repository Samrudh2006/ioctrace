"""The page's RDAP, CT, geo and ASN collectors, run in node with fetch stubbed."""

import os
import shutil
import subprocess
import unittest


class CollectSourcesTests(unittest.TestCase):
    def test_a_wrong_shaped_body_is_a_failed_source_on_the_page_too(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "collect_sources_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
