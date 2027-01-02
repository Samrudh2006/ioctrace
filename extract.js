/* Pull indicators out of whatever the visitor already has: a log excerpt, a CSV
   export from a SIEM, a pasted IOC list from a report. Nothing here invents an
   indicator - every item is a token that was in the text, and anything the tool
   will not query (a private address, a CIDR range, a file name that looks like a
   domain) is kept in the list with the reason it was skipped, so the reader can
   see what the page decided and disagree with it. */
(function (root) {
  "use strict";

  var HASH_LENGTHS = { 32: "md5", 40: "sha1", 64: "sha256" };

  /* How many set-aside tokens are shown back to the reader, and how long one may be.
     "20 other tokens" tells an analyst that something in their file was not queried
     and leaves them to find it; three examples name what the page could not read. */
  var ASIDE_EXAMPLES = 3;
  var ASIDE_EXAMPLE_CHARS = 60;

  /* A token that ends in one of these is a file name in the log, not a domain
     somebody registered. Without this list every "app.log" and "bundle.js" in a
     log file becomes a domain lookup. */
  var FILE_EXTENSIONS = ("log txt json jsonl ndjson js mjs cjs ts jsx tsx html htm xhtml css scss png jpg jpeg " +
    "gif svg webp ico bmp tif tiff pdf doc docx xls xlsx ppt pptx csv tsv md rst py pyc pyo rb go rs " +
    "java class jar war sh bash zsh fish ps1 bat cmd exe dll so dylib sys tmp temp bak old orig swp " +
    "yml yaml xml ini conf cfg toml env properties zip gz tgz tar bz2 xz zst 7z rar mp3 mp4 mov avi mkv " +
    "wav ogg flac woff woff2 ttf otf eot map lock pkg deb rpm iso img bin dat db sqlite sql pem crt key " +
    "cer p12 pfx asc sig gpg part crdownload download").split(" ");

  var IPV4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
  /* Deliberately strict: a full eight-group address, or a compressed one that
     still has a "::" and at least one hex group. A bare "12:34:56" in a log
     timestamp fails every branch, which is the point. */
  var IPV6 = /^(([0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}|([0-9A-Fa-f]{1,4}:){1,7}:|([0-9A-Fa-f]{1,4}:){1,6}:[0-9A-Fa-f]{1,4}|([0-9A-Fa-f]{1,4}:){1,5}(:[0-9A-Fa-f]{1,4}){1,2}|([0-9A-Fa-f]{1,4}:){1,4}(:[0-9A-Fa-f]{1,4}){1,3}|([0-9A-Fa-f]{1,4}:){1,3}(:[0-9A-Fa-f]{1,4}){1,4}|([0-9A-Fa-f]{1,4}:){1,2}(:[0-9A-Fa-f]{1,4}){1,5}|[0-9A-Fa-f]{1,4}:((:[0-9A-Fa-f]{1,4}){1,6})|:((:[0-9A-Fa-f]{1,4}){1,7}|:))$/;

  /* Indicators are often pasted defanged, so they are safe to open in a ticket:
     example[.]com, hxxp://host, 1.10.16[.]1. Refanging is part of reading the
     input, not a guess about what it means. */
  function refang(text) {
    return String(text)
      .replace(/\[\.\]|\(\.\)|\{\.\}|\[dot\]|\(dot\)/gi, ".")
      .replace(/\[:\]|\(:\)/g, ":")
      .replace(/hxxps/gi, "https")
      .replace(/hxxp/gi, "http");
  }

  /* The compressed spelling of an IPv6 address, so a case file says 2001:db8::1 whichever way the
     log wrote it. The command line has always compressed (Python's ipaddress does it), and the page
     kept the long form: one address, two values, and the value is what a case file and a report carry.
     The URL parser is the platform's own IPv6 normaliser, so there is no second implementation here to
     drift from it. */
  function canonicalIpv6(address) {
    try {
      var host = new URL("http://[" + address + "]/").hostname;
      return host.replace(/^\[|\]$/g, "");
    } catch (e) {
      return address;
    }
  }

  function trimToken(token) {
    var t = token;
    var lead = /^[("'<\[{,;]+/;
    var tail = /[)"'>\]}.,;:!?]+$/;
    var guard = 0;
    while (lead.test(t) && guard++ < 8) t = t.replace(lead, "");
    guard = 0;
    while (tail.test(t) && guard++ < 8) t = t.replace(tail, "");
    /* A key=value log line hides the indicator behind its label: src=10.0.0.5,
       dst=evil.example. The label is dropped only when it looks like a bare
       identifier, so a URL with a query string (https://h/p?a=b) is untouched. */
    var labelled = t.match(/^([A-Za-z_][A-Za-z0-9_.-]{0,40})=(.+)$/);
    if (labelled) t = labelled[2];
    return t;
  }

  function validDomain(name) {
    if (!name || name.length > 253 || name.indexOf(".") < 0) return false;
    var labels = name.replace(/\.$/, "").split(".");
    if (labels.length < 2) return false;
    for (var i = 0; i < labels.length; i++) {
      if (!/^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$/.test(labels[i])) return false;
    }
    var tld = labels[labels.length - 1];
    if (tld.length < 2 || /^\d+$/.test(tld)) return false;
    if (FILE_EXTENSIONS.indexOf(tld.toLowerCase()) > -1) return false;
    return true;
  }

  /* The IPv4 address inside an IPv4-mapped IPv6 one, in either spelling. Returns null
     for anything that is not exactly that, so a real IPv6 address is never rewritten. */
  function mappedIpv4(rest) {
    if (IPV4.test(rest)) return rest;
    var hex = rest.match(/^([0-9a-f]{1,4}):([0-9a-f]{1,4})$/i);
    if (!hex) return null;
    var hi = parseInt(hex[1], 16);
    var lo = parseInt(hex[2], 16);
    return [(hi >> 8) & 255, hi & 255, (lo >> 8) & 255, lo & 255].join(".");
  }

  function ipv4Parts(text) {
    if (!IPV4.test(text)) return null;
    return text.split(".").map(function (part) { return parseInt(part, 10); });
  }

  /* Addresses that cannot say anything about an incident: they are the reader's
     own network, a loopback, a link-local, or a reserved range. Querying them
     returns noise (RDAP 404, a geo lookup on a LAN address) and costs the keyless
     sources a request each, so they are listed and left alone. */
  function privateReason(text) {
    var parts = ipv4Parts(text);
    if (parts) {
      var a = parts[0], b = parts[1];
      if (a === 0) return "reserved (0.0.0.0/8)";
      if (a === 10) return "private (10.0.0.0/8)";
      if (a === 127) return "loopback (127.0.0.0/8)";
      if (a === 169 && b === 254) return "link-local (169.254.0.0/16)";
      if (a === 172 && b >= 16 && b <= 31) return "private (172.16.0.0/12)";
      if (a === 192 && b === 168) return "private (192.168.0.0/16)";
      if (a === 100 && b >= 64 && b <= 127) return "carrier-grade NAT (100.64.0.0/10)";
      if (a === 198 && (b === 18 || b === 19)) return "benchmark (198.18.0.0/15)";
      /* Ranges that cannot describe a real incident: they are the addresses a document,
         a test suite or an example uses. Querying them returns a 404 from RDAP and a
         geo answer about nowhere, which costs a free source a request and tells the
         reader nothing. Listed with the reason instead, the same as a private address. */
      if (a === 192 && b === 0 && parts[2] === 0) return "reserved (192.0.0.0/24)";
      if (a === 192 && b === 0 && parts[2] === 2) return "documentation (192.0.2.0/24)";
      if (a === 198 && b === 51 && parts[2] === 100) return "documentation (198.51.100.0/24)";
      if (a === 203 && b === 0 && parts[2] === 113) return "documentation (203.0.113.0/24)";
      if (a >= 224 && a <= 239) return "multicast (224.0.0.0/4)";
      if (a >= 240) return "reserved (240.0.0.0/4)";
      return null;
    }
    if (text === "::" || text === "::1") return "loopback/reserved (" + text + ")";
    var lower = text.toLowerCase();
    if (/^2001:0?db8:/.test(lower)) return "documentation (2001:db8::/32)";
    if (/^f[cd][0-9a-f]{2}:/.test(lower)) return "unique local (fc00::/7)";
    if (/^fe[89ab][0-9a-f]:/.test(lower)) return "link-local (fe80::/10)";
    if (/^ff[0-9a-f]{2}:/.test(lower)) return "multicast (ff00::/8)";
    return null;
  }

  /* One token in, one decision out. The order matters: a URL is a URL before its
     host is a domain, and an address with a port or a prefix is still the address. */
  function classifyToken(raw) {
    var token = trimToken(raw);
    if (!token) return null;
    if (token.length > 2048) return null;

    if (/^https?:\/\//i.test(token)) {
      try {
        var url = new URL(token);
        var host = url.hostname.replace(/^\[|\]$/g, "").toLowerCase();
        if (!host) return null;
        var urlPrivate = privateReason(host);
        return {
          kind: "url", value: token, host: host,
          skip_reason: urlPrivate ? "URL on a " + urlPrivate + " address" : null
        };
      } catch (err) {
        return null;
      }
    }

    /* A dual-stack log writes an IPv4 address in IPv6 form: ::ffff:8.8.8.8 on one line,
       ::ffff:808:808 on another. The dotted one failed every branch and was set aside as
       "other" - an address in the visitor's file that the page neither queried nor
       explained - and the hex one passed as a public IPv6 and was queried as an address
       no source recognises. Both are the IPv4 address inside, so both are read as it, and
       the line number still points at the line the visitor wrote. */
    var mapped = token.match(/^::ffff:([0-9a-f:.]{3,15})$/i);
    if (mapped) {
      var inner = mappedIpv4(mapped[1]);
      if (inner) {
        var mappedReason = privateReason(inner);
        return { kind: "ipv4", value: inner, host: inner,
                 skip_reason: mappedReason ? mappedReason + " address" : null };
      }
    }

    /* A range is not an indicator this tool can enrich: it would have to pick one
       address out of it, and that would be the page inventing the input. */
    var cidr = token.match(/^([0-9A-Fa-f:.]+)\/(\d{1,3})$/);
    if (cidr && (IPV4.test(cidr[1]) || IPV6.test(cidr[1]))) {
      return { kind: "cidr", value: token, host: cidr[1], skip_reason: "CIDR range, not a single indicator" };
    }

    /* The token first, then the token with a port taken off it: "::1" is an
       address and "1.10.16.1:443" is an address plus punctuation, and stripping
       the port before trying the whole token turns the first into ":". */
    var addressCandidates = [token];
    var withoutPort = token.replace(/:\d{1,5}$/, "");
    if (withoutPort !== token) addressCandidates.push(withoutPort);
    for (var c = 0; c < addressCandidates.length; c++) {
      var address = addressCandidates[c];
      if (IPV4.test(address)) {
        var reason = privateReason(address);
        return { kind: "ipv4", value: address, host: address, skip_reason: reason ? reason + " address" : null };
      }
      if (IPV6.test(address)) {
        var canonical6 = canonicalIpv6(address);
        var reason6 = privateReason(canonical6);
        return { kind: "ipv6", value: canonical6, host: canonical6, skip_reason: reason6 ? reason6 + " address" : null };
      }
    }
    if (/^\[[0-9A-Fa-f:]+\]$/.test(token)) {
      var inner = token.replace(/^\[|\]$/g, "");
      if (IPV6.test(inner)) {
        var canonicalB = canonicalIpv6(inner);
        var reasonB = privateReason(canonicalB);
        return { kind: "ipv6", value: canonicalB, host: canonicalB, skip_reason: reasonB ? reasonB + " address" : null };
      }
    }

    if (/^[A-Fa-f0-9]+$/.test(token) && HASH_LENGTHS[token.length]) {
      return { kind: HASH_LENGTHS[token.length], value: token.toLowerCase(), host: "", skip_reason: null };
    }

    /* A proxy or firewall log writes a destination with its port:
       dst=no-such-host.example:8080. The port is not part of the name the sources
       are asked about, so it comes off the token the same way it already does for
       an address. Before this, the whole token failed every branch and the
       indicator vanished from a file that plainly contained it. */
    var withoutPort = token.replace(/:\d{1,5}$/, "");
    var nameCandidates = withoutPort !== token ? [withoutPort, token] : [token];
    for (var n = 0; n < nameCandidates.length; n++) {
      if (nameCandidates[n].indexOf("/") > -1 || nameCandidates[n].indexOf("@") > -1 ||
          nameCandidates[n].indexOf("\\") > -1) continue;
      var candidate = nameCandidates[n].replace(/\.$/, "").toLowerCase();
      /* www. is dropped before the collectors run, because a host's records belong to the
         name without it. That is a change to the analyst's own token, so the item keeps
         what was typed: a log line that said www.example.com must not be reported back as
         example.com with nothing said about it. */
      var asTyped = null;
      if (candidate.indexOf("www.") === 0) { asTyped = candidate; candidate = candidate.slice(4); }
      if (!validDomain(candidate)) continue;
      return { kind: "domain", value: candidate, host: candidate, as_typed: asTyped, skip_reason: null };
    }
    return null;
  }

  /* A token this tool will not query is still something the visitor put in the
     file, so the page counts it and says why instead of reporting that it found
     nothing. The reason is coarse on purpose: the point is that the file was read
     to the end, not that every word in a log is an indicator. */
  function setAsideReason(raw) {
    var token = trimToken(raw);
    if (!token) return "";
    if (/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(token)) return "email";
    if (/[^\x00-\x7F]/.test(token) && token.indexOf(".") > -1) return "idn";
    /* A name DNS cannot hold is not a name this tool can query, and "other" left the reader
       with a count and nothing to act on. The limits are the same 63 and 253 validDomain
       applies, so this names the reason that function turned the token down. */
    var name = token.replace(/\.$/, "");
    if (name.indexOf(".") > -1) {
      var labels = name.split(".");
      for (var i = 0; i < labels.length; i++) {
        if (labels[i].length > 63) return "long-label";
      }
      if (name.length > 253) return "long-name";
    }
    if (token.length < 2 || /^[^\w]+$/.test(token)) return "";
    return "other";
  }

  /* The text is read line by line so every item can name the line it came from:
     an analyst checking the page's answer wants to look at the line in their own
     file, not search the whole thing again. */
  function fromText(text, options) {
    var opts = options || {};
    var limit = typeof opts.limit === "number" ? opts.limit : 10;
    var maxScan = typeof opts.maxScanLines === "number" ? opts.maxScanLines : 20000;
    var lines = String(text == null ? "" : text).split(/\r?\n/);
    var scanned = Math.min(lines.length, maxScan);
    var items = [];
    var seen = Object.create(null);
    var stats = {
      lines: lines.length,
      lines_scanned: scanned,
      found: 0,
      duplicates: 0,
      capped: 0,
      by_kind: {},
      skipped: {},
      set_aside: {},
      set_aside_examples: {}
    };

    for (var n = 0; n < scanned; n++) {
      var tokens = refang(lines[n]).split(/[\s"'`<>|\\,;()\[\]{}]+/);
      for (var t = 0; t < tokens.length; t++) {
        var item = classifyToken(tokens[t]);
        if (!item) {
          var aside = setAsideReason(tokens[t]);
          if (aside) {
            stats.set_aside[aside] = (stats.set_aside[aside] || 0) + 1;
            var shown = trimToken(tokens[t]);
            var examples = stats.set_aside_examples[aside] || (stats.set_aside_examples[aside] = []);
            if (examples.length < ASIDE_EXAMPLES && shown.length <= ASIDE_EXAMPLE_CHARS &&
                examples.indexOf(shown) === -1) {
              examples.push(shown);
            }
          }
          continue;
        }
        var key = item.kind + "|" + item.value.toLowerCase();
        if (seen[key]) { stats.duplicates++; continue; }
        seen[key] = true;
        item.line = n + 1;
        if (item.skip_reason) {
          stats.skipped[item.kind] = (stats.skipped[item.kind] || 0) + 1;
          items.push(item);
          continue;
        }
        stats.found++;
        stats.by_kind[item.kind] = (stats.by_kind[item.kind] || 0) + 1;
        items.push(item);
      }
    }

    /* The cap is on indicators that will actually be queried; skipped items stay
       visible because their reason is part of the answer. `offset` is how a
       visitor works through a file bigger than one press without the page firing
       a hundred lookups at free sources at once: the next press starts where the
       last one stopped. */
    var offset = Math.max(0, typeof opts.offset === "number" ? opts.offset : 0);
    var seenQueryable = 0;
    var queried = 0;
    var kept = [];
    for (var i = 0; i < items.length; i++) {
      /* Skipped entries are reported once, on the first page: repeating them on
         every later page would list the same private address again each press. */
      if (items[i].skip_reason) { if (!offset) kept.push(items[i]); continue; }
      seenQueryable++;
      if (seenQueryable <= offset) continue;
      if (queried >= limit) { stats.capped++; continue; }
      queried++;
      kept.push(items[i]);
    }
    stats.queryable = seenQueryable;
    stats.offset = offset;
    stats.remaining = Math.max(0, seenQueryable - offset - queried);
    return { items: kept, stats: stats, limit: limit, offset: offset };
  }

  /* A file the visitor chose can be bigger than one press should hold. The read
     is bounded, but a bound nobody is told about is a silent cut: a 500 KB log
     read to 20 KB looks exactly like a file with a handful of indicators in it.
     So the caller gets the whole text up to the bound, cut on a line boundary,
     plus the numbers it did not read. */
  /* A link carries the list in its fragment. Two things can go wrong there, and
     both used to look identical to "this page was opened without a link": the
     fragment can hold something else, or it can be a list cut short by the chat
     app or terminal that carried it, which no longer decodes. Silence there is a
     plausible wrong answer - an empty box and no reason - so each case is named. */
  /* A saved case or batch file is JSON, and it arrives as bytes. Reading it as
     UTF-8 when it is UTF-16, or parsing a file that was cut short, produces the
     same flat "Unexpected token" whatever the cause, which sends a visitor looking
     for a corrupt file when the real answer is "this was saved as UTF-16" or "this
     download was truncated". So the parse reports what it saw. */
  function jsonDiagnosis(text, decoded) {
    var notes = [];
    if (decoded && decoded.encoding && decoded.encoding !== "utf-8") {
      notes.push("it was read as " + decoded.encoding.toUpperCase() + " because of its byte-order mark");
    }
    if (decoded && decoded.nuls) {
      notes.push("it holds " + decoded.nuls + " NUL character(s), so it is probably UTF-16 saved without a byte-order mark");
    }
    if (decoded && decoded.replaced) {
      notes.push(decoded.replaced + " character(s) could not be decoded");
    }
    var trimmed = String(text || "").replace(/\s+$/, "");
    var last = trimmed.charAt(trimmed.length - 1);
    if (trimmed && last !== "}" && last !== "]") {
      notes.push("it ends with " + JSON.stringify(last) + ", not a closing brace or bracket, so the file may have been cut short");
    }
    if (notes.length) {
      /* The parser's own sentence ends here, so the diagnosis starts a new one. */
      notes[0] = notes[0].replace(/^./, function (c) { return c.toUpperCase(); });
    }
    return notes.length ? ". " + notes.join("; ") + "." : "";
  }

  function readJson(bytes) {
    var decoded = decodeText(bytes);
    var text = decoded.text;
    if (!text.trim()) {
      return { decoded: decoded, payload: null,
               problem: "this file is empty, so there is nothing to replay" };
    }
    try {
      return { decoded: decoded, payload: JSON.parse(text), problem: "" };
    } catch (err) {
      return { decoded: decoded, payload: null,
               problem: "this file is not JSON: " + String((err && err.message) || err) +
                        jsonDiagnosis(text, decoded) };
    }
  }

  /* A permalink carries the list in the fragment, and a long link is exactly what gets
     cut when it is pasted into a chat or an email. A cut that leaves a valid encoding
     decodes to a shorter list and looks perfect, so the link carries the line count it
     was made with: a link that decodes to fewer lines than it claims was cut, and the
     page says so instead of filling the box with part of a list. */
  function hashFor(text) {
    var value = String(text == null ? "" : text);
    var lines = value.split("\n").filter(function (line) { return line.trim(); }).length;
    return "#i=" + encodeURIComponent(value) + "&n=" + lines;
  }

  function listFromHash(hash) {
    var raw = String(hash || "").replace(/^#/, "");
    if (!raw) return { text: "", problem: "" };
    if (raw.indexOf("i=") !== 0) {
      return { text: "", problem: "the address bar carries something other than a list (it does not start with i=), so the box was left as it is" };
    }
    var claimed = null;
    var body = raw.slice(2);
    var cut = body.lastIndexOf("&n=");
    if (cut !== -1) {
      claimed = parseInt(body.slice(cut + 3), 10);
      body = body.slice(0, cut);
    }
    try {
      var text = decodeURIComponent(body);
      if (claimed !== null && !isNaN(claimed)) {
        var lines = text.split("\n").filter(function (line) { return line.trim(); }).length;
        if (lines < claimed) {
          return { text: "", problem: "the link says it carried " + claimed + " line(s) of a list but only " +
            lines + " arrived, so it was cut when it was shared or copied. The box is empty rather than half-filled: " +
            "paste the list, or send the link again in one piece." };
        }
      }
      return { text: text, problem: "" };
    } catch (err) {
      return { text: "", problem: "the link in the address bar carries a list that cannot be read: " +
        String((err && err.message) || err) + ". A long link is often cut when it is shared or copied, and a cut link decodes to nothing. " +
        "The box is empty rather than half-filled; paste the list, or send the link again in one piece." };
    }
  }

  /* A file arrives as bytes, and its bytes say which encoding it uses. Reading a
     UTF-16 file as UTF-8 does not fail loudly: it yields NULs and replacement
     characters, the extractor finds nothing, and "no indicator found" is then a
     wrong answer about a file full of them. So the decoder reports the encoding it
     used and counts what it could not decode, and the page says both. */
  function decodeText(bytes) {
    var view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || []);
    var encoding = "utf-8";
    var offset = 0;
    if (view.length >= 2 && view[0] === 0xFF && view[1] === 0xFE) { encoding = "utf-16le"; offset = 2; }
    else if (view.length >= 2 && view[0] === 0xFE && view[1] === 0xFF) { encoding = "utf-16be"; offset = 2; }
    else if (view.length >= 3 && view[0] === 0xEF && view[1] === 0xBB && view[2] === 0xBF) { encoding = "utf-8"; offset = 3; }
    var text;
    try {
      text = new TextDecoder(encoding).decode(view.subarray(offset));
    } catch (err) {
      /* A runtime without that decoder is not a reason to guess: the bytes are
         decoded as UTF-8, and the failure is named in the count below. */
      text = new TextDecoder("utf-8").decode(view);
      encoding = "utf-8";
      return { text: text, encoding: encoding, replaced: text.length, nuls: 0, bytes: view.length,
               error: "this browser has no " + encoding + " decoder (" + String((err && err.message) || err) + ")" };
    }
    var replaced = 0;
    var nuls = 0;
    for (var i = 0; i < text.length; i++) {
      var code = text.charCodeAt(i);
      if (code === 0xFFFD) replaced++;
      else if (code === 0) nuls++;
    }
    return { text: text, encoding: encoding, replaced: replaced, nuls: nuls, bytes: view.length };
  }

  function wholeText(text, maxChars) {
    var whole = String(text == null ? "" : text);
    var max = typeof maxChars === "number" && maxChars > 0 ? maxChars : 2000000;
    if (whole.length <= max) return { text: whole, cut: null };
    /* The cut lands on a line break, never inside a token. Half a domain is a
       plausible wrong indicator, which is worse than a missing one; so a file with
       no line break inside the bound is cut at the last space, and a file with
       neither is not read at all and says why. */
    var at = whole.lastIndexOf("\n", max);
    var edge = "line";
    if (at < 1) {
      at = Math.max(whole.lastIndexOf(" ", max), whole.lastIndexOf("\t", max));
      edge = "space";
    }
    if (at < 1) { at = 0; edge = "none"; }
    var kept = whole.slice(0, at);
    return {
      text: kept,
      cut: { total_chars: whole.length, kept_chars: at,
             kept_lines: kept ? kept.split(/\r?\n/).length : 0, edge: edge }
    };
  }

  var api = { fromText: fromText, classifyToken: classifyToken, refang: refang, privateReason: privateReason,
    validDomain: validDomain, wholeText: wholeText, setAsideReason: setAsideReason, mappedIpv4: mappedIpv4,
    decodeText: decodeText, listFromHash: listFromHash, hashFor: hashFor,
    ASIDE_EXAMPLE_CHARS: ASIDE_EXAMPLE_CHARS, ASIDE_EXAMPLES: ASIDE_EXAMPLES,
    readJson: readJson, jsonDiagnosis: jsonDiagnosis };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_EXTRACT = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
