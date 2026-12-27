#!/usr/bin/env node
/* What the DNS phase costs, and what the whole indicator costs around it.

   The collector asks the resolver for A, AAAA, NS, MX, TXT and CNAME. Asked one
   after another that is the sum of six round trips; asked together it is one. The
   script times the DNS phase on its own (the gap between the first two progress
   callbacks) and the whole enrich beside it, so the saving is visible and so the
   thing that actually dominates - a third-party API, not the resolver - is not
   hidden behind a single number.

       node bench/measure_dns.js [runs-per-domain]
*/
"use strict";
const path = require("path");
const collect = require(path.join(__dirname, "..", "collect.js"));

const INDICATORS = ["example.com", "github.com", "cloudflare.com", "wikipedia.org", "openai.com"];
const runs = parseInt(process.argv[2] || "2", 10);

function stats(values) {
  const clean = values.filter((n) => typeof n === "number").sort((a, b) => a - b);
  if (!clean.length) return { samples: values, mean_ms: null, median_ms: null };
  return {
    samples: values,
    mean_ms: Math.round(clean.reduce((s, n) => s + n, 0) / clean.length),
    median_ms: clean[Math.floor(clean.length / 2)],
    min_ms: clean[0],
    max_ms: clean[clean.length - 1]
  };
}

(async () => {
  const dns = [];
  const total = [];
  for (const indicator of INDICATORS) {
    for (let i = 0; i < runs; i++) {
      const marks = [];
      const t0 = Date.now();
      await collect.enrich(indicator, function () { marks.push(Date.now()); });
      total.push(Date.now() - t0);
      if (marks.length > 1) dns.push(marks[1] - marks[0]);
    }
  }
  console.log(JSON.stringify({
    indicators: INDICATORS,
    runs_per_indicator: runs,
    dns_phase: stats(dns),
    whole_indicator: stats(total)
  }, null, 2));
})();
