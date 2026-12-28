#!/usr/bin/env node
/* The extractor is the part of the file input that can be wrong in a way nobody
   notices: a log file read as a hundred domains, a private address queried, a
   version string treated as a host. These cases pin each of those down. Run:
       node tests/extract_test.js
   tests/test_extract.py runs this under unittest when node is available. */
"use strict";

const path = require("path");
const extract = require(path.join(__dirname, "..", "extract.js"));
const batch = require(path.join(__dirname, "..", "batch.js"));

let failures = 0;
/* A check that needs an await is queued here, and the summary waits for the queue. Without
   this the file printed "all checks passed" and exited 0 for a run that had just printed
   FAIL: the summary ran at the end of the synchronous body, before any awaited check. */
const pendingChecks = [];
function check(name, condition, detail) {
  if (condition) return;
  failures++;
  console.error("FAIL " + name + (detail ? " - " + detail : ""));
}
function eq(name, actual, expected) {
  check(name, JSON.stringify(actual) === JSON.stringify(expected),
    "expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
}

/* Defanged indicators are refanged, and a URL is a URL before its host is a domain. */
const defanged = extract.fromText("see hxxps://bad[.]example/login.php and evil[.]example[.]com\n", { limit: 10 });
eq("defanged kinds", defanged.items.map((i) => i.kind), ["url", "domain"]);
eq("defanged url value", defanged.items[0].value, "https://bad.example/login.php");
eq("defanged url host", defanged.items[0].host, "bad.example");
eq("defanged domain value", defanged.items[1].value, "evil.example.com");

/* A log file is full of file names, timestamps and paths. None of them is an indicator. */
const log = extract.fromText(
  "2026-12-27 12:34:56 ERROR /var/log/app.log could not load bundle.js at 12:34:56\n" +
  "wrote report.csv and chart-1.2.3.png\n", { limit: 10 });
eq("log has no indicators", log.items.length, 0);

/* Private, loopback and link-local addresses are listed with a reason, not queried. */
const priv = extract.fromText("10.0.0.5 192.168.1.1 169.254.1.1 127.0.0.1 ::1\n", { limit: 10 });
eq("private count", priv.items.length, 5);
check("private all skipped", priv.items.every((i) => i.skip_reason), JSON.stringify(priv.items));
eq("private not counted as found", priv.stats.found, 0);
eq("private skipped tally", priv.stats.skipped.ipv4, 4);

/* A port or a bracket is punctuation around the address, not part of it. */
const ports = extract.fromText("blocked 1.10.16.1:443, then 8.8.8.8 and [2606:4700:10::6814:179a]:443\n", { limit: 10 });
eq("port kinds", ports.items.map((i) => i.kind), ["ipv4", "ipv4", "ipv6"]);
eq("port stripped", ports.items[0].value, "1.10.16.1");
eq("bracketed v6 unwrapped", ports.items[2].value, "2606:4700:10::6814:179a");
check("no skip reasons on public addresses", ports.items.every((i) => !i.skip_reason));

/* A range is not one indicator; the page does not pick an address out of it. */
const cidr = extract.fromText("netblock 1.10.16.0/20\n", { limit: 10 });
eq("cidr kind", cidr.items[0].kind, "cidr");
check("cidr skipped", !!cidr.items[0].skip_reason);

/* All three hash lengths, lowercased. */
const hashes = extract.fromText(
  "44d88612fea8a8f36de82e1278abb02f\n" +
  "3395856CE81F2B7382DEE72602F798B642F14140\n" +
  "275A021BBFB6489E54D471899F7DB9D1663FC695EC2FE2A2C4538AABF651FD0F\n", { limit: 10 });
eq("hash kinds", hashes.items.map((i) => i.kind), ["md5", "sha1", "sha256"]);
eq("hash lowercased", hashes.items[1].value, "3395856ce81f2b7382dee72602f798b642f14140");

/* The same indicator twice is one lookup, and the count says so. */
const dupes = extract.fromText("example.com\nEXAMPLE.com\nexample.com\n", { limit: 10 });
eq("dedupe", dupes.items.length, 1);
eq("dedupe tally", dupes.stats.duplicates, 2);

/* www. is the same registered name, and querying it would 404 in RDAP and raise a
   false "no registration record" signal. */
const www = extract.fromText("https://www.example.org/ and www.example.org\n", { limit: 10 });
eq("www url host", www.items[0].host, "www.example.org");
eq("www domain normalised", www.items[1].value, "example.org");

/* The cap bounds the work, and the count of what was left out is kept. */
const many = [];
for (let i = 1; i <= 15; i++) many.push("host" + i + ".example");
const capped = extract.fromText(many.join("\n"), { limit: 10 });
eq("cap applied", capped.items.length, 10);
eq("cap tally", capped.stats.capped, 5);
eq("cap found", capped.stats.found, 15);

/* A file bigger than one press is read in pages, and the counts say where the
   next press starts. */
const paged = extract.fromText(many.join("\n"), { limit: 10, offset: 10 });
eq("second page size", paged.items.length, 5);
eq("second page starts after the first ten", paged.items[0].value, "host11.example");
eq("remaining after the second page", paged.stats.remaining, 0);
eq("queryable total", paged.stats.queryable, 15);
const pageTwoWithSkip = extract.fromText("10.0.0.5\n" + many.join("\n"), { limit: 10, offset: 10 });
eq("skipped entries are not repeated on a later page",
  pageTwoWithSkip.items.filter((i) => i.skip_reason).length, 0);
eq("later page still returns the remaining queryable indicators", pageTwoWithSkip.items.length, 5);

/* Skipped entries do not eat the cap: ten queryable indicators are still queried
   when the file also contains a hundred private addresses. */
const mixed = extract.fromText("10.0.0.1 10.0.0.2 10.0.0.3\n" + many.slice(0, 12).join("\n"), { limit: 10 });
eq("skipped do not eat the cap", mixed.items.filter((i) => !i.skip_reason).length, 10);

/* Line numbers point at the line in the visitor's own file. */
const lines = extract.fromText("nothing here\nmalware.example\n", { limit: 10 });
eq("line number", lines.items[0].line, 2);

/* A URL on a private address is listed, not queried. */
const urlPrivate = extract.fromText("http://192.168.0.10/admin\n", { limit: 10 });
eq("private url kind", urlPrivate.items[0].kind, "url");
check("private url skipped", /private/.test(urlPrivate.items[0].skip_reason || ""));

/* A log line hides the indicator behind its label, and the label is not part of it. */
const labelled = extract.fromText(
  "2026-12-27T22:14:01Z host=ws-14 src=10.0.0.5 dst=no-such-host-zz9q.example ua=Mozilla/5.0\n" +
  "GET hxxps://cdn-update[.]example-zz8q.example/payload.js\n", { limit: 10 });
eq("labelled kinds", labelled.items.map((i) => i.kind), ["ipv4", "domain", "url"]);
eq("label dropped from the address", labelled.items[0].value, "10.0.0.5");
check("labelled private address still skipped", !!labelled.items[0].skip_reason);
eq("label dropped from the domain", labelled.items[1].value, "no-such-host-zz9q.example");
eq("query string untouched", extract.fromText("https://example.com/p?a=b&c=d", { limit: 5 }).items[0].value,
  "https://example.com/p?a=b&c=d");

/* An email address is not an indicator this tool can enrich, and its domain is not
   extracted on the visitor's behalf. It is counted, though: a file of mailboxes
   must not read as an empty file. */
const email = extract.fromText("from alerts@example.com on 2026-12-27\n", { limit: 10 });
eq("email not split into a domain", email.items.length, 0);
eq("email counted as set aside", email.stats.set_aside.email, 1);

/* A proxy or firewall log writes a destination with its port. The port is not part
   of the name, and failing the whole token lost the indicator from a file that
   plainly contained it. */
const ported = extract.fromText("dst=no-such-host-zz7q.example:8080\n1.10.16.1:443\n", { limit: 10 });
eq("host with a port is a domain", ported.items[0].kind, "domain");
eq("port dropped from the domain", ported.items[0].value, "no-such-host-zz7q.example");
eq("address with a port is still an address", ported.items[1].value, "1.10.16.1");
eq("host with a port is not set aside", ported.stats.set_aside.email, undefined);

/* A non-ASCII host is named rather than dropped in silence. */
const idn = extract.fromText("münchen-zz6q.de\n", { limit: 5 });
eq("internationalised name is not queried", idn.items.length, 0);
eq("internationalised name counted", idn.stats.set_aside.idn, 1);

/* The read is bounded, and the bound is reported: a cut file must not look like a
   short one. */
const cut = extract.wholeText("a\nb\nc\nd\n", 5);
eq("cut keeps whole lines", cut.text, "a\nb\nc");
eq("cut reports the characters it did not read", cut.cut.total_chars, 8);
eq("cut reports the characters it kept", cut.cut.kept_chars, 5);
eq("cut reports the lines it kept", cut.cut.kept_lines, 3);
eq("a file under the bound is untouched", extract.wholeText("a\nb\n", 100).cut, null);

/* A cut never lands inside a token: half a domain is a plausible wrong indicator,
   which is worse than a missing one. */
const noNewline = extract.wholeText("aaaa bbbb cccc", 8);
eq("no line break inside the bound cuts at the last space", noNewline.text, "aaaa");
eq("the edge is named", noNewline.cut.edge, "space");
const oneToken = extract.wholeText("aaaaaaaaaaaaaaaaaaaa", 5);
eq("a single long token is not cut at all", oneToken.text, "");
eq("and the empty read says which edge it hit", oneToken.cut.edge, "none");

/* A token too long to be an indicator is still counted as read. */
eq("an over-long token is counted", extract.fromText("x".repeat(3000)).stats.set_aside.other, 1);

/* The verdict card says what made the verdict thinner - both kinds. */
eq("a structural limit alone is named", batch.partialNote(true, 0).indexOf("cannot read the public blocklists") > -1, true);
eq("and it says nothing about failures", batch.partialNote(true, 0).indexOf("failed in this run"), -1);
eq("a failed source is named with its count", batch.partialNote(true, 1).indexOf("1 source failed in this run") > -1, true);
eq("the failure sentence is plural for more", batch.partialNote(false, 3).indexOf("3 sources failed in this run") > -1, true);
eq("a clean command-line case shows nothing", batch.partialNote(false, 0), "");

/* A batch file carries the build that produced it, so its replay can name both. */
pendingChecks.push((async function () {
  const empty = await batch.run([], { version: "9.9.9" });
  eq("a batch records its version", empty.tool.version, "9.9.9");
  const unversioned = await batch.run([], {});
  eq("and says nothing rather than guessing", unversioned.tool.version, "");
})());

/* A run the page no longer wants stops before the next indicator, rather than asking free
   keyless sources for rows that will be thrown away. Two files chosen in a row is the case:
   the older run's rows must not be mixed into the newer batch. */
pendingChecks.push((async function () {
  const items = extract.fromText("example.com\nexample.net\nexample.org", { limit: 10 }).items;
  let asked = 0;
  const stopped = await batch.run(items, {
    version: "1.1.58",
    shouldStop: function () { return asked >= 1; },
    pauseMs: 0,
    enrich: async function (value) { asked++; return { indicator: value, collected_at: "2026-12-28T00:00:00Z", fields: [] }; },
    evaluate: function () { return { score: 0, band: "no_signal", signals: [], basis: {} }; }
  });
  eq("a stopped run keeps the rows it did", stopped.rows.length, 1);
  eq("and asks the source no more than that", asked, 1);
  eq("while a run with no stop condition does the whole list",
    (await batch.run(items, { version: "1.1.58", pauseMs: 0,
      enrich: async function (value) { return { indicator: value, fields: [] }; },
      evaluate: function () { return { score: 0, band: "no_signal", signals: [], basis: {} }; } })).rows.length, 3);
})());

/* A case file records the build that collected it; a match means the scorer still agrees. */
eq("a case from another build names both", batch.replayBuildNote({ version: "1.0.0" }, "1.1.52").indexOf("Saved by ioctrace 1.0.0, replayed by 1.1.52") > -1, true);
eq("and says what a match does not prove", batch.replayBuildNote({ version: "1.0.0" }, "1.1.52").indexOf("not that a fresh run would collect the same fields") > -1, true);
eq("a case with no build says so", batch.replayBuildNote({}, "1.1.52").indexOf("does not say which build collected it") > -1, true);
eq("the same build says nothing", batch.replayBuildNote({ version: "1.1.52" }, "1.1.52"), "");

/* A failure keeps the request it happened at and the time, so no surface can drop them. */
const parts = batch.failureParts({ source: "RDAP", source_url: "https://rdap.org/domain/example.com",
  error: "HTTP 503", fetched_at: "2026-12-28T14:00:00Z" });
eq("a failure keeps its url", parts.url, "https://rdap.org/domain/example.com");
eq("a failure keeps its time", parts.at, "2026-12-28T14:00:00Z");
eq("a failure keeps its reason", parts.reason, "HTTP 503");
const bareParts = batch.failureParts({});
eq("a failure with nothing recorded says so", [bareParts.source, bareParts.reason],
  ["unknown source", "no reason recorded"]);

/* A name DNS cannot hold is set aside with the reason, not as "other": the count alone
   left the reader with a number and nothing to act on. */
const longLabel = extract.fromText("x".repeat(64) + ".example\n", { limit: 10 });
eq("a label DNS cannot hold is counted by name", longLabel.stats.set_aside["long-label"], 1);
eq("and it is not queried", longLabel.items.length, 0);
const longName = extract.fromText(("a".repeat(63) + ".").repeat(4) + "example\n", { limit: 10 });
eq("a name longer than DNS allows is counted by name", longName.stats.set_aside["long-name"], 1);
const longLabelPhrase = batch.setAsidePhrase({ set_aside: { "long-label": 2 }, set_aside_examples: {} });
check("the sentence names the label limit", longLabelPhrase.indexOf("label longer than 63 characters") > -1, longLabelPhrase);
const longNamePhrase = batch.setAsidePhrase({ set_aside: { "long-name": 1 }, set_aside_examples: {} });
check("the sentence names the name limit", longNamePhrase.indexOf("253 characters DNS allows") > -1, longNamePhrase);

/* A token shaped like a spreadsheet formula is not an indicator, so the paste path
   cannot put one into the CSV export; that path is closed by construction. */
eq("a formula-shaped token is not an indicator",
  extract.fromText("=1+1 @SUM(A1) +cmd -2+3", { limit: 10 }).items.length, 0);


/* --- A file is decoded by its own byte-order mark, not by a UTF-8 guess. --- */

const encoder = new TextEncoder();
function bytesOf(text, encoding) {
  if (!encoding || encoding === "utf-8") return encoder.encode(text);
  const units = [];
  for (let i = 0; i < text.length; i++) units.push(text.charCodeAt(i));
  const out = [];
  if (encoding === "utf-16le") {
    out.push(0xff, 0xfe);
    units.forEach((u) => out.push(u & 0xff, u >> 8));
  } else if (encoding === "utf-16be") {
    out.push(0xfe, 0xff);
    units.forEach((u) => out.push(u >> 8, u & 0xff));
  }
  return Uint8Array.from(out);
}

const LIST_TEXT = "1.10.16.1\nexample.com\n44d88612fea8a8f36de82e1278abb02f";

const plain = extract.decodeText(bytesOf(LIST_TEXT));
eq("plain UTF-8 is reported as utf-8", plain.encoding, "utf-8");
eq("plain UTF-8 reads the text back", plain.text, LIST_TEXT);
eq("plain UTF-8 has nothing undecodable", plain.replaced, 0);
const bommed = extract.decodeText(Uint8Array.from([0xef, 0xbb, 0xbf].concat(Array.from(bytesOf(LIST_TEXT)))));
eq("a UTF-8 BOM is reported as utf-8", bommed.encoding, "utf-8");
eq("the BOM is not left at the start of the text", bommed.text, LIST_TEXT);

["utf-16le", "utf-16be"].forEach((encoding) => {
  const decoded = extract.decodeText(bytesOf(LIST_TEXT, encoding));
  eq(encoding + " is named as the encoding", decoded.encoding, encoding);
  eq(encoding + " reads the text back", decoded.text, LIST_TEXT);
  eq(encoding + " finds the same indicators",
    extract.fromText(decoded.text, { limit: 10 }).items.length, 3);
});

const broken = extract.decodeText(Uint8Array.from([0x41, 0xff, 0xfe, 0x41, 0xff]));
eq("undecodable bytes are counted", broken.replaced > 0, true);

const noBom = Uint8Array.from(Array.from(bytesOf("example.com", "utf-16le")).slice(2));
const nuled = extract.decodeText(noBom);
eq("a BOM-less UTF-16 file is read as utf-8", nuled.encoding, "utf-8");
eq("its NULs are counted", nuled.nuls > 0, true);

/* --- A permalink that cannot be read is named, not silently empty. --- */

const good = extract.listFromHash("#i=" + encodeURIComponent(LIST_TEXT));
eq("a good fragment gives the list", good.text, LIST_TEXT);
eq("a good fragment has no problem", good.problem, "");
const none = extract.listFromHash("");
eq("no fragment gives no text", none.text, "");
eq("no fragment is not a problem", none.problem, "");
const foreign = extract.listFromHash("#section-2");
eq("a fragment that is not a list gives no text", foreign.text, "");
eq("and says the address bar carries something else", foreign.problem.includes("other than a list"), true);
const cutLink = extract.listFromHash("#i=example.com%0A1.10.16.1%E0%A4%A");
eq("a cut link gives no text", cutLink.text, "");
eq("and says the link cannot be read", cutLink.problem.includes("cannot be read"), true);
eq("and says a cut link is the likely cause", cutLink.problem.includes("cut when it is shared"), true);


/* --- A saved case or batch file that is not plain UTF-8 JSON says why. --- */

const CASE_JSON = JSON.stringify({ schema: "ioctrace.case/1", evidence: { indicator: "example.com" }, verdict: { score: 0, band: "no_signal" } });
const parsed = extract.readJson(encoder.encode(CASE_JSON));
eq("plain JSON parses", (parsed.payload || {}).schema, "ioctrace.case/1");
eq("and reports no problem", parsed.problem, "");
eq("and names utf-8", parsed.decoded.encoding, "utf-8");

const utf16Json = extract.readJson(bytesOf(CASE_JSON, "utf-16le"));
eq("a UTF-16 case file gives a payload", utf16Json.payload !== null, true);
eq("a UTF-16 case file parses", (utf16Json.payload || {}).schema, "ioctrace.case/1");
eq("and the encoding is named", utf16Json.decoded.encoding, "utf-16le");

const empty = extract.readJson(new Uint8Array(0));
eq("an empty file gives no payload", empty.payload, null);
eq("and says it is empty", empty.problem.includes("empty"), true);

const truncated = extract.readJson(encoder.encode(CASE_JSON.slice(0, 40)));
eq("a truncated file gives no payload", truncated.payload, null);
eq("and says it is not JSON", truncated.problem.includes("not JSON"), true);
eq("and says it may have been cut short", truncated.problem.includes("cut short"), true);
eq("and the diagnosis starts a sentence, not a fragment", truncated.problem.includes(". It ends with"), true);

/* UTF-16 without a byte-order mark: JSON.parse sees NULs, and the message says why. */
const noBomJson = extract.readJson(noBom);
eq("a BOM-less UTF-16 file gives no payload", noBomJson.payload, null);
eq("and the NULs are named as the likely cause", noBomJson.problem.includes("UTF-16 saved without a byte-order mark"), true);

/* A token the tool cannot read is counted and named: "20 other tokens" told the
   reader something was skipped and left them to find it. Three of each kind are kept,
   each short enough to read, and the same token is not repeated. */
const aside = extract.fromText(["AKIAIOSFODNN7EXAMPLE", "C:\\Windows\\System32\\cmd.exe",
  "deadbeef", "admin", "user@example.com", "b\u00fccher.example"].join("\n"), { limit: 10 });
eq("the other tokens are counted", aside.stats.set_aside.other, 6);
eq("and three of them are named", aside.stats.set_aside_examples.other.length, 3);
eq("the first is the token as it was in the file", aside.stats.set_aside_examples.other[0], "AKIAIOSFODNN7EXAMPLE");
eq("the email is named", aside.stats.set_aside_examples.email, ["user@example.com"]);
eq("so is the internationalised name", aside.stats.set_aside_examples.idn, ["b\u00fccher.example"]);

/* A token longer than the display bound is counted but not shown, so the sentence
   cannot become the file it came from. */
const longToken = "z".repeat(200);
const longAside = extract.fromText(longToken + "\n", { limit: 10 });
eq("a long token is still counted", longAside.stats.set_aside.other, 1);
eq("but not shown", longAside.stats.set_aside_examples.other, []);

/* The same token twice is one example, not two. */
const repeatAside = extract.fromText("deadbeef deadbeef\n", { limit: 10 });
eq("a repeated token is counted twice", repeatAside.stats.set_aside.other, 2);
eq("and named once", repeatAside.stats.set_aside_examples.other, ["deadbeef"]);

/* The scan bound is 20,000 lines. A file longer than that is read in part, and the
   stats carry both numbers so the page can say so: a bound nobody is told about looks
   exactly like a file that held nothing more. */
const longList = Array.from({ length: 10 }, (_, i) => "10.0.0." + i).join("\n");
const scannedPart = extract.fromText(longList, { limit: 10, maxScanLines: 4 });
eq("the bound cuts at four lines", scannedPart.stats.lines_scanned, 4);
eq("and the file's own line count is kept", scannedPart.stats.lines, 10);
eq("only the lines read are turned into indicators", scannedPart.items.length, 4);

const wholeList = extract.fromText(longList, { limit: 10 });
eq("a file inside the bound is read whole", wholeList.stats.lines_scanned, wholeList.stats.lines);

/* The sentence the page shows for a cut file names both numbers and the next step. */
const cutNote = batch.truncatedNote({ lines_scanned: 20000, lines: 20001 });
check("the cut note says how many lines were read", cutNote.includes("the first 20000"));
check("and what to do about it", cutNote.includes("Split the file"));
check("and that the rest were not read", cutNote.includes("not read"));

/* The "no indicator found" sentence is built in batch.js so the branch can be tested.
   It used to name the character cut and the tokens it set aside and say nothing about the
   lines the scan bound never reached, because the truncation sentence was only built on
   the branch that has rows to show. */
const nothingCut = batch.nothingFoundNote({ sourceName: "small.txt",
  stats: { lines: 3, lines_scanned: 3 } });
check("a small file says nothing about a line bound", !nothingCut.includes("more than"));
check("and names what the page does read", nothingCut.includes("IP addresses, domains"));

const nothingLong = batch.nothingFoundNote({ sourceName: "long-list.txt",
  stats: { lines: 20001, lines_scanned: 20000 }, asideText: "Set aside and not queried: 20,000 other tokens." });
check("a cut file names the bound it hit", nothingLong.includes("the first 20000"));
check("says the rest were not read", nothingLong.includes("lines after that were not read"));
check("and keeps the set-aside sentence", nothingLong.includes("Set aside and not queried"));

const nothingBoth = batch.nothingFoundNote({ sourceName: "big.txt",
  cutText: "This file is 3 MB; the page read the first 2 MB.",
  stats: { lines: 10, lines_scanned: 4 } });
check("a character cut and a line cut are both named",
  nothingBoth.indexOf("the page read the first 2 MB") < nothingBoth.indexOf("more than 4 lines"));

/* The character-cut sentence moved out of app.js, where no test reached it, and it
   rounded 11 characters up to "1 KB" - the one case where the number matters most,
   because a file whose first 2 MB holds no line break is barely read at all. */
const tiny = batch.cutPhrase({ kept_chars: 11, kept_lines: 1, total_chars: 3000013 }, 2000000);
check("a tiny read is named in characters", tiny.includes("the first 11 characters"));
check("and not rounded up to a kilobyte", !tiny.includes("1 KB"));
check("the file size is still named", tiny.includes("2.9 MB"));

const big = batch.cutPhrase({ kept_chars: 2000000, kept_lines: 20000, total_chars: 3000000 }, 2000000);
check("a full read bound is named in MB", big.includes("the first 1.9 MB"));
check("and says what the limit is", big.includes("reads at most 1.9 MB"));

const noBreak = batch.cutPhrase({ kept_chars: 0, kept_lines: 0, total_chars: 3000000 }, 2000000);
check("nothing readable says why nothing was taken", noBreak.includes("no line break or space"));

/* "www." is dropped before the collectors run, which is right for a host and wrong to do
   silently: the file said www.example.com and the report must not give back example.com
   with nothing said. The item keeps what was typed, and the batch says it in a sentence. */
const wwwRun = extract.fromText("www.example.com\nwww.bad.example\nplain.example");
eq("the queried value drops www.", wwwRun.items[0].value, "example.com");
eq("but the item keeps what was typed", wwwRun.items[0].as_typed, "www.example.com");
eq("a plain name has nothing to keep", wwwRun.items[2].as_typed, null);
const wwwNote = batch.normalisedNote(wwwRun.items.map(function (i) {
  return { indicator: i.value, as_typed: i.as_typed };
}));
check("the note counts them", wwwNote.indexOf("2 indicators were queried without") === 0);
check("and names both sides", wwwNote.indexOf("www.example.com -> example.com") > -1);
eq("no note when nothing was normalised", batch.normalisedNote([{ indicator: "example.com" }]), "");

/* The set-aside sentence lived inline in app.js, where no test reached it, and read
   "1 other token that are not an address" on a live run. It lives in batch.js now. */
const asideOne = batch.setAsidePhrase({ set_aside: { other: 1 }, set_aside_examples: { other: ["build/"] } });
check("one token takes a singular verb", asideOne.includes("1 other token that is not an address"));
check("and the analyst's own token is shown back", asideOne.includes("'build/'"));
check("a singular token is not called tokens", !asideOne.includes("1 other tokens"));

const asideMany = batch.setAsidePhrase({ set_aside: { other: 20, email: 3 },
  set_aside_examples: { other: ["a", "b", "c"], email: ["x@example.com"] } });
check("many tokens take a plural verb", asideMany.includes("20 other tokens that are not"));
check("three addresses are plural", asideMany.includes("3 email addresses"));
check("and the sentence opens with what it is", asideMany.startsWith("Set aside and not queried: "));

/* A count with no example is not a sentence a reader can check: the extractor only keeps
   examples that fit, so a long token arrives as a number and nothing else. Say why. */
const asideLong = batch.setAsidePhrase({ set_aside: { other: 2 }, set_aside_examples: {} });
check("a count with no example says why", asideLong.includes("no example shown"));
check("and names the bound the extractor applied",
  asideLong.includes("longer than " + batch.ASIDE_EXAMPLE_CHARS + " characters"));
check("while a count with an example stays as it was", asideOne.includes("- for example"));

/* The fallback in batch.js must be the extractor's own bound, not a second copy that can
   drift away from it. */
eq("batch's aside bound matches the extractor's", batch.ASIDE_EXAMPLE_CHARS, extract.ASIDE_EXAMPLE_CHARS);

const asideNone = batch.setAsidePhrase({ set_aside: {} });
eq("nothing set aside says nothing", asideNone, "");

/* "Analyse list" scans the box, and after a big file the box holds only the first
   20,000 characters. The file name line says the page reads the whole file, which is
   true of the load and false of that press, so the press says what it scanned. */
const boxNote = batch.boxScanNote("big.log", 20000, 512345);
check("the press names how much of the file it scanned",
  boxNote.includes("the first 20000 of 512345 characters of big.log"));
check("and says this press read only that", boxNote.includes("this press scanned only what is in the box"));
check("and what to do to scan all of it", boxNote.includes("choose the file again"));

/* A dual-stack log writes an IPv4 address in IPv6 form. The dotted spelling used to fail
   every branch and be set aside as "other" - an address in the visitor's file that the page
   neither queried nor explained - and the hex spelling passed as a public IPv6 and was
   queried as an address no source recognises. */
const mappedPrivate = extract.classifyToken("::ffff:192.168.1.1");
eq("a mapped private address is read as the address inside", [mappedPrivate.kind, mappedPrivate.value],
  ["ipv4", "192.168.1.1"]);
check("and refused as private", mappedPrivate.skip_reason.indexOf("private") > -1);
const mappedPublic = extract.classifyToken("::ffff:8.8.8.8");
eq("a mapped public address is queried as its IPv4", mappedPublic.value, "8.8.8.8");
eq("with nothing to skip", mappedPublic.skip_reason, null);
eq("the hex spelling is the same address", extract.classifyToken("::ffff:808:808").value, "8.8.8.8");
eq("and a mapped private in hex is private too",
  extract.classifyToken("::ffff:c0a8:101").skip_reason.indexOf("private") > -1, true);
eq("a real IPv6 address is not rewritten",
  extract.classifyToken("2001:4860:4860::8888").value, "2001:4860:4860::8888");
eq("nor is a plain IPv4", extract.classifyToken("8.8.8.8").value, "8.8.8.8");
eq("a mapped address is no longer set aside as other",
  extract.fromText("::ffff:8.8.8.8", { limit: 10 }).stats.set_aside.other || 0, 0);

/* Documentation and protocol-assignment ranges cannot describe an incident. Querying one
   costs a free source a request and returns a 404 and a geo answer about nowhere, so they
   are listed with the reason, the way a private address already was. */
eq("a documentation address says so", extract.classifyToken("203.0.113.9").skip_reason,
  "documentation (203.0.113.0/24) address");
eq("and so do the other two documentation ranges",
  [extract.classifyToken("192.0.2.5").skip_reason, extract.classifyToken("198.51.100.7").skip_reason],
  ["documentation (192.0.2.0/24) address", "documentation (198.51.100.0/24) address"]);
eq("2001:db8:: is documentation too", extract.classifyToken("2001:db8::1").skip_reason,
  "documentation (2001:db8::/32) address");
eq("the IETF protocol block is reserved", extract.classifyToken("192.0.0.9").skip_reason,
  "reserved (192.0.0.0/24) address");
eq("while a public address is still queried", extract.classifyToken("8.8.8.8").skip_reason, null);
eq("and a public IPv6 is still queried", extract.classifyToken("2001:4860:4860::8888").skip_reason, null);

/* "Use now" on the landing page lands on the console, and the click was the request for a
   run. Opened cold from the landing page and watched for nine seconds, the console said
   READY with an empty box and no result: the run only happened on a second press. The
   entry point carries ?run=1 now, and the console reads it on arrival. */
eq("no parameter means no run on arrival", batch.entryRun(""), "");
eq("the version stamp alone is not a run", batch.entryRun("?v=cc2c65f7"), "");
eq("run=1 runs the landing page's own example", batch.entryRun("?run=1"), "8.8.8.8");
eq("run=1 with an indicator runs that one", batch.entryRun("?run=1&i=1.1.1.1&v=ab"), "1.1.1.1");
eq("the parameters are readable in either order", batch.entryRun("?i=example.com&run=1"), "example.com");
eq("run=0 is not a request to run", batch.entryRun("?run=0&i=1.1.1.1"), "");
eq("a percent-encoded indicator is decoded", batch.entryRun("?run=1&i=example%2Ecom"), "example.com");

/* The label above the batch box says how much of the file the page reads. It said "the
   page reads the whole file" for a file over the 2 MB read bound too - watched on the live
   page, a 2.2 MB log said exactly that while the status line below it said the page had
   read 1.9 MB and stopped at line 51613. A label a reader cannot check is the same fault
   as an export that says "whole" about a cut input. */
eq("a small file says nothing about the box", batch.fileLabel("small.log", 12, 8000, null, 20000), "small.log (12 KB)");
check("a file under the read bound still says the page reads all of it",
  batch.fileLabel("big.log", 123, 126396, null, 20000).includes("the page reads the whole file"));
const overBound = batch.fileLabel("three-meg.log", 2271, 1999000,
  { kept_chars: 1999000, total_chars: 2326000, kept_lines: 51613, edge: "line" }, 20000);
check("a file over the read bound names the bound it stopped at", overBound.includes("the page read the first 1.9 MB"));
check("and the size of the whole file", overBound.includes("of this 2.2 MB file"));
check("and the line it stopped at", overBound.includes("up to line 51613"));
check("and that the rest was not read", overBound.includes("did not read the rest"));
check("it never claims to have read the whole file", !overBound.includes("reads the whole file"));
const nothingRead = batch.fileLabel("one-token.txt", 2441, 0,
  { kept_chars: 0, total_chars: 2500000, kept_lines: 0, edge: "none" }, 20000);
check("a file with nothing readable says nothing was read", nothingRead.includes("nothing of the file was read"));
check("and does not report a read of zero characters", !nothingRead.includes("first 0 characters"));
check("and says why", nothingRead.includes("half a token would be a wrong answer"));

/* The note says it on the page; the export has to say it too. Pressing "Analyse list"
   on the truncated box used to run over the box's 20,000 characters while the CSV said
   `whole` on every row - a file that states it read all of an input it read a sixth of.
   Watched on the page first: a 126,396-character log, 476 of 3,002 lines scanned, and
   the one indicator past the 20,000th character gone from the result. */
const pressCut = batch.displayCut({ name: "incident.log", total: 126396 }, "x".repeat(20000));
eq("the press cut names the file it came from", pressCut.name, "incident.log");
eq("how much the press read", pressCut.kept_chars, 20000);
eq("out of how much the file held", pressCut.total_chars, 126396);
eq("and is marked as a display cut, not a read cut", pressCut.edge, "display");
eq("a press on the truncated box does not export as whole",
  batch.inputCompleteness({ stats: { cut: pressCut } }), "cut-chars-20000-of-126396");
const pressNote = batch.displayCutPhrase(pressCut);
check("the press sentence names the file", pressNote.includes("incident.log"));
check("says what it read", pressNote.includes("read the box, not the file"));
check("names the token every exported row will carry",
  pressNote.includes("cut-chars-20000-of-126396"));
check("and that it is not called whole", pressNote.includes("rather than whole"));
check("the sentence and the CSV column are the same token",
  pressNote.includes(batch.inputCompleteness({ stats: { cut: pressCut } })));
check("a cut of nothing says nothing", batch.displayCutPhrase(null) === "");

/* A permalink carries the list in the fragment, and a long link is what gets cut when it
   is pasted into a chat. A cut that still decodes to a shorter list looks perfect, so the
   link carries the line count it was made with and a short decode is named. */
const list3 = "example.com\n8.8.8.8\n1.1.1.1";
const link3 = extract.hashFor(list3);
check("a link starts with i=", link3.indexOf("#i=") === 0);
check("and carries the line count", link3.indexOf("&n=3") > 0);
const back3 = extract.listFromHash(link3);
eq("a whole link comes back", back3.text, list3);
eq("with no problem", back3.problem, "");

/* A cut that still decodes: the encoding survived, one line did not. This is the case a
   length check cannot catch and the count can. */
const chopped = "#i=" + encodeURIComponent("example.com\n8.8.8.8") + "&n=3";
const cutBack = extract.listFromHash(chopped);
eq("a cut link fills nothing", cutBack.text, "");
check("and says it was cut", cutBack.problem.includes("was cut when it was shared"));
check("naming both counts", cutBack.problem.includes("3 line(s)") && cutBack.problem.includes("only"));

/* A list whose own text contains the count's marker must survive the round trip: the
   count is read from the last "&n=" in the fragment and the list body is percent-encoded,
   so a literal &n= in the text arrives as %26n%3D and cannot be mistaken for it. */
const trickyList = "example.com&n=7\n8.8.8.8";
const trickyLink = extract.hashFor(trickyList);
check("the literal &n= is encoded in the link", trickyLink.indexOf("%26n%3D") > 0);
eq("and the list comes back unchanged", extract.listFromHash(trickyLink).text, trickyList);
eq("with no complaint about a cut", extract.listFromHash(trickyLink).problem, "");
check("while the count is still the real one", trickyLink.indexOf("&n=2") > 0);

const oldLink = "#i=" + encodeURIComponent(list3);
eq("a link from before the count still loads", extract.listFromHash(oldLink).text, list3);
eq("with no complaint", extract.listFromHash(oldLink).problem, "");

/* A diagnosis is added to the parser's own words, never instead of them. */
const plainBad = extract.readJson(encoder.encode("not json at all"));
eq("a non-JSON file keeps the parser's message", plainBad.problem.includes("not JSON"), true);

/* The summary waits for every queued check, so an awaited one cannot report FAIL after the
   file has already said it passed. */
Promise.all(pendingChecks).then(function () {
  if (failures) {
    console.error(failures + " extractor check(s) failed");
    process.exit(1);
  }
  console.log("extract: all checks passed");
}, function (err) {
  console.error("an async check threw: " + (err && err.stack || err));
  process.exit(1);
});
