/* One snapshot of the page's collectors, with every request answered from a
   scenario file instead of the network. The other half of the comparison
   bench/parity_collectors.py runs.

   Usage: node bench/collect_snapshot.js scenario.json > page.json */
const collect = require("../collect.js");

/* The sources the page and the command line both implement. Blocklists, TLS and
   HTTP are command-line only and are not compared. */
const SHARED = new Set([
  "Google Public DNS (DoH)",
  "RDAP (rdap.org bootstrap)",
  "Cert Spotter (SSLMate) CT API",
  "ipwho.is",
  "Team Cymru IP-to-ASN (DNS)"
]);

function stub(routes) {
  global.fetch = function (url) {
    const u = String(url);
    const route = routes.find((r) => u.indexOf(r.match) > -1);
    if (!route) return Promise.reject(new Error("this scenario has no answer for " + u));
    const body = JSON.stringify(route.body || {});
    /* `ok` follows the status, as fetch does. Hard-coding true made every canned answer
       a success, so a scenario could not express a refusal at all and a 403 case would
       have been read as a 200 with a strange body. */
    return Promise.resolve({
      ok: (route.status || 200) < 400, status: route.status || 200, url: u,
      headers: { get: () => "application/json" },
      json: () => Promise.resolve(JSON.parse(body)),
      text: () => Promise.resolve(body)
    });
  };
}

async function main() {
  const scenario = require(require("path").resolve(process.argv[2]));
  const out = [];
  for (const c of scenario.cases) {
    stub(c.routes || []);
    const ev = await collect.enrich(c.indicator, null, {});
    const fields = {};
    ev.fields.filter((f) => SHARED.has(f.source)).forEach((f) => { fields[f.key] = f.value; });
    const errors = Array.from(new Set(ev.errors.map((e) => e.source).filter((s) => SHARED.has(s)))).sort();
    const error_text = {};
    ev.errors.filter((e) => SHARED.has(e.source)).forEach((e) => { error_text[e.source] = e.error; });
    out.push({ indicator: c.indicator, fields, errors, error_text });
  }
  console.log(JSON.stringify(out, null, 1));
}

main().catch((err) => { console.error(err.stack); process.exit(1); });
