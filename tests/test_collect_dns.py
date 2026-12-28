"""The page's DNS collector, run in node with fetch stubbed.

The collector is JavaScript, so its cases run under the same unittest command CI
uses. Skips rather than fails on a machine with no node.
"""

import os
import shutil
import subprocess
import unittest


class CollectDnsTests(unittest.TestCase):
    def test_a_resolver_failure_is_not_a_name_with_no_addresses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        result = subprocess.run([node, os.path.join(root, "tests", "collect_dns_test.js")],
                                cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
