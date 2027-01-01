"""A file of indicators, one row at a time, each row its own case.

A SOC analyst does not triage one indicator at a time, so a tool that only takes one is a demo of a tool.
The three guarantees that make this a feature rather than a liability, and what each test holds:

  * per-row provenance is the single case's - a decided row is written as a CASE file, so `--replay` on that
    one file recomputes it alone (test_a_decided_row_replays_on_its_own);
  * a partial batch is honest - a row that could not be decided is written too, with its reason, rather than
    dropped (test_a_refused_row_is_still_written);
  * the cap refuses before the first network call, because a run that enriches 499 rows and then refuses the
    500th has already made 499 rows of requests against free sources
    (test_a_file_over_the_cap_is_refused_before_any_request).

The tests run the real command line with --no-lists, so nothing here touches the blocklists; the rows still
make their own keyless requests, which is why the sample is three indicators rather than a hundred.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import ioctrace.cli as cli  # noqa: E402


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write_list(self, name, lines):
        path = os.path.join(self.folder.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return path

    def run_batch(self, path, *extra):
        return subprocess.run([sys.executable, "-m", "ioctrace", "--file", path, "--no-lists", *extra],
                              cwd=ROOT, capture_output=True, text=True, timeout=180)

    def test_a_decided_row_replays_on_its_own(self):
        listing = self.write_list("two.txt", ["1.1.1.1", "# a comment", "not an indicator at all"])
        saved = os.path.join(self.folder.name, "rows")
        done = self.run_batch(listing, "--save-dir", saved)
        self.assertEqual(done.returncode, 1,
                         "one row was refused, so the batch should report 1: %s%s"
                         % (done.stdout, done.stderr))
        names = sorted(os.listdir(saved))
        self.assertEqual(len(names), 2, "the comment line was counted as a row: %s" % names)
        decided = [n for n in names if n.startswith("row-001")][0]
        row = os.path.join(saved, decided)
        with open(row, encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["schema"], cli.CASE_SCHEMA,
                         "a decided row was not written as a case file, so it cannot replay alone")
        replay = subprocess.run([sys.executable, "-m", "ioctrace", "--replay", row], cwd=ROOT,
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(replay.returncode, 0, replay.stdout + replay.stderr)
        self.assertIn("MATCH", replay.stdout)

    def test_a_refused_row_is_still_written(self):
        listing = self.write_list("bad.txt", ["not an indicator at all"])
        saved = os.path.join(self.folder.name, "rows")
        done = self.run_batch(listing, "--save-dir", saved)
        self.assertEqual(done.returncode, 3,
                         "a batch where no row could be decided is cannot-decide, not a pass: %s%s"
                         % (done.stdout, done.stderr))
        names = os.listdir(saved)
        self.assertEqual(len(names), 1, "the refused row was dropped instead of written: %s" % names)
        with open(os.path.join(saved, names[0]), encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["schema"], cli.ROW_SCHEMA)
        self.assertEqual(payload["status"], "skipped")
        self.assertTrue(payload["reason"].strip(), "the refusal carries no reason")

    def test_a_file_over_the_cap_is_refused_before_any_request(self):
        # The indicator is deliberately one that would answer quickly; the point is that nothing is asked.
        listing = self.write_list("many.txt", ["1.1.1.%d" % (i + 1) for i in range(cli.BATCH_LIMIT + 1)])
        done = self.run_batch(listing, "--limit", str(cli.BATCH_LIMIT))
        self.assertEqual(done.returncode, 1)
        self.assertIn("refused before the first network call", done.stderr)
        self.assertIn(str(cli.BATCH_LIMIT), done.stderr)
        self.assertEqual(done.stdout.strip(), "", "a refused file still printed rows: %r" % done.stdout)

    def test_an_empty_file_is_refused_rather_than_passing_on_nothing(self):
        listing = self.write_list("empty.txt", ["# only a comment", ""])
        done = self.run_batch(listing)
        self.assertEqual(done.returncode, 1)
        self.assertIn("holds no indicator", done.stderr)

    def test_a_batch_replays_row_by_row(self):
        listing = self.write_list("replay.txt", ["1.1.1.1", "not an indicator at all"])
        saved = os.path.join(self.folder.name, "replay.json")
        self.assertEqual(self.run_batch(listing, "--json").returncode, 1)
        # Write the batch object to a file, then replay it: every decided row is recomputed from its own
        # evidence, and the refused row is counted apart rather than folded into the total.
        with open(saved, "w", encoding="utf-8") as fh:
            fh.write(self.run_batch(listing, "--json").stdout)
        done = subprocess.run([sys.executable, "-m", "ioctrace", "--replay", saved], cwd=ROOT,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("1 of 1 row(s) replayed to the identical verdict", done.stdout)
        self.assertIn("1 row(s) were never decided", done.stdout)

    def test_a_tampered_row_is_a_mismatch_not_a_pass(self):
        listing = self.write_list("tamper.txt", ["1.1.1.1"])
        payload = json.loads(self.run_batch(listing, "--json").stdout)
        payload["rows"][0]["verdict"]["score"] = 99
        saved = os.path.join(self.folder.name, "tampered.json")
        with open(saved, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        done = subprocess.run([sys.executable, "-m", "ioctrace", "--replay", saved], cwd=ROOT,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("MISMATCH", done.stdout)

    def test_the_batch_object_is_the_schema_the_console_writes(self):
        listing = self.write_list("one.txt", ["1.1.1.1"])
        done = self.run_batch(listing, "--json")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        payload = json.loads(done.stdout)
        self.assertEqual(payload["schema"], cli.BATCH_SCHEMA)
        self.assertEqual(payload["tool"]["surface"], "cli")
        self.assertEqual(payload["totals"]["indicators"], 1)
        self.assertEqual(payload["totals"]["queried"], 1)
        row = payload["rows"][0]
        self.assertEqual(row["status"], "done")
        self.assertIn("evidence", row, "a done row carries no evidence object of its own")
        self.assertIn("verdict", row)


class CommittedBatchSampleTests(unittest.TestCase):
    """The page's batch number is the committed sample replayed, not a figure somebody typed.

    The page says "3 of 3 rows replay to the identical verdict". That sentence is only worth reading if a
    machine can disagree with it: this replays bench/batches/2027-01-01/batch.json with the same function the
    CLI prints its replay line from, and requires the published figures to be that replay. A row that stopped
    reproducing would fail here before it could sit on the page looking true.
    """

    def test_the_published_batch_figure_is_the_committed_sample_replayed(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "bench", "batches", "2027-01-01", "batch.json"), encoding="utf-8") as fh:
            payload = json.load(fh)
        counts = cli.replay_counts(payload)
        with open(os.path.join(root, "results", "figures.json"), encoding="utf-8") as fh:
            published = {f["name"]: f["value"] for f in json.load(fh)["figures"]}
        self.assertEqual(counts["mismatched"], 0, "a row of the committed sample no longer reproduces")
        self.assertEqual(counts["decided"], int(published["Batch rows in the sample"]))
        self.assertEqual(counts["matched"], int(published["Batch rows replayed to the identical verdict"]))
        asked = {int((row["verdict"].get("basis") or {})["sources_asked"]) for row in payload["rows"]
                 if "sources_asked" in (row["verdict"].get("basis") or {})}
        self.assertEqual(len(asked), 1, "the sample's rows were asked different numbers of sources")
        self.assertEqual(asked.pop(), int(published["Sources asked for one indicator in the batch sample"]))
        for row in payload["rows"]:
            sources = {f["source"] for f in row["evidence"]["fields"] if f.get("source")}
            lookups = [x for x in sources if not str(x).endswith("(public download)")]
            self.assertEqual(len(lookups), int(published["Lookups one address costs"]),
                             "a row's request cost is its sources minus the blocklists")


class RefusalSampleTests(unittest.TestCase):
    """The page's refusal sentence is the committed sample's own rows, not a number somebody typed.

    The claim is the one that matters most for a batch - a row that could not be decided is kept, not dropped -
    and it is the easiest to state loosely. This reads the committed refusal sample, counts what its rows say,
    and requires the published figures to be that count.
    """

    def test_the_published_refusal_figures_are_the_samples_own_rows(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "bench", "batches", "2027-01-01-refusal", "batch.json"),
                  encoding="utf-8") as fh:
            payload = json.load(fh)
        rows = payload["rows"]
        decided = [r for r in rows if r.get("status") == "done"]
        refused = [r for r in rows if r.get("status") not in ("done", None)]
        with open(os.path.join(root, "results", "figures.json"), encoding="utf-8") as fh:
            published = {f["name"]: f["value"] for f in json.load(fh)["figures"]}
        self.assertEqual(len(decided), int(published["Rows decided in the refusal sample"]))
        self.assertEqual(len(rows), int(published["Rows in the refusal sample"]))
        self.assertEqual(len(refused), int(published["Rows refused in the refusal sample"]))
        self.assertTrue(refused, "the refusal sample holds no refused row, so it proves nothing")
        self.assertTrue(all(r.get("reason") for r in refused), "a refused row kept no reason")


class CapSampleTests(unittest.TestCase):
    """The page's row cap is the constant that enforces it, and the refused file is one row over.

    A stated bound is only worth reading if the number on the page is the number in the code and the file beside
    it shows the boundary being hit. This reads both: the constant, the committed 51-row file, and the figures.
    """

    def test_the_cap_figure_is_the_constant_and_the_file_is_one_row_over(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        source = open(os.path.join(root, "ioctrace", "cli.py"), encoding="utf-8").read()
        cap = int(re.search(r"^BATCH_LIMIT = (\d+)$", source, re.M).group(1))
        with open(os.path.join(root, "bench", "batches", "2027-01-01-cap", "big.txt"), encoding="utf-8") as fh:
            rows = len([line for line in fh if line.strip()])
        self.assertEqual(rows, cap + 1, "the committed file is not one row over the cap, so it shows no boundary")
        with open(os.path.join(root, "results", "figures.json"), encoding="utf-8") as fh:
            published = {f["name"]: f["value"] for f in json.load(fh)["figures"]}
        self.assertEqual(cap, int(published["Rows a batch file may hold"]))
        self.assertEqual(rows, int(published["Rows in the file the cap refused"]))


class ThePagePrintsACommandThatWorksTests(unittest.TestCase):
    """The command the page prints for replaying one row is run here, against the committed row file.

    A page that prints a command is making a promise about a string a reader will paste. This takes the command
    out of index.html, finds the row file it names among the committed samples, runs it, and requires the verdict
    the page promises: a row replays on its own and says whether it still scores the same.
    """

    def test_the_replay_command_on_the_page_replays_a_committed_row(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        found = re.search(r"ioctrace --replay ([\w.\-]+\.json)", page)
        self.assertIsNotNone(found, "the page no longer prints a replay command for a single row")
        name = found.group(1)
        rows = []
        for base, _, files in os.walk(os.path.join(root, "bench", "batches")):
            if name in files:
                rows.append(os.path.join(base, name))
        self.assertTrue(rows, "the row file the page names (%s) is not in the committed samples" % name)
        done = subprocess.run([sys.executable, "-m", "ioctrace", "--replay", rows[0]],
                              cwd=root, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("MATCH", done.stdout)


if __name__ == "__main__":
    unittest.main()
