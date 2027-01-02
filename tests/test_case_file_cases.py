"""The two surfaces recognise the same set of unreadable saved files.

Their sentences differ on purpose: one is read in a terminal, the other by someone
looking at a file they just dropped on a page, and each should sound like its surface.
What must not drift is the set - a fifth case handled on one side and not the other is
exactly the silent gap this repository keeps finding.

The list lives in `bench/case-file-cases.json`. Every case in it is driven through both
surfaces here: the command line through `cli.main --replay`, the page through
`extract.js`'s `readJson` in node. A case added to the list with no handler on either side
fails, and the keywords are the case's own words, not a shared sentence.
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
sys.path.insert(0, ROOT)

from ioctrace import cli  # noqa: E402

CASES = json.load(open(os.path.join(ROOT, "bench", "case-file-cases.json"), encoding="utf-8"))

NODE = """
const extract = require('./extract.js');
const cases = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')).cases;
const out = {};
for (const c of cases) {
  const bytes = c.utf16
    ? Buffer.from(c.text, 'utf16le')
    : Buffer.from(c.text, 'utf8');
  const read = extract.readJson(bytes);
  out[c.id] = read.problem || '';
}
console.log(JSON.stringify(out));
"""


class CaseFileCasesTest(unittest.TestCase):
    def test_the_list_names_its_own_limit(self):
        """A case that only one surface can see is recorded as such, with the reason."""
        shared = {c["id"] for c in CASES["cases"]}
        cli_only = {c["id"] for c in CASES["cli_only"]}
        self.assertFalse(shared & cli_only, "a case cannot be both shared and one-sided")
        for entry in CASES["cli_only"]:
            self.assertTrue(entry["why"].strip(), "%s has no reason" % entry["id"])

    def test_the_command_line_recognises_every_case(self):
        scratch = mkcase()
        self.addCleanup(shutil.rmtree, scratch, True)
        for case in CASES["cases"]:
            path = os.path.join(scratch, case["id"] + ".json")
            data = case["text"].encode("utf-16-le") if case.get("utf16") else case["text"].encode("utf-8")
            with open(path, "wb") as fh:
                fh.write(data)
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                code = cli.main(["--replay", path])
            message = errors.getvalue()
            self.assertEqual(2, code, "%s did not exit 2: %s" % (case["id"], message))
            self.assertIn(case["cli"], message, "%s: the command line did not name it: %s"
                          % (case["id"], message))

    def test_the_page_recognises_every_case(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        listing = os.path.join(ROOT, "bench", "case-file-cases.json")
        result = subprocess.run([node, "-e", NODE, listing], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr[-800:])
        problems = json.loads(result.stdout)
        for case in CASES["cases"]:
            problem = problems.get(case["id"], "")
            self.assertIn(case["page"], problem, "%s: the page did not name it: %s"
                          % (case["id"], problem))


if __name__ == "__main__":
    unittest.main()
