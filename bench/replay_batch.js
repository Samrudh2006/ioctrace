#!/usr/bin/env node
/* The hero claim, checked: a saved batch replays to the verdicts it stored.

   The page says "the verdict replays from the saved evidence". This takes a
   committed batch file - the same JSON the page downloads - recomputes every
   scored row with the same scorer, and fails when a score, a band or the ordered
   signal list differs from what the file says. No network, no clock: the scorer
   is a pure function of the evidence, which is what makes the sentence true.

       node bench/replay_batch.js cases/batch-example.json
*/
"use strict";
const fs = require("fs");
const path = require("path");
const score = require(path.join(__dirname, "..", "score.js"));

const file = process.argv[2] || path.join(__dirname, "..", "cases", "batch-example.json");
const payload = JSON.parse(fs.readFileSync(file, "utf8"));

if (payload.schema !== "ioctrace.batch/1") {
  console.error("not an IOCTRACE batch file: schema is " + payload.schema);
  process.exit(2);
}

let scored = 0;
let matched = 0;
const failures = [];
for (const row of payload.rows || []) {
  if (row.status !== "done" || !row.evidence) continue;
  scored++;
  const again = score.evaluate(row.evidence);
  const stored = row.verdict || {};
  const storedIds = (stored.signals || []).map((s) => s.id).join(",");
  const againIds = again.signals.map((s) => s.id).join(",");
  const same = stored.score === again.score && stored.band === again.band && storedIds === againIds;
  if (same) {
    matched++;
  } else {
    failures.push(row.indicator + ": stored " + stored.score + "/" + stored.band + " [" + storedIds +
      "], recomputed " + again.score + "/" + again.band + " [" + againIds + "]");
  }
}

if (!scored) {
  console.error("no scored rows in " + file + " to replay");
  process.exit(2);
}
for (const failure of failures) console.error("replay mismatch: " + failure);
console.log("batch replay: " + matched + " of " + scored + " scored rows in " + path.basename(file) +
  " recomputed to the identical score, band and signal list from the saved evidence");
process.exit(failures.length ? 1 : 0);
