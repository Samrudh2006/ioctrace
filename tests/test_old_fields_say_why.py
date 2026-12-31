"""A field fetched before its case was collected says why, or it is a record with no date.

What it would catch that nothing else does: a saved case may hold a field whose fetch time is older
than the case itself, and nothing checked that the bundle says so. The Cert Spotter collector caches
its answer when the free API refuses with HTTP 429 and re-emits the cached fields with the time they
were really fetched - honest, and marked, by a `ct.from_cache` field carrying `cached_at`. Measured
across the 342 committed case files: 8 such fields, all marked, and 682 blocklist fields that are
older because the two public lists are downloaded once per pass.

Read the other way round, an unmarked old field is a record whose time predates the thing it
describes, which is how a 70-minute-old CT answer inside a fresh case read as a 4245-second "span"
when a measurement read the case naively. Nothing was wrong with the data; what was missing was a
check that the reason is stated. A collector that starts stamping a field with an old time and no
marker now fails here rather than in someone's arithmetic.

Blocklists are exempt by name, with the reason: they are downloaded once per pass, so every case in
that pass carries the download's time.
"""

import glob
import json
import os
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = os.path.join(ROOT, "bench", "results", "cases")

# Downloaded once per pass; the field carries the download's time, which is older than the case.
PASS_LEVEL = ("OpenPhish community feed (public download)", "Phishing Army blocklist (public download)")
MARKER = "ct.from_cache"
TOLERANCE = timedelta(seconds=5)


def stamp(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def unmarked(case):
    """Every field in `case` fetched before the case was collected and not explained."""
    evidence = case.get("evidence") or {}
    if not evidence.get("collected_at"):
        return []
    started = stamp(evidence["collected_at"])
    fields = evidence.get("fields") or []
    marked = {f.get("value", {}).get("cached_at") for f in fields
              if f.get("key") == MARKER and isinstance(f.get("value"), dict)}
    out = []
    for field in fields:
        if field.get("source") in PASS_LEVEL:
            continue
        fetched = stamp(field["fetched_at"])
        if fetched < started - TOLERANCE and field["fetched_at"] not in marked:
            out.append((field.get("key"), field.get("source"), field["fetched_at"], evidence["collected_at"]))
    return out


class OldFieldsSayWhyTests(unittest.TestCase):
    def test_every_field_older_than_its_case_is_marked_or_a_pass_level_list(self):
        paths = sorted(glob.glob(os.path.join(CASES, "*.json")))
        self.assertTrue(paths, "no case files to examine")
        examined = 0
        offenders = []
        for path in paths:
            with open(path) as fh:
                case = json.load(fh)
            examined += len((case.get("evidence") or {}).get("fields") or [])
            for item in unmarked(case):
                offenders.append((os.path.basename(path),) + item)
        self.assertEqual(offenders, [], "%d of %d fields across %d case files are older than their "
                                        "case and do not say why" % (len(offenders), examined, len(paths)))

    def test_the_check_sees_a_case_whose_marker_was_removed(self):
        # The fault this guards, planted: the same case with its cache marker dropped. The check has
        # to name the fields, not pass because the data looked fine.
        paths = sorted(glob.glob(os.path.join(CASES, "*.json")))
        planted = None
        for path in paths:
            with open(path) as fh:
                case = json.load(fh)
            if any(f.get("key") == MARKER for f in (case.get("evidence") or {}).get("fields") or []):
                planted = case
                break
        self.assertIsNotNone(planted, "no committed case carries a cache marker, so this test cannot "
                                      "plant the fault it describes")
        evidence = planted["evidence"]
        evidence["fields"] = [f for f in evidence["fields"] if f.get("key") != MARKER]
        self.assertNotEqual(unmarked(planted), [], "dropping the marker did not make the check notice")


if __name__ == "__main__":
    unittest.main()
