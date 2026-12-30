/* IOCTrace web UI: live keyless enrichment in the browser, plus replay of a
   case file written by the CLI. */
(function () {
  "use strict";

  var SCORE = window.IOCTRACE_SCORE;
  var COLLECT = window.IOCTRACE_COLLECT;
  var EXTRACT = window.IOCTRACE_EXTRACT;
  var BATCH = window.IOCTRACE_BATCH;
  var VERSION = "1.1.219";
  var current = null;
  var lastBatch = null;
  var batchState = null;
  var waitTimer = null;
  /* Two presses can overlap: choosing a file starts a run, and a second file chosen while
     the first is still querying starts another. Both awaits resolve, and the older run's
     rows used to be appended to the newer run's batch - rows from one file under the
     other file's name, with line numbers that do not exist in it. Each run takes a
     ticket; a run whose ticket is no longer the newest writes nothing and stops asking
     sources for the rest of its list. */
  var runTicket = 0;
  /* The single-indicator status line has the same problem as the batch one: a slow run
     finishing after a captured case was loaded must not overwrite what the case said. */
  var statusTicket = 0;

  function $(id) { return document.getElementById(id); }
  /* Every control is bound through a lookup that gives up when the element is
     not there. A browser holding yesterday's markup and today's script is the
     one case a content hash cannot prevent - the hash is in the page, and the
     page is the thing that is old - so one missing button must not take the
     other twelve listeners down with it. */
  function on(id, event, handler) {
    var element = $(id);
    if (!element) return false;
    element.addEventListener(event, handler);
    return true;
  }
  var REQUIRED_IDS = ["indicator", "run", "status", "verdict", "score", "signals", "fields",
    "batch-input", "batch-run", "batch-rows", "batch-download", "batch-csv",
    "batch-remember", "batch-remember-note", "no-answer"];

  /* Markup older than this script is named out loud instead of failing silently:
     the reader is told the page is a cached copy and offered the reload. */
  function checkMarkup() {
    var missing = REQUIRED_IDS.filter(function (id) { return !$(id); });
    if (!missing.length) return true;
    var bar = document.createElement("div");
    bar.className = "stale-copy";
    bar.setAttribute("role", "alert");
    bar.innerHTML = "This page is an older cached copy: the script expects controls it does not have (" +
      esc(missing.slice(0, 3).join(", ")) + (missing.length > 3 ? ", and " + (missing.length - 3) + " more" : "") +
      "). <a href=\"?fresh=" + Date.now() + "\">Reload the current page</a>.";
    if (document.body && document.body.firstChild) document.body.insertBefore(bar, document.body.firstChild);
    else if (document.body) document.body.appendChild(bar);
    return false;
  }
  function esc(text) {
    return String(text).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }
  /* One rule for a value, the same one the command line, the Markdown report and the landing
     page's table use: a null and an empty list say "(none)", a list is its items joined with
     commas, and an object is JSON - not "listed: false, matched: ...", which was this page's own
     third spelling of a value the other surfaces printed as Python or as JSON. */
  function valueText(value) {
    if (value === null || value === undefined) return "(none)";
    if (Array.isArray(value)) return value.length ? value.join(", ") : "(none)";
    if (typeof value === "object") {
      var ordered = {};
      Object.keys(value).sort().forEach(function (k) { ordered[k] = value[k]; });
      return JSON.stringify(ordered);
    }
    return String(value);
  }
  function show(id, visible) { $(id).hidden = !visible; }

  /* A file can be bigger than one press should hold, and the box on the page is a
     display of the input rather than the input itself. Both bounds are named in
     the note: a bound nobody is told about reads exactly like a file that held
     nothing more. */
  var READ_LIMIT = 2000000;
  var SHOW_LIMIT = 20000;
  /* Set when the box holds only the first SHOW_LIMIT characters of a file the page read
     whole. "Analyse list" scans the box, so a press after a big file has to say what it
     scanned; without this the file name line says "the page reads the whole file" while
     the press reads a twentieth of it. Cleared as soon as the box stops being that file. */
  var boxCutFrom = null;
  /* How the last file was decoded, kept with the batch so the export carries it. */
  var encoding = null;

  /* Remembering a list is opt-in and removable, and every outcome is said out loud:
     stored with the time and the character count, refused with the reason and both
     numbers, restored, deleted. A browser that refuses storage is reported as
     refusing, never passed off as saved. */
  var REMEMBER_STORE = (function () {
    try {
      var store = window.localStorage;
      if (!store) return null;
      /* Some browsers expose the object and throw on the first use. */
      store.getItem("ioctrace.storage-probe/1");
      return store;
    } catch (err) {
      return null;
    }
  })();

  function rememberNote(message) {
    var note = $("batch-remember-note");
    if (note) note.textContent = message;
  }

  function rememberTicked() {
    var box = $("batch-remember");
    return !!(box && box.checked);
  }

  function rememberNow(text, source) {
    if (!rememberTicked()) return null;
    /* The box holds only the first SHOW_LIMIT characters of a big file, so a list saved
       from it is shorter than the file. Say which file and how much, or a restore reads
       as the whole thing. */
    var cutFrom = boxCutFrom && text.length === boxCutFrom.shown ? boxCutFrom : null;
    var result = BATCH.rememberSave(REMEMBER_STORE, text, source, cutFrom);
    if (result.saved) {
      rememberNote("Remembered " + result.characters + " characters of " + result.source +
        " on this device, saved " + result.saved_at +
        (result.cut_from ? " - that is only the first " + result.cut_from.shown + " of " +
          result.cut_from.total + " characters of " + result.cut_from.name +
          ", because the box never held the rest" : "") +
        ". Untick the box or press Clear to delete it.");
    } else if (result.cleared) {
      rememberNote(result.reason);
    } else {
      rememberNote("Not remembered: " + result.reason + ".");
    }
    return result;
  }

  function rememberRestore(fromLink) {
    if (!REMEMBER_STORE) return null;
    var saved = BATCH.rememberLoad(REMEMBER_STORE);
    if (!saved) return null;
    if (saved.problem) {
      rememberNote(saved.problem + " Nothing else on this page is affected.");
      return null;
    }
    var box = $("batch-remember");
    if (box) box.checked = true;
    if (!fromLink && $("batch-input")) $("batch-input").value = saved.text;
    rememberNote("Restored " + saved.characters + " characters of " + saved.source +
      " that you asked this page to remember, saved " + saved.saved_at +
      (saved.cut_from ? " - that is only the first " + saved.cut_from.shown + " of " +
        saved.cut_from.total + " characters of " + saved.cut_from.name +
        ", so the rest of that file is not here" : "") +
      ". Untick the box or press Clear to delete it from this device.");
    return saved;
  }

  function mbText(chars) {
    var n = Number(chars) || 0;
    return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  }

  /* The sentence lives in batch.js, where a test can reach it. */
  function cutPhrase(cut) {
    return BATCH.cutPhrase(cut, READ_LIMIT);
  }

  /* The sentence itself lives in batch.js, where a test can reach it. */
  function setAsidePhrase(stats) {
    return BATCH.setAsidePhrase(stats);
  }

  /* `original` is the case file this render came from, when the page is replaying one. The
     export a visitor downloads has to keep the file's own record: which build collected it and
     what verdict it claimed. Before this, replaying a 1.0.0 case and downloading it produced a
     file that said 1.1.130 had collected it and that the recomputed verdict was the stored one,
     so a re-import could never reproduce the disagreement it started with. */
  function render(ev, verdict, original) {
    var isPartial = !ev.fields.some(function (f) { return f.key.indexOf("lists.") === 0; });
    var card = $("verdict");
    card.hidden = false;
    card.dataset.band = verdict.band;
    /* A run where nothing answered is shown as no answer, not as a band with a zero
       next to it: "no signal" and "0/100" is what a clean indicator looks like too. */
    var noAnswer = !!verdict.no_answer;
    $("band").textContent = noAnswer ? "no answer" : verdict.band.replace("_", " ");
    $("score").textContent = noAnswer ? "\u2014" : verdict.score;
    var noAnswerNote = $("no-answer");
    noAnswerNote.hidden = !noAnswer;
    /* For a hash nothing is asked, so nothing failed: saying every source failed points the
       reader at an empty "Source errors" list and hides the real reason. */
    var hashKind = ["md5", "sha1", "sha256"].indexOf(String(ev.kind || "").toLowerCase()) > -1;
    if (noAnswer) {
      noAnswerNote.textContent = hashKind
        ? "No source was asked for this indicator, so there is no result here. That is not a low " +
          "score and not a clean one: no keyless source covers file hashes, so nothing was queried."
        : "No source answered for this indicator, so there is no result here. " +
          "That is not a low score and not a clean one: every source this page tried failed, and " +
          "each failure is listed below with its reason.";
    }
    $("band-meaning").textContent = verdict.band_meaning;
    $("statement").textContent = SCORE.statement(verdict);
    $("subject").textContent = ev.indicator;
    $("kind").textContent = ev.kind;
    $("collected").textContent = ev.collected_at;
    var partial = $("partial");
    /* The sentence lives in batch.js, where a test can reach it, and it now covers the run's
       own failures as well as the page's structural limits. */
    var partialText = BATCH.partialNote(isPartial, (ev.errors || []).length, ev.kind);
    partial.hidden = !partialText;
    partial.textContent = partialText;
    $("replay-result").hidden = true;

    show("signals-section", true);
    var rows = verdict.signals.map(function (hit) {
      return "<tr><td class='w mono' data-l='weight'>" + hit.weight +
        "</td><td data-l='signal'>" + esc(hit.label) +
        "</td><td class='muted' data-l='detail'>" + esc(hit.detail) +
        "</td><td class='mono' data-l='evidence field'>" + esc(hit.evidence) + "</td></tr>";
    }).join("");
    $("signals").innerHTML = rows;
    $("no-signals").hidden = verdict.signals.length > 0;
    /* With no source answered, "the sources that answered" is nobody, and pointing the
       reader at the "not checked" list points them at the wrong list: the failures are
       the evidence here. */
    $("no-signals").textContent = noAnswer
      ? (hashKind
          ? "No source was asked, so no check was run against real data. This is not a clean bill of health; what was skipped is listed under \"Not checked\"."
          : "No source answered, so no check was run against real data. This is not a clean bill of health; the failures are listed under \"Source errors\".")
      : "No check matched in the sources that answered. That is not a clean bill of health; read the \"not checked\" list.";
    $("signal-count").textContent = verdict.signals.length + " fired of " + SCORE.SIGNALS.length + " checks";

    show("evidence-section", true);
    var basis = verdict.basis || {};
    $("field-count").textContent = ev.fields.length + " fields, " + (basis.fields_with_provenance || 0) + " with full provenance";
    /* A field name is one identifier and must not split mid-token: at 1440 the column is narrow
       enough that "lists.phishing_army" broke as "lists.phishing_a" / "rmy", which reads as a
       rendering fault in the column whose job is to name the field. A <wbr> after each dot lets it
       break where a reader expects an identifier to break, and nowhere else.
       data-l carries each cell's column name into the phone layout, where the five-column
       table becomes one labelled block per row: on a 350px screen the URL and the fetch time
       sat off the right edge behind a sideways scroll, so the two columns a reader needs to
       check the page's own claim were the two they could not see. */
    $("fields").innerHTML = ev.fields.map(function (f) {
      return "<tr><td class='mono' data-l='field'>" + esc(f.key).replace(/\./g, ".<wbr>") + "</td>" +
        "<td class='mono' data-l='value'>" + esc(valueText(f.value)) + "</td>" +
        "<td data-l='source'>" + esc(f.source) + "</td>" +
        "<td class='url' data-l='source url'><a href='" + esc(f.source_url) +
        "' target='_blank' rel='noopener noreferrer' title='" + esc(f.source_url) + "'>" +
        esc(f.source_url) + "</a></td>" +
        "<td class='mono' data-l='fetched (utc)'>" + esc(f.fetched_at) + "</td></tr>";
    }).join("");

    show("notes-section", true);
    $("not-checked").innerHTML = (ev.not_checked || []).map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") ||
      "<li>Nothing was skipped.</li>";
    /* The failure list names the request, not only the service: "RDAP ... HTTP 503" with no
       URL leaves the reader unable to tell which of the two RDAP endpoints failed, and the
       evidence has carried the URL and the time all along. */
    /* The URL used to sit inside the sentence, so it wrapped like prose and broke mid-token
       ("...&expand=iss" / "uer)"). A value belongs on its own line: the sentence says what failed
       and when, and the URL is a value beneath it, one line with an ellipsis and the whole URL in
       its title. The same rule as the evidence table, applied by changing the shape. */
    $("errors").innerHTML = (ev.errors || []).map(function (e) {
      var f = BATCH.failureParts(e);
      var where = f.url ? "<span class='err-url'><a href='" + esc(f.url) +
        "' target='_blank' rel='noopener noreferrer' title='" + esc(f.url) + "'>" +
        esc(f.url) + "</a></span>" : "";
      return "<li>" + esc(f.source) + (f.at ? " at " + esc(f.at) : "") + ": " +
        esc(f.reason) + where + "</li>";
    }).join("");
    $("no-errors").hidden = (ev.errors || []).length > 0;

    current = {
      schema: "ioctrace.case/1",
      tool: (original && original.tool) || { name: "ioctrace", version: VERSION },
      evidence: ev,
      verdict: (original && original.verdict) || verdict
    };
    if (original) {
      current.replayed_by = { name: "ioctrace", version: VERSION };
      current.recomputed = { score: verdict.score, band: verdict.band, signals: verdict.signals };
    }
  }

  async function run(raw) {
    var status = $("status");
    var button = $("run");
    var ticket = ++statusTicket;
    function current() { return ticket === statusTicket; }
    button.disabled = true;
    status.textContent = "collecting...";
    try {
      var ev = await COLLECT.enrich(raw, function (step) {
        if (current()) status.textContent = step + "...";
      });
      var verdict = SCORE.evaluate(ev);
      render(ev, verdict);
      /* A name queried without a leading "www." says so here, the same sentence the list
         path uses, so one page never gives back a different name from the one typed. */
      var typed = ev.as_typed && ev.as_typed !== ev.indicator
        ? " - the input was " + ev.as_typed + "; queried as " + ev.indicator : "";
      if (current()) status.textContent = "done in " + ev.fields.length + " fields, " +
        (ev.errors || []).length + " source errors" + typed;
    } catch (err) {
      if (current()) status.textContent = String(err.message || err);
    } finally {
      if (current()) button.disabled = false;
    }
  }

  function bandClass(band) { return "band-cell band-" + band; }

  function renderBatch(result) {
    lastBatch = result;
    var totals = result.totals;
    $("batch-section").hidden = false;
    $("batch-count").textContent = totals.indicators + " indicators from the input";
    $("batch-summary").textContent = BATCH.statement(totals);
    /* Worst first: with sixty rows the one that matters should not be found by
       scrolling. Ties keep the order the indicators appeared in the file, so the
       table is still traceable back to the input. */
    function rank(row) {
      if (row.status === "done") return row.verdict.score > 0 ? 0 : 1;
      if (row.status === "error") return 2;
      if (row.status === "not_attempted") return 4;
      return 3;
    }
    var display = result.rows.map(function (row, index) { return { row: row, index: index }; });
    display.sort(function (a, b) {
      var ra = rank(a.row), rb = rank(b.row);
      if (ra !== rb) return ra - rb;
      if (a.row.status === "done" && b.row.status === "done") {
        var diff = b.row.verdict.score - a.row.verdict.score;
        if (diff) return diff;
      }
      return a.index - b.index;
    });
    $("batch-rows").innerHTML = display.map(function (entry) {
      var row = entry.row;
      var index = entry.index;
      if (row.status === "not_attempted") {
        return "<tr class='row-skipped'><td class='mono' data-l='indicator'>" + esc(row.indicator) +
          "</td><td data-l='kind'>" + esc(row.kind) + "</td><td class='w mono' data-l='score'>-</td>" +
          "<td colspan='3' class='muted' data-l='status'>not attempted: " + esc(row.reason) +
          "</td><td class='mono' data-l='fields'></td><td class='mono' data-l='line'>" + row.line +
          "</td><td></td></tr>";
      }
      if (row.status === "skipped") {
        return "<tr class='row-skipped'><td class='mono' data-l='indicator'>" + esc(row.indicator) +
          "</td><td data-l='kind'>" + esc(row.kind) + "</td><td class='w mono' data-l='score'>-</td>" +
          "<td colspan='3' class='muted' data-l='status'>not queried: " + esc(row.reason) +
          "</td><td class='mono' data-l='fields'></td><td class='mono' data-l='line'>" + row.line +
          "</td></tr>";
      }
      if (row.status === "error") {
        return "<tr class='row-error'><td class='mono' data-l='indicator'>" + esc(row.indicator) +
          "</td><td data-l='kind'>" + esc(row.kind) + "</td><td class='w mono' data-l='score'>-</td>" +
          "<td colspan='3' class='muted' data-l='status'>could not be queried: " + esc(row.reason) +
          "</td><td class='mono' data-l='fields'></td><td class='mono' data-l='line'>" + row.line +
          "</td><td></td></tr>";
      }
      var v = row.verdict || {};
      var vb = v.basis || {};
      var top = (v.signals && v.signals.length) ? v.signals[0].label : "no signal in the sources that answered";
      return "<tr class='row-done' data-index='" + index + "' tabindex='0' role='button' aria-label='Open the evidence for " +
        esc(row.indicator) + "'><td class='mono' data-l='indicator'>" + esc(row.indicator) +
        "</td><td data-l='kind'>" + esc(row.kind) + "</td><td class='w mono' data-l='score'>" + v.score +
        "</td><td class='" + bandClass(v.band) + "' data-l='band'>" + esc(v.band.replace("_", " ")) +
        "</td><td class='muted' data-l='signals'>" + esc(top) + "</td><td class='mono' data-l='fields'>" + (vb.fields || 0) +
        "</td><td class='mono" + (vb.sources_failed ? " bad" : "") + "' data-l='failed'>" + (vb.sources_failed || 0) +
        "</td><td class='mono' data-l='line'>" + row.line +
        "</td><td><button class='copy' data-index='" + index + "' title='Copy this row as a ticket line'>copy</button></td></tr>";
    }).join("");

    var note = $("batch-note");
    var extra = [];
    var s = result.stats || {};
    /* What the page did with the file is part of the answer: a bound it does not
       name looks the same as a file that held nothing more. */
    if (s.cut) extra.push(cutPhrase(s.cut));
    if (result.capped) extra.push(result.capped + " more indicator(s) in this input have not been queried yet; a press queries at most " + result.limit + " so the free sources are not hammered, and the button above continues where this page stopped.");
    if (result.truncated) extra.push(BATCH.truncatedNote(s));
    /* A row whose indicator lost a leading "www." says so here, so the table never gives
       back a different name from the one the file carried without a word. */
    var normalised = BATCH.normalisedNote(result.rows);
    if (normalised) extra.push(normalised);
    if (s.duplicates) extra.push(s.duplicates + " repeated token(s) were counted once.");
    /* How much of the tool ran, not only how much of the file was read. */
    var coverage = BATCH.coverageNote(result.coverage);
    if (coverage) extra.push(coverage);
    var aside = setAsidePhrase(s);
    if (aside) extra.push(aside);
    note.textContent = extra.join(" ");
    note.hidden = extra.length === 0;
    show("batch-section", true);
  }

  function openBatchRow(index, scroll) {
    if (!lastBatch) return;
    var row = lastBatch.rows[index];
    if (!row || row.status !== "done") return;
    /* A row can say it was scored and carry no evidence - a file from another
       version, or one edited by hand. There is nothing to open, and rendering an
       empty evidence object used to throw and take the whole table down. */
    if (!row.evidence || !row.evidence.fields) {
      var result = $("replay-result");
      result.hidden = false;
      result.className = "replay-result mismatch";
      result.textContent = row.indicator + ": the file carries no evidence for this row, so there is " +
        "nothing to open. The verdict in the table is the one the file stored, not one recomputed here.";
      return;
    }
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
      /* Prefer a row with evidence to open: the point of opening one is to show the
         evidence behind it. A row that carries none is named when its own row is
         clicked, not chosen as the worst. */
      if (!row.evidence || !row.evidence.fields) return;
      if ((row.verdict || {}).score > bestScore) { bestScore = row.verdict.score; best = index; }
    });
    if (best >= 0) openBatchRow(best, false);
  }

  /* The JSON is the record; the CSV is what goes into a ticket or a spreadsheet,
     so it carries the verdict and the reason in the analyst's own columns. */
  /* One line per indicator, in the shape a ticket or a chat message takes. It
     says what the score is, why, how much evidence stands behind it and when it
     was collected - the four things a reader needs to judge it without opening
     the page. */
  function ticketLine(row) {
    if (row.status !== "done") {
      return row.indicator + " (" + row.kind + ") - " +
        (row.status === "skipped" ? "not queried: " : row.status === "not_attempted" ? "not attempted: " : "could not be queried: ") +
        row.reason;
    }
    var v = row.verdict || {};
    var vb = v.basis || {};
    var signals = v.signals || [];
    var top = signals.length ? signals[0].label : "no signal in the sources that answered";
    return row.indicator + " (" + row.kind + ") - " + v.score + "/100 " + String(v.band || "").replace("_", " ").toUpperCase() +
      " - " + (signals.length > 1
        /* A line that says "2 signals:" and then names one reads as a list that lost an entry.
           With more than one, the count introduces the top signal and says so. */
        ? signals.length + " signals, top: " + top
        : signals.length + " signal" + (signals.length === 1 ? "" : "s") + ": " + top) +
      " - " + (vb.fields_with_provenance || 0) + " of " + (vb.fields || 0) + " fields with provenance, " +
      (vb.sources_failed || 0) + " source request" + (vb.sources_failed === 1 ? "" : "s") + " failed" +
      " - collected " + (row.evidence && row.evidence.collected_at ? row.evidence.collected_at : "");
  }

  function copyText(text) {
    var fallback = function () { return legacyCopy(text); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      /* A headless browser, or one where the permission prompt is never answered,
         can leave writeText pending forever; the timeout is what keeps the button
         from saying nothing happened. */
      return Promise.race([
        navigator.clipboard.writeText(text).then(function () { return true; }, fallback),
        new Promise(function (resolve) { setTimeout(function () { resolve(fallback()); }, 700); })
      ]);
    }
    return Promise.resolve(fallback());
  }

  function legacyCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    document.body.removeChild(area);
    return ok;
  }

  /* The list lives in the fragment: never sent to a server, never in a referrer,
     and this page asks no third party for anything before the visitor presses the
     button, so a link does not tell anyone what is in it. */
  /* A file can be missing the band or the score - an older case, a hand-edited one - and a sentence
     built by concatenating the fields reads "stored 0/100 undefined", which is the page showing its own
     variable name to a reader. Both the single-case sentence and the batch note use these. Found on
     30 Dec, in the single case first and in the batch note second. */
  function saidScore(v) {
    return (typeof v === "number" && isFinite(v)) ? v + "/100" : "no score in the file";
  }
  function saidBand(v) {
    return (typeof v === "string" && v) ? v : "no band in the file";
  }

  function permalinkFor(text) {
    return location.origin + location.pathname + EXTRACT.hashFor(text);
  }

  function downloadCsv() {
    if (!lastBatch) return;
    /* The CSV is built in batch.js so the neutralisation is testable without a
       browser, and the count is said out loud here: a value that comes back with a
       leading quote is the page protecting the reader, not the page editing them. */
    var csv = BATCH.csvLines(lastBatch);
    var blob = new Blob([csv.lines.join("\n") + "\n"], { type: "text/csv" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "ioctrace-batch-" + lastBatch.collected_at.replace(/[^0-9]/g, "").slice(0, 14) + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    /* A CSV is read away from this page, so the download says what the `input` column
       means rather than leaving the reader to infer it from rows that look complete. */
    var input = BATCH.inputCompleteness(lastBatch);
    var partial = input === "whole" ? "" :
      " The input column on every row says this export covers part of the input (" + input +
      "), so it does not list everything that was in the file or list.";
    $("batch-status").textContent = (csv.neutralised
      ? "CSV downloaded: " + csv.neutralised + " row(s) began with =, +, - or @ and carry a leading quote in the " +
        "indicator column, so a spreadsheet shows them as text instead of running them; the last column says which, " +
        "and the JSON download keeps the value exactly as it was."
      : "CSV downloaded: no cell began with a character a spreadsheet would run.") + partial;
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

  async function runBatch(text, sourceName, offset, cut, encoding) {
    var status = $("batch-status");
    var button = $("batch-run");
    var start = offset || 0;
    var ticket = ++runTicket;
    function mine() { return ticket === runTicket; }
    /* The box can show less than the file held, so the list that is remembered is
       the text being analysed, named after where it came from. */
    if (!start) rememberNow(text, sourceName || "the pasted list");
    var extracted = EXTRACT.fromText(text, { limit: 10, offset: start });
    if (!extracted.items.length) {
      var aside = setAsidePhrase(extracted.stats);
      status.textContent = start
        ? "That is every indicator in this input; there is no next page."
        : BATCH.nothingFoundNote({
            sourceName: sourceName,
            cutText: cut ? (cut.edge === "display" ? BATCH.displayCutPhrase(cut) : cutPhrase(cut)) : "",
            stats: extracted.stats,
            asideText: aside
          });
      if (!start) show("batch-section", false);
      return;
    }
    button.disabled = true;
    var queried = extracted.items.filter(function (item) { return !item.skip_reason; }).length;
    status.textContent = "found " + extracted.items.length + " entries, " + queried + " to query in " +
      (sourceName || "the pasted list");
    try {
      var result = await BATCH.run(extracted.items, {
        version: VERSION,
        enrich: COLLECT.enrich,
        evaluate: SCORE.evaluate,
        onProgress: function (done, total, row) {
          if (!mine()) return;
          clearInterval(waitTimer);
          status.textContent = "querying " + done + "/" + total + ": " + row.indicator +
            (row.status === "skipped" ? " (skipped)" : "") +
            (row.status === "not_attempted" ? " (not attempted: out of time)" : "");
        },
        /* A throttle pause is shown as a pause with its reason and a countdown, so
           the page reads as waiting rather than hung. */
        enrichOptions: {
          /* One object for every indicator in this run: a source that refuses once is not
             asked again for the rest of it, and each row says so. */
          refusals: {},
          onWait: function (ms, url, httpStatus) {
            if (!mine()) return;
            var host = "";
            try { host = new URL(url).host; } catch (err) { host = url; }
            var until = Date.now() + ms;
            status.textContent = host + " answered HTTP " + httpStatus +
              " (throttled); retrying in " + (ms / 1000).toFixed(1) + " s";
            clearInterval(waitTimer);
            waitTimer = setInterval(function () {
              var left = Math.max(0, until - Date.now());
              if (left <= 0) { clearInterval(waitTimer); return; }
              status.textContent = host + " answered HTTP " + httpStatus +
                " (throttled); retrying in " + (left / 1000).toFixed(1) + " s";
            }, 200);
          }
        },
        budgetMs: 90000,
        shouldStop: function () { return !mine(); }
      });
      /* A newer run owns the page now. Its rows are the ones on screen and in the
         download; this run's are dropped rather than mixed into them. */
      if (!mine()) return;
      /* Pages accumulate: a second press adds its rows to the first one's and the
         summary is recomputed over all of them, so the table always describes the
         whole file read so far rather than the last press. */
      if (!start || !batchState) batchState = { rows: [], text: text, sourceName: sourceName, offset: 0, cut: cut || null, encoding: encoding || null };
      if (cut) batchState.cut = cut;
      if (encoding) batchState.encoding = encoding;
      batchState.rows = batchState.rows.concat(result.rows);
      batchState.offset = start + result.totals.queried;
      batchState.text = text;
      batchState.sourceName = sourceName;
      var stats = {};
      Object.keys(extracted.stats).forEach(function (k) { stats[k] = extracted.stats[k]; });
      if (batchState.cut) stats.cut = batchState.cut;
      if (batchState.encoding) stats.encoding = batchState.encoding;
      var combined = {
        schema: result.schema,
        tool: result.tool,
        collected_at: result.collected_at,
        rows: batchState.rows,
        totals: BATCH.total(batchState.rows),
        capped: extracted.stats.remaining,
        limit: extracted.limit,
        truncated: extracted.stats.lines_scanned < extracted.stats.lines,
        coverage: "sources-" + COLLECT.WEB_COVERAGE.read + "-of-" + COLLECT.WEB_COVERAGE.total,
        stats: stats
      };
      renderBatch(combined);
      if (!start) openWorstRow(combined);
      var next = $("batch-next");
      next.hidden = !(extracted.stats.remaining > 0);
      next.textContent = "Query the next " + Math.min(extracted.limit, extracted.stats.remaining);
      /* The wording lives in batch.js so it can be tested; see batchStatus(). */
      /* batchStatus ends without a full stop, so the press sentence starts one: two
         sentences run together read as one long one, which is how it looked on the page. */
      var statusText = BATCH.batchStatus(combined.totals, extracted.stats.remaining);
      if (cut && cut.edge === "display") {
        statusText += (/[.!?]$/.test(statusText) ? " " : ". ") + BATCH.displayCutPhrase(cut);
      }
      status.textContent = statusText;
    } catch (err) {
      if (mine()) status.textContent = String((err && err.message) || err);
    } finally {
      /* The button belongs to the newest run: a stale run finishing first must not
         re-enable it while another is still querying. */
      if (mine()) button.disabled = false;
    }
  }

  /* Replay a saved batch: the only thing this path may use is the file. It calls
     no collector, reads no clock and touches no network - every verdict here is
     recomputed from the evidence the file carries, and compared with the verdict
     the file stored. A mismatch is reported, not smoothed over. */
  function replayBatch(payload) {
    if (payload && payload.schema === "ioctrace.case/1") {
      throw new Error("this is a single-indicator case file (ioctrace.case/1), not a batch file; it replays in the single-indicator replay, not here");
    }
    if (!payload || payload.schema !== "ioctrace.batch/1") {
      /* The single-case path names the schema it found and the one it expects; this one named only
         the expected one, so a reader with a newer file was told what a batch should be and not
         what their file was. */
      throw new Error("has schema " + JSON.stringify(payload && payload.schema) +
                      "; a batch file is ioctrace.batch/1");
    }
    /* The comparison lives in batch.js so it can be tested without a browser. */
    var replayed = BATCH.replayRows(payload.rows, SCORE.evaluate);
    var rows = replayed.rows;
    var combined = {
      schema: payload.schema,
      tool: payload.tool,
      /* The file says which build collected it; this says which build read it back, the same way
         the single-case export does. Without it a batch a newer build replayed is indistinguishable
         from one it collected, and the two exports disagreed about what a replay records. */
      replayed_by: { name: "ioctrace", version: VERSION },
      collected_at: payload.collected_at,
      rows: rows,
      totals: BATCH.total(rows),
      capped: 0,
      limit: 0,
      truncated: false,
      /* A replayed batch queried nothing: the rows are recomputed from the file. Saying
         that is better than an empty cell, which reads as "nothing to report". */
      coverage: "replay-no-collector-run",
      stats: { duplicates: 0, lines_scanned: 0, lines: 0 }
    };
    renderBatch(combined);
    /* Open the worst row so the evidence table is on screen: the claim being
       checked is that every field still renders from the saved file, with the
       fetch time it was collected at. */
    openWorstRow(combined);
    /* Named, both kinds: a row that recomputed to a different answer, and a row that
       could not be recomputed at all because the file carries no evidence for it. The
       second used to be counted in the denominator and named nowhere. */
    /* Three outcomes, named separately: the verdict reproduced exactly; it reproduced
       with the signals presented in a different order (a real difference, since signals
       are listed by weight, but not a wrong answer); or it did not reproduce at all. A
       row that could not be compared is the fourth, and it is named with its reason. */
    var reordered = (replayed.reordered || []).map(function (r) {
      return r.indicator + " (same verdict " + r.replay.again.score + "/" + r.replay.again.band +
        ", stored order " + r.replay.stored.order.join(" then ") +
        ", recomputed order " + r.replay.again.order.join(" then ") + ")";
    });
    var named = replayed.differing.map(function (r) {
      return r.indicator + " (stored " + saidScore(r.replay.stored.score) + " " +
        saidBand(r.replay.stored.band) + ", recomputed " + saidScore(r.replay.again.score) + " " +
        saidBand(r.replay.again.band) + ")";
    }).concat(replayed.missing.map(function (r) {
      return r.indicator + " (" + (r.replay.reason || "the row could not be recomputed") +
        ", so nothing was compared; the verdict shown is the one the file stored)";
    }));
    $("batch-status").textContent = "replay: " + replayed.same + " of " + replayed.scored +
      " scored row(s) recomputed to the identical score, band and signal list from the saved evidence" +
      (reordered.length ? "; " + reordered.length + " came back with the same verdict and the signals " +
        "in a different order" : "") +
      (named.length ? "; " + named.length + " did not reproduce, and " + (named.length === 1 ? "is" : "are") +
        " named below" : "") +
      ". No network was used." + BATCH.replayBuildNote(payload.tool, VERSION);
    var note = $("batch-note");
    note.hidden = false;
    note.textContent = (named.length || reordered.length)
      ? [reordered.length ? "Rows whose verdict reproduced with the signals in a different order: " +
          reordered.join("; ") + "." : "",
         named.length ? "Rows that did not replay identically: " + named.join("; ") + "." : ""]
        .filter(Boolean).join(" ")
      : "Every scored row replayed from the evidence in this file alone, with the fetch times the file records. Nothing was fetched to produce this view. Replay shows the verdict follows from this file's evidence; it does not show the file came from a real fetch - a file edited consistently would replay identically.";
    return combined;
  }

  function readFile(file) {
    var status = $("batch-status");
    status.textContent = "reading " + file.name + "...";
    var reader = new FileReader();
    reader.onload = function () {
      /* The whole file is what gets read. The box below shows the first 20 KB
         because it is a display, not the input: cutting the text before the
         extractor ever saw it is how a 500 KB log used to look like a file with
         three indicators in it. */
      var decoded = EXTRACT.decodeText(new Uint8Array(reader.result || new ArrayBuffer(0)));
      var whole = EXTRACT.wholeText(decoded.text, READ_LIMIT);
      var kb = Math.max(1, Math.round(file.size / 1024));
      /* Reading a file as UTF-8 when it is not UTF-8 does not fail: it produces
         replacement characters and NULs, the extractor finds nothing, and the page
         would say "no indicator found" about a file full of them. The encoding and
         every undecodable byte are named instead. */
      var encodingNote = "";
      if (decoded.encoding !== "utf-8") {
        encodingNote = " - read as " + decoded.encoding.toUpperCase() + ", because the file starts with that byte-order mark";
      }
      if (decoded.replaced) {
        encodingNote += " - " + decoded.replaced + " character(s) could not be decoded, so indicators inside them are missing from this run";
      }
      if (decoded.nuls) {
        encodingNote += " - the file holds " + decoded.nuls + " NUL character(s), so it is probably UTF-16 saved without a byte-order mark and was read as UTF-8; save it as UTF-8 and load it again";
      }
      /* The label says how much of the file the page actually reads: the whole of it under
         the read bound, and the bound itself when the file is over it. */
      $("batch-name").textContent =
        BATCH.fileLabel(file.name, kb, whole.text.length, whole.cut, SHOW_LIMIT) + encodingNote;
      $("batch-input").value = whole.text.length > SHOW_LIMIT ? whole.text.slice(0, SHOW_LIMIT) : whole.text;
      /* The encoding facts are said on the name line; they belong in the export too, or a
         reader of the file cannot tell a clean decode from one that lost characters. */
      encoding = { encoding: decoded.encoding, replaced: decoded.replaced || 0, nuls: decoded.nuls || 0 };
      boxCutFrom = whole.text.length > SHOW_LIMIT
        ? { name: file.name, shown: SHOW_LIMIT, total: whole.text.length,
            label: $("batch-name").textContent } : null;
      runBatch(whole.text, file.name, 0, whole.cut, encoding);
    };
    reader.onerror = function () {
      status.textContent = "could not read " + file.name + ": " + (reader.error && reader.error.message);
    };
    /* The bytes, not a UTF-8 guess: the decoder below needs the byte-order mark
       and the undecodable bytes, and readAsText hides both. */
    reader.readAsArrayBuffer(file);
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
        /* The bytes, decoded by their own byte-order mark, so a case file saved as
           UTF-16 is read rather than reported as corrupt. */
        var read = EXTRACT.readJson(new Uint8Array(reader.result || new ArrayBuffer(0)));
        if (read.problem) throw new Error(read.problem);
        var payload = read.payload;
        if (payload.schema === "ioctrace.batch/1") {
          throw new Error("this is a batch file (ioctrace.batch/1), not a single-indicator case file; it replays in \"Replay a saved batch\", not here");
        }
        /* The command line names the schema it found and the one it expects; a page that says
           only "not an IOCTrace case file" leaves the reader with a file and no next step. */
        if (payload.schema !== "ioctrace.case/1") {
          throw new Error("has schema " + JSON.stringify(payload.schema) +
                          "; a case file is ioctrace.case/1");
        }
        var ev = payload.evidence;
        if (!ev || typeof ev !== "object" || Array.isArray(ev)) {
          throw new Error("this file has no evidence object, so there is nothing to replay");
        }
        var stored = payload.verdict || {};
        var again = SCORE.evaluate(ev);
        /* The same three outcomes the batch replay reports: reproduced, reproduced with
           the signals in a different order, or not reproduced. */
        var compared = BATCH.compareVerdict(stored, again);
        var fields = (ev.fields || []).length;
        result.className = "replay-result " + (compared.same || compared.reordered ? "match" : "mismatch");
        /* Which build collected the file matters to what a match means, so it goes on every
           outcome, not only a failure. */
        var buildNote = BATCH.replayBuildNote(payload.tool, VERSION);
        result.textContent = compared.same
          ? "Replay matched: stored " + saidScore(stored.score) + " " + saidBand(stored.band) + ", recomputed " + saidScore(again.score) + " " + saidBand(again.band) + " from " + fields + " saved fields, no network used." + buildNote
          : compared.reordered
            ? "Replay matched the verdict with the signals in a different order: stored " + saidScore(stored.score) + " " + saidBand(stored.band) +
              " (" + compared.storedOrder.join(" then ") + "), recomputed " + saidScore(again.score) + " " + saidBand(again.band) +
              " (" + compared.againOrder.join(" then ") + ") from " + fields + " saved fields, no network used." + buildNote
            : "Replay MISMATCH: stored " + saidScore(stored.score) + " " + saidBand(stored.band) + ", recomputed " + saidScore(again.score) + " " + saidBand(again.band) + "." + buildNote;
        render(ev, again, payload);
        $("replay-result").hidden = false;
      } catch (err) {
        /* A file that could not be read is not a verdict that did not match: the reader's next
           step is to look at the file, not at the evidence. The class says which it was. */
        result.className = "replay-result error";
        result.textContent = "Could not replay: " + err.message;
      }
    };
    reader.readAsArrayBuffer(file);
  }

  /* The CSV text, the batch JSON and the rendered order are reachable from outside so a
     check can read them without a download: `window.IOCTRACE_UI.csvText()`, `batchJson()`
     and `caseJson()`. The JSON ones matter because the export is the record a replay and a
     ticket rest on, and a check that cannot read it can only read the code that builds it. */
  window.IOCTRACE_UI = {
    csvText: function () { return lastBatch ? BATCH.csvLines(lastBatch).lines.join("\n") + "\n" : ""; },
    batchJson: function () { return lastBatch ? JSON.stringify(lastBatch, null, 2) + "\n" : ""; },
    caseJson: function () { return current ? JSON.stringify(current, null, 2) + "\n" : ""; },
    ticketLines: function () { return lastBatch ? lastBatch.rows.map(ticketLine) : []; },
    replayBatch: replayBatch,
    permalinkFor: permalinkFor,
    order: function () {
      return Array.prototype.map.call(document.querySelectorAll("#batch-rows tr"), function (tr) {
        return tr.children[0].textContent + " " + (tr.children[3] ? tr.children[3].textContent : "");
      });
    }
  };

  document.addEventListener("DOMContentLoaded", function () {
    /* An old page still gets its controls bound: what exists keeps working, and
       the banner above it says why the page looks different from the docs. */
    checkMarkup();
    /* A shared link fills the box and says so; it does not run on its own, because
       running queries third-party sources and the visitor should choose that. */
    var link = EXTRACT.listFromHash(location.hash);
    var fromLink = link.text;
    if ($("batch-remember")) {
      if (!REMEMBER_STORE) {
        $("batch-remember").disabled = true;
        rememberNote("This browser gives the page no storage (private mode, or storage blocked), so a list cannot be remembered here. Everything else on this page works as usual.");
      } else {
        rememberRestore(fromLink);
      }
    }
    if (fromLink && $("batch-input")) {
      $("batch-input").value = fromLink;
      $("link-note").hidden = false;
      $("batch-status").textContent = "loaded " +
        fromLink.split("\n").filter(function (l) { return l.trim(); }).length +
        " line(s) from the link in the address bar; press Analyse list to query them";
    }
    if (link.problem) $("batch-status").textContent = link.problem;
    if ($("version")) $("version").textContent = "ioctrace " + VERSION;
    on("run", "click", function () {
      var value = $("indicator").value.trim();
      if (value) run(value);
    });
    on("indicator", "keydown", function (event) {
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
        var ticket = ++statusTicket;
        function current() { return ticket === statusTicket; }
        $("status").textContent = "loading captured case " + chip.dataset.case + "...";
        try {
          var resp = await fetch(chip.dataset.case);
          if (!resp.ok) throw new Error("HTTP " + resp.status);
          var payload = await resp.json();
          var verdict = SCORE.evaluate(payload.evidence);
          render(payload.evidence, verdict);
          if (current()) $("status").textContent = "captured case: " + payload.evidence.indicator + " (" + payload.evidence.collected_at + ")";
        } catch (err) {
          if (current()) $("status").textContent = "could not load the captured case: " + err.message;
        }
      });
    });
    on("download", "click", download);
    on("replay", "change", function (event) {
      if (event.target.files && event.target.files[0]) replay(event.target.files[0]);
    });

    on("batch-run", "click", function () {
      var text = $("batch-input").value;
      /* The box holds only the first 20,000 characters of a bigger file, so this press
         reads the box and not the file. That is a cut, and it goes into the run the same
         way a file read's cut does: the note below the name says it on the page, and the
         cut says it in the exported CSV and JSON, where the page's note cannot follow. */
      var cut = null;
      var sourceName = "the pasted list";
      var enc = null;
      if (boxCutFrom && text.length >= boxCutFrom.shown) {
        $("batch-name").textContent = boxCutFrom.label + " - " +
          BATCH.boxScanNote(boxCutFrom.name, boxCutFrom.shown, boxCutFrom.total);
        cut = BATCH.displayCut(boxCutFrom, text);
        sourceName = boxCutFrom.name;
        enc = encoding;
      }
      if (text.trim()) runBatch(text, sourceName, 0, cut, enc);
      else $("batch-status").textContent = "Paste a list or choose a file first.";
    });
    on("batch-clear", "click", function () {
      if ($("batch-remember")) $("batch-remember").checked = false;
      var gone = BATCH.rememberForget(REMEMBER_STORE);
      rememberNote(gone.removed ? "Deleted the remembered list from this device." : gone.reason + ".");
      $("batch-input").value = "";
      boxCutFrom = null;
      encoding = null;
      $("batch-name").textContent = "";
      $("batch-file").value = "";
      $("batch-status").textContent = "";
      $("batch-section").hidden = true;
      $("batch-next").hidden = true;
      lastBatch = null;
      batchState = null;
    });
    on("batch-remember", "change", function () {
      if (!rememberTicked()) {
        var gone = BATCH.rememberForget(REMEMBER_STORE);
        rememberNote(gone.removed ? "Deleted the remembered list from this device." : gone.reason + ".");
        return;
      }
      rememberNow($("batch-input").value, "the list in the box");
    });
    var rememberTimer = null;
    on("batch-input", "input", function () {
      /* The box is the reader's own text now, not the display of a file, and it was not
         decoded by this page. */
      boxCutFrom = null;
      encoding = null;
      if (!rememberTicked()) return;
      if (rememberTimer) clearTimeout(rememberTimer);
      rememberTimer = setTimeout(function () {
        rememberNow($("batch-input").value, "the list in the box");
      }, 800);
    });
    on("batch-file", "change", function (event) {
      if (event.target.files && event.target.files[0]) readFile(event.target.files[0]);
    });
    on("batch-replay", "change", function (event) {
      var file = event.target.files && event.target.files[0];
      if (!file) return;
      var reader = new FileReader();
      reader.onload = function () {
        try {
          var read = EXTRACT.readJson(new Uint8Array(reader.result || new ArrayBuffer(0)));
          if (read.problem) throw new Error(read.problem);
          $("batch-status").className = "status";
          replayBatch(read.payload);
          $("batch-name").textContent = file.name + " (replayed, no network)" +
            (read.decoded.encoding !== "utf-8" ? " - read as " + read.decoded.encoding.toUpperCase() : "");
        } catch (err) {
          /* A file that could not be read is not a batch that replayed with a difference: the
             status line carries the class so a reader and a check can tell the two apart, the
             same way the single-case result does. */
          $("batch-status").className = "status error";
          $("batch-status").textContent = "could not replay " + file.name + ": " + String(err.message || err);
        }
      };
      reader.onerror = function () {
        $("batch-status").textContent = "could not read " + file.name + " (" + ((reader.error && reader.error.message) || "no reason given") + ")";
      };
      reader.readAsArrayBuffer(file);
    });
    on("batch-download", "click", downloadBatch);
    on("batch-csv", "click", downloadCsv);
    on("batch-link", "click", function () {
      var text = $("batch-input").value.trim();
      var note = $("link-note");
      if (!text) {
        $("batch-status").textContent = "Paste a list first; a permalink carries the list, not a result.";
        return;
      }
      var link = permalinkFor(text);
      var box = $("link-box");
      /* The link is shown in a box whether or not the clipboard accepted it, so a
         blocked copy leaves the visitor with the link rather than an instruction
         that is not true. */
      box.value = link;
      box.hidden = false;
      box.focus();
      box.select();
      copyText(link).then(function (ok) {
        note.hidden = false;
        $("batch-status").textContent = ok
          ? "permalink copied: " + text.split("\n").filter(function (l) { return l.trim(); }).length + " line(s) of the list, in the fragment"
          : "the browser blocked the clipboard; the permalink is selected in the box, copy it from there";
      });
    });
    on("batch-next", "click", function () {
      if (batchState) runBatch(batchState.text, batchState.sourceName, batchState.offset);
    });
    on("batch-rows", "click", function (event) {
      var copy = event.target.closest("button.copy");
      if (copy) {
        event.stopPropagation();
        var row = lastBatch && lastBatch.rows[parseInt(copy.dataset.index, 10)];
        if (!row) return;
        copyText(ticketLine(row)).then(function (ok) {
          /* "press ctrl+c" would be a lie when nothing was selected; a blocked
             copy says it was blocked and the row is one click from its evidence. */
          copy.textContent = ok ? "copied" : "copy blocked";
          setTimeout(function () { copy.textContent = "copy"; }, 1600);
        });
        return;
      }
      var tr = event.target.closest("tr.row-done");
      if (tr) openBatchRow(parseInt(tr.dataset.index, 10));
    });
    on("batch-rows", "keydown", function (event) {
      if (event.key !== "Enter" && event.key !== " ") return;
      var tr = event.target.closest("tr.row-done");
      if (tr) { event.preventDefault(); openBatchRow(parseInt(tr.dataset.index, 10)); }
    });
    /* "Use now" from the landing page lands here with ?run=1: the click was the request,
       so the run starts on arrival rather than waiting for a second press. */
    var entry = BATCH.entryRun(location.search);
    if (entry && $("indicator")) {
      $("indicator").value = entry;
      run(entry);
    }

    var card = $("batch-card");
    if (card) {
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
    }
  });
})();
