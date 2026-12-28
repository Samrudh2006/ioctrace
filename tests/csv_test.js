/* The CSV export is a file an analyst opens in Excel, Sheets or LibreOffice, and an
   indicator list is exactly the text that arrives from somewhere else. A cell that
   begins with =, +, - or @ is a formula to a spreadsheet, so it is exported with a
   leading quote: the standard neutralisation. These cases fix the behaviour, the
   count that is reported beside it, and that nothing else about the value moves. */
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
function check(label, ok) {
  if (!ok) { console.error("FAIL " + label); failures++; }
}

const LEADING = ["=1+1", "+cmd|' /C calc'!A0", "-2+3", "@SUM(A1:A9)", "\tTAB", "\rCR"];

/* Every one of the five leading characters a spreadsheet treats as a formula. */
LEADING.forEach((value) => {
  const out = batch.neutralise(value);
  eq("neutralised starts with a quote: " + JSON.stringify(value), out[0], "'");
  eq("the value after the quote is byte-identical: " + JSON.stringify(value), out.slice(1), value);
});

/* A cell that is not a formula is untouched. */
eq("a plain indicator is untouched", batch.neutralise("plain.example"), "plain.example");
eq("an empty cell stays empty", batch.neutralise(null), "");

/* A quoted value that also holds a comma and a quote is still valid CSV. */
const tricky = batch.csvLines({ rows: [{ indicator: '=1+1,"x"', kind: "domain", status: "skipped",
  reason: "a reason with, a comma", line: 1 }] });
check("a neutralised cell with a comma and a quote is quoted and doubled",
  tricky.lines[1].startsWith('"\'=1+1,""x"""'));

/* A CSV is opened away from the page, so the row itself has to say whether the input
   was whole. A file cut at 20,000 lines, a file read only to its first 2 MB and a list
   with 12 indicators still unqueried used to export rows identical to a complete one. */
const wholeInput = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped",
  reason: "loopback", line: 1 }], stats: { lines: 3, lines_scanned: 3 } });
eq("a whole input says whole", wholeInput.lines[1].split(",")[11], "whole");
check("and the header names the column", wholeInput.lines[0].includes(",input,"));

const cutInput = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped",
  reason: "loopback", line: 1 }], stats: { lines: 25000, lines_scanned: 20000 }, capped: 12 });
check("a cut input names the lines it read",
  cutInput.lines[1].includes("cut-lines-20000-of-25000"));
check("and the indicators it never queried", cutInput.lines[1].includes("not-queried-12"));

const charCut = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped",
  reason: "loopback", line: 1 }], stats: { lines: 5, lines_scanned: 5, cut: { total_chars: 3000000, kept_chars: 2000000 } } });
check("a character cut names both sizes", charCut.lines[1].includes("cut-chars-2000000-of-3000000"));

/* How the bytes were read is part of whether the export is complete: a file decoded as
   UTF-16, or holding bytes that could not be decoded, produces ordinary-looking rows
   that are missing whatever sat inside them. */
const utf16 = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped",
  reason: "loopback", line: 1 }], stats: { lines: 2, lines_scanned: 2, encoding: { encoding: "utf-16le", replaced: 0, nuls: 0 } } });
check("a UTF-16 file says how it was read", utf16.lines[1].includes("read-as-utf-16le"));

const lossy = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped",
  reason: "loopback", line: 1 }], stats: { lines: 2, lines_scanned: 2, encoding: { encoding: "utf-8", replaced: 5000, nuls: 7 } } });
check("undecodable bytes are counted", lossy.lines[1].includes("undecodable-5000"));
check("and NULs are counted", lossy.lines[1].includes("nul-7"));
eq("a clean UTF-8 decode says nothing about encoding",
  batch.inputCompleteness({ stats: { encoding: { encoding: "utf-8", replaced: 0, nuls: 0 } } }), "whole");

/* The neutralised column stays last, because README says it is the last one. */
const order = batch.csvLines({ rows: [], stats: {} }).lines[0].split(",");
eq("neutralised is still the last column", order[order.length - 1], "neutralised");
eq("and input sits just before it", order[order.length - 2], "input");

/* The count is reported, and the row that carries a neutralised cell says so. */
const mixed = batch.csvLines({
  rows: LEADING.map((value, i) => ({ indicator: value, kind: "domain", status: "skipped", reason: "r", line: i + 1 }))
    .concat([{ indicator: "plain.example", kind: "domain", status: "skipped", reason: "r", line: 9 }])
});
eq("six rows were neutralised", mixed.neutralised, 6);
eq("the last column marks them", mixed.lines[1].split(",").pop(), "leading-quote");
eq("a plain row leaves the column empty", mixed.lines[mixed.lines.length - 1].split(",").pop(), "");

/* The batch object is not edited: the JSON download keeps the value as it was. */
const original = { rows: [{ indicator: "=1+1", kind: "domain", status: "skipped", reason: "r", line: 1 }] };
batch.csvLines(original);
eq("the row itself is untouched", original.rows[0].indicator, "=1+1");

/* The line above the table has to carry the skipped count: an input of seven private
   addresses read "0 queried so far, 0 suspicious or worse, 0 could not be queried" with
   seven skipped rows underneath it. */
const nothingQueried = batch.batchStatus({ queried: 0, flagged: 0, errors: 0, skipped: 7 }, 0);
eq("an all-skipped input names the skipped rows", nothingQueried,
  "done: 0 queried so far, 0 suspicious or worse, 0 could not be queried, 7 skipped before querying");
eq("a full press says what is left", batch.batchStatus({ queried: 10, flagged: 1, errors: 0, skipped: 2 }, 2),
  "done: 10 queried so far, 1 suspicious or worse, 0 could not be queried, 2 skipped before querying, 2 still to query");
eq("nothing skipped, nothing left", batch.batchStatus({ queried: 12, flagged: 0, errors: 0, skipped: 0 }, 0),
  "done: 12 queried so far, 0 suspicious or worse, 0 could not be queried");

if (failures) {
  console.error(failures + " csv check(s) failed");
  process.exit(1);
}
console.log("csv: all checks passed");
