/* IOCTrace web UI: live keyless enrichment in the browser, plus replay of a
   case file written by the CLI. */
(function () {
  "use strict";

  var SCORE = window.IOCTRACE_SCORE;
  var COLLECT = window.IOCTRACE_COLLECT;
  var VERSION = "1.0.0";
  var current = null;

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
  });
})();
