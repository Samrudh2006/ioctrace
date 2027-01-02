/* The page's copies of the RDAP, CT, geo and ASN collectors, with fetch stubbed.
   Each of these was fixed on the command line for reading a wrong-shaped 200 as
   "this source had nothing to say". The page carries its own copies of the same
   logic, so the same four shapes are fixed here. */
const collect = require("../collect.js");

let failures = 0;
function eq(label, got, want) {
  const a = JSON.stringify(got), b = JSON.stringify(want);
  if (a !== b) { console.error("FAIL " + label + " - expected " + b + ", got " + a); failures++; }
}
function check(label, ok) { if (!ok) { console.error("FAIL " + label); failures++; } }

/* One source answers with `body`; every other source is offline for the case. */
function only(match, body, status) {
  global.fetch = function (url) {
    if (String(url).indexOf(match) === -1) {
      return Promise.reject(Object.assign(new Error("this source is offline for this case"), { status: 0 }));
    }
    const payload = typeof body === "string" ? body : JSON.stringify(body);
    return Promise.resolve({
      ok: true, status: status || 200,
      headers: { get: () => "application/json" },
      json: () => Promise.resolve(JSON.parse(payload)),
      text: () => Promise.resolve(payload)
    });
  };
}
/* Every request is recorded, and answered by the first route whose match appears in
   the URL. A route that is not listed rejects, so a collector that should not run
   shows up as a failure rather than as silence. */
function recording(routes) {
  const seen = [];
  global.fetch = function (url) {
    const u = String(url);
    seen.push(u);
    for (const route of routes) {
      if (u.indexOf(route.match) === -1) continue;
      const payload = typeof route.body === "string" ? route.body : JSON.stringify(route.body);
      /* `ok` follows the status, as fetch does: hard-coding true made every canned
         answer a success, so a refusal could not be expressed here at all. */
      return Promise.resolve({
        ok: (route.status || 200) < 400, status: route.status || 200,
        headers: { get: () => "application/json" },
        json: () => Promise.resolve(JSON.parse(payload)),
        text: () => Promise.resolve(payload)
      });
    }
    return Promise.reject(Object.assign(new Error("no route for " + u), { status: 0 }));
  };
  return seen;
}
function fields(ev, key) { return ev.fields.filter((f) => f.key === key); }
function errorsFrom(ev, source) { return ev.errors.filter((e) => String(e.source).indexOf(source) > -1); }

async function run() {
  const domain = collect.classify("example.com").value;
  const ip = collect.classify("8.8.8.8").value;

  /* 1. RDAP answers 200 with an errorCode: not a registration. */
  only("rdap.org", { errorCode: 429, title: "Too Many Requests" });
  let ev = await collect.enrich(domain, null, {});
  eq("a 200 with errorCode records no rdap.found", fields(ev, "rdap.found").length, 0);
  check("and is recorded as a failure naming the code",
    errorsFrom(ev, "RDAP").some((e) => String(e.error).includes("errorCode 429")));

  /* 2. A 404 is an answer only when a registry gave it. rdap.org is a bootstrap: it forwards the
     query to the registry that answers for the object, so a 404 that never left the bootstrap means
     it could not name a registry - an answer about the run, not about the indicator. Both were read
     as "no registration record exists" and fired a signal, which is how 2001:db8::1 scored 4/100 low
     on one run and 0/100 no_signal on the next, decided only by which of the two came back. */
  global.fetch = function (url) {
    return Promise.resolve({
      ok: false, status: 404,
      url: "https://rdap.arin.net/registry/domain/" + domain,
      headers: { get: () => "application/rdap+json" },
      text: () => Promise.resolve(""),
      json: () => Promise.reject(new Error("no body"))
    });
  };
  ev = await collect.enrich(domain, null, {});
  eq("a 404 from a registry records not found", (fields(ev, "rdap.found")[0] || {}).value, false);
  eq("and no failure", errorsFrom(ev, "RDAP").length, 0);

  /* 2b. The same 404 from the bootstrap itself is a non-answer, not a record. */
  only("rdap.org", { errorCode: 404, title: "Not Found" });
  ev = await collect.enrich(domain, null, {});
  eq("a bootstrap 404 records no rdap.found", fields(ev, "rdap.found").length, 0);
  check("and is recorded as a non-answer naming the bootstrap",
    errorsFrom(ev, "RDAP").some((e) => String(e.error).includes("without naming a registry")));

  /* 3. Cert Spotter answers with an error object: not a list, and not a count. */
  only("certspotter", { code: 401, message: "invalid token" });
  ev = await collect.enrich(domain, null, {});
  eq("an error object is not counted as issuances", fields(ev, "ct.issuance_count").length, 0);
  check("and is named as not a list",
    errorsFrom(ev, "Cert Spotter").some((e) => String(e.error).includes("not a list of issuances")));

  /* 4. ipwho.is answers with none of its fields: a failed source. */
  only("ipwho.is", { success: true });
  ev = await collect.enrich(ip, null, {});
  eq("a body with no geo fields records none", ev.fields.filter((f) => f.key.indexOf("geo.") === 0).length, 0);
  check("and is recorded as a failure",
    errorsFrom(ev, "ipwho.is").some((e) => String(e.error).includes("none of country")));

  /* 5. Team Cymru's resolver fails: not an address without an ASN. */
  only("dns.google", { Status: 2 });
  ev = await collect.enrich(ip, null, {});
  eq("SERVFAIL records no asn.number", fields(ev, "asn.number").length, 0);
  check("and is recorded as a failure naming the status",
    errorsFrom(ev, "Team Cymru").some((e) => String(e.error).includes("DNS Status 2")));

  /* 6. A name that does not resolve still gets a certificate-transparency query.
     The command line used to skip CT here because there was no address to connect
     to, and the parity harness never saw it: it calls the collectors directly and
     never runs either side's choice of which collectors to call. CT is an API query
     about the name, and a parked name's only evidence is often its old issuances. */
  const seen = recording([
    { match: "type=", body: { Status: 3 } },
    { match: "rdap.org", body: { errorCode: 404, title: "Not Found" } },
    { match: "certspotter", body: [] }
  ]);
  ev = await collect.enrich("does-not-resolve.example", null, {});
  check("a dead name still asks certificate transparency",
    seen.some((u) => u.indexOf("certspotter") > -1));
  eq("and records the empty issuance list as a count of zero", (fields(ev, "ct.issuance_count")[0] || {}).value, 0);
  eq("and records the negative DNS answer", (fields(ev, "dns.status")[0] || {}).value, "NXDOMAIN");

  /* 7. A refusal keeps the source's own words, and the long message is cut exactly the
     way the command line cuts it: same 300 characters, same suffix, once. */
  const longMessage = "Cannot search this name because it is not beneath an eTLD available " +
    "for public registration; if you need to monitor this domain, please contact " +
    "sslmate@sslmate.com to discuss alternative options and quote this ticket reference " +
    "in your message so the team can find the original request and the plan it was made under";
  recording([
    { match: "type=", body: { Status: 3 } },
    { match: "rdap.org", body: { errorCode: 404, title: "Not Found" } },
    { match: "certspotter", status: 403, body: { code: "not_allowed_by_plan", message: longMessage } }
  ]);
  ev = await collect.enrich("nx-refusal-ct.example", null, {});
  const ctError = (errorsFrom(ev, "Cert Spotter")[0] || {}).error || "";
  const full = "HTTP 403 (code not_allowed_by_plan: " + longMessage + ")";
  eq("the refusal names the API's own code and message",
    ctError.slice(0, "HTTP 403 (code not_allowed_by_plan: Cannot search".length),
    "HTTP 403 (code not_allowed_by_plan: Cannot search");
  eq("and is cut once, at the same 300 characters as the command line",
    ctError, full.slice(0, 300) + " ... [cut from " + full.length + " characters]");

  /* 8. A collector that does not apply to this kind of indicator says so. The page used
     to skip ASN and geolocation for a name with no address, and certificate transparency
     for an address, without a word: the case showed no asn.* or ct.* field and no reason,
     which reads the same as a source that answered and had nothing to say. */
  recording([{ match: "type=", body: { Status: 3 } }, { match: "rdap.org", body: { errorCode: 404 } }, { match: "certspotter", body: [] }]);
  ev = await collect.enrich("does-not-resolve.example", null, {});
  check("a name with no address says ASN and geolocation were not queried",
    ev.not_checked.some((line) => line.indexOf("ASN and geolocation were not queried") > -1));
  recording([{ match: "type=PTR", body: { Status: 3 } }, { match: "rdap.org", body: { errorCode: 404 } }, { match: "ipwho.is", body: { success: false } }, { match: "cymru", body: { Status: 3 } }]);
  ev = await collect.enrich("203.0.113.9", null, {});
  check("an address says certificate transparency does not cover it",
    ev.not_checked.some((line) => line.indexOf("certificate transparency covers names") > -1));

  /* 9. A file hash asks no network source at all. */
  const hashSeen = recording([]);
  ev = await collect.enrich("44d88612fea8a8f36de82e1278abb02f", null, {});
  eq("a hash makes no request", hashSeen.length, 0);
  check("and says why it has no reputation source",
    ev.not_checked.some((line) => line.indexOf("abuse.ch retired its keyless file exports") > -1));

  /* 10. A source that answers 429 in a batch is not asked again for the rest of it. Asking
     anyway cost a 1.5 s pause, a second request and - when the refusal hangs - the whole
     8 s deadline: on the live page four of ten indicators spent their deadline on
     rdap.org after it began refusing. The row that skipped it says which source and why,
     instead of reporting an HTTP error it never got. */
  {
    const seen = [];
    global.fetch = function (url) {
      const u = String(url);
      seen.push(u);
      if (u.indexOf("rdap.org") > -1) {
        return Promise.resolve({ ok: false, status: 429,
          headers: { get: () => "application/json" },
          json: () => Promise.resolve({ code: "rate_limited", message: "slow down" }),
          text: () => Promise.resolve(JSON.stringify({ code: "rate_limited", message: "slow down" })) });
      }
      return Promise.reject(Object.assign(new Error("offline for this case"), { status: 0 }));
    };
    const refusals = {};
    const firstRow = await collect.enrich("example.com", null, { refusals });
    const afterFirst = seen.length;
    const secondRow = await collect.enrich("example.net", null, { refusals });
    const secondRdap = seen.slice(afterFirst).filter((u) => u.indexOf("rdap.org") > -1);
    eq("a source that answered 429 is not asked again in the same batch", secondRdap.length, 0);
    const skipped = secondRow.errors.filter((e) => /not asked again/.test(e.error));
    check("and the row says it was not asked again", skipped.length > 0);
    check("naming the source's host", skipped.some((e) => /rdap\.org/.test(e.error)));
    check("and the status it refused with", skipped.some((e) => /429/.test(e.error)));
    check("while the first row carries the refusal it actually got",
      firstRow.errors.some((e) => /429/.test(e.error) && !/not asked again/.test(e.error)));
    const freshSeen = [];
    global.fetch = function (url) { freshSeen.push(String(url));
      return Promise.reject(Object.assign(new Error("offline for this case"), { status: 0 })); };
    await collect.enrich("example.org", null, { refusals: {} });
    check("a new batch asks the source again",
      freshSeen.some((u) => u.indexOf("rdap.org") > -1));
    const single = await collect.enrich("example.edu", null, {});
    check("a single indicator has no batch to remember", single.errors.length > 0);
  }

  if (failures) { console.error(failures + " check(s) failed"); process.exit(1); }
  console.log("collect sources: all checks passed");
}

run().catch((err) => { console.error("FAIL " + err.stack); process.exit(1); });
