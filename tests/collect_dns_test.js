/* The page's own DNS collector, with fetch stubbed.
   The command line tool learned this at f0d32b2: a resolver failure is not a name
   with no records. The page had the same mistake, and here it was worse - the
   empty `dns.addresses` field was enough to make a run where nothing worked look
   like a scored result instead of no result. */
const collect = require("../collect.js");
const score = require("../score.js");

let failures = 0;
function eq(label, got, want) {
  const a = JSON.stringify(got), b = JSON.stringify(want);
  if (a !== b) { console.error("FAIL " + label + " - expected " + b + ", got " + a); failures++; }
}
function check(label, ok) { if (!ok) { console.error("FAIL " + label); failures++; } }

/* Only DoH is answered; every other source is offline, so these cases are about the
   DNS collector and nothing else can quietly supply a field. */
function stub(status, answer) {
  global.fetch = function (url) {
    if (String(url).indexOf("dns.google") === -1) {
      return Promise.reject(new Error("this source is offline for this case"));
    }
    const body = { Status: status };
    if (answer) body.Answer = answer;
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/dns-json" },
                             json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
  };
}

async function run() {
  const ind = collect.classify("example.com");

  /* 1. Every request fails: no fields at all, and therefore no result. */
  global.fetch = function () { return Promise.reject(new Error("simulated network failure")); };
  let ev = await collect.enrich(ind.value, null, {});
  eq("a total failure records no field", ev.fields.map((f) => f.key), []);
  check("and records the failures", ev.errors.length > 0);
  let v = score.evaluate(ev);
  eq("the verdict says no answer", v.no_answer, true);
  check("and does not present a band meaning", v.band_meaning.includes("no source answered"));

  /* 2. SERVFAIL: a failed source, not "this name has no addresses". */
  stub(2);
  ev = await collect.enrich(ind.value, null, {});
  eq("SERVFAIL records no dns.addresses", ev.fields.filter((f) => f.key === "dns.addresses").length, 0);
  check("SERVFAIL is recorded as an error naming the status",
    ev.errors.some((e) => String(e.error).includes("SERVFAIL")));
  eq("and the verdict is no answer", score.evaluate(ev).no_answer, true);

  /* 3. NXDOMAIN: a real negative answer, kept. */
  stub(3);
  ev = await collect.enrich(ind.value, null, {});
  const addresses = ev.fields.filter((f) => f.key === "dns.addresses")[0];
  check("NXDOMAIN records an empty address list", addresses && JSON.stringify(addresses.value) === "[]");
  const status = ev.fields.filter((f) => f.key === "dns.status")[0];
  eq("NXDOMAIN is named", status && status.value, "NXDOMAIN");
  eq("and the verdict is an answer", score.evaluate(ev).no_answer, false);

  /* 4. A real answer still reads, and the signal for a dead name does not fire. */
  stub(0, [{ type: 1, data: "93.184.216.34" }]);
  ev = await collect.enrich(ind.value, null, {});
  const a = ev.fields.filter((f) => f.key === "dns.a")[0];
  eq("a real A answer is recorded", a && a.value, ["93.184.216.34"]);
  eq("the status is NOERROR", ev.fields.filter((f) => f.key === "dns.status")[0].value, "NOERROR");
  eq("and no signal fires", score.evaluate(ev).signals.map((s) => s.id), []);

  if (failures) { console.error(failures + " check(s) failed"); process.exit(1); }
  console.log("collect: all checks passed");
}

run().catch((err) => { console.error("FAIL " + err.stack); process.exit(1); });
