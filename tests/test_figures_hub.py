"""The hub's labels for our figures, kept honest.

The hub reads `results/figures.json` and matches on its own labels. A mapping that
drifts - a figure renamed here, a hub label pointed at the wrong entry - publishes one
number under another number's name, which is worse than a missing figure because it
looks answered. These checks hold the four mappings we have agreed, and refuse a
mapping that cannot be resolved from the file it names.
"""

import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGURES = os.path.join(ROOT, "results", "figures.json")

AGREED = {
    "Malicious flagged": ("Listed malicious indicators flagged", "bench/results/summary.json",
                          "detection.malicious_flagged"),
    "Benign flagged": ("Popular domains flagged", "bench/results/summary.json",
                       "detection.benign_flagged"),
    "Saved cases re-scored identically": ("Saved cases replaying to the identical verdict",
                                          "bench/results/summary.json", "replay.matched"),
    "Collector errors in the run": ("Source errors in the capture", "bench/results/summary.json",
                                    "source_availability.source_errors"),
}


def figures():
    with open(FIGURES, encoding="utf-8") as fh:
        return json.load(fh)["figures"]


class HubMappingTests(unittest.TestCase):
    def test_every_agreed_label_points_at_the_entry_it_was_agreed_for(self):
        by_hub = {entry["hub_name"]: entry for entry in figures() if "hub_name" in entry}
        for hub, (name, file, key) in AGREED.items():
            self.assertIn(hub, by_hub, "the hub label %r has no entry" % hub)
            entry = by_hub[hub]
            self.assertEqual(entry["name"], name, "%r points at the wrong figure" % hub)
            self.assertEqual(entry["file"], file)
            self.assertEqual(entry["keys"], [key], "%r reads the wrong key" % hub)

    def test_a_label_is_never_used_twice(self):
        labels = [entry["hub_name"] for entry in figures() if "hub_name" in entry]
        self.assertEqual(len(labels), len(set(labels)), "two figures claim the same hub label")

    def test_a_mapped_figure_can_be_resolved_by_the_hub(self):
        for entry in figures():
            if "hub_name" not in entry:
                continue
            self.assertTrue(entry["derivable"],
                            "%r is mapped to the hub but has no key to read" % entry["hub_name"])
            self.assertEqual(entry["value"], str(entry["computed"]),
                             "%r publishes a value its own key does not produce" % entry["hub_name"])


if __name__ == "__main__":
    unittest.main()
