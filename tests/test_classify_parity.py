"""The page and the command line classify the same input the same way.

Every field both copies collect is keyed on the classified kind and host. When they
disagree about what an input *is*, they are not two views of one answer - they are two
answers. Found on 2026-12-28 by running both over a table of awkward inputs: the page
treated anything containing a colon as IPv6, so `javascript:alert(1)` and
`evil.example:443` were sent to the RDAP address lookup as addresses while the command
line refused them.

The table is `bench/classify-cases.json`. A case can be a classification or a refusal;
either way both sides must say the same thing, word for word, because a reader comparing
a page error with a command line error is comparing the words.
"""

import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.indicator import IndicatorError, classify  # noqa: E402

CASES = os.path.join(ROOT, "bench", "classify-cases.json")
SCRIPT = """
const collect = require(%s);
const cases = JSON.parse(require("fs").readFileSync(%s, "utf8")).cases;
const out = {};
for (const raw of cases) {
  try { const i = collect.classify(raw); out[raw] = {kind: i.kind, host: i.host, value: i.value, as_typed: i.as_typed || null}; }
  catch (e) { out[raw] = {error: String(e.message)}; }
}
console.log(JSON.stringify(out));
"""


def python_answers(cases):
    out = {}
    for raw in cases:
        try:
            ind = classify(raw)
            out[raw] = {"kind": ind.kind, "host": ind.host, "value": ind.value, "as_typed": ind.as_typed}
        except IndicatorError as exc:
            out[raw] = {"error": str(exc)}
    return out


def page_answers(cases):
    node = shutil.which("node")
    if not node:
        return None
    script = SCRIPT % (json.dumps(os.path.join(ROOT, "collect.js")), json.dumps(CASES))
    # node writes UTF-8 whatever the platform, and text=True would decode it with the
    # locale codec: on Windows that turns the internationalised case into mojibake, the
    # key no longer matches, and the page looks like it answered nothing.
    result = subprocess.run([node, "-e", script], capture_output=True, text=True,
                            encoding="utf-8", cwd=ROOT)
    if result.returncode != 0:
        raise AssertionError("the page's classify did not run: %s" % (result.stderr[-800:],))
    return json.loads(result.stdout)


class ClassifyParityTests(unittest.TestCase):
    def setUp(self):
        with open(CASES, encoding="utf-8") as fh:
            self.cases = json.load(fh)["cases"]

    def test_the_table_covers_the_shapes_that_matter(self):
        # A table that quietly lost its awkward inputs would pass on nothing.
        joined = " ".join(self.cases)
        for needle in ("2001:db8::1", "javascript:", "@", ":", "http://", "44D88612", "x" * 63):
            self.assertIn(needle, joined, "the table no longer covers %r" % needle)

    def test_the_two_classifiers_agree(self):
        page = page_answers(self.cases)
        if page is None:
            self.skipTest("node is not installed here, so the page's classify cannot be run")
        mine = python_answers(self.cases)
        problems = []
        for raw in self.cases:
            if mine.get(raw) != page.get(raw):
                problems.append("%r: command line %r, page %r" % (raw, mine.get(raw), page.get(raw)))
        self.assertEqual(problems, [], "\n".join(problems))

    def test_a_colon_is_not_an_address(self):
        # The specific bug, kept as its own case so it cannot come back quietly.
        page = page_answers(["javascript:alert(1)", "evil.example:443", "2001:db8::1"])
        if page is None:
            self.skipTest("node is not installed here")
        for raw in ("javascript:alert(1)", "evil.example:443"):
            self.assertIn("error", page[raw], "%r was classified as %r" % (raw, page[raw]))
        self.assertEqual(page["2001:db8::1"]["kind"], "ipv6")


if __name__ == "__main__":
    unittest.main()
