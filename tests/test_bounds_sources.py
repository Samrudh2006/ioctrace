"""The bounds scan reads every module the tool ships, not a list typed beside it.

`check_bounds` held 18 file names in its own source. `value_text.js` shipped in 1.1.222 with bounds
of its own and nothing scanned it, because nobody remembered to add it - a typed list is a list that
misses the next module. The scan reads the root browser scripts and every module in the package now.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_bounds  # noqa: E402


class BoundsSourcesTest(unittest.TestCase):
    def test_the_scan_reads_the_module_the_typed_list_missed(self):
        self.assertIn("value_text.js", check_bounds.sources())

    def test_every_root_browser_script_and_every_package_module_is_read(self):
        listed = set(check_bounds.sources())
        for name in os.listdir(ROOT):
            if name.endswith(".js") and os.path.isfile(os.path.join(ROOT, name)):
                self.assertIn(name, listed)
        for folder, dirs, files in os.walk(os.path.join(ROOT, "ioctrace")):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                if name.endswith(".py"):
                    rel = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, "/")
                    self.assertIn(rel, listed)

    def test_a_module_added_next_week_is_scanned_without_editing_the_guard(self):
        root = tempfile.mkdtemp(prefix="bounds-sources-")
        os.makedirs(os.path.join(root, "ioctrace", "sources"))
        with open(os.path.join(root, "new.js"), "w", encoding="utf-8") as fh:
            fh.write("var x = rows.slice(0, 5);\n")
        with open(os.path.join(root, "ioctrace", "sources", "fresh.py"), "w", encoding="utf-8") as fh:
            fh.write("MAX_BYTES = 4096\n")
        found = check_bounds.sources(root)
        self.assertIn("new.js", found)
        self.assertIn("ioctrace/sources/fresh.py", found)

    def test_the_scan_reads_what_sources_returns_and_not_a_list_of_its_own(self):
        """A typed list inside hits() would leave sources() correct and the scan unchanged."""
        root = tempfile.mkdtemp(prefix="bounds-hits-")
        with open(os.path.join(root, "fresh.js"), "w", encoding="utf-8") as fh:
            fh.write("var rows = all.slice(0, 7);\n")
        with unittest.mock.patch.object(check_bounds, "ROOT", root), \
                unittest.mock.patch.object(check_bounds, "sources", lambda root=root: ["fresh.js"]):
            found = check_bounds.hits()
        self.assertEqual([(rel, number) for rel, number, _line in found], [("fresh.js", 1)])

    def test_a_source_that_is_listed_and_absent_stops_the_run(self):
        root = tempfile.mkdtemp(prefix="bounds-missing-")
        with unittest.mock.patch.object(check_bounds, "ROOT", root), \
                unittest.mock.patch.object(check_bounds, "sources", lambda root=root: ["gone.js"]):
            with self.assertRaises(SystemExit) as caught:
                check_bounds.hits()
        self.assertIn("gone.js", str(caught.exception))

    def test_tests_and_bench_are_not_scanned(self):
        found = check_bounds.sources()
        self.assertFalse([f for f in found if f.startswith(("tests/", "bench/"))], found)


if __name__ == "__main__":
    unittest.main()
