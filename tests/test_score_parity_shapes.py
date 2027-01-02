"""The two scorers agree on awkward evidence, not only on real case files.

`bench/parity.js` compares the page's scorer with the command line's over saved case
files - real runs, which are all well formed because the collectors wrote them. The
scorer also has to survive evidence nobody normal wrote: a null where a number should be,
a negative age, a duplicate key with two values, a field attributed to a source that does
not exist, a bundle where every source failed.

Two scorers that disagree on those are two answers, and the number is the thing a reader
acts on. Sixteen such bundles are compared here, field for field: score, band, the ordered
signal list, and whether the run is reported as no answer at all.
"""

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

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.score import evaluate  # noqa: E402

CT = "Cert Spotter (SSLMate) CT API"
RDAP = "RDAP (rdap.org bootstrap)"
ASN = "Team Cymru IP-to-ASN (DNS)"
GEO = "ipwho.is"
DNS = "Google Public DNS (DoH)"

PAGE = """
const score = require('./score.js');
const fs = require('fs');
const payload = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const verdict = score.evaluate(payload.evidence);
console.log(JSON.stringify({
  score: verdict.score,
  band: verdict.band,
  signals: verdict.signals.map((s) => s.id),
  no_answer: !!verdict.no_answer
}));
"""


def field(key, value, source=DNS):
    return {"key": key, "value": value, "source": source,
            "source_url": "https://example.invalid/x", "fetched_at": "2026-12-28T00:00:00Z"}


def error(source, text="boom"):
    return {"source": source, "source_url": "https://example.invalid/x", "error": text,
            "fetched_at": "2026-12-28T00:00:00Z"}


def bundle(fields=(), errors=(), not_checked=()):
    return {"schema": "ioctrace.evidence/1", "indicator": "example.com", "kind": "domain",
            "host": "example.com", "collected_at": "2026-12-28T00:00:00Z",
            "fields": list(fields), "errors": list(errors), "not_checked": list(not_checked)}


SHAPES = {
    "nothing at all": bundle(),
    "only a not_checked line": bundle(not_checked=["blocklist matching: not read"]),
    "an error and nothing else": bundle(errors=[error(GEO)]),
    "a dns status only": bundle(fields=[field("dns.status", "NXDOMAIN")]),
    "a name with no addresses": bundle(fields=[field("dns.status", "NOERROR")]),
    "a ct count that is a word": bundle(fields=[field("ct.issuances_last_30d", "lots", CT)]),
    "a ct count that is negative": bundle(fields=[field("ct.issuances_last_30d", -5, CT)]),
    "a ct count of a billion": bundle(fields=[field("ct.issuances_last_30d", 10 ** 9, CT)]),
    "a negative registration age": bundle(fields=[field("rdap.age_days", -30, RDAP)]),
    "an ASN of zero": bundle(fields=[field("asn.number", 0, ASN)]),
    "a blocklist entry that is an object": bundle(fields=[field("lists.spamhaus_drop", {"a": 1}, "Spamhaus DROP")]),
    "a blocklist entry that is empty": bundle(fields=[field("lists.spamhaus_drop", "", "Spamhaus DROP")]),
    "a blocklist entry that claims listing": bundle(fields=[field("lists.spamhaus_drop", {"listed": True, "detail": "1.2.3.4/32"}, "Spamhaus DROP")]),
    "tls verified as a string": bundle(fields=[field("tls.verified", "false", "Direct TLS handshake (socket)")]),
    "an http status as a string": bundle(fields=[field("web.http_status", "503", "Direct HTTP request (socket)")]),
    "one key with two values": bundle(fields=[field("ct.issuances_last_30d", 1, CT), field("ct.issuances_last_30d", 100, CT)]),
    "a null where a number should be": bundle(fields=[field("ct.issuances_last_30d", None, CT)]),
    "a field from a source that does not exist": bundle(fields=[field("ct.issuances_last_30d", 50, "Not A Source")]),
    "every source failed": bundle(errors=[error(s) for s in (DNS, RDAP, ASN, GEO, CT)]),
}


class ScoreParityShapesTest(unittest.TestCase):
    def test_the_two_scorers_agree_on_awkward_evidence(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed here")
        scratch = mkcase()
        self.addCleanup(shutil.rmtree, scratch, True)
        path = os.path.join(scratch, "case.json")
        disagreements = []
        for name, evidence in SHAPES.items():
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"schema": "ioctrace.case/1",
                           "tool": {"name": "ioctrace", "version": "1.1.22"},
                           "evidence": evidence, "verdict": {}}, fh)
            page = subprocess.run([node, "-e", PAGE, path], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(0, page.returncode, page.stderr[-800:])
            page_answer = json.loads(page.stdout)
            verdict = evaluate(Evidence.from_dict(evidence))
            cli_answer = {"score": verdict["score"], "band": verdict["band"],
                          "signals": [s["id"] for s in verdict["signals"]],
                          "no_answer": bool(verdict.get("no_answer"))}
            if page_answer != cli_answer:
                disagreements.append("%s: page %s, command line %s"
                                     % (name, page_answer, cli_answer))
        self.assertEqual([], disagreements, "\n".join(disagreements))


if __name__ == "__main__":
    unittest.main()
