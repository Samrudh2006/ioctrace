#!/usr/bin/env node
/* Parity check: give the JavaScript scorer and the Python scorer the same saved
   evidence bundles and require the same score, band and ordered signal list.
   Usage: node bench/parity.js [cases-dir] */
"use strict";
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const casesDir = process.argv[2] || path.join(ROOT, "bench", "results", "cases");
const score = require(path.join(ROOT, "score.js"));

if (!fs.existsSync(casesDir)) {
  console.error("no cases directory at " + casesDir + " - run bench/measure.py first");
  process.exit(2);
}

const files = fs.readdirSync(casesDir).filter((name) => name.endsWith(".json")).sort();
if (!files.length) {
  console.error("no case files in " + casesDir);
  process.exit(2);
}

function pythonVerdict(casePath) {
  const out = execFileSync("python3", ["-c", `
import json, sys
sys.path.insert(0, ${JSON.stringify(ROOT)})
from ioctrace.evidence import Evidence
from ioctrace.score import evaluate
payload = json.load(open(sys.argv[1], encoding="utf-8"))
verdict = evaluate(Evidence.from_dict(payload["evidence"]))
print(json.dumps({"score": verdict["score"], "band": verdict["band"],
                  "signals": [s["id"] for s in verdict["signals"]]}))
`, casePath], { encoding: "utf8" });
  return JSON.parse(out);
}

let matched = 0;
const mismatches = [];
for (const name of files) {
  const casePath = path.join(casesDir, name);
  const payload = JSON.parse(fs.readFileSync(casePath, "utf8"));
  const js = score.evaluate(payload.evidence);
  const py = pythonVerdict(casePath);
  const same = js.score === py.score && js.band === py.band &&
    js.signals.map((s) => s.id).join(",") === py.signals.join(",");
  if (same) matched++;
  else mismatches.push({ name, js: { score: js.score, band: js.band }, py });
}

console.log(`parity: ${matched}/${files.length} bundles scored identically by the JavaScript and Python scorers`);
if (mismatches.length) {
  console.log(JSON.stringify(mismatches.slice(0, 10), null, 2));
  process.exit(3);
}
