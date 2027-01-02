/* Browser collectors. Same field keys as the Python collectors, so a bundle
   made here replays in the CLI (and vice versa). */
(function (root) {
  "use strict";

  var DOH = "https://dns.google/resolve";
  var RDAP = "https://rdap.org";
  var CT = "https://api.certspotter.com/v1/issuances";
  var GEO = "https://ipwho.is";

  var HASH_LENGTHS = { 32: "md5", 40: "sha1", 64: "sha256" };

  /* Two limits, both needed. A single request that never answers would hold the
     page forever, so each fetch has its own timeout; and six collectors in a row
     each waiting eight seconds is still a minute of a visitor staring at
     "collecting", so the whole indicator has a budget and whatever did not run
     inside it is written into the evidence as not queried. A timeout is recorded
     as a source error with its URL, never as a quiet empty answer. */
  var REQUEST_TIMEOUT_MS = 8000;
  var INDICATOR_BUDGET_MS = 25000;
  var THROTTLE_PAUSE_MS = 1500;
  /* Set per enrich() call and cleared after it. batch.js queries one indicator at
     a time, so a module-level hook cannot report one indicator's wait as another's;
     it exists so the page can show that a pause is a throttle rather than a hang. */
  var waitHook = null;

  function newBudget(budgetMs) {
    return { deadline: Date.now() + (budgetMs || INDICATOR_BUDGET_MS), spent: false };
  }
  function budgetSpent(budget) {
    if (budget && Date.now() > budget.deadline) budget.spent = true;
    return !!(budget && budget.spent);
  }
  function budgetSkip(ev, source, url, budget) {
    ev.errors.push({
      source: source,
      source_url: url || "",
      error: "not queried: the " + Math.round((budget ? INDICATOR_BUDGET_MS : INDICATOR_BUDGET_MS) / 1000) +
        " s budget for this indicator was spent by the sources ahead of it",
      fetched_at: now()
    });
  }

  function now() { return new Date().toISOString().replace(/\.\d{3}Z$/, "Z"); }
  function field(key, value, source, url, at) {
    return { key: key, value: value, source: source, source_url: url, fetched_at: at || now() };
  }
  function validDomain(name) {
    if (name.length > 253 || name.indexOf(".") < 0) return false;
    var labels = name.replace(/\.$/, "").split(".");
    if (labels.length < 2) return false;
    for (var i = 0; i < labels.length; i++) {
      if (!/^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$/.test(labels[i])) return false;
    }
    return labels[labels.length - 1].length >= 2 && !/^\d+$/.test(labels[labels.length - 1]);
  }
  /* A colon is not an address. This used to answer "IPv6" for anything containing one,
     so `javascript:alert(1)` and `evil.example:443` were classified as addresses and sent
     to the RDAP address lookup. The browser's own URL parser accepts a bracketed literal
     only when it really is IPv6, which is the check that costs nothing here. */
  function isIpv6(text) {
    if (text.indexOf(":") === -1) return false;
    try {
      new URL("http://[" + text + "]/");
      return true;
    } catch (err) {
      return false;
    }
  }
  function isIp(text) {
    var v4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
    return v4.test(text) || isIpv6(text);
  }
  function classify(raw) {
    var text = String(raw || "").trim().replace(/^[<"']+|[>"']+$/g, "");
    if (!text) throw new Error("empty indicator");
    if (text.indexOf("://") > -1) {
      var u;
      try {
        u = new URL(text);
      } catch (err) {
        /* A URL that will not parse has no host to look up; saying "only http and https"
           for it, as the command line used to, names the wrong problem. One bracket around
           the address is its own wrong problem: the host is right there, so "no host to
           look up" sends the reader looking for something that is not missing. */
        throw new Error(bracketGap(text) ? BRACKET_URL_REFUSAL : "the URL has no host to look up");
      }
      if (u.protocol !== "http:" && u.protocol !== "https:") throw new Error("only http and https URLs are supported");
      if (!u.hostname) throw new Error("the URL has no host to look up");
      return { kind: "url", value: text, host: u.hostname.replace(/^\[|\]$/g, "").toLowerCase() };
    }
    if (isIp(text)) return { kind: text.indexOf(":") > -1 ? "ipv6" : "ipv4", value: text, host: text };
    if (/^[A-Fa-f0-9]+$/.test(text) && HASH_LENGTHS[text.length]) {
      return { kind: HASH_LENGTHS[text.length], value: text.toLowerCase(), host: "" };
    }
    var candidate = text.replace(/\.$/, "").toLowerCase();
    /* A bracketed address is how IPv6 appears inside a URL, and people paste it that way.
       The command line has always accepted it; the page did not, which made the same
       input an address in one copy and an error in the other. */
    if (candidate.charAt(0) === "[" && candidate.charAt(candidate.length - 1) === "]") {
      candidate = candidate.slice(1, -1);
    }
    if (isIp(candidate)) return { kind: candidate.indexOf(":") > -1 ? "ipv6" : "ipv4", value: candidate, host: candidate };
    if (validDomain(candidate)) {
      /* The list path has always dropped a leading "www." before querying, on the ground
         that a name's reputation belongs to the registrable name; the single box did not,
         so one page gave two answers for one input. Both drop it now, and both keep what
         was typed so the report can say which name it queried. */
      var asTyped = null;
      if (candidate.indexOf("www.") === 0) { asTyped = candidate; candidate = candidate.slice(4); }
      if (validDomain(candidate)) return { kind: "domain", value: candidate, host: candidate, as_typed: asTyped };
      return { kind: "domain", value: candidate, host: candidate, as_typed: asTyped };
    }
    throw new Error(BASE_REFUSAL + refusalHint(text));
  }

  /* What to do about it, when the input is a near miss this tool can name. The command
     line adds the same hint from the same shapes, and the parity table checks the two
     sentences are identical - a reader comparing the page with the terminal is
     comparing the words. */
  var BASE_REFUSAL = "not an IP address, domain, http(s) URL or 32/40/64 character file hash";
  var BRACKET_URL_REFUSAL = "the URL has one square bracket missing around its address; " +
    "paste it with both, like http://[2001:db8::1]/";

  /* One bracket in the authority of a URL is how an IPv6 link arrives when a copy stopped
     short. Only the part before the path counts: a bracket in a path is just a character,
     and calling that a missing bracket would be the same guess in the other direction. */
  function bracketGap(text) {
    var rest = text.slice(text.indexOf("://") + 3);
    var cut = rest.search(/[/?#]/);
    var authority = cut < 0 ? rest : rest.slice(0, cut);
    return (authority.indexOf("[") > -1) !== (authority.indexOf("]") > -1);
  }

  function refusalHint(text) {
    /* A bracketed address with one bracket missing is how it arrives when a copy of a URL
       stopped short. It used to fall through to the host-and-port hint, which named a port
       that is not in the input. */
    if ((text.charAt(0) === "[") !== (text.charAt(text.length - 1) === "]")) {
      var inner = text.charAt(0) === "[" ? text.slice(1) : text.slice(0, -1);
      if (isIp(inner)) {
        return " - that is an address with one square bracket missing; paste it with both " +
          "brackets or neither";
      }
    }
    if (/[^\x00-\x7F]/.test(text) && text.indexOf(".") > -1) {
      return " - that is an internationalised name; this tool queries ASCII names, so " +
        "paste the punycode form (it starts with xn--)";
    }
    if (/^[A-Fa-f0-9]+$/.test(text) && [31, 33, 39, 41, 63, 65].indexOf(text.length) > -1) {
      return " - that is " + text.length + " hexadecimal characters; a file hash is 32 (MD5), " +
        "40 (SHA-1) or 64 (SHA-256)";
    }
    /* The DNS limits are why a name like this is not a name, and the refusal used to say
       only that it was not one of the four kinds: true, and nothing to act on. */
    if (text.indexOf(".") > -1) {
      var name = text.replace(/\.$/, "");
      var labels = name.split(".");
      for (var i = 0; i < labels.length; i++) {
        if (labels[i].length > 63) {
          return " - that name has a label longer than 63 characters; DNS does not allow one, " +
            "so it is not a name this tool can query";
        }
      }
      if (name.length > 253) {
        return " - that name is longer than the 253 characters DNS allows";
      }
    }
    if (/^[^\s/]+\.[^\s/]+\/\S*$/.test(text)) {
      return " - that looks like a host and a path with no scheme; add http:// or https:// in front";
    }
    if (/%[^\s]+$/.test(text)) {
      return " - that is an address with a zone or interface suffix; drop the % and what " +
        "follows it, and paste the address on its own";
    }
    if (/^\S+:\d{1,5}$/.test(text)) {
      return " - that is a host and a port; paste the host on its own";
    }
    return "";
  }

  async function fetchOnce(url, accept, limit) {
    var controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = controller ? setTimeout(function () { controller.abort(); }, limit) : null;
    try {
      /* The browser follows redirects and the Fetch API does not expose the hops, so a
         page cannot apply the command line's policy. What it can do is make sure a hop
         can never carry anything of the visitor's: no cookies or auth on any request,
         and no referrer telling the landing host where the request came from. The final
         URL is kept and used as each field's source, so a redirect is still visible in
         the evidence even though the chain is not. */
      var resp = await fetch(url, {
        headers: accept ? { Accept: accept } : {},
        redirect: "follow",
        credentials: "omit",
        referrerPolicy: "no-referrer",
        signal: controller ? controller.signal : undefined
      });
      if (!resp.ok) {
        var err = new Error("HTTP " + resp.status);
        err.status = resp.status;
        err.finalUrl = resp.url || url;
        /* A source that refuses usually says why in the body. "HTTP 403" alone leaves
           the reader guessing whether the request was wrong or the plan was, so the
           parsed body is kept for the collector to use if it knows how. */
        try {
          var refused = JSON.parse(await resp.text());
          if (refused && typeof refused === "object" && (refused.code || refused.message)) {
            /* The source's own words, in the message every collector already records, so
               one rule covers all of them and matches the command line's refusal_text. */
            err.message = "HTTP " + resp.status + " (code " + refused.code + ": " + refused.message + ")";
          }
        } catch (ignored) { /* a body that is not JSON adds nothing */ }
        throw err;
      }
      return { data: await resp.json(), finalUrl: resp.url || url };
    } catch (err) {
      if (err && (err.name === "AbortError" || /aborted/i.test(String(err.message)))) {
        var timedOut = new Error("no answer within " + limit + " ms, so the request was abandoned");
        timedOut.timedOut = true;
        timedOut.finalUrl = url;
        throw timedOut;
      }
      throw err;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  /* A batch asks the same free source once per indicator, ten times in a minute. When one
     of them answers 429 it has said it does not want the next nine, and asking anyway
     costs a 1.5 s pause, a second request and - when the refusal turns into a hang - the
     whole 8 s deadline. Measured on the live page on 2026-12-28: four of ten indicators
     spent their full 8 s deadline on rdap.org after it began refusing, and every row of a
     six-indicator run carried the same Cert Spotter 429. So the refusal is remembered for
     the rest of the batch, and each later row says which source it did not ask again
     rather than reporting an HTTP error it never received. */
  var refusedHosts = null;

  function hostOf(url) {
    try { return new URL(url).host; } catch (err) { return String(url); }
  }

  /* A free source answering 429 is not down, it is saying "not so fast". One
     retry after a pause is the difference between a row that says "HTTP 429" and
     a row with an answer; a second 429 is reported as the source's answer. */
  async function jsonFetch(url, accept, timeoutMs) {
    var host = hostOf(url);
    var already = refusedHosts && refusedHosts[host];
    if (already) {
      var skip = new Error("not asked again: " + host + " answered HTTP " + already.status + " at " +
        already.at + " in this batch, so this row was left without it rather than asking a " +
        "source that had just refused");
      skip.status = already.status;
      skip.notRetried = true;
      throw skip;
    }
    var limit = timeoutMs || REQUEST_TIMEOUT_MS;
    try {
      return await fetchOnce(url, accept, limit);
    } catch (err) {
      if (!err || (err.status !== 429 && err.status !== 503)) throw err;
      if (refusedHosts) refusedHosts[host] = { status: err.status, at: now() };
      if (waitHook) waitHook(THROTTLE_PAUSE_MS, url, err.status);
      await new Promise(function (resolve) { setTimeout(resolve, THROTTLE_PAUSE_MS); });
      return await fetchOnce(url, accept, limit);
    }
  }

  var DNS_STATUS_NAMES = { 0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED" };

  function statusName(code) {
    return DNS_STATUS_NAMES[code] || ("RCODE" + code);
  }

  async function collectDns(ev, ind, budget) {
    if (budgetSpent(budget)) { budgetSkip(ev, "Google Public DNS (DoH)", DOH, budget); return; }
    var name = ind.host;
    var isAddress = ind.kind === "ipv4" || ind.kind === "ipv6";
    var types = isAddress ? ["PTR"] : ["A", "AAAA", "NS", "MX", "TXT", "CNAME"];

    /* Six record types, one resolver: asked in sequence they cost the sum of six
       round trips (measured 70-137 ms per domain), asked together they cost one.
       The answers are still written in the fixed type order, so the evidence
       bundle does not depend on which reply arrived first. */
    var queries = types.map(function (type) {
      var query = name;
      if (type === "PTR") query = name.indexOf(":") > -1 ? name : name.split(".").reverse().join(".") + ".in-addr.arpa";
      return { type: type, url: DOH + "?name=" + encodeURIComponent(query) + "&type=" + type };
    });

    var replies = await Promise.all(queries.map(function (q) {
      return jsonFetch(q.url, "application/dns-json").then(function (out) {
        return { ok: true, out: out };
      }, function (err) {
        return { ok: false, err: err };
      });
    }));

    var answers = {};
    var answered = [];
    for (var i = 0; i < queries.length; i++) {
      var type = queries[i].type;
      var url = queries[i].url;
      var reply = replies[i];
      if (!reply.ok) {
        ev.errors.push({ source: "Google Public DNS (DoH)", source_url: url, error: String(reply.err.message), fetched_at: now() });
        continue;
      }
      var out = reply.out;
      var status = out.data.Status;
      /* 0 is NOERROR and 3 is NXDOMAIN, a real answer. Anything else is the resolver
         failing, and a failed resolver has no Answer list - read as one, it says the
         name has no records at all. The command line tool was fixed for this; this is
         the page's copy of the same mistake. */
      if (status !== 0 && status !== 3) {
        ev.errors.push({ source: "Google Public DNS (DoH)", source_url: url,
                         error: "DNS Status " + status + " (" + statusName(status) + ") for " + type +
                                ", which is not an answer", fetched_at: now() });
        continue;
      }
      var records = (out.data.Answer || []).map(function (a) { return String(a.data).replace(/^"|"$/g, ""); });
      answers[type] = records;
      answered.push(type);
      if (type === "A") ev.fields.push(field("dns.status", statusName(status), "Google Public DNS (DoH)", url));
      if (records.length) ev.fields.push(field("dns." + type.toLowerCase(), records, "Google Public DNS (DoH)", url));
    }
    /* Only a query that answered can say the name has no addresses. With every query
       failed, "no addresses" is a claim nobody made - and it was enough to make a run
       where nothing worked look like a scored result. */
    /* An empty array is truthy in JavaScript, so `!answers.A` was false the moment the
       query answered with no records - the negative answer was never recorded, and the
       field only ever appeared when the query had failed. Both halves were backwards. */
    var hasA = !!(answers.A && answers.A.length);
    var hasAAAA = !!(answers.AAAA && answers.AAAA.length);
    if (!isAddress && answered.length && !hasA && !hasAAAA) {
      ev.fields.push(field("dns.addresses", [], "Google Public DNS (DoH)", DOH + "?name=" + encodeURIComponent(name) + "&type=A"));
    }
  }

  function vcardName(entity) {
    var vcard = entity.vcardArray;
    if (!vcard || !vcard[1]) return null;
    for (var i = 0; i < vcard[1].length; i++) {
      if (vcard[1][i][0] === "fn") return vcard[1][i][3];
    }
    return null;
  }
  /* Every email in a vcardArray, in the shapes registries actually send. The common
     one is a bare string in the value slot; the command line collector had the same
     bug and it is why neither side ever reported an abuse contact. */
  function vcardEmails(entity) {
    var vcard = entity.vcardArray;
    if (!vcard || !vcard[1]) return [];
    var out = [];
    for (var i = 0; i < vcard[1].length; i++) {
      var prop = vcard[1][i];
      if (!prop || prop[0] !== "email" || prop.length < 4) continue;
      var items = Array.isArray(prop[3]) ? prop[3] : [prop[3]];
      for (var j = 0; j < items.length; j++) {
        var item = items[j];
        if (typeof item === "string" && item.trim()) out.push(item.trim());
        else if (item && typeof item.value === "string" && item.value.trim()) out.push(item.value.trim());
      }
    }
    return out;
  }
  function findRole(entities, role) {
    for (var i = 0; i < (entities || []).length; i++) {
      var roles = entities[i].roles || [];
      if (roles.indexOf(role) > -1) return entities[i];
      var nested = findRole(entities[i].entities, role);
      if (nested) return nested;
    }
    return null;
  }

  /* Whether a URL is still rdap.org, so a 404 came from the bootstrap rather than a registry. */
  function atBootstrap(u) {
    try {
      var host = new URL(u).hostname.toLowerCase();
      return host === "rdap.org" || host === "www.rdap.org";
    } catch (e) {
      return true;
    }
  }

  async function collectRdap(ev, ind, budget) {
    if (["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) return;
    var url = RDAP + (isIp(ind.host) ? "/ip/" : "/domain/") + ind.host;
    if (budgetSpent(budget)) { budgetSkip(ev, "RDAP (rdap.org bootstrap)", url, budget); return; }
    var out;
    try {
      out = await jsonFetch(url, "application/rdap+json");
    } catch (err) {
      if (err.status === 404) {
        /* A 404 that never left rdap.org means the bootstrap could not name a registry for this
           object: an answer about this run, not a record of no registration. The command line read
           it as "no registration record exists" and fired a signal, so 2001:db8::1 scored 4/100 low
           on one run and 0/100 on the next; this is the page's copy of the same mistake. */
        var finalUrl = err.finalUrl || url;
        if (atBootstrap(finalUrl)) {
          ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: finalUrl,
                           error: "the bootstrap answered 404 without naming a registry for this object, so no registry was asked",
                           fetched_at: now() });
          return;
        }
        ev.fields.push(field("rdap.found", false, "RDAP (rdap.org bootstrap)", finalUrl));
        return;
      }
      ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: url, error: String(err.message), fetched_at: now() });
      return;
    }
    var data = out.data;
    var srcUrl = out.finalUrl;
    /* Some registries answer 200 with an RDAP error object. Read as data it says the
       domain exists, with no handle, events or nameservers. The command line tool was
       fixed for this; this is the page's copy of the same mistake. */
    if (!data || typeof data !== "object" || Array.isArray(data)) {
      ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: srcUrl,
                       error: "the RDAP body is not a JSON object", fetched_at: now() });
      return;
    }
    if (data.errorCode) {
      var title = data.title ? " (" + data.title + ")" : "";
      if (String(data.errorCode) === "404") {
        if (atBootstrap(srcUrl)) {
          ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: srcUrl,
                           error: "the bootstrap answered an RDAP error 404 without naming a registry for this object, so no registry was asked",
                           fetched_at: now() });
          return;
        }
        ev.fields.push(field("rdap.found", false, "RDAP (rdap.org bootstrap)", srcUrl));
        ev.fields.push(field("rdap.error", "errorCode 404" + title, "RDAP (rdap.org bootstrap)", srcUrl));
        return;
      }
      ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: srcUrl,
                       error: "RDAP answered 200 with errorCode " + data.errorCode + title, fetched_at: now() });
      return;
    }
    ev.fields.push(field("rdap.found", true, "RDAP (rdap.org bootstrap)", srcUrl));
    if (data.handle) ev.fields.push(field("rdap.handle", data.handle, "RDAP (rdap.org bootstrap)", srcUrl));
    var keys = { registration: "rdap.created", expiration: "rdap.expires", "last changed": "rdap.updated" };
    (data.events || []).forEach(function (e) {
      var key = keys[String(e.eventAction || "").toLowerCase()];
      if (key && e.eventDate) ev.fields.push(field(key, e.eventDate, "RDAP (rdap.org bootstrap)", srcUrl));
    });
    if (data.status) ev.fields.push(field("rdap.status", data.status, "RDAP (rdap.org bootstrap)", srcUrl));
    if (data.nameservers) {
      ev.fields.push(field("rdap.nameservers", data.nameservers.map(function (ns) { return String(ns.ldhName || "").toLowerCase(); }).filter(Boolean), "RDAP (rdap.org bootstrap)", srcUrl));
    }
    var registrar = findRole(data.entities, "registrar");
    if (registrar && vcardName(registrar)) ev.fields.push(field("rdap.registrar", vcardName(registrar), "RDAP (rdap.org bootstrap)", srcUrl));
    var abuseEntity = findRole(data.entities, "abuse");
    var abuseEmails = abuseEntity ? vcardEmails(abuseEntity) : [];
    if (abuseEmails.length) {
      var seenEmails = {};
      var uniqueEmails = abuseEmails.filter(function (e) {
        if (seenEmails[e]) return false;
        seenEmails[e] = true;
        return true;
      });
      ev.fields.push(field("rdap.abuse_email", uniqueEmails, "RDAP (rdap.org bootstrap)", srcUrl));
    }
    var created = ev.fields.filter(function (f) { return f.key === "rdap.created"; })[0];
    if (created && !isIp(ind.host)) {
      var age = Math.floor((Date.now() - new Date(created.value).getTime()) / 86400000);
      if (!isNaN(age)) ev.fields.push(field("rdap.age_days", age, "RDAP (rdap.org bootstrap)", srcUrl));
    }
    if (isIp(ind.host)) {
      if (data.name) ev.fields.push(field("rdap.network_name", data.name, "RDAP (rdap.org bootstrap)", srcUrl));
      if (data.country) ev.fields.push(field("rdap.country", data.country, "RDAP (rdap.org bootstrap)", srcUrl));
      if (data.type) ev.fields.push(field("rdap.network_type", data.type, "RDAP (rdap.org bootstrap)", srcUrl));
      if (data.startAddress && data.endAddress) ev.fields.push(field("rdap.network_range", data.startAddress + " - " + data.endAddress, "RDAP (rdap.org bootstrap)", srcUrl));
    }
  }

  /* Team Cymru answers for an address in a DNS name built from it: the octets reversed
     for IPv4, every nibble of the 128-bit address reversed for IPv6. The page used to
     return early for anything with a colon in it, so an IPv6 address produced no asn.*
     field and nothing saying ASN had not been looked up, while the command line asked
     origin6 and got an answer. Two answers again; this is the page catching up. */
  function cymruQuery(ip) {
    if (ip.indexOf(":") === -1) return ip.split(".").reverse().join(".") + ".origin.asn.cymru.com";
    var halves = ip.toLowerCase().split("::");
    var head = halves[0] ? halves[0].split(":") : [];
    var tail = halves.length > 1 && halves[1] ? halves[1].split(":") : [];
    var groups = [];
    var i;
    for (i = 0; i < head.length; i++) groups.push(head[i]);
    for (i = 0; i < 8 - head.length - tail.length; i++) groups.push("0");
    for (i = 0; i < tail.length; i++) groups.push(tail[i]);
    var nibbles = groups.map(function (g) { return ("0000" + g).slice(-4); }).join("");
    return nibbles.split("").reverse().join(".") + ".origin6.asn.cymru.com";
  }

  async function cymru(ev, ip, budget) {
    var query = cymruQuery(ip);
    var url = DOH + "?name=" + encodeURIComponent(query) + "&type=TXT";
    if (budgetSpent(budget)) { budgetSkip(ev, "Team Cymru IP-to-ASN (DNS)", url, budget); return; }
    try {
      var out = await jsonFetch(url, "application/dns-json");
      var status = out.data.Status;
      /* 0 is NOERROR and 3 is NXDOMAIN, a real answer. Anything else is the resolver
         failing, and read as an empty Answer list it says this address has no ASN. */
      if (status !== 0 && status !== 3) {
        throw new Error("DNS Status " + status + " from the resolver, which is not an answer");
      }
      var answers = (out.data.Answer || []).map(function (a) { return String(a.data).replace(/^"|"$/g, ""); });
      if (!answers.length) { ev.fields.push(field("asn.number", null, "Team Cymru IP-to-ASN (DNS)", url)); return; }
      var parts = answers[0].split("|").map(function (p) { return p.trim(); });
      if (parts.length >= 5) {
        ev.fields.push(field("asn.number", parseInt(parts[0].split(" ")[0], 10), "Team Cymru IP-to-ASN (DNS)", url));
        ev.fields.push(field("asn.prefix", parts[1], "Team Cymru IP-to-ASN (DNS)", url));
        ev.fields.push(field("asn.country", parts[2], "Team Cymru IP-to-ASN (DNS)", url));
        ev.fields.push(field("asn.registry", parts[3], "Team Cymru IP-to-ASN (DNS)", url));
        ev.fields.push(field("asn.allocated", parts[4], "Team Cymru IP-to-ASN (DNS)", url));
      }
      var asn = (ev.fields.filter(function (f) { return f.key === "asn.number"; })[0] || {}).value;
      if (asn) {
        var nameUrl = DOH + "?name=" + encodeURIComponent("AS" + asn + ".asn.cymru.com") + "&type=TXT";
        var nameOut = await jsonFetch(nameUrl, "application/dns-json");
        var nameAnswers = (nameOut.data.Answer || []).map(function (a) { return String(a.data).replace(/^"|"$/g, ""); });
        if (nameAnswers.length) {
          var nameParts = nameAnswers[0].split("|").map(function (p) { return p.trim(); });
          if (nameParts.length >= 5) ev.fields.push(field("asn.name", nameParts[4], "Team Cymru IP-to-ASN (DNS)", nameUrl));
        }
      }
    } catch (err) {
      ev.errors.push({ source: "Team Cymru IP-to-ASN (DNS)", source_url: url, error: String(err.message), fetched_at: now() });
    }
  }

  async function geo(ev, ip, suffix, budget) {
    var url = GEO + "/" + ip;
    if (budgetSpent(budget)) { budgetSkip(ev, "ipwho.is", url, budget); return; }
    try {
      var out = await jsonFetch(url);
      var data = out.data;
      if (!data || typeof data !== "object" || Array.isArray(data)) {
        throw new Error("the geolocation body is not a JSON object");
      }
      if (data.success === false) throw new Error(data.message || "lookup failed");
      /* A 200 carrying none of the fields this source exists for leaves the row looking
         as if geolocation had nothing to say. It is a failed source. */
      if (!data.country && !data.city && !data.connection && !data.type) {
        throw new Error("the response held none of country, city, connection or type, so nothing was recorded from it");
      }
      if (data.country) ev.fields.push(field("geo.country" + suffix, data.country, "ipwho.is", url));
      if (data.city) ev.fields.push(field("geo.city" + suffix, data.city, "ipwho.is", url));
      var c = data.connection || {};
      if (c.org || c.isp) ev.fields.push(field("geo.org" + suffix, c.org || c.isp, "ipwho.is", url));
      if (c.asn) ev.fields.push(field("geo.asn" + suffix, c.asn, "ipwho.is", url));
      if (data.type) ev.fields.push(field("geo.ip_type" + suffix, data.type, "ipwho.is", url));
    } catch (err) {
      ev.errors.push({ source: "ipwho.is", source_url: url, error: String(err.message), fetched_at: now() });
    }
  }

  async function ct(ev, ind, budget) {
    if (isIp(ind.host) || ["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) return;
    var url = CT + "?domain=" + encodeURIComponent(ind.host) + "&include_subdomains=true&expand=dns_names&expand=issuer";
    if (budgetSpent(budget)) { budgetSkip(ev, "Cert Spotter (SSLMate) CT API", url, budget); return; }
    try {
      var out = await jsonFetch(url);
      var issuances = out.data;
      /* A body that is not a list is not an issuance history: counting its keys put a
         number in the case file and then crashed the collector walking it. */
      if (!Array.isArray(issuances)) {
        var detail = "";
        if (issuances && typeof issuances === "object" && (issuances.code || issuances.message)) {
          detail = " (code " + issuances.code + ": " + issuances.message + ")";
        }
        ev.errors.push({ source: "Cert Spotter (SSLMate) CT API", source_url: out.finalUrl,
                         error: "the CT body is not a list of issuances" + detail, fetched_at: now() });
        return;
      }
      ev.fields.push(field("ct.issuance_count", issuances.length, "Cert Spotter (SSLMate) CT API", out.finalUrl));
      if (!issuances.length) return;
      var dates = issuances.map(function (i) { return new Date(i.not_before); }).filter(function (d) { return !isNaN(d); });
      if (dates.length) {
        dates.sort(function (a, b) { return a - b; });
        ev.fields.push(field("ct.earliest", dates[0].toISOString().replace(/\.\d{3}Z$/, "Z"), "Cert Spotter (SSLMate) CT API", out.finalUrl));
        ev.fields.push(field("ct.latest", dates[dates.length - 1].toISOString().replace(/\.\d{3}Z$/, "Z"), "Cert Spotter (SSLMate) CT API", out.finalUrl));
        var cutoff = Date.now() - 30 * 86400000;
        ev.fields.push(field("ct.issuances_last_30d", dates.filter(function (d) { return d.getTime() >= cutoff; }).length, "Cert Spotter (SSLMate) CT API", out.finalUrl));
      }
      var issuers = [];
      var names = [];
      issuances.forEach(function (item) {
        var name = item.issuer && item.issuer.name;
        if (name && issuers.indexOf(name) < 0) issuers.push(name);
        (item.dns_names || []).forEach(function (n) { if (names.indexOf(n) < 0) names.push(n); });
      });
      if (issuers.length) ev.fields.push(field("ct.issuers", issuers.sort(), "Cert Spotter (SSLMate) CT API", out.finalUrl));
      if (names.length) {
        ev.fields.push(field("ct.dns_names_sample", names.slice(0, 25), "Cert Spotter (SSLMate) CT API", out.finalUrl));
        ev.fields.push(field("ct.distinct_names", names.length, "Cert Spotter (SSLMate) CT API", out.finalUrl));
      }
    } catch (err) {
      ev.errors.push({ source: "Cert Spotter (SSLMate) CT API", source_url: url,
                       error: String(err.message), fetched_at: now() });
    }
  }

  function capError(text) {
    var value = String(text);
    return value.length > 300 ? value.slice(0, 300) + " ... [cut from " + value.length + " characters]" : value;
  }

  /* Applied once, after the collectors, so a message that was already cut is never cut
     again - the cut adds its own suffix, and re-cutting that would shorten the text and
     then report the wrong original length. */
  function capErrors(ev) {
    ev.errors.forEach(function (e) { e.error = capError(e.error); });
  }

  /* What this page reads and what the command line reads, as counts. The CSV carries them
     as a token on every row, because a row opened away from the page - in a ticket, a
     spreadsheet, an email - otherwise reads as a full run of every source, and seven of
     the twelve the command line has are never queried from a browser. The counts are
     checked against ioctrace/sources/ by scripts/check_page_sources.py, so this is a
     statement to be verified, not a number typed beside one. */
  var WEB_COVERAGE = { read: 5, total: 12 };

  var WEB_NOT_CHECKED = [
    "blocklist matching (Spamhaus DROP, OpenPhish, Phishing Army, Tor exit, Feodo): those lists are not served with CORS headers, so this page cannot read them - the CLI runs that check",
    "TLS certificate and HTTP response headers: a browser cannot read cross-origin response headers",
    "paid reputation services (VirusTotal, AbuseIPDB, GreyNoise): they need a key, so their opinion is deliberately not part of this verdict",
    "sandbox detonation of a file or a URL",
    "passive DNS history: no keyless source returns per-indicator history"
  ];

  async function enrich(raw, onStep, options) {
    var ind = classify(raw);
    var budget = newBudget(options && options.budgetMs);
    waitHook = (options && options.onWait) || null;
    /* Set on every call: a single indicator gets no memory (null), and a batch passes the
       same object for every row so one refusal covers the rest of it. */
    refusedHosts = (options && options.refusals) || null;
    var ev = {
      schema: "ioctrace.evidence/1",
      indicator: ind.value,
      /* The name that was typed, when normalisation changed it. The evidence stays keyed on
         the queried name; this is what lets the page say which name it queried. */
      as_typed: ind.as_typed || null,
      kind: ind.kind,
      host: ind.host,
      collected_at: now(),
      fields: [],
      errors: [],
      not_checked: WEB_NOT_CHECKED.slice()
    };
    if (["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) {
      ev.not_checked.unshift("file-hash reputation: abuse.ch retired its keyless file exports and MalwareBazaar now needs a free Auth-Key, so no keyless feed covers hashes");
      /* A hash is not a name or an address, so every collector this page runs would
         have nothing to ask about. Saying so once is the difference between "nothing
         applies to a hash" and "five sources went quiet". */
      ev.not_checked.push("DNS (Google Public DNS), RDAP, ASN (Team Cymru), geolocation (ipwho.is) and certificate transparency (Cert Spotter) cover names and addresses, not file hashes, so none of them was queried for this indicator");
      onStep && onStep("no keyless hash sources - returning a format-only bundle");
      capErrors(ev);
      return ev;
    }
    onStep && onStep("querying Google Public DNS");
    await collectDns(ev, ind, budget);
    onStep && onStep("querying RDAP registration data");
    await collectRdap(ev, ind, budget);
    var address = isIp(ind.host) ? ind.host : ((ev.fields.filter(function (f) { return f.key === "dns.a"; })[0] || { value: [] }).value || [])[0];
    if (address) {
      onStep && onStep("querying ASN and geolocation for " + address);
      await cymru(ev, address, budget);
      await geo(ev, address, isIp(ind.host) ? "" : "_resolved", budget);
    } else if (!isIp(ind.host)) {
      /* ASN and geolocation look up an address and there is none. Saying so is the
         difference between "not read" and "read and found nothing": without this the
         case showed no asn.* or geo.* field and no reason either. */
      ev.not_checked.push("ASN and geolocation were not queried: the name does not resolve to an address, so there is nothing to look up");
    }
    if (!isIp(ind.host)) {
      onStep && onStep("querying certificate transparency");
      await ct(ev, ind, budget);
    } else {
      /* A certificate belongs to a name. Skipping this silently left an address case with
         no ct.* field and no reason, which reads the same as a source that answered and
         had nothing to say. */
      ev.not_checked.push("certificate transparency covers names, not addresses, so it was not queried for this indicator");
    }
    waitHook = null;
    capErrors(ev);
    if (budget.spent) {
      ev.not_checked.unshift("the run spent its " + Math.round(INDICATOR_BUDGET_MS / 1000) +
        " s budget for this indicator before every collector answered; the sources it did not reach are listed under source errors, so this verdict is thinner than a full run");
    }
    return ev;
  }

  var api = { classify: classify, enrich: enrich, WEB_NOT_CHECKED: WEB_NOT_CHECKED,
              WEB_COVERAGE: WEB_COVERAGE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_COLLECT = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
