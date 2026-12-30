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

const LEADING = ["=1+1", "+cmd|' /C calc'!A0", "-2+3", "@SUM(A1:A9)", "\tTAB", "\rCR",
  /* A spreadsheet trims leading spaces before deciding whether a cell is a formula, so a value
     that hides its formula character behind one is the same hazard. */
  " =1+1", "  +cmd|' /C calc'!A0", " \t=SUM(A1:A9)"];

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
/* By name, not by position: a column added to the left of this one used to fail this check
   for the wrong reason, and a check that breaks when the header grows teaches people to
   renumber it rather than read it. */
const wholeCells = wholeInput.lines[1].split(",");
eq("a whole input says whole", wholeCells[wholeInput.lines[0].split(",").indexOf("input")], "whole");
check("and the header names the column", wholeInput.lines[0].includes(",input,"));

/* A row from a page run says how much of the tool ran, because seven of the twelve
   sources are never queried from a browser and the note under the table does not travel. */
const coverageHeader = wholeInput.lines[0].split(",");
eq("the coverage column is there", coverageHeader.indexOf("coverage") > -1, true);
eq("an unrecorded coverage says so rather than showing nothing",
  wholeInput.lines[1].split(",")[coverageHeader.indexOf("coverage")], "unrecorded");
const withCoverage = batch.csvLines({ rows: [{ indicator: "example.com", kind: "domain", status: "done",
  verdict: { score: 0, band: "no_signal", signals: [], basis: { fields: 3, sources_failed: 0 } },
  evidence: { errors: [] }, line: 1 }], stats: {}, coverage: "sources-5-of-12" });
eq("a page run's coverage is the token it was given",
  withCoverage.lines[1].split(",")[coverageHeader.indexOf("coverage")], "sources-5-of-12");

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

/* A row says when it was measured and which build measured it. The file name carries the
   time as well, and a name is what a spreadsheet loses first. */
const dated = batch.csvLines({
  collected_at: "2026-12-28T16:30:02Z",
  tool: { name: "ioctrace", surface: "web", version: "1.1.55" },
  rows: [{ indicator: "a.example", kind: "domain", status: "skipped", reason: "loopback", line: 1 }]
});
const datedHeader = dated.lines[0].split(",");
check("the CSV names a collection time", datedHeader.indexOf("collected_at") > -1);
check("and the build that measured it", datedHeader.indexOf("tool_version") > -1);
const datedCells = dated.lines[1].split(",");
eq("the row carries the time", datedCells[datedHeader.indexOf("collected_at")], "2026-12-28T16:30:02Z");
eq("the row carries the build", datedCells[datedHeader.indexOf("tool_version")], "1.1.55");
const undated = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "skipped", reason: "r", line: 1 }] });
eq("a batch with no time leaves the cell empty rather than inventing one",
  undated.lines[1].split(",")[undated.lines[0].split(",").indexOf("collected_at")], "");

/* The row's own fetch time, not the batch's. A batch run has one collected_at for the run,
   but each row was fetched at its own moment, and the ticket line has always printed the
   row's. The CSV printed the batch's for every row, so the same indicator carried 19:17:34 in
   the ticket and 19:17:35 in the CSV. */
const perRow = batch.csvLines({
  collected_at: "2026-12-27T19:17:35Z",
  rows: [
    { indicator: "done.example", kind: "domain", status: "done", line: 1,
      evidence: { collected_at: "2026-12-27T19:17:34Z", fields: [] },
      verdict: { score: 10, band: "low", signals: [], basis: { fields: 2, sources_failed: 1 } } },
    { indicator: "skipped.example", kind: "domain", status: "skipped", reason: "loopback", line: 2 }
  ]
});
const perRowHeader = perRow.lines[0].split(",");
const timeAt = perRowHeader.indexOf("collected_at");
eq("a measured row carries its own fetch time",
  perRow.lines[1].split(",")[timeAt], "2026-12-27T19:17:34Z");
eq("a row that was never fetched keeps the batch time",
  perRow.lines[2].split(",")[timeAt], "2026-12-27T19:17:35Z");

/* A count of failed sources is not a name. A six-indicator run against the live page had
   exactly one failed source on every row - Cert Spotter answering HTTP 429, a quota that
   clears - and the CSV could only say "1". A reader opening the file away from the page
   cannot tell a quota from a broken row. */
const named = batch.csvLines({
  rows: [{ indicator: "python.org", kind: "domain", status: "done", line: 1,
    verdict: { score: 0, band: "no_signal", signals: [], basis: { fields: 20, sources_failed: 2 } },
    evidence: { errors: [{ source: "RDAP (rdap.org bootstrap)" },
                         { source: "Cert Spotter (SSLMate) CT API" },
                         { source: "RDAP (rdap.org bootstrap)" }] } }]
});
const namedHeader = named.lines[0].split(",");
check("the CSV names the failed sources", namedHeader.indexOf("failed_sources") > -1);
eq("the names are listed once each, in the order they happened",
  named.lines[1].split(",")[namedHeader.indexOf("failed_sources")],
  "RDAP (rdap.org bootstrap) | Cert Spotter (SSLMate) CT API");
eq("and the count is still there", named.lines[1].split(",")[namedHeader.indexOf("sources_failed")], "2");
const noFailure = batch.csvLines({ rows: [{ indicator: "a.example", kind: "domain", status: "done",
  line: 1, verdict: { score: 0, band: "no_signal", signals: [], basis: {} }, evidence: { errors: [] } }] });
eq("a row with no failure leaves the cell empty",
  noFailure.lines[1].split(",")[noFailure.lines[0].split(",").indexOf("failed_sources")], "");
eq("a row with no evidence at all does not invent a source",
  batch.failedSourceNames({}), "");
eq("an error with no source name says so rather than showing nothing",
  batch.failedSourceNames({ evidence: { errors: [{}] } }), "unknown source");

/* The neutralised column stays last, because README says it is the last one. */
const order = batch.csvLines({ rows: [], stats: {} }).lines[0].split(",");
eq("neutralised is still the last column", order[order.length - 1], "neutralised");
eq("coverage sits just before it", order[order.length - 2], "coverage");
eq("and input just before that", order[order.length - 3], "input");

/* A hash has no keyless reputation source, so the card must not tell a reader that the
   command line would have run the blocklists for it. Watched on the live page before this
   was fixed: a 32-character hash drew "the command line tool runs those checks". */
const hashNote = batch.partialNote(true, 0, "md5");
check("a hash run says no keyless source covers hashes",
  hashNote.includes("no keyless source covers file hashes"));
check("and does not claim the command line would run the blocklists",
  !hashNote.includes("The command line tool runs those checks"));
const domainNote = batch.partialNote(true, 0, "domain");
check("a domain run still names the two things the page cannot read",
  domainNote.includes("cannot read the public blocklists"));
check("and says the command line runs them", domainNote.includes("The command line tool runs those checks"));

/* The note under the table says how much of the tool ran, in the same token the CSV
   carries, so the table and the download cannot disagree. */
const pageNote = batch.coverageNote("sources-5-of-12");
check("a page run's note names both counts", pageNote.includes("read 5 of the 12 sources"));
check("and how many it cannot read", pageNote.includes("7 it cannot read from a browser"));
check("a replay says no collector ran", batch.coverageNote("replay-no-collector-run").includes("no collector ran"));
check("an unrecorded batch says so rather than claiming coverage",
  batch.coverageNote("").includes("does not record which sources it read"));
check("a token with a nonsense count says nothing", batch.coverageNote("sources-0-of-12") === "");
check("a malformed token falls back to saying it is unrecorded",
  batch.coverageNote("sources-x").includes("does not record which sources it read"));

/* The count is reported, and the row that carries a neutralised cell says so. */
const mixed = batch.csvLines({
  rows: LEADING.map((value, i) => ({ indicator: value, kind: "domain", status: "skipped", reason: "r", line: i + 1 }))
    .concat([{ indicator: "plain.example", kind: "domain", status: "skipped", reason: "r", line: 9 }])
});
eq("every formula row was neutralised", mixed.neutralised, LEADING.length);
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

/* A row whose verdict is "no answer" has no score and no band. The page's own card prints an
   em dash and "no answer" for it; the CSV printed 0 and no_signal, which is a clean verdict in a
   spreadsheet for an indicator nothing was asked about - a hash, where no keyless source is asked. */
const noAnswer = batch.csvLines({ collected_at: "2026-12-30T00:00:00Z", coverage: "x", tool: { version: "1" },
  rows: [
    { indicator: "44d88612fea8a8f36de82e1278abb02f", kind: "md5", status: "done", line: 1,
      evidence: { collected_at: "2026-12-30T00:00:00Z" },
      verdict: { score: 0, band: "no_signal", no_answer: true, signals: [], basis: { fields: 0, sources_failed: 0 } } },
    { indicator: "8.8.8.8", kind: "ipv4", status: "done", line: 2,
      evidence: { collected_at: "2026-12-30T00:00:00Z" },
      verdict: { score: 0, band: "no_signal", no_answer: false, signals: [], basis: { fields: 3, sources_failed: 0 } } }] });
const header = noAnswer.lines[0].split(",");
const bandAt = header.indexOf("band");
const scoreAt = header.indexOf("score");
const hashRow = noAnswer.lines[1].split(",");
const ipRow = noAnswer.lines[2].split(",");
eq("a no-answer row states no answer as its band", hashRow[bandAt], "no answer");
eq("a no-answer row leaves the score cell empty", hashRow[scoreAt], "");
eq("a scored row still states its band", ipRow[bandAt], "no_signal");
eq("a scored row still states its score", ipRow[scoreAt], "0");

if (failures) {
  console.error(failures + " csv check(s) failed");
  process.exit(1);
}
console.log("csv: all checks passed");
