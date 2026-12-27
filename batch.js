/* Run the same collectors and the same scorer over a list of indicators, one at
   a time, and total up what came back. Sequential on purpose: the keyless
   sources are free and shared, and a page that fires twenty parallel lookups at
   them is the reason free sources start refusing browsers. */
(function (root) {
  "use strict";

  var FLAGGED = ["suspicious", "high", "critical"];
  var DEFAULT_PAUSE_MS = 700;
  var DEFAULT_BUDGET_MS = 90000;

  function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }

  function now() { return new Date().toISOString().replace(/\.\d{3}Z$/, "Z"); }

  function emptyTotals() {
    return {
      indicators: 0,
      queried: 0,
      skipped: 0,
      errors: 0,
      not_attempted: 0,
      flagged: 0,
      no_signal: 0,
      bands: { critical: 0, high: 0, suspicious: 0, low: 0, no_signal: 0 },
      fields: 0,
      fields_with_provenance: 0,
      sources_answered: 0,
      sources_failed: 0,
      signals_fired: 0
    };
  }

  function total(rows) {
    var t = emptyTotals();
    rows.forEach(function (row) {
      t.indicators++;
      if (row.status === "skipped") { t.skipped++; return; }
      if (row.status === "error") { t.errors++; return; }
      if (row.status === "not_attempted") { t.not_attempted++; return; }
      t.sources_failed += ((row.evidence && row.evidence.errors) || []).length;
      t.queried++;
      var v = row.verdict;
      var b = row.verdict.basis;
      if (t.bands[v.band] !== undefined) t.bands[v.band]++;
      if (FLAGGED.indexOf(v.band) > -1) t.flagged++;
      if (v.band === "no_signal") t.no_signal++;
      t.fields += b.fields;
      t.fields_with_provenance += b.fields_with_provenance;
      t.sources_answered += b.sources_answered;
      t.signals_fired += b.signals_fired;
    });
    return t;
  }

  async function run(items, options) {
    var opts = options || {};
    var enrich = opts.enrich;
    var evaluate = opts.evaluate;
    var onProgress = opts.onProgress;
    var pauseMs = typeof opts.pauseMs === "number" ? opts.pauseMs : DEFAULT_PAUSE_MS;
    var budgetMs = typeof opts.budgetMs === "number" ? opts.budgetMs : DEFAULT_BUDGET_MS;
    var startedAt = Date.now();
    var rows = [];

    for (var i = 0; i < items.length; i++) {
      var item = items[i];
      var row = {
        indicator: item.value,
        kind: item.kind,
        host: item.host || "",
        line: item.line
      };
      /* A wall-clock budget, not a silent stop: everything after it is reported as
         not attempted with the reason, so a batch that ran out of time looks
         different from a batch that found nothing. */
      if (Date.now() - startedAt > budgetMs) {
        rows.push({
          indicator: item.value,
          kind: item.kind,
          host: item.host || "",
          line: item.line,
          status: "not_attempted",
          reason: "the batch reached its " + Math.round(budgetMs / 1000) + " s wall-clock budget before this indicator was queried"
        });
        continue;
      }
      if (item.skip_reason) {
        row.status = "skipped";
        row.reason = item.skip_reason;
        rows.push(row);
        onProgress && onProgress(i + 1, items.length, row);
        continue;
      }
      onProgress && onProgress(i + 1, items.length, row);
      try {
        var evidence = await enrich(item.value, null, opts.enrichOptions);
        var verdict = evaluate(evidence);
        row.status = "done";
        row.evidence = evidence;
        row.verdict = verdict;
      } catch (err) {
        row.status = "error";
        row.reason = String((err && err.message) || err);
      }
      rows.push(row);
      /* Free sources throttle a burst; a short gap between indicators keeps the
         answers coming instead of trading ten rows for ten 429s. */
      if (pauseMs && i < items.length - 1) await sleep(pauseMs);
    }

    return {
      schema: "ioctrace.batch/1",
      tool: { name: "ioctrace", surface: "web" },
      collected_at: now(),
      rows: rows,
      totals: total(rows)
    };
  }

  function statement(totals) {
    if (!totals.queried) {
      return "No indicator in this input could be queried. The reasons are in the table.";
    }
    var plural = function (n, word) { return n + " " + word + (n === 1 ? "" : "s"); };
    var skipped = totals.skipped
      ? " " + totals.skipped + (totals.skipped === 1 ? " was" : " were") + " skipped before querying."
      : "";
    if (totals.not_attempted) {
      skipped += " " + totals.not_attempted + " " + (totals.not_attempted === 1 ? "was" : "were") +
        " not attempted because the batch ran out of its time budget; they are listed with the reason rather than dropped.";
    }
    var fields;
    if (totals.fields === 0) {
      fields = totals.sources_failed
        ? " No field came back: every source request that was made failed, and each row names which."
        : " No field came back: none of the keyless sources covers this kind of indicator, which is why the rows say no signal rather than clean.";
    } else {
      fields = " " + totals.fields_with_provenance + " of " + totals.fields +
        " fields carry their source URL and fetch time.";
    }
    return "Queried " + plural(totals.queried, "indicator") + " with the keyless collectors: " +
      totals.flagged + " came back suspicious or worse, " + totals.no_signal +
      " had no signal, " + totals.errors + " could not be queried." + skipped + fields +
      (totals.sources_failed
        ? " " + totals.sources_failed + " source request" + (totals.sources_failed === 1 ? " failed or was throttled" : "s failed or were throttled") +
          "; each row names which, and a row with fewer fields is thinner than it looks."
        : "");
  }

  /* A spreadsheet runs a cell that begins with one of these. A CSV export is
     exactly the file an analyst opens in Excel or Sheets, and an indicator list is
     exactly the text that arrives from somewhere else, so a value that looks like a
     formula is written with a leading quote: the standard neutralisation. The value
     is otherwise byte-identical, and the row is marked in the export so a reader can
     see which cell differs from the one that was pasted. */
  var FORMULA_LEAD = /^[=+\-@\t\r]/;

  function neutralise(value) {
    var text = value === null || value === undefined ? "" : String(value);
    return FORMULA_LEAD.test(text) ? "'" + text : text;
  }

  function csvCell(value) {
    var text = neutralise(value);
    return /[",\n\r]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  /* One line per indicator, in the columns a ticket or a spreadsheet wants. The last
     column names the neutralisation, so a value that lost its leading character to a
     quote is identified in the file itself rather than only in the page around it. */
  function csvLines(batch) {
    var header = ["indicator", "kind", "status", "score", "band", "signals", "top_signal",
      "fields", "sources_failed", "source_line", "reason", "neutralised"];
    var lines = [header.join(",")];
    var changed = 0;
    batch.rows.forEach(function (row) {
      var v = row.verdict || {};
      var top = v.signals && v.signals.length ? v.signals[0].label : "";
      var cells = [row.indicator, row.kind, row.status,
        row.status === "done" ? v.score : "", row.status === "done" ? v.band : "",
        row.status === "done" ? v.signals.length : "", top,
        row.status === "done" ? v.basis.fields : "",
        row.status === "done" ? v.basis.sources_failed : "",
        row.line, row.reason || ""].map(function (value) {
          return value === null || value === undefined ? "" : String(value);
        });
      var quoted = cells.filter(function (cell) { return FORMULA_LEAD.test(cell); }).length;
      if (quoted) changed++;
      lines.push(cells.map(csvCell).join(",") + "," + (quoted ? "leading-quote" : ""));
    });
    return { lines: lines, neutralised: changed };
  }

  var api = { run: run, total: total, statement: statement, FLAGGED: FLAGGED,
    csvLines: csvLines, neutralise: neutralise };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_BATCH = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
