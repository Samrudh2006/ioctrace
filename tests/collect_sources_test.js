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

  /* 2. RDAP answers 200 with errorCode 404: a real not-found. */
  only("rdap.org", { errorCode: 404, title: "Not Found" });
  ev = await collect.enrich(domain, null, {});
  eq("errorCode 404 records not found", fields(ev, "rdap.found")[0].value, false);
  eq("and no failure", errorsFrom(ev, "RDAP").length, 0);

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

  if (failures) { console.error(failures + " check(s) failed"); process.exit(1); }
  console.log("collect sources: all checks passed");
}

run().catch((err) => { console.error("FAIL " + err.stack); process.exit(1); });
