/* Browser collectors. Same field keys as the Python collectors, so a bundle
   made here replays in the CLI (and vice versa). */
(function (root) {
  "use strict";

  var DOH = "https://dns.google/resolve";
  var RDAP = "https://rdap.org";
  var CT = "https://api.certspotter.com/v1/issuances";
  var GEO = "https://ipwho.is";

  var HASH_LENGTHS = { 32: "md5", 40: "sha1", 64: "sha256" };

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
  function isIp(text) {
    var v4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
    return v4.test(text) || text.indexOf(":") > -1;
  }
  function classify(raw) {
    var text = String(raw || "").trim().replace(/^[<"']+|[>"']+$/g, "");
    if (!text) throw new Error("empty indicator");
    if (text.indexOf("://") > -1) {
      var u = new URL(text);
      if (u.protocol !== "http:" && u.protocol !== "https:") throw new Error("only http and https URLs are supported");
      return { kind: "url", value: text, host: u.hostname.replace(/^\[|\]$/g, "").toLowerCase() };
    }
    if (isIp(text)) return { kind: text.indexOf(":") > -1 ? "ipv6" : "ipv4", value: text, host: text };
    if (/^[A-Fa-f0-9]+$/.test(text) && HASH_LENGTHS[text.length]) {
      return { kind: HASH_LENGTHS[text.length], value: text.toLowerCase(), host: "" };
    }
    var candidate = text.replace(/\.$/, "").toLowerCase();
    if (isIp(candidate)) return { kind: candidate.indexOf(":") > -1 ? "ipv6" : "ipv4", value: candidate, host: candidate };
    if (validDomain(candidate)) return { kind: "domain", value: candidate, host: candidate };
    throw new Error("not an IP address, domain, http(s) URL or 32/40/64 character file hash");
  }

  async function jsonFetch(url, accept) {
    var resp = await fetch(url, { headers: accept ? { Accept: accept } : {}, redirect: "follow" });
    if (!resp.ok) {
      var err = new Error("HTTP " + resp.status);
      err.status = resp.status;
      err.finalUrl = resp.url || url;
      throw err;
    }
    return { data: await resp.json(), finalUrl: resp.url || url };
  }

  async function collectDns(ev, ind) {
    var name = ind.host;
    var isAddress = ind.kind === "ipv4" || ind.kind === "ipv6";
    var types = isAddress ? ["PTR"] : ["A", "AAAA", "NS", "MX", "TXT", "CNAME"];
    var answers = {};
    for (var i = 0; i < types.length; i++) {
      var type = types[i];
      var query = name;
      if (type === "PTR") query = name.indexOf(":") > -1 ? name : name.split(".").reverse().join(".") + ".in-addr.arpa";
      var url = DOH + "?name=" + encodeURIComponent(query) + "&type=" + type;
      try {
        var out = await jsonFetch(url, "application/dns-json");
        var records = (out.data.Answer || []).map(function (a) { return String(a.data).replace(/^"|"$/g, ""); });
        answers[type] = records;
        if (type === "A") ev.fields.push(field("dns.status", out.data.Status === 0 ? "NOERROR" : "RCODE" + out.data.Status, "Google Public DNS (DoH)", url));
        if (records.length) ev.fields.push(field("dns." + type.toLowerCase(), records, "Google Public DNS (DoH)", url));
      } catch (err) {
        ev.errors.push({ source: "Google Public DNS (DoH)", source_url: url, error: String(err.message), fetched_at: now() });
      }
    }
    if (!isAddress && !answers.A && !answers.AAAA) {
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
  function findRole(entities, role) {
    for (var i = 0; i < (entities || []).length; i++) {
      var roles = entities[i].roles || [];
      if (roles.indexOf(role) > -1) return entities[i];
      var nested = findRole(entities[i].entities, role);
      if (nested) return nested;
    }
    return null;
  }

  async function collectRdap(ev, ind) {
    if (["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) return;
    var url = RDAP + (isIp(ind.host) ? "/ip/" : "/domain/") + ind.host;
    var out;
    try {
      out = await jsonFetch(url, "application/rdap+json");
    } catch (err) {
      if (err.status === 404) {
        ev.fields.push(field("rdap.found", false, "RDAP (rdap.org bootstrap)", err.finalUrl || url));
        return;
      }
      ev.errors.push({ source: "RDAP (rdap.org bootstrap)", source_url: url, error: String(err.message), fetched_at: now() });
      return;
    }
    var data = out.data;
    var srcUrl = out.finalUrl;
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

  async function cymru(ev, ip) {
    if (ip.indexOf(":") > -1) return;
    var query = ip.split(".").reverse().join(".") + ".origin.asn.cymru.com";
    var url = DOH + "?name=" + encodeURIComponent(query) + "&type=TXT";
    try {
      var out = await jsonFetch(url, "application/dns-json");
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

  async function geo(ev, ip, suffix) {
    var url = GEO + "/" + ip;
    try {
      var out = await jsonFetch(url);
      var data = out.data;
      if (data.success === false) throw new Error(data.message || "lookup failed");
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

  async function ct(ev, ind) {
    if (isIp(ind.host) || ["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) return;
    var url = CT + "?domain=" + encodeURIComponent(ind.host) + "&include_subdomains=true&expand=dns_names&expand=issuer";
    try {
      var out = await jsonFetch(url);
      var issuances = out.data;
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
      ev.errors.push({ source: "Cert Spotter (SSLMate) CT API", source_url: url, error: String(err.message), fetched_at: now() });
    }
  }

  var WEB_NOT_CHECKED = [
    "blocklist matching (Spamhaus DROP, OpenPhish, Phishing Army, Tor exit, Feodo): those lists are not served with CORS headers, so this page cannot read them - the CLI runs that check",
    "TLS certificate and HTTP response headers: a browser cannot read cross-origin response headers",
    "paid reputation services (VirusTotal, AbuseIPDB, GreyNoise): they need a key, so their opinion is deliberately not part of this verdict",
    "sandbox detonation of a file or a URL",
    "passive DNS history: no keyless source returns per-indicator history"
  ];

  async function enrich(raw, onStep) {
    var ind = classify(raw);
    var ev = {
      schema: "ioctrace.evidence/1",
      indicator: ind.value,
      kind: ind.kind,
      host: ind.host,
      collected_at: now(),
      fields: [],
      errors: [],
      not_checked: WEB_NOT_CHECKED.slice()
    };
    if (["md5", "sha1", "sha256"].indexOf(ind.kind) > -1) {
      ev.not_checked.unshift("file-hash reputation: abuse.ch retired its keyless file exports and MalwareBazaar now needs a free Auth-Key, so no keyless feed covers hashes");
      onStep && onStep("no keyless hash sources - returning a format-only bundle");
      return ev;
    }
    onStep && onStep("querying Google Public DNS");
    await collectDns(ev, ind);
    onStep && onStep("querying RDAP registration data");
    await collectRdap(ev, ind);
    var address = isIp(ind.host) ? ind.host : ((ev.fields.filter(function (f) { return f.key === "dns.a"; })[0] || { value: [] }).value || [])[0];
    if (address) {
      onStep && onStep("querying ASN and geolocation for " + address);
      await cymru(ev, address);
      await geo(ev, address, isIp(ind.host) ? "" : "_resolved");
    }
    if (!isIp(ind.host)) {
      onStep && onStep("querying certificate transparency");
      await ct(ev, ind);
    }
    return ev;
  }

  var api = { classify: classify, enrich: enrich, WEB_NOT_CHECKED: WEB_NOT_CHECKED };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.IOCTRACE_COLLECT = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
