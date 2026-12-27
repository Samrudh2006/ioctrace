/* IOCTrace web UI: live keyless enrichment in the browser, plus replay of a
   case file written by the CLI. */
(function () {
  "use strict";

  var SCORE = window.IOCTRACE_SCORE;
  var COLLECT = window.IOCTRACE_COLLECT;
  var EXTRACT = window.IOCTRACE_EXTRACT;
  var BATCH = window.IOCTRACE_BATCH;
  var VERSION = "1.1.1";
  var current = null;
  var lastBatch = null;
  var batchState = null;

  function $(id) { return document.getElementById(id); }
  function esc(text) {
    return String(text).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  function valueText(value) {
    if (value === null || value === undefined) return "-";
    if (Array.isArray(value)) return value.length ? value.join(", ") : "(empty)";
    if (typeof value === "object") {
      return Object.keys(value).map(function (k) { return k + ": " + value[k]; }).join(", ");
    }
    return String(value);
  }
  function show(id, visible) { $(id).hidden = !visible; }

  function render(ev, verdict) {
    var isPartial = !ev.fields.some(function (f) { return f.key.indexOf("lists.") === 0; });
    var card = $("verdict");
    card.hidden = false;
    card.dataset.band = verdict.band;
    $("band").textContent = verdict.band.replace("_", " ");
    $("score").textContent = verdict.score;
    $("band-meaning").textContent = verdict.band_meaning;
    $("statement").textContent = SCORE.statement(verdict);
    $("subject").textContent = ev.indicator;
    $("kind").textContent = ev.kind;
    $("collected").textContent = ev.collected_at;
    var partial = $("partial");
    if (isPartial) {
      partial.hidden = false;
      partial.textContent = "Partial run: this page cannot read the public blocklists or another site's TLS and HTTP headers, so no blocklist signal was evaluated. The command line tool runs those checks; its case files load here in full.";
    } else {
      partial.hidden = true;
    }
    $("replay-result").hidden = true;

    show("signals-section", true);
    var rows = verdict.signals.map(function (hit) {
      return "<tr><td class='w mono'>" + hit.weight + "</td><td>" + esc(hit.label) +
        "</td><td class='muted'>" + esc(hit.detail) + "</td><td class='mono'>" + esc(hit.evidence) + "</td></tr>";
    }).join("");
    $("signals").innerHTML = rows;
    $("no-signals").hidden = verdict.signals.length > 0;
    $("signal-count").textContent = verdict.signals.length + " fired of " + SCORE.SIGNALS.length + " checks";

    show("evidence-section", true);
    $("field-count").textContent = ev.fields.length + " fields, " + verdict.basis.fields_with_provenance + " with full provenance";
    $("fields").innerHTML = ev.fields.map(function (f) {
      return "<tr><td class='mono'>" + esc(f.key) + "</td><td class='mono'>" + esc(valueText(f.value)) +
        "</td><td>" + esc(f.source) + "</td><td class='url'><a href='" + esc(f.source_url) +
        "' target='_blank' rel='noopener noreferrer'>" + esc(f.source_url) + "</a></td><td class='mono'>" +
        esc(f.fetched_at) + "</td></tr>";
    }).join("");

    show("notes-section", true);
    $("not-checked").innerHTML = (ev.not_checked || []).map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") ||
      "<li>Nothing was skipped.</li>";
    $("errors").innerHTML = (ev.errors || []).map(function (e) {
      return "<li>" + esc(e.source) + ": " + esc(e.error) + "</li>";
    }).join("");
    $("no-errors").hidden = (ev.errors || []).length > 0;

    current = {
      schema: "ioctrace.case/1",
      tool: { name: "ioctrace", version: VERSION },
      evidence: ev,
      verdict: verdict
    };
  }

  async function run(raw) {
    var status = $("status");
    var button = $("run");
    button.disabled = true;
    status.textContent = "collecting...";
    try {
      var ev = await COLLECT.enrich(raw, function (step) { status.textContent = step + "..."; });
      var verdict = SCORE.evaluate(ev);
      render(ev, verdict);
      status.textContent = "done in " + ev.fields.length + " fields, " + (ev.errors || []).length + " source errors";
    } catch (err) {
      status.textContent = String(err.message || err);
    } finally {
      button.disabled = false;
    }
  }

  function bandClass(band) { return "band-cell band-" + band; }

  function renderBatch(result) {
    lastBatch = result;
    var totals = result.totals;
    $("batch-section").hidden = false;
    $("batch-count").textContent = totals.indicators + " indicators from the input";
    $("batch-summary").textContent = BATCH.statement(totals);
    $("batch-rows").innerHTML = result.rows.map(function (row, index) {
      if (row.status === "skipped") {
        return "<tr class='row-skipped'><td class='mono'>" + esc(row.indicator) + "</td><td>" + esc(row.kind) +
          "</td><td class='w mono'>-</td><td colspan='3' class='muted'>not queried: " + esc(row.reason) +
          "</td><td class='mono'></td><td class='mono'>" + row.line + "</td></tr>";
      }
      if (row.status === "error") {
        return "<tr class='row-error'><td class='mono'>" + esc(row.indicator) + "</td><td>" + esc(row.kind) +
          "</td><td class='w mono'>-</td><td colspan='3' class='muted'>could not be queried: " + esc(row.reason) +
          "</td><td class='mono'></td><td class='mono'>" + row.line + "</td></tr>";
      }
      var v = row.verdict;
      var top = v.signals.length ? v.signals[0].label : "no signal in the sources that answered";
      return "<tr class='row-done' data-index='" + index + "' tabindex='0' role='button' aria-label='Open the evidence for " +
        esc(row.indicator) + "'><td class='mono'>" + esc(row.indicator) + "</td><td>" + esc(row.kind) +
        "</td><td class='w mono'>" + v.score + "</td><td class='" + bandClass(v.band) + "'>" + esc(v.band.replace("_", " ")) +
        "</td><td class='muted'>" + esc(top) + "</td><td class='mono'>" + v.basis.fields +
        "</td><td class='mono" + (v.basis.sources_failed ? " bad" : "") + "'>" + v.basis.sources_failed +
        "</td><td class='mono'>" + row.line + "</td></tr>";
    }).join("");

    var note = $("batch-note");
    var extra = [];
    if (result.capped) extra.push(result.capped + " more indicator(s) in this input have not been queried yet; a press queries at most " + result.limit + " so the free sources are not hammered, and \"Query the next " + result.limit + "\" continues where this page stopped.");
    if (result.truncated) extra.push("The input was longer than " + result.stats.lines_scanned + " lines; only those lines were read.");
    if (result.stats && result.stats.duplicates) extra.push(result.stats.duplicates + " repeated token(s) were counted once.");
    note.textContent = extra.join(" ");
    note.hidden = extra.length === 0;
    show("batch-section", true);
  }

  function openBatchRow(index, scroll) {
    if (!lastBatch) return;
    var row = lastBatch.rows[index];
    if (!row || row.status !== "done") return;
    render(row.evidence, row.verdict);
    if (scroll !== false) $("verdict").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* The page should not end on a table of numbers: open the row that scored
     highest, so the evidence for the worst thing in the visitor's file is the
     first thing under the summary. */
  function openWorstRow(result) {
    var best = -1;
    var bestScore = -1;
    result.rows.forEach(function (row, index) {
      if (row.status !== "done") return;
      if (row.verdict.score > bestScore) { bestScore = row.verdict.score; best = index; }
    });
    if (best >= 0) openBatchRow(best, false);
  }

  function downloadBatch() {
    if (!lastBatch) return;
    var blob = new Blob([JSON.stringify(lastBatch, null, 2) + "\n"], { type: "application/json" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "ioctrace-batch-" + lastBatch.collected_at.replace(/[^0-9]/g, "").slice(0, 14) + ".json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }

  async function runBatch(text, sourceName, offset) {
    var status = $("batch-status");
    var button = $("batch-run");
    var start = offset || 0;
    var extracted = EXTRACT.fromText(text, { limit: 10, offset: start });
    if (!extracted.items.length) {
      status.textContent = start
        ? "That is every indicator in this input; there is no next page."
        : "No indicator found in " + (sourceName || "that input") +
          ". The page reads IP addresses, domains, http(s) URLs and 32/40/64 character file hashes.";
      if (!start) show("batch-section", false);
      return;
    }
    button.disabled = true;
    var queried = extracted.items.filter(function (item) { return !item.skip_reason; }).length;
    status.textContent = "found " + extracted.items.length + " entries, " + queried + " to query in " +
      (sourceName || "the pasted list");
    try {
      var result = await BATCH.run(extracted.items, {
        enrich: COLLECT.enrich,
        evaluate: SCORE.evaluate,
        onProgress: function (done, total, row) {
          status.textContent = "querying " + done + "/" + total + ": " + row.indicator +
            (row.status === "skipped" ? " (skipped)" : "");
        }
      });
      /* Pages accumulate: a second press adds its rows to the first one's and the
         summary is recomputed over all of them, so the table always describes the
         whole file read so far rather than the last press. */
      if (!start || !batchState) batchState = { rows: [], text: text, sourceName: sourceName, offset: 0 };
      batchState.rows = batchState.rows.concat(result.rows);
      batchState.offset = start + result.totals.queried;
      batchState.text = text;
      batchState.sourceName = sourceName;
      var combined = {
        schema: result.schema,
        tool: result.tool,
        collected_at: result.collected_at,
        rows: batchState.rows,
        totals: BATCH.total(batchState.rows),
        capped: extracted.stats.remaining,
        limit: extracted.limit,
        truncated: extracted.stats.lines_scanned < extracted.stats.lines,
        stats: extracted.stats
      };
      renderBatch(combined);
      if (!start) openWorstRow(combined);
      var next = $("batch-next");
      next.hidden = !(extracted.stats.remaining > 0);
      next.textContent = "Query the next " + Math.min(extracted.limit, extracted.stats.remaining);
      status.textContent = "done: " + combined.totals.queried + " queried so far, " + combined.totals.flagged +
        " suspicious or worse, " + combined.totals.errors + " could not be queried" +
        (extracted.stats.remaining ? ", " + extracted.stats.remaining + " still to query" : "");
    } catch (err) {
      status.textContent = String((err && err.message) || err);
    } finally {
      button.disabled = false;
    }
  }

  function readFile(file) {
    var status = $("batch-status");
    $("batch-name").textContent = file.name + " (" + Math.max(1, Math.round(file.size / 1024)) + " KB)";
    status.textContent = "reading " + file.name + "...";
    var reader = new FileReader();
    reader.onload = function () {
      var text = String(reader.result || "");
      $("batch-input").value = text.length > 20000 ? text.slice(0, 20000) : text;
      runBatch(text, file.name);
    };
    reader.onerror = function () {
      status.textContent = "could not read " + file.name + ": " + (reader.error && reader.error.message);
    };
    reader.readAsText(file);
  }

  function download() {
    if (!current) return;
    var blob = new Blob([JSON.stringify(current, null, 2) + "\n"], { type: "application/json" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "ioctrace-" + current.evidence.indicator.replace(/[^a-z0-9.-]+/gi, "_") + ".json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }

  function replay(file) {
    var reader = new FileReader();
    reader.onload = function () {
      var result = $("replay-result");
      result.hidden = false;
      try {
        var payload = JSON.parse(String(reader.result));
        if (payload.schema !== "ioctrace.case/1") throw new Error("not an IOCTrace case file");
        var ev = payload.evidence;
        var stored = payload.verdict || {};
        var again = SCORE.evaluate(ev);
        var storedIds = (stored.signals || []).map(function (s) { return s.id; }).join(",");
        var againIds = again.signals.map(function (s) { return s.id; }).join(",");
        var same = stored.score === again.score && stored.band === again.band && storedIds === againIds;
        result.className = "replay-result " + (same ? "match" : "mismatch");
        result.textContent = same
          ? "Replay matched: stored " + stored.score + "/100 " + stored.band + ", recomputed " + again.score + "/100 " + again.band + " from " + ev.fields.length + " saved fields, no network used."
          : "Replay MISMATCH: stored " + stored.score + "/100 " + stored.band + ", recomputed " + again.score + "/100 " + again.band + ".";
        render(ev, again);
        $("replay-result").hidden = false;
      } catch (err) {
        result.className = "replay-result mismatch";
        result.textContent = "Could not replay: " + err.message;
      }
    };
    reader.readAsText(file);
  }

  document.addEventListener("DOMContentLoaded", function () {
    $("version").textContent = "ioctrace " + VERSION;
    $("run").addEventListener("click", function () {
      var value = $("indicator").value.trim();
      if (value) run(value);
    });
    $("indicator").addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        var value = $("indicator").value.trim();
        if (value) run(value);
      }
    });
    Array.prototype.forEach.call(document.querySelectorAll(".chip[data-value]"), function (chip) {
      chip.addEventListener("click", function () {
        $("indicator").value = chip.dataset.value;
        run(chip.dataset.value);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".chip[data-case]"), function (chip) {
      chip.addEventListener("click", async function () {
        $("status").textContent = "loading captured case " + chip.dataset.case + "...";
        try {
          var resp = await fetch(chip.dataset.case);
          if (!resp.ok) throw new Error("HTTP " + resp.status);
          var payload = await resp.json();
          var verdict = SCORE.evaluate(payload.evidence);
          render(payload.evidence, verdict);
          $("status").textContent = "captured case: " + payload.evidence.indicator + " (" + payload.evidence.collected_at + ")";
        } catch (err) {
          $("status").textContent = "could not load the captured case: " + err.message;
        }
      });
    });
    $("download").addEventListener("click", download);
    $("replay").addEventListener("change", function (event) {
      if (event.target.files && event.target.files[0]) replay(event.target.files[0]);
    });

    $("batch-run").addEventListener("click", function () {
      var text = $("batch-input").value;
      if (text.trim()) runBatch(text, "the pasted list");
      else $("batch-status").textContent = "Paste a list or choose a file first.";
    });
    $("batch-clear").addEventListener("click", function () {
      $("batch-input").value = "";
      $("batch-name").textContent = "";
      $("batch-file").value = "";
      $("batch-status").textContent = "";
      $("batch-section").hidden = true;
      $("batch-next").hidden = true;
      lastBatch = null;
      batchState = null;
    });
    $("batch-file").addEventListener("change", function (event) {
      if (event.target.files && event.target.files[0]) readFile(event.target.files[0]);
    });
    $("batch-download").addEventListener("click", downloadBatch);
    $("batch-next").addEventListener("click", function () {
      if (batchState) runBatch(batchState.text, batchState.sourceName, batchState.offset);
    });
    $("batch-rows").addEventListener("click", function (event) {
      var tr = event.target.closest("tr.row-done");
      if (tr) openBatchRow(parseInt(tr.dataset.index, 10));
    });
    $("batch-rows").addEventListener("keydown", function (event) {
      if (event.key !== "Enter" && event.key !== " ") return;
      var tr = event.target.closest("tr.row-done");
      if (tr) { event.preventDefault(); openBatchRow(parseInt(tr.dataset.index, 10)); }
    });
    var card = $("batch-card");
    ["dragenter", "dragover"].forEach(function (name) {
      card.addEventListener(name, function (event) { event.preventDefault(); card.classList.add("dropping"); });
    });
    ["dragleave", "dragend"].forEach(function (name) {
      card.addEventListener(name, function () { card.classList.remove("dropping"); });
    });
    card.addEventListener("drop", function (event) {
      event.preventDefault();
      card.classList.remove("dropping");
      var file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (file) readFile(file);
    });
  });
})();
