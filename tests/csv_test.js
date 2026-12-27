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

if (failures) {
  console.error(failures + " csv check(s) failed");
  process.exit(1);
}
console.log("csv: all checks passed");
