"""Collectors that run together still write the evidence in one fixed order.

The collectors used to run one after another, so a run cost the sum of their times: measured on 2027-01-02,
the sum of the per-collector medians was 2.16 s against a median wall time of 2.11 s. They now start in two
groups - the ones that need nothing first, then the ones that need the dns answer - and each group's buffers
merge in the order the evidence has always had, so a case file looks the same as before.

What this cannot decide: whether the network answers in the same order. It fixes the merge order and the
overlap, not a source's latency.
"""

import os
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace import breaker  # noqa: E402
from ioctrace.cli import _finish_collector, _start_collector  # noqa: E402
from ioctrace.evidence import Evidence  # noqa: E402


def collector(tag, delay=0.0, fields=1):
    """A collector that writes `fields` fields tagged with its name after `delay` seconds."""
    def run(buffer, ind, timeout, **kwargs):
        time.sleep(delay)
        for i in range(fields):
            buffer.add("%s.%d" % (tag, i), i, "test source %s" % tag, "https://example.invalid/%s" % tag)
    return run


class TheMergeOrderIsFixedTests(unittest.TestCase):
    def setUp(self):
        self.ev = Evidence(indicator="example.com", kind="domain", host="example.com")
        self.state = {"sources": {}}
        self._enabled = breaker.enabled
        breaker.enabled = lambda: False  # the skip is off by default; recording still happens
        self.addCleanup(setattr, breaker, "enabled", self._enabled)

    def test_buffers_merge_in_the_order_they_are_finished_not_the_order_they_finish(self):
        # Started slowest-first so that completion order is the reverse of the merge order.
        jobs = [
            _start_collector(self.ev, "slow", collector("slow", 0.15), None, 5, 2.0,
                             "https://example.invalid/slow", self.state),
            _start_collector(self.ev, "fast", collector("fast", 0.0), None, 5, 2.0,
                             "https://example.invalid/fast", self.state),
        ]
        for job in jobs:  # merge order: slow, then fast - whatever order they finished in
            _finish_collector(self.ev, job, self.state)
        self.assertEqual([f.key for f in self.ev.fields], ["slow.0", "fast.0"],
                         "the evidence order followed completion order, so a case file would move")

    def test_collectors_started_together_overlap(self):
        start = time.time()
        jobs = [_start_collector(self.ev, tag, collector(tag, 0.3), None, 5, 2.0,
                                 "https://example.invalid/%s" % tag, self.state)
                for tag in ("a", "b", "c")]
        for job in jobs:
            _finish_collector(self.ev, job, self.state)
        elapsed = time.time() - start
        self.assertLess(elapsed, 0.75,
                        "three 0.3 s collectors took %.2f s, so they did not overlap" % elapsed)

    def test_a_collector_that_overruns_is_recorded_and_its_late_writes_discarded(self):
        job = _start_collector(self.ev, "late", collector("late", 0.5), None, 5, 0.1,
                               "https://example.invalid/late", self.state)
        _finish_collector(self.ev, job, self.state)
        self.assertTrue(any(f.key == "collector.late.timed_out" for f in self.ev.fields))
        self.assertEqual([f.key for f in self.ev.fields if f.key.startswith("late.")], [],
                         "a partial result was merged after the deadline")
