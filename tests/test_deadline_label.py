"""A collector that ioctrace abandoned says so, and says it is ioctrace.

Found by the per-source table: the evidence named "tls_http collector (ioctrace)" as
the source of a field, in five cases, beside eleven named third-party sources. A
reader cannot resolve a twelfth source that is the tool itself and will assume the
data is wrong. The field is real - it records that the collector was abandoned at its
deadline, which is why the tls and http fields are missing - so it keeps its place
and states what it is.
"""

import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench"))

import derive  # noqa: E402
from ioctrace.cli import _run_collector  # noqa: E402
from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.indicator import classify  # noqa: E402


class DeadlineLabelTests(unittest.TestCase):
    def test_an_abandoned_collector_names_ioctrace_not_a_source(self):
        ev = Evidence(indicator="example.com", kind="domain", host="example.com")

        def slow(buffer, ind, timeout, **_kwargs):
            time.sleep(2.0)

        _run_collector(ev, "tls_http", slow, classify("example.com"), 1, 0.05,
                       "https://example.com/")
        field = [f for f in ev.fields if f.key == "collector.tls_http.timed_out"]
        self.assertTrue(field, "the abandoned collector recorded nothing")
        self.assertEqual(field[0].source, "ioctrace itself (collector deadline)")
        # and the reason it was abandoned is written where a reader looks for reasons
        self.assertTrue(any("abandoned after" in note for note in ev.not_checked))

    def test_the_old_label_is_gone_from_the_code(self):
        with open(os.path.join(ROOT, "ioctrace", "cli.py"), encoding="utf-8") as fh:
            # the exact old expression, not the words: the comment above the fix quotes them
            self.assertNotIn('f"{name} collector (ioctrace)"', fh.read())


class OwnFieldsAreNotASourceTests(unittest.TestCase):
    def test_a_collector_deadline_field_is_not_counted_as_a_source_answering(self):
        case = {"evidence": {"fields": [
            {"key": "dns.a", "source": "Google Public DNS (DoH)"},
            {"key": "collector.tls_http.timed_out", "source": "ioctrace itself (collector deadline)"},
        ], "errors": []}}
        block = derive.source_reliability([case])
        self.assertEqual([item["source"] for item in block["sources"]], ["Google Public DNS (DoH)"])
        self.assertEqual(block["own_fields"], 1)


if __name__ == "__main__":
    unittest.main()
