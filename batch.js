/* Run the same collectors and the same scorer over a list of indicators, one at
   a time, and total up what came back. Sequential on purpose: the keyless
   sources are free and shared, and a page that fires twenty parallel lookups at
   them is the reason free sources start refusing browsers. */
(function (root) {
  "use strict";

  var FLAGGED = ["suspicious", "high", "critical"];
  var DEFAULT_PAUSE_MS = 700;
  var DEFAULT_BUDGET_MS = 90000;

  /* A visitor's indicator list is their working material, and a reload that loses
     it looks exactly like a page that never had it. Remembering is therefore
     opt-in, capped, and every outcome is named: stored with the time and the
     character count, refused with the reason and both numbers, restored, deleted.
     Nothing is written unless the page asks, and the page asks only when the
     visitor ticks the box. */
  var REMEMBER_KEY = "ioctrace.batch.input/1";
  var REMEMBER_LIMIT = 100000;
  var REMEMBER_SCHEMA = "ioctrace.remember/1";

  function rememberSave(store, text, source, cutFrom) {
    if (!store) {
      return { saved: false, reason: "this browser gives the page no storage, so the list cannot be remembered here" };
    }
    var value = String(text == null ? "" : text);
    if (!value.trim()) {
      rememberForget(store);
      return { saved: false, cleared: true, reason: "there is nothing to remember, so any list saved on this device was deleted" };
    }
    /* Over the cap the list is refused, not cut down: a stored copy that is
       quietly shorter than the list it claims to be is the silent loss this
       whole file exists to avoid. */
    if (value.length > REMEMBER_LIMIT) {
      return { saved: false, reason: "the list is " + value.length + " characters, over the " +
        REMEMBER_LIMIT + "-character limit for remembering it, so nothing was stored and nothing was cut" };
    }
    var record = {
      schema: REMEMBER_SCHEMA,
      saved_at: now(),
      characters: value.length,
      source: source || "the pasted list",
      /* A list remembered out of a box that held only the first 20,000 characters of a
         bigger file is a shorter list than the file, and the restore has to say so: the
         page's own rule is that a stored copy quietly shorter than what it claims to be
         is the silent loss this file exists to avoid. */
      cut_from: cutFrom ? { name: cutFrom.name, shown: cutFrom.shown, total: cutFrom.total } : null,
      text: value
    };
    try {
      store.setItem(REMEMBER_KEY, JSON.stringify(record));
    } catch (err) {
      return { saved: false, reason: "this browser refused to store the list (" + String((err && err.message) || err) + ")" };
    }
    return { saved: true, characters: record.characters, saved_at: record.saved_at, source: record.source,
             cut_from: record.cut_from };
  }

  function rememberLoad(store) {
    if (!store) return null;
    var raw;
    try {
      raw = store.getItem(REMEMBER_KEY);
    } catch (err) {
      return { problem: "this browser refused to read its own storage (" + String((err && err.message) || err) + "), so no list was restored" };
    }
    if (raw === null || raw === undefined || raw === "") return null;
    var record;
    try {
      record = JSON.parse(raw);
    } catch (err) {
      rememberForget(store);
      return { problem: "the list saved on this device was not readable, so it was deleted rather than half-restored" };
    }
    if (!record || record.schema !== REMEMBER_SCHEMA || typeof record.text !== "string") {
      rememberForget(store);
      return { problem: "the list saved on this device came from an older version of this page, so it was deleted rather than guessed at" };
    }
    return {
      text: record.text,
      saved_at: record.saved_at || "an unrecorded time",
      source: record.source || "the pasted list",
      cut_from: record.cut_from || null,
      characters: typeof record.characters === "number" ? record.characters : record.text.length
    };
  }

  function rememberForget(store) {
    if (!store) return { removed: false, reason: "this browser gives the page no storage, so there was nothing stored to delete" };
    try {
      store.removeItem(REMEMBER_KEY);
    } catch (err) {
      return { removed: false, reason: "this browser refused to delete the saved list (" + String((err && err.message) || err) + ")" };
    }
    return { removed: true };
  }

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
      var v = row.verdict || {};
      var b = v.basis || {};
      if (t.bands[v.band] !== undefined) t.bands[v.band]++;
      if (FLAGGED.indexOf(v.band) > -1) t.flagged++;
      if (v.band === "no_signal") t.no_signal++;
      t.fields += b.fields || 0;
      t.fields_with_provenance += b.fields_with_provenance || 0;
      t.sources_answered += b.sources_answered || 0;
      t.signals_fired += b.signals_fired || 0;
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
      /* A caller can abandon a run it no longer wants: a second file chosen while the
         first is still querying leaves the older run with nothing to show, and its rows
         would be mixed into the newer batch. Stopping here, before the next indicator,
         also stops asking free keyless sources for lookups whose rows will be thrown
         away. What the run did so far is returned as it is. */
      if (typeof opts.shouldStop === "function" && opts.shouldStop()) break;
      var item = items[i];
      var row = {
        indicator: item.value,
        kind: item.kind,
        host: item.host || "",
        as_typed: item.as_typed || null,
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
      /* The version travels with the file. A single case file has always carried it, and
         the batch file did not, so a downloaded batch could not say which build produced it
         and its replay could not say which build was reading it. Empty when the caller does
         not pass one, and the replay note names that rather than guessing. */
      tool: { name: "ioctrace", surface: "web", version: String(opts.version || "") },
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

  /* The line above the batch table. It lives here rather than inline in the page so the
     numbers a reader sees first can be tested: an input where nothing could be queried
     used to read "0 queried so far, 0 suspicious or worse, 0 could not be queried" with
     seven skipped rows sitting underneath it. */
  function batchStatus(totals, remaining) {
    return "done: " + totals.queried + " queried so far, " + totals.flagged +
      " suspicious or worse, " + totals.errors + " could not be queried" +
      (totals.skipped ? ", " + totals.skipped + " skipped before querying" : "") +
      (remaining ? ", " + remaining + " still to query" : "");
  }

  /* What the page says when a list had more lines than it read. The sentence lives here
     so it can be tested: the bound is 20,000 lines, and a bound nobody is told about looks
     exactly like a file that held nothing more. */
  function truncatedNote(stats) {
    var s = stats || {};
    return "This input has more than " + s.lines_scanned + " lines; the page reads the first " +
      s.lines_scanned + " so a long log cannot stall the tab, and the lines after that were " +
      "not read. Split the file and load the rest as another file.";
  }

  /* What the page read and did not query, said out loud. Without this, a file of email
     addresses and file paths produced "no indicator found", which is true and useless: the
     reader cannot tell an empty file from one this tool does not cover. It lived inline in
     app.js, where no test could reach the singular/plural it kept getting wrong ("1 other
     token that are not an address"). */
  function setAsidePhrase(stats) {
    var s = (stats && stats.set_aside) || {};
    var examples = (stats && stats.set_aside_examples) || {};
    /* A count says something in the file was not queried and leaves the reader to find it.
       The extractor keeps up to three of each kind, so the sentence can name them: the
       analyst's own token, shown back, is the difference between "20 other tokens" and
       "these three, and 17 more". */
    var exampleChars = ASIDE_CHARS;
    function shown(kind) {
      var list = examples[kind] || [];
      /* A count with no example reads as a page that lost them. The extractor keeps an
         example only when it fits its own bound, so a longer token arrives here as a number
         and nothing else - say why rather than leave the reader wondering whether the thing
         they are looking for is one of them. */
      if (!list.length) {
        return (s[kind] ? " (no example shown: each was longer than " + exampleChars + " characters)" : "");
      }
      return " - for example " + list.map(function (t) { return "'" + t + "'"; }).join(", ");
    }
    var parts = [];
    if (s.email) parts.push(s.email + " email address" + (s.email === 1 ? "" : "es") +
      " (mailboxes are not enriched by this tool)" + shown("email"));
    if (s.idn) parts.push(s.idn + " internationalised domain name" + (s.idn === 1 ? "" : "s") + shown("idn"));
    if (s["long-label"]) parts.push(s["long-label"].toLocaleString() + " name" +
      (s["long-label"] === 1 ? "" : "s") + " with a label longer than 63 characters, which DNS " +
      "does not allow" + shown("long-label"));
    if (s["long-name"]) parts.push(s["long-name"].toLocaleString() + " name" +
      (s["long-name"] === 1 ? " is" : "s are") + " longer than the 253 characters DNS allows" +
      shown("long-name"));
    if (s.other) parts.push(s.other.toLocaleString() + " other token" + (s.other === 1 ? "" : "s") +
      (s.other === 1 ? " that is not an address, a name, a URL or a hash"
                     : " that are not an address, a name, a URL or a hash") + shown("other"));
    if (!parts.length) return "";
    return "Set aside and not queried: " + parts.join("; ") + ".";
  }

  /* The rows whose indicator was normalised before it was queried, said out loud. Dropping
     "www." is the right thing to do with a host and the wrong thing to do silently: the
     analyst's file said one name and the report would give back another. */
  function normalisedNote(rows, limit) {
    var cap = typeof limit === "number" ? limit : 3;
    var changed = (rows || []).filter(function (row) { return row && row.as_typed; });
    if (!changed.length) return "";
    var examples = changed.slice(0, cap).map(function (row) {
      return row.as_typed + " -> " + row.indicator;
    }).join(", ");
    return changed.length + " indicator" + (changed.length === 1 ? " was" : "s were") +
      " queried without a leading \"www.\": " + examples +
      (changed.length > cap ? ", and " + (changed.length - cap) + " more" : "") + ".";
  }

  /* What the page says when the box holds a cut-down display of a file and the reader
     presses "Analyse list". The box shows the first 20,000 characters of a big file, so a
     press scans that much and no more - while the file name line above it says the page
     reads the whole file. That sentence is true of the file load and false of this press,
     and a reader who does not notice scans a fraction of their log and is told nothing. */
  function boxScanNote(name, shownChars, totalChars) {
    return "the box holds the first " + shownChars + " of " + totalChars + " characters of " +
      name + ", so this press scanned only what is in the box; choose the file again to scan all of it.";
  }

  /* The landing page's "Use now" lands on the console, and the visitor has already asked
     for a run by clicking it. The console read nothing from the address bar, so it opened
     cold and waited for a second press: opened from the landing page and watched for nine
     seconds, it said READY with an empty box and no result. `entryRun` returns the
     indicator to run on arrival, and "" when the page was opened without asking for one.
     The default is the address the landing page's own example runs. */
  function entryRun(search) {
    var query = String(search == null ? "" : search).replace(/^\?/, "");
    var params = {};
    query.split("&").forEach(function (pair) {
      if (!pair) return;
      var parts = pair.split("=");
      var key = parts[0];
      var value = parts[1] || "";
      try {
        params[decodeURIComponent(key)] = decodeURIComponent(value);
      } catch (err) {
        params[key] = value;
      }
    });
    if (params.run !== "1") return "";
    var wanted = String(params.i || "").trim();
    return wanted || "8.8.8.8";
  }

  /* The line above the batch box names the file and says how much of it the page reads.
     Under the read bound that is the whole file. Over it the page stops at the bound, and
     a label that still said "the page reads the whole file" was a claim a reader could
     not check - watched on the live page, a 2.2 MB log said exactly that while the status
     line below it said the page had read 1.9 MB and stopped at line 51613. The label now
     names the bound it stopped at, in the same words the status line uses. */
  function fileLabel(name, kb, textChars, cut, shownChars) {
    var shown = typeof shownChars === "number" ? shownChars : 20000;
    var out = name + " (" + kb + " KB)";
    if (cut) {
      /* A file with no line break and no space in its first read bound is not read at all:
         the cut lands on nothing, because half a token would be a plausible wrong
         indicator. "the first 0 characters ... up to line 0" was true and read as a bug. */
      if (!cut.kept_chars) {
        return out + " - the box below shows the first " + Math.round(shown / 1024) +
          " KB, and nothing of the file was read: it has no line break or space in its first " +
          sizeText(cut.total_chars) + ", and half a token would be a wrong answer";
      }
      return out + " - the box below shows the first " + Math.round(shown / 1024) +
        " KB, and the page read the first " + sizeText(cut.kept_chars) + " of this " +
        sizeText(cut.total_chars) + " file (up to line " + cut.kept_lines +
        ") and did not read the rest";
    }
    if (textChars > shown) {
      return out + " - the box below shows the first " + Math.round(shown / 1024) +
        " KB; the page reads the whole file";
    }
    return out;
  }

  /* A press on the box after a bigger file was chosen reads the box, and the box is a
     display of the file's first 20,000 characters. The note above says that on the page,
     but a note does not travel: the CSV and the JSON are what a reader opens later, and a
     row that says the input was whole about a press that read a sixth of the file is the
     silent cut this tool refuses everywhere else. So the press builds a cut of its own,
     and `inputCompleteness` names it in every row it exports. */
  function displayCut(box, text) {
    var kept = String(text == null ? "" : text);
    var b = box || {};
    return {
      total_chars: Number(b.total) || kept.length,
      kept_chars: kept.length,
      kept_lines: kept ? kept.split(/\r?\n/).length : 0,
      edge: "display",
      name: String(b.name || "")
    };
  }

  /* The sentence for that press. The file-read cut says the page stopped reading a file;
     this one says the press read the box, names the file it came from, and says how to
     read all of it. Both numbers are written the way the reader met them on the page. */
  function displayCutPhrase(cut) {
    if (!cut) return "";
    /* The note beside the file name already gives the counts in plain words, so this
       sentence does not repeat them: it says what the press did and what the download
       will say about it. The token is read from `inputCompleteness`, the same function
       that writes the CSV column, so the sentence and the file cannot drift apart. */
    var token = inputCompleteness({ stats: { cut: cut } });
    return "This press read the box, not the file" + (cut.name ? " " + cut.name : "") +
      ", so every row it exports says " + token + " rather than whole.";
  }

  /* Characters are written the way the page's own numbers are: below a kilobyte a count
     in characters, above it KB, above a megabyte MB. A read of 11 characters rounded to
     "1 KB" is the one case where the number matters most. */
  function sizeText(chars) {
    var n = Number(chars) || 0;
    if (n < 1024) return n + " character" + (n === 1 ? "" : "s");
    if (n >= 1048576) return (n / 1048576).toFixed(1) + " MB";
    return Math.max(1, Math.round(n / 1024)) + " KB";
  }

  /* What the page says when a list held no indicator it could query. It lives here so
     the branch can be tested: this sentence used to name the character cut and the tokens
     set aside and say nothing about the lines the scan bound never reached, because the
     truncation sentence was only built on the branch that has rows to show. */
  function nothingFoundNote(opts) {
    var o = opts || {};
    var s = o.stats || {};
    var out = "No indicator found in " + (o.sourceName || "that input") + ". ";
    if (o.cutText) out += o.cutText + " ";
    if (s.lines_scanned < s.lines) out += truncatedNote(s) + " ";
    out += "The page reads IP addresses, domains, http(s) URLs and 32/40/64 character file hashes.";
    if (o.asideText) out += " " + o.asideText;
    return out;
  }

  /* A spreadsheet runs a cell that begins with one of these. A CSV export is
     exactly the file an analyst opens in Excel or Sheets, and an indicator list is
     exactly the text that arrives from somewhere else, so a value that looks like a
     formula is written with a leading quote: the standard neutralisation. The value
     is otherwise byte-identical, and the row is marked in the export so a reader can
     see which cell differs from the one that was pasted. */
  /* The extractor keeps a set-aside example only when it fits this many characters, and the
     sentence that shows the count has to use the same number or it will name a bound the
     extractor never applied. Read from the extractor where the page loads it, with a
     fallback for the Node tests; a check pins the two together. */
  var ASIDE_CHARS = (root.IOCTRACE_EXTRACT && root.IOCTRACE_EXTRACT.ASIDE_EXAMPLE_CHARS) || 60;

  /* A cell that starts with a formula character, or with whitespace and then one: a spreadsheet
     trims leading spaces before it decides whether to evaluate, so " =1+1" is as live as
     "=1+1" and the old pattern left it alone. Found by reading the exported CSV as a
     spreadsheet rather than as text. */
  var FORMULA_LEAD = /^\s*[=+\-@\t\r]/;

  /* What makes a verdict thinner than a full run, said on the verdict card.

     Two different things, and the card named only the first: the page cannot read the
     blocklists or another site's TLS and HTTP headers (structural, true of every page run),
     and a source that failed in this run. A run with one failed source showed the same
     sentence as a clean one, and a command-line case file - which does carry `lists.*`
     fields, so the structural sentence is hidden - showed nothing at all about its own
     failures. The count was in the status line and the panel; the card is what a reader
     reads. */
  function partialNote(structural, errorCount, kind) {
    var errors = Number(errorCount) || 0;
    var parts = [];
    var hash = ["md5", "sha1", "sha256"].indexOf(String(kind || "")) > -1;
    if (structural) {
      if (hash) {
        /* A hash has no keyless reputation source at all, so the command line cannot evaluate a
           blocklist signal for one either. Watched on the live page: a 32-character hash drew
           "the command line tool runs those checks", which reads as "the CLI would have scored
           this", and it would not. */
        parts.push("Partial run: no keyless source covers file hashes, so a hash gets a " +
          "format-only answer here and on the command line. The page also cannot read the " +
          "public blocklists or another site's TLS and HTTP headers, which changes nothing for " +
          "a hash.");
      } else {
        parts.push("Partial run: this page cannot read the public blocklists or another site's " +
          "TLS and HTTP headers, so no blocklist signal was evaluated. The command line tool runs " +
          "those checks; its case files load here in full.");
      }
    }
    if (errors > 0) {
      parts.push(errors + " source" + (errors === 1 ? "" : "s") + " failed in this run, so this " +
        "verdict is thinner than one with every source answering. Each failure is listed under " +
        "Source errors with its URL and the time it was tried.");
    }
    return parts.join(" ");
  }

  /* A replay proves the saved fields still score the same. It does not prove a fresh run of
     this build would collect the same fields, and a case file records the build that made
     it - which the page read and threw away. Saying it is the difference between "this
     file's evidence still gives this verdict" and "this is what you would get today". */
  function replayBuildNote(tool, current) {
    var saved = String((tool && tool.version) || "").trim();
    var now = String(current || "").trim();
    if (!saved) {
      return " The file does not say which build collected it, so this match says only that " +
        "the saved fields still score the same.";
    }
    if (now && saved !== now) {
      return " Saved by ioctrace " + saved + ", replayed by " + now + " - a match says the saved " +
        "fields still score the same, not that a fresh run would collect the same fields.";
    }
    return "";
  }

  /* A failure is only useful with the address it happened at and the time it happened. The
     evidence carries both; the page's panel showed only the source and the reason, so a
     reader with one failed source could not tell which request failed or when - and the
     terminal dropped the URL too, while the markdown report kept it. One shape, used by
     every surface, is what stops the next one from dropping a part. */
  function failureParts(err) {
    var e = err || {};
    return {
      source: e.source || "unknown source",
      url: e.source_url || "",
      at: e.fetched_at || "",
      reason: e.error || "no reason recorded"
    };
  }

  function neutralise(value) {
    var text = value === null || value === undefined ? "" : String(value);
    return FORMULA_LEAD.test(text) ? "'" + text : text;
  }

  /* Which sources failed, by name, for a row that carries them. The CSV named a count
     (`sources_failed 1`) and nothing else, so a reader opening the file away from the page
     could see that a row was thin and not that the one failure on every row of a six-row
     batch was Cert Spotter answering HTTP 429 - a quota that clears, not a row that is
     wrong. The names come from the same evidence the JSON carries, deduplicated in the
     order they were recorded. */
  function failedSourceNames(row) {
    var errors = (row && row.evidence && row.evidence.errors) || [];
    var seen = {}, names = [];
    errors.forEach(function (e) {
      var name = (e && e.source) || "unknown source";
      if (seen[name]) return;
      seen[name] = true;
      names.push(name);
    });
    return names.join(" | ");
  }

  function csvCell(value) {
    var text = neutralise(value);
    return /[",\n\r]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  /* What the page did with the file when it hit its read bound, in one place: the note
     under the table uses it, and so does the "no indicator found" line. It lived inline in
     app.js where no test reached it, and it rounded 11 characters up to "1 KB", which is
     the one case where the number matters most: a file whose first 2 MB holds no break,
     so almost nothing was read. */
  function cutPhrase(cut, readLimit) {
    var limit = readLimit || 2000000;
    if (!cut) return "";
    var total = cut.total_chars >= 1048576
      ? (cut.total_chars / 1048576).toFixed(1) + " MB"
      : Math.max(1, Math.round(cut.total_chars / 1024)) + " KB";
    var kept = cut.kept_chars < 1024
      ? cut.kept_chars + " character" + (cut.kept_chars === 1 ? "" : "s")
      : (cut.kept_chars >= 1048576
          ? (cut.kept_chars / 1048576).toFixed(1) + " MB"
          : Math.max(1, Math.round(cut.kept_chars / 1024)) + " KB");
    if (!cut.kept_chars) {
      return "This file has no line break or space in its first " + (limit / 1048576).toFixed(1) +
        " MB, so no indicator was taken from it whole: half a token would be a wrong answer. Split it and load a part.";
    }
    return "This file is " + total + "; the page read the first " + kept +
      " (up to line " + cut.kept_lines + ") and did not read the rest. " +
      "Split the file and load the parts, or paste the part you need: one file reads at most " +
      (limit / 1048576).toFixed(1) + " MB.";
  }

  /* What the run could read at all, in the words the note under the table uses. The page
     reads five of the twelve sources the command line has, and a table of scores with no
     mention of the seven it never asked reads as a complete answer: the "not checked" list
     sits inside each row's evidence, one click away, and the row that matters is the one
     nobody opens. The numbers come from the token the CSV carries, so the sentence and the
     download cannot disagree. */
  function coverageNote(token) {
    var text = String(token || "");
    if (text === "replay-no-collector-run") {
      return "This is a replay: no collector ran, so nothing here was queried now - every row is recomputed from the file it came from.";
    }
    var match = /^sources-(\d+)-of-(\d+)$/.exec(text);
    if (!match) {
      return "This batch does not record which sources it read, so a row from it looks the same as one that read every source the tool has.";
    }
    var read = parseInt(match[1], 10);
    var total = parseInt(match[2], 10);
    if (!(read > 0) || !(total >= read)) return "";
    var missing = total - read;
    return "This run read " + read + " of the " + total + " sources the command line has: " +
      missing + " it cannot read from a browser are named in the \"not checked\" list under each row's evidence.";
  }

  /* How complete the input was, as a token every row can carry. The page says these
     things in sentences around the table; a CSV is opened away from the page, where a
     file cut at 20,000 lines, a file read only to its first 2 MB, and a list with 12
     indicators still unqueried all look exactly like a complete export. A row that does
     not say so is a row that invites a wrong conclusion about the input. */
  function inputCompleteness(batch) {
    var b = batch || {};
    var s = b.stats || {};
    var enc = s.encoding || {};
    var parts = [];
    /* How the bytes were read belongs with how much of them was read: a file decoded
       as UTF-16, or one holding undecodable bytes, produces rows that look ordinary and
       are missing whatever sat inside those bytes. */
    if (enc.encoding && enc.encoding !== "utf-8") parts.push("read-as-" + enc.encoding);
    if (enc.replaced) parts.push("undecodable-" + enc.replaced);
    if (enc.nuls) parts.push("nul-" + enc.nuls);
    if (s.lines && s.lines_scanned < s.lines) {
      parts.push("cut-lines-" + s.lines_scanned + "-of-" + s.lines);
    }
    if (s.cut && s.cut.total_chars && s.cut.kept_chars < s.cut.total_chars) {
      parts.push("cut-chars-" + s.cut.kept_chars + "-of-" + s.cut.total_chars);
    }
    if (b.capped) parts.push("not-queried-" + b.capped);
    return parts.length ? parts.join(" ") : "whole";
  }

  /* One line per indicator, in the columns a ticket or a spreadsheet wants. The last
     column names the neutralisation, so a value that lost its leading character to a
     quote is identified in the file itself rather than only in the page around it. The
     `input` column says whether the rows came from the whole input or part of it. */
  function csvLines(batch) {
    /* The row says when it was measured and which build measured it. The file name carries
       the time too, but a name is the first thing a spreadsheet loses when the sheet is
       renamed, pasted elsewhere or emailed on: a row that cannot say when it was collected
       is a number with no date on it. */
    var header = ["indicator", "kind", "status", "score", "band", "signals", "top_signal",
      "fields", "sources_failed", "failed_sources", "source_line", "reason", "collected_at",
      "tool_version", "input", "coverage", "neutralised"];
    var input = inputCompleteness(batch);
    /* Which sources the run could read at all. `input` says how much of the input was read;
       this says how much of the tool was. A browser page reads five of the twelve sources
       the command line has, so a row from it is partial whatever the input was, and the row
       has to say so where the note under the table cannot follow it. */
    var coverage = batch.coverage || "unrecorded";
    var collected = String(batch.collected_at || "");
    var build = String((batch.tool && batch.tool.version) || "");
    var lines = [header.join(",")];
    var changed = 0;
    batch.rows.forEach(function (row) {
      var v = row.verdict || {};
      var vb = v.basis || {};
      var top = v.signals && v.signals.length ? v.signals[0].label : "";
      /* The row's own fetch time, not the batch's. The ticket line has always printed
         `evidence.collected_at`; this column printed the batch's single timestamp for every
         row, so the same indicator carried two different collection times depending on which
         export a reader took - 19:17:34 in the ticket, 19:17:35 in the CSV, for a row whose
         evidence says 19:17:34. A row with no evidence (skipped, unqueried) has no fetch of
         its own and keeps the batch time. */
      var rowCollected = (row.evidence && row.evidence.collected_at) || collected;
      /* A row whose verdict is "no answer" has no score and no band: the page's own card prints an
         em dash and "no answer" for it, and this export printed 0 and no_signal, which is a clean
         verdict on a spreadsheet for an indicator nothing was asked about. */
      var noAnswer = !!v.no_answer;
      var cells = [row.indicator, row.kind, row.status,
        row.status === "done" && !noAnswer ? v.score : "",
        row.status === "done" ? (noAnswer ? "no answer" : v.band) : "",
        row.status === "done" ? v.signals.length : "", top,
        row.status === "done" ? (vb.fields || 0) : "",
        row.status === "done" ? (vb.sources_failed || 0) : "",
        failedSourceNames(row),
        row.line, row.reason || "", rowCollected, build, input, coverage].map(function (value) {
          return value === null || value === undefined ? "" : String(value);
        });
      var quoted = cells.filter(function (cell) { return FORMULA_LEAD.test(cell); }).length;
      if (quoted) changed++;
      lines.push(cells.map(csvCell).join(",") + "," + (quoted ? "leading-quote" : ""));
    });
    return { lines: lines, neutralised: changed };
  }

  /* One line per indicator, in the shape a ticket or a chat message takes. It says what the verdict
     is, why, how much evidence stands behind it and when it was collected - the four things a reader
     needs to judge it without opening the page. It lives here, beside the CSV, because both are the
     same claim in two shapes and a line built inside app.js cannot be reached by a test: the CSV said
     "no answer" for a row nothing was asked about while this printed "0/100 NO SIGNAL". */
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
    var verdictText = v.no_answer
      ? "no answer - nothing was asked, so there is no score"
      : v.score + "/100 " + String(v.band || "").replace("_", " ").toUpperCase();
    return row.indicator + " (" + row.kind + ") - " + verdictText +
      " - " + (signals.length > 1
        /* A line that says "2 signals:" and then names one reads as a list that lost an entry.
           With more than one, the count introduces the top signal and says so. */
        ? signals.length + " signals, top: " + top
        : signals.length + " signal" + (signals.length === 1 ? "" : "s") + ": " + top) +
      " - " + (vb.fields_with_provenance || 0) + " of " + (vb.fields || 0) + " fields with provenance, " +
      (vb.sources_failed || 0) + " source request" + (vb.sources_failed === 1 ? "" : "s") + " failed" +
      " - collected " + (row.evidence && row.evidence.collected_at ? row.evidence.collected_at : "");
  }

  /* Replay a saved batch from the file alone: every scored row is recomputed from the
     evidence inside it and compared with the verdict the file stored. A row that says
     it was scored but carries no evidence cannot be recomputed - and leaving it out
     of both counts is how a replay reads "1 of 2" without saying which row or why, so
     it gets a replay of its own, marked missing, and is named. */
  /* One comparison, used by both of the page's replay paths. Three outcomes, because
     signals are listed by weight and an order is part of the verdict - but a reordering
     is not a wrong answer either, so it is named rather than reported as a mismatch. The
     single-indicator replay used to do its own two-outcome comparison and call a
     reordering a mismatch, which made it disagree with the batch replay and with the
     command line. */
  function compareVerdict(stored, again) {
    var s = stored || {};
    var a = again || {};
    var storedOrder = (s.signals || []).map(function (x) { return x.id; });
    var againOrder = (a.signals || []).map(function (x) { return x.id; });
    var sameVerdict = s.score === a.score && s.band === a.band;
    var sameOrder = JSON.stringify(storedOrder) === JSON.stringify(againOrder);
    var sameSet = JSON.stringify(storedOrder.slice().sort()) === JSON.stringify(againOrder.slice().sort());
    return {
      same: sameVerdict && sameOrder,
      reordered: sameVerdict && !sameOrder && sameSet,
      storedOrder: storedOrder,
      againOrder: againOrder
    };
  }

  function replayRows(rows, evaluate) {
    /* A file is not trusted to hold a list. A string where the rows should be is a
       file this page cannot read, and saying so is better than reporting "0 of 0
       scored rows" for a file that plainly had rows in it. An entry that is not an
       object is one bad row, not a reason to refuse the file: it is listed as an
       error with its reason and the rest replays. */
    if (rows !== undefined && rows !== null && !Array.isArray(rows)) {
      throw new Error("this file's rows are not a list, so there is nothing to replay");
    }
    var out = (rows || []).map(function (row) {
      if (!row || typeof row !== "object") {
        return { indicator: "(entry " + (typeof row === "string" ? JSON.stringify(row) : String(row)) + ")",
                 kind: "", status: "error", line: 0,
                 reason: "this entry in the file is not a row, so it was not replayed" };
      }
      var copy = {};
      Object.keys(row).forEach(function (k) { copy[k] = row[k]; });
      if (row.status !== "done") return copy;
      var stored = row.verdict || {};
      if (!row.evidence) {
        /* Nothing to recompute from. The row still renders, from what the file stored,
           with the parts it did not store written as zero rather than as undefined. */
        copy.verdict = {
          score: typeof stored.score === "number" ? stored.score : 0,
          band: stored.band || "no_signal",
          band_meaning: stored.band_meaning || "",
          signals: stored.signals || [],
          basis: stored.basis || { fields: 0, fields_with_provenance: 0, sources_answered: 0,
                                   sources_failed: 0, signals_fired: 0 }
        };
        copy.replay = { same: false, missing: true, again: null,
                        reason: "the file says it was scored but carries no evidence",
                        stored: { score: stored.score, band: stored.band } };
        return copy;
      }
      if (typeof stored.score !== "number" || !stored.basis) {
        /* A file from another version, or one edited by hand, can hold a verdict with
           no score or no basis. There is nothing to compare against - but the evidence
           is there, so the row is recomputed and shown, and named as one that could not
           be compared. It used to throw inside the totals pass and take the whole
           replay down with it. */
        var rebuilt = evaluate(row.evidence);
        copy.replay = { same: false, missing: true,
                        reason: "the file's stored verdict is incomplete (no score or no basis)",
                        stored: { score: stored.score, band: stored.band },
                        again: { score: rebuilt.score, band: rebuilt.band } };
        copy.verdict = rebuilt;
        return copy;
      }
      var again = evaluate(row.evidence);
      var storedOrder = (stored.signals || []).map(function (s) { return s.id; });
      var againOrder = again.signals.map(function (s) { return s.id; });
      var sameVerdict = stored.score === again.score && stored.band === again.band;
      var sameOrder = JSON.stringify(storedOrder) === JSON.stringify(againOrder);
      /* Order is part of the verdict - signals are listed by weight - so a reordering is
         a real difference and comparing sets would hide it. It is not a wrong answer
         either, so it gets its own outcome: a future scorer that reorders should produce
         a legible note on every historical file, not a wall of mismatches. */
      var sameSet = JSON.stringify(storedOrder.slice().sort()) === JSON.stringify(againOrder.slice().sort());
      copy.replay = {
        same: sameVerdict && sameOrder,
        reordered: sameVerdict && !sameOrder && sameSet,
        missing: false,
        stored: { score: stored.score, band: stored.band, order: storedOrder },
        again: { score: again.score, band: again.band, order: againOrder }
      };
      copy.verdict = again;
      return copy;
    });
    var scored = out.filter(function (r) { return r.status === "done"; });
    return {
      rows: out,
      scored: scored.length,
      same: scored.filter(function (r) { return r.replay && r.replay.same; }).length,
      reordered: scored.filter(function (r) { return r.replay && r.replay.reordered; }),
      differing: scored.filter(function (r) { return r.replay && !r.replay.same && !r.replay.reordered && !r.replay.missing; }),
      missing: scored.filter(function (r) { return r.replay && r.replay.missing; })
    };
  }

  var api = { run: run, total: total, statement: statement, batchStatus: batchStatus,
    truncatedNote: truncatedNote, nothingFoundNote: nothingFoundNote,
    boxScanNote: boxScanNote, entryRun: entryRun, fileLabel: fileLabel, displayCut: displayCut, displayCutPhrase: displayCutPhrase, setAsidePhrase: setAsidePhrase, normalisedNote: normalisedNote,
    failureParts: failureParts, replayBuildNote: replayBuildNote, partialNote: partialNote,
    ASIDE_EXAMPLE_CHARS: ASIDE_CHARS,
    compareVerdict: compareVerdict, FLAGGED: FLAGGED,
    ticketLine: ticketLine, csvLines: csvLines, neutralise: neutralise, replayRows: replayRows, failedSourceNames: failedSourceNames,
    inputCompleteness: inputCompleteness, cutPhrase: cutPhrase, coverageNote: coverageNote,
    rememberSave: rememberSave, rememberLoad: rememberLoad, rememberForget: rememberForget,
    REMEMBER_KEY: REMEMBER_KEY, REMEMBER_LIMIT: REMEMBER_LIMIT };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_BATCH = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
