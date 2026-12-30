/* The ticket line is what a reader pastes into a chat or a ticket, and it is built beside the CSV now
   so a test can reach it. The page's card prints "no answer" for a verdict of no result - a hash, where
   no keyless source is asked - and this line printed "0/100 NO SIGNAL", the same false-clean label the
   CSV carried until 1.1.242. */
const batch = require("../batch.js");

let failures = 0;
function eq(label, got, want) {
  if (JSON.stringify(got) !== JSON.stringify(want)) {
    console.error("FAIL " + label + " - expected " + JSON.stringify(want) + ", got " + JSON.stringify(got));
    failures++;
  }
}
function has(label, text, needle) {
  if (text.indexOf(needle) === -1) {
    console.error("FAIL " + label + " - expected to find " + JSON.stringify(needle) + " in " + JSON.stringify(text));
    failures++;
  }
}

const evidence = { collected_at: "2026-12-30T00:00:00Z" };

eq("a no-answer row says nothing was asked",
  batch.ticketLine({ indicator: "44d88612fea8a8f36de82e1278abb02f", kind: "md5", status: "done",
    evidence: evidence,
    verdict: { score: 0, band: "no_signal", no_answer: true, signals: [], basis: { fields: 0, sources_failed: 0 } } }),
  "44d88612fea8a8f36de82e1278abb02f (md5) - no answer - nothing was asked, so there is no score - "
  + "0 signals: no signal in the sources that answered - 0 of 0 fields with provenance, 0 source requests "
  + "failed - collected 2026-12-30T00:00:00Z");

const scored = batch.ticketLine({ indicator: "8.8.8.8", kind: "ipv4", status: "done", evidence: evidence,
  verdict: { score: 82, band: "critical", no_answer: false,
    signals: [{ label: "listed on Spamhaus DROP" }], basis: { fields: 9, fields_with_provenance: 9, sources_failed: 1 } } });
has("a scored row still states its score", scored, "82/100 CRITICAL");
has("a scored row names its top signal", scored, "1 signal: listed on Spamhaus DROP");
has("a scored row counts the failed requests", scored, "1 source request failed");

eq("a skipped row says why it was not queried",
  batch.ticketLine({ indicator: "10.0.0.1", kind: "ipv4", status: "skipped", reason: "private address" }),
  "10.0.0.1 (ipv4) - not queried: private address");

if (failures) {
  console.error(failures + " ticket check(s) failed");
  process.exit(1);
}
console.log("ticket: all checks passed");
