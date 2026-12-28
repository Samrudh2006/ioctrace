/* Replay compares what the file stored with what its own evidence recomputes. The
   case that matters most is the one that cannot be recomputed at all: a row that
   says it was scored but carries no evidence. It must be named, not silently left
   out of both counts, or the page reads "1 of 2 scored rows recomputed" and gives
   the reader no way to find the other one. */
const batch = require("../batch.js");

let failures = 0;
function eq(label, got, want) {
  const a = JSON.stringify(got);
  const b = JSON.stringify(want);
  if (a !== b) {
    console.error("FAIL " + label + " - expected " + b + ", got " + a);
    failures++;
  }
}

// models SCORE.evaluate: a full verdict, with the basis the totals pass reads
const evaluate = (evidence) => ({ score: evidence.score, band: evidence.band,
  signals: evidence.signals || [], basis: { fields: 2, fields_with_provenance: 2,
  sources_answered: 1, sources_failed: 0, signals_fired: 1 } });
const BASIS = { fields: 2, fields_with_provenance: 2, sources_answered: 1, sources_failed: 0, signals_fired: 1 };
const verdict = (score, band) => ({ score, band, signals: [{ id: "dns.nxdomain" }], basis: BASIS });
const evidence = (score, band) => ({ score, band, signals: [{ id: "dns.nxdomain" }] });

const rows = [
  // recomputes identically
  { indicator: "same.example", kind: "domain", status: "done", line: 1,
    evidence: evidence(10, "low"), verdict: verdict(10, "low") },
  // the file stored a different answer from the one its evidence gives
  { indicator: "tampered.example", kind: "domain", status: "done", line: 2,
    evidence: evidence(10, "low"), verdict: verdict(99, "critical") },
  // says it was scored, carries no evidence at all
  { indicator: "empty.example", kind: "domain", status: "done", line: 3,
    verdict: verdict(40, "suspicious") },
  // has evidence but a stored verdict with no basis: nothing to compare against
  { indicator: "no-basis.example", kind: "domain", status: "done", line: 4,
    evidence: evidence(10, "low"), verdict: { score: 10, band: "low", signals: [{ id: "dns.nxdomain" }] } },
  // says it was scored, carries neither evidence nor a basis: the thinnest row a
  // hand-edited file can hold, and the one that used to throw on render
  { indicator: "bare.example", kind: "domain", status: "done", line: 5,
    verdict: { score: 30, band: "suspicious" } },
  // never queried, so there is nothing to replay
  { indicator: "10.0.0.1", kind: "ipv4", status: "skipped", reason: "private", line: 6 }
];

const out = batch.replayRows(rows, evaluate);

eq("six rows in, six rows out", out.rows.length, 6);
eq("five rows were scored", out.scored, 5);
eq("one replayed identically", out.same, 1);
eq("one recomputed to a different answer", out.differing.map((r) => r.indicator), ["tampered.example"]);
eq("three could not be compared, and all are named",
  out.missing.map((r) => r.indicator), ["empty.example", "no-basis.example", "bare.example"]);
eq("every scored row is accounted for", out.same + out.differing.length + out.missing.length, out.scored);

/* A verdict with no basis cannot be compared, and used to throw inside the totals
   pass and take the whole replay down. It is named with its own reason instead. */
const noBasis = out.rows.find((r) => r.indicator === "no-basis.example");
eq("the incomplete verdict is marked missing", noBasis.replay.missing, true);
eq("with the reason it is missing", /incomplete/.test(noBasis.replay.reason), true);
// the evidence is there, so the row is still recomputed and shown, just not compared
eq("and it is recomputed from its own evidence", noBasis.verdict.score, 10);
eq("so the reader sees an answer, not a blank", noBasis.verdict.basis.fields, 2);

// a row with no evidence keeps the stored verdict and fills the gaps with zero,
// so the table and the ticket line render instead of throwing
const bare = out.rows.find((r) => r.indicator === "bare.example");
eq("a row with neither evidence nor a basis fills the gap with zero", bare.verdict.basis.fields, 0);
eq("and keeps the score the file stored", bare.verdict.score, 30);

/* The totals pass survives both kinds of incomplete row. */
const totals = batch.total(out.rows);
eq("totals count the five scored rows", totals.queried, 5);
// every row that can show a verdict contributes: the identical row, the tampered
// row, the no-basis row (recomputed) and the evidence-less row (stored verdict)
eq("and add up the fields the table shows", totals.fields, 8);

const empty = out.rows.find((r) => r.indicator === "empty.example");
eq("the missing row is marked, not dropped", empty.replay.missing, true);
eq("and it is not counted as identical", empty.replay.same, false);
eq("it keeps the verdict the file stored", [empty.replay.stored.score, empty.replay.stored.band], [40, "suspicious"]);
eq("with nothing recomputed", empty.replay.again, null);

const tampered = out.rows.find((r) => r.indicator === "tampered.example");
eq("a tampered row names both answers",
  [tampered.replay.stored.score, tampered.replay.again.score], [99, 10]);

const skipped = out.rows.find((r) => r.indicator === "10.0.0.1");
eq("a skipped row has no replay", skipped.replay, undefined);

/* The file's rows are copied, not edited: a replay must not change what it read. */
eq("the input rows are untouched", rows[1].verdict.score, 99);
eq("and the replayed row is a copy", out.rows[1] !== rows[1], true);

/* An empty or absent row list is not an error. */
eq("no rows", batch.replayRows([], evaluate).scored, 0);
eq("no payload rows", batch.replayRows(undefined, evaluate).rows.length, 0);

/* A file whose rows are not a list is refused with a sentence, not with a type error. */
let refused = "";
try { batch.replayRows("not-a-list", evaluate); } catch (err) { refused = err.message; }
eq("rows that are not a list are refused by name", /rows are not a list/.test(refused), true);

/* One junk entry does not take the file with it: it is listed as an error row. */
const junk = batch.replayRows([null, 5, { indicator: "fine-zz9q.example", kind: "domain", status: "skipped", reason: "private", line: 9 }], evaluate);
eq("every entry is still listed", junk.rows.length, 3);
eq("the junk entries are error rows", junk.rows.slice(0, 2).map((r) => r.status), ["error", "error"]);
eq("and each says why", /not a row/.test(junk.rows[0].reason), true);
eq("the good row is untouched", junk.rows[2].indicator, "fine-zz9q.example");

/* Order is part of the verdict, so a reordering is named - and it is named as a
   reordering, not as a mismatch. A future scorer that lists its signals differently
   should produce a legible note on every historical file rather than a wall of
   mismatches that teaches a reader to ignore the check. */
const twoSignals = (order) => ({ score: 21, band: "low", basis: BASIS,
  signals: order.map((id) => ({ id })) });
const reorderRow = { indicator: "reordered.example", kind: "domain", status: "done", line: 1,
  evidence: twoSignals(["domain_age_90d", "ct_burst"]),
  verdict: twoSignals(["ct_burst", "domain_age_90d"]) };
const reorderOut = batch.replayRows([reorderRow], evaluate);
eq("a reordering is not counted as identical", reorderOut.same, 0);
eq("it is counted as reordered", reorderOut.reordered.map((r) => r.indicator), ["reordered.example"]);
eq("and not as a mismatch", reorderOut.differing.length, 0);
eq("both orders are kept for the reader",
  [reorderOut.rows[0].replay.stored.order, reorderOut.rows[0].replay.again.order],
  [["ct_burst", "domain_age_90d"], ["domain_age_90d", "ct_burst"]]);
eq("a different signal with the same score is still a mismatch",
  batch.replayRows([{ indicator: "wrong.example", kind: "domain", status: "done", line: 1,
    evidence: twoSignals(["domain_age_90d", "ct_burst"]),
    verdict: twoSignals(["domain_age_90d", "not_a_real_signal"]) }], evaluate).differing.length, 1);

/* One comparison for both of the page's replay paths. The single-indicator replay used
   to do its own two-outcome comparison, so it called a reordering a mismatch while the
   batch replay called it a reordering and the command line gave it its own exit code. */
eq("an identical verdict compares equal",
  batch.compareVerdict({ score: 21, band: "low", signals: [{ id: "a" }, { id: "b" }] },
    { score: 21, band: "low", signals: [{ id: "a" }, { id: "b" }] }).same, true);
const orderOnly = batch.compareVerdict(
  { score: 21, band: "low", signals: [{ id: "a" }, { id: "b" }] },
  { score: 21, band: "low", signals: [{ id: "b" }, { id: "a" }] });
eq("a reordering is not a match", orderOnly.same, false);
eq("it is a reordering", orderOnly.reordered, true);
eq("and both orders are kept", [orderOnly.storedOrder, orderOnly.againOrder], [["a", "b"], ["b", "a"]]);
const differentSignal = batch.compareVerdict(
  { score: 21, band: "low", signals: [{ id: "a" }, { id: "b" }] },
  { score: 21, band: "low", signals: [{ id: "a" }, { id: "c" }] });
eq("a different signal is not a reordering", differentSignal.reordered, false);
eq("and is not a match", differentSignal.same, false);
const wrongScore = batch.compareVerdict(
  { score: 99, band: "critical", signals: [{ id: "a" }] },
  { score: 21, band: "low", signals: [{ id: "a" }] });
eq("a wrong score is neither", [wrongScore.same, wrongScore.reordered], [false, false]);

if (failures) {
  console.error(failures + " replay check(s) failed");
  process.exit(1);
}
console.log("replay: all checks passed");
