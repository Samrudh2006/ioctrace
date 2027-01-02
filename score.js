/* IOCTrace scorer - the same table as ioctrace/score.py, kept in step by bench/parity.js.
   Pure function of the evidence: no network, no clock. */
(function (root) {
  "use strict";

  var BANDS = [[80, "critical"], [60, "high"], [30, "suspicious"], [1, "low"], [0, "no_signal"]];
  var BAND_MEANING = {
    critical: "several independent sources corroborate that this indicator is hostile",
    high: "a public hostile-infrastructure list or a broken security control matches",
    suspicious: "weak signals only; corroborate before acting on it",
    low: "one weak signal; treat as unconfirmed",
    no_signal: "nothing matched in the sources that were consulted - this is not a clean bill of health"
  };

  function listed(v) { return !!(v && typeof v === "object" && v.listed); }
  function listedDetail(v) {
    if (!v || typeof v !== "object") return "";
    return v.listed ? "matched " + v.matched : "not in " + (v.entries || 0) + " entries";
  }

  var SIGNALS = [
    { id: "spamhaus_drop", weight: 40, label: "IP sits inside a Spamhaus DROP netblock", field: "lists.spamhaus_drop", when: listed, detail: listedDetail },
    { id: "feodo_c2", weight: 40, label: "IP is a known Feodo Tracker botnet command-and-control", field: "lists.feodo_c2", when: listed, detail: listedDetail },
    { id: "openphish", weight: 35, label: "Host appears in the OpenPhish community feed", field: "lists.openphish", when: listed, detail: listedDetail },
    { id: "phishing_army", weight: 35, label: "Host appears in the Phishing Army blocklist", field: "lists.phishing_army", when: listed, detail: listedDetail },
    { id: "tor_exit", weight: 12, label: "IP is a Tor exit node (privacy tool, not proof of malice)", field: "lists.tor_exit", when: listed, detail: listedDetail },
    { id: "domain_age_90d", weight: 15, label: "Domain was registered less than 90 days ago", field: "rdap.age_days",
      when: function (v) { return typeof v === "number" && v < 90; },
      detail: function (v) { return "registered " + v + " days before collection"; } },
    { id: "domain_age_365d", weight: 6, label: "Domain was registered less than a year ago", field: "rdap.age_days",
      when: function (v) { return typeof v === "number" && v >= 90 && v < 365; },
      detail: function (v) { return "registered " + v + " days before collection"; } },
    /* Two spellings, one meaning: a run records NXDOMAIN, a case file captured before f0d32b2
       holds RCODE3, and a saved file must replay to the verdict it was scored with. SERVFAIL is
       neither - a failed source, not a name without records. */
    { id: "dns_nxdomain", weight: 6, label: "Domain does not resolve in DNS (dead, or taken down)", field: "dns.status",
      when: function (v) { return typeof v === "string" && (v === "NXDOMAIN" || v.indexOf("RCODE") === 0); },
      detail: function (v) { return "DNS status " + v; } },
    { id: "rdap_missing", weight: 4, label: "No registration record exists for the name", field: "rdap.found",
      when: function (v) { return v === false; }, detail: function () { return "RDAP returned 404"; } },
    { id: "tls_unverified", weight: 12, label: "TLS certificate did not verify", field: "tls.verified",
      when: function (v) { return v === false; }, detail: function () { return "handshake failed certificate validation"; } },
    /* A burst on a name decades old is a renewal; only a young domain fires. Unknown age: no fire. */
    { id: "ct_burst", weight: 6, label: "More than 20 certificates in 30 days on a domain under a year old", field: "ct.issuances_last_30d",
      when: function (v) { return typeof v === "number" && v > 20; },
      detail: function (v) { return v + " certificates in 30 days"; },
      also: function (ev) { var a = ev["rdap.age_days"]; return typeof a === "number" && a >= 0 && a < 365; } },
    { id: "http_server_error", weight: 5, label: "Host answers with a 5xx status", field: "web.http_status",
      when: function (v) { return typeof v === "number" && v >= 500; },
      detail: function (v) { return "HTTP " + v; } }
  ];

  var WEIGHT_TOTAL = SIGNALS.reduce(function (sum, s) { return sum + s.weight; }, 0);

  /* Which collector owns each field prefix: a failed source can only remove its own signals. */
  var FIELD_SOURCE = [["rdap.", "RDAP"], ["dns.", "DNS"], ["ct.", "Cert Spotter"], ["tls.", "TLS"],
    ["web.", "HTTP"], ["lists.", "blocklist"], ["asn.", "Team Cymru"], ["geo.", "ipwho.is"]];

  function lowerBound(evidence) {
    var failed = (evidence.errors || []).map(function (e) { return String(e.source || ""); });
    if (!failed.length) return [];
    var culprits = [];
    SIGNALS.forEach(function (signal) {
      FIELD_SOURCE.forEach(function (pair) {
        if (String(signal.field).indexOf(pair[0]) !== 0) return;
        failed.forEach(function (name) {
          if (name.toLowerCase().indexOf(pair[1].toLowerCase()) > -1 && culprits.indexOf(name) === -1) {
            culprits.push(name);
          }
        });
      });
    });
    return culprits;
  }

  function band(score) {
    for (var i = 0; i < BANDS.length; i++) if (score >= BANDS[i][0]) return BANDS[i][1];
    return "no_signal";
  }

  var HASH_KINDS = ["md5", "sha1", "sha256"];

  function fieldMap(evidence) {
    var map = {};
    (evidence.fields || []).forEach(function (f) {
      /* One key is one value. A bundle that repeats a key is a collector bug, and both scorers
         keep the first entry, as the command line does: keeping the last scored a duplicate ct
         count of 1 then 100 as a burst while the command line saw no signal. */
      if (!(f.key in map)) map[f.key] = f.value;
    });
    return map;
  }

  function coverage(evidence) {
    var fields = evidence.fields || [];
    var complete = fields.filter(function (f) { return f.key && f.source && f.source_url && f.fetched_at; }).length;
    return { fields: fields.length, with_provenance: complete, ratio: fields.length ? complete / fields.length : 0 };
  }

  function evaluate(evidence) {
    var values = fieldMap(evidence);
    var hits = [];
    SIGNALS.forEach(function (signal) {
      if (!(signal.field in values)) return;
      var value = values[signal.field];
      var matched = false;
      try {
        matched = !!signal.when(value);
        if (matched && signal.also) matched = !!signal.also(values);
      } catch (e) { matched = false; }
      if (!matched) return;
      hits.push({ id: signal.id, weight: signal.weight, label: signal.label,
                  detail: signal.detail(value), evidence: signal.field });
    });
    hits.sort(function (a, b) { return b.weight - a.weight || (a.id < b.id ? -1 : 1); });
    var score = Math.min(100, hits.reduce(function (sum, h) { return sum + h.weight; }, 0));
    var cov = coverage(evidence);
    var sources = [];
    /* The tool's own records - a collector deadline, the source breaker - are not keyless sources.
       Counting them made a skipped source read as a source that answered. */
    (evidence.fields || []).forEach(function (f) {
      if (sources.indexOf(f.source) < 0 && String(f.source).indexOf("ioctrace itself") !== 0) sources.push(f.source);
    });
    /* No field at all means no source answered: not a low score but no result, and it must not
       read as a band with a reassuring sentence under it. */
    var noAnswer = cov.fields === 0;
    /* A hash is not a failed run: no keyless source covers file hashes, so nothing is asked and
       nothing can fail. Seen live: a 32-character hash drew "every source this page tried failed"
       over an empty error list. */
    var hash = HASH_KINDS.indexOf(String(evidence.kind || "").toLowerCase()) > -1;
    /* A cached field describes the host as it was when that answer was fetched, not now; the
       collector marks it and the sentence carries the mark. */
    var allFields = evidence.fields || [];
    var cachedAnswers = allFields.filter(function (f) {
      return /\.from_cache$/.test(String(f.key || "")) && f.value && f.value.cached_at;
    }).map(function (f) {
      var siblings = allFields.filter(function (g) {
        return g !== f && g.source === f.source && g.fetched_at === f.value.cached_at;
      }).length;
      return {
        source: f.source,
        cached_at: String(f.value.cached_at),
        age_seconds: parseInt(f.value.age_seconds, 10) || 0,
        fields: siblings
      };
    });
    /* A source the breaker cooled is not a source that answered with nothing: it was never asked,
       and the sentence has to say which one and why. */
    var skippedSources = allFields.filter(function (f) {
      return /\.skipped$/.test(String(f.key || "")) && f.value && f.value.skipped_until;
    }).map(function (f) {
      return {
        source: String(f.value.source || f.source),
        until: String(f.value.skipped_until),
        answered: parseInt(f.value.answered, 10) || 0,
        asked: parseInt(f.value.asked, 10) || 0,
        refusals: parseInt(f.value.refusals_in_a_row, 10) || 0
      };
    });
    var lower = lowerBound(evidence);
    return {
      score: score,
      lower_bound: lower.length > 0,
      lower_bound_because: lower,
      band: band(score),
      no_answer: noAnswer,
      band_meaning: noAnswer
        ? (hash
            ? "no keyless source covers file hashes, so nothing was asked and this is no result rather than a low score"
            : "no source answered for this indicator, so this is no result rather than a low score")
        : BAND_MEANING[band(score)],
      signals: hits,
      not_checked: (evidence.not_checked || []).slice(),
      basis: {
        fields: cov.fields,
        fields_with_provenance: cov.with_provenance,
        provenance_ratio: Math.round(cov.ratio * 10000) / 10000,
        sources_answered: sources.length,
        /* The denominator: "from 5 sources" and "from 5 of 6 sources asked" are the same run
           and not the same statement. Kept string for string with ioctrace/score.py. */
        sources_asked: sources.concat((evidence.errors || []).map(function (e) {
          return String(e.source || "a source");
        })).filter(function (name, i, all) { return all.indexOf(name) === i; }).length,
        sources_failed: (evidence.errors || []).length,
        failed_sources: (evidence.errors || []).map(function (e) { return String(e.source || "a source"); })
          .filter(function (name, i, all) { return all.indexOf(name) === i; }).sort(),
        cached_answers: cachedAnswers,
        skipped_sources: skippedSources,
        signals_fired: hits.length,
        weight_total: WEIGHT_TOTAL,
        kind: String(evidence.kind || "")
      }
    };
  }

  /* One condition on a verdict, in the words an analyst would use, naming each source once. */
  function conditionPhrase(kind, value, named) {
    if (kind === "failed") {
      var names = value.slice();
      names.forEach(function (name) { named[name] = true; });
      var plural = names.length !== 1;
      return names.length + " source" + (plural ? "s" : "") + " did not answer (" + names.join(", ") +
        ") and " + (plural ? "were" : "was") + " left out of the score";
    }
    if (kind === "skipped") {
      named[value.source] = true;
      return value.source + " was not asked: cooled after " + value.refusals + " refusals in a row, " +
        "and it has answered " + value.answered + " of " + value.asked + " asks";
    }
    var already = !!named[value.source];
    named[value.source] = true;
    var count = value.fields;
    return count + " field" + (count === 1 ? "" : "s") + " " + (count === 1 ? "is" : "are") +
      " from a cached answer " + ageText(value.age_seconds || 0) + " old" +
      (already ? "" : " (" + value.source + ")");
  }

  /* How old a cached answer was, in the unit a reader would use. Mirrors _age_text in score.py. */
  function ageText(seconds) {
    if (seconds < 90) return seconds + " seconds";
    if (seconds < 90 * 60) return Math.round(seconds / 60) + " minutes";
    return Math.round(seconds / 3600) + " hours";
  }

  /* A list as prose: "a", "a and b", "a, b and c". Mirrors _and_list in score.py. */
  function andList(names) {
    var kept = names.map(String).filter(function (name) { return !!name; });
    if (!kept.length) return "a source";
    var last = kept.pop();
    return (kept.length ? kept.join(", ") + " and " : "") + last;
  }

  function statement(verdict) {
    var b = verdict.basis;
    if (!b.fields) {
      if (HASH_KINDS.indexOf(String(b.kind || "").toLowerCase()) > -1) {
        return "No source was asked for this indicator: no keyless source covers file hashes, so " +
          "there is no evidence to score and nothing to replay. This is no result, not a clean " +
          "one; what was skipped is listed below.";
      }
      return "No source answered for this indicator, so there is no evidence to score and nothing to replay. " +
        "This is no result, not a clean one; the failures are listed beside it.";
    }
    var plural = b.signals_fired === 1 ? "signal" : "signals";
    /* A verdict saved before sources_asked existed still has to produce a true sentence, so the
       denominator falls back to the arithmetic it would have been. String for string with score.py. */
    var asked = b.sources_asked || (b.sources_answered + (b.failed_sources || []).length);
    var sentence = b.signals_fired + " corroborating " + plural + " from " + b.sources_answered +
      " of " + asked + " keyless sources asked; " +
      b.fields_with_provenance + " of " + b.fields +
      " fields carry their source URL and fetch time, so the verdict replays from the saved evidence.";
    /* Conditions are list entries rendered in a fixed order, not clauses glued on by hand; a
       source is named once because the renderer tracks what it named. Mirrors score.py. */
    var failed = b.failed_sources || [];
    var named = {};
    var conditions = [];
    if (failed.length) conditions.push(["failed", failed]);
    (b.cached_answers || []).forEach(function (cached) {
      if (cached.fields) conditions.push(["cached", cached]);
    });
    (b.skipped_sources || []).forEach(function (skipped) {
      conditions.push(["skipped", skipped]);
    });
    if (conditions.length) {
      sentence += " " + conditions.map(function (condition) {
        return conditionPhrase(condition[0], condition[1], named);
      }).join("; ") + ".";
      if (failed.length) sentence += " This verdict is drawn from a partial answer.";
    }
    if (verdict.lower_bound) {
      /* Identical to _lower_bound_clause in score.py; check_statement_parity.py compares them. */
      var culprits = (verdict.lower_bound_because || []).map(String).filter(function (name) { return !!name; });
      var unnamed = culprits.filter(function (name) { return !named[name]; });
      var claim;
      if (unnamed.length) claim = "every signal from " + andList(unnamed) + " could only have raised it";
      else if (culprits.length > 1) claim = "every signal those sources own could only have raised it";
      else if (culprits.length) claim = "every signal that source owns could only have raised it";
      else claim = "every signal a source that did not answer owns could only have raised it";
      sentence += " The score is therefore a lower bound: " + claim + ".";
    }
    return sentence;
  }

  /* ageText, conditionPhrase and listed are exported so scripts/check_field_parity.py can compare them
     with _age_text, _condition_phrase and _listed directly. They were private, which is why the two
     surfaces answered those three questions and nothing could ask both at once - the row said
     "none yet" because the page's answer was unreachable, not because it agreed. */
  var api = { evaluate: evaluate, statement: statement, SIGNALS: SIGNALS, WEIGHT_TOTAL: WEIGHT_TOTAL,
              ageText: ageText, conditionPhrase: conditionPhrase, listed: listed, lowerBound: lowerBound };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_SCORE = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
