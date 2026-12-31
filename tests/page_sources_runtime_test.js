/* Every source the page names leaves a trace in the evidence, for every kind of input.

The static half of this audit (`scripts/check_page_sources.py`) asks whether the page
says which sources it cannot read. This half asks the other question: for a given
indicator, does each source the page *does* read leave something behind - a field from
it, an error from it, or a line in not_checked saying why it was not asked? A source
that answers nothing at all is indistinguishable from a source that was never asked, and
that is the silent loss this repository keeps finding.

Fetch is stubbed to answer every source, so a missing trace is the page's decision, not
a network failure.
*/
const collect = require("../collect.js");

let failures = 0;
function fail(message) { console.error("FAIL " + message); failures++; }

const SOURCES = [
  { source: "Google Public DNS (DoH)", key: "Google Public DNS" },
  { source: "RDAP (rdap.org bootstrap)", key: "RDAP" },
  { source: "Team Cymru IP-to-ASN (DNS)", key: "Team Cymru" },
  { source: "ipwho.is", key: "ipwho.is" },
  { source: "Cert Spotter (SSLMate) CT API", key: "certificate transparency" }
];

function answering() {
  global.fetch = function (url) {
    const u = String(url);
    let body;
    if (u.indexOf("dns.google") > -1) {
      const type = new URL(u).searchParams.get("type");
      const name = new URL(u).searchParams.get("name") || "";
      if (name.indexOf("origin.asn.cymru.com") > -1 || name.indexOf("origin6.asn.cymru.com") > -1) {
        body = { Status: 0, Answer: [{ data: '"15169 | 8.8.8.0/24 | US | arin | 1992-12-01"' }] };
      } else if (name.indexOf("asn.cymru.com") > -1) {
        body = { Status: 0, Answer: [{ data: '"15169 | US | arin | 2000-03-30 | GOOGLE, US"' }] };
      } else if (type === "PTR") {
        body = { Status: 0, Answer: [{ data: "dns.google." }] };
      } else if (type === "A") {
        body = { Status: 0, Answer: [{ data: "93.184.216.34" }] };
      } else if (type === "AAAA") {
        body = { Status: 0, Answer: [{ data: "2606:2800:220:1:248:1893:25c8:1946" }] };
      } else if (type === "MX") {
        body = { Status: 0, Answer: [{ data: "0 mail.example.com." }] };
      } else if (type === "NS") {
        body = { Status: 0, Answer: [{ data: "a.iana-servers.net." }] };
      } else {
        body = { Status: 0, Answer: [{ data: '"v=spf1 -all"' }] };
      }
    } else if (u.indexOf("rdap.org") > -1) {
      body = { handle: "TEST-1", ldhName: "example.com", status: ["active"],
               entities: [{ roles: ["registrar"],
                            vcardArray: ["vcard", [["fn", {}, "text", "Test Registrar"]]],
                            entities: [{ roles: ["abuse"],
                                         vcardArray: ["vcard", [["fn", {}, "text", "Test Abuse Desk"],
                                                                ["email", {}, "text", "abuse@test-registrar.example"]]] }] }] };
    } else if (u.indexOf("ipwho.is") > -1) {
      body = { success: true, country: "United States", city: "Ashburn", type: "IPv4",
               connection: { asn: 15169, org: "Google LLC", isp: "Google" } };
    } else if (u.indexOf("certspotter") > -1) {
      body = [];
    } else {
      return Promise.reject(new Error("a source the page should not be asking: " + u));
    }
    const payload = JSON.stringify(body);
    return Promise.resolve({
      ok: true, status: 200,
      headers: { get: () => "application/json" },
      json: () => Promise.resolve(JSON.parse(payload)),
      text: () => Promise.resolve(payload)
    });
  };
}

function trace(ev, entry) {
  if (ev.fields.some((f) => f.source === entry.source)) return "a field";
  if (ev.errors.some((e) => e.source === entry.source)) return "an error";
  if (ev.not_checked.some((line) => line.indexOf(entry.key) > -1)) return "a named skip";
  return null;
}

const CASES = [
  { label: "an IPv4 address", input: "8.8.8.8" },
  { label: "an IPv6 address", input: "2001:4860:4860::8888" },
  { label: "a domain", input: "example.com" },
  { label: "a URL", input: "https://example.com/login" },
  { label: "a SHA-256 hash", input: "44d88612fea8a8f36de82e1278abb02f" }
];

(async function () {
  for (const item of CASES) {
    answering();
    const ev = await collect.enrich(item.input);
    for (const entry of SOURCES) {
      const got = trace(ev, entry);
      if (!got) {
        fail(item.label + " (" + item.input + "): " + entry.source +
             " left no field, no error and no named skip - nothing says it was ever asked");
      }
    }
    /* A field, an error or a skip is not enough on its own: the trace has to be the
       right one. A source that answered is a field; one that failed is an error. */
    if (item.input !== "44d88612fea8a8f36de82e1278abb02f") {
      for (const entry of SOURCES) {
        if (trace(ev, entry) === "a named skip" && entry.source !== "Cert Spotter (SSLMate) CT API") {
          fail(item.label + ": " + entry.source + " answered everything, yet the page skipped it");
        }
      }
    }
  }

  /* And the other direction: a source that fails must say so by name, not go quiet.
     Each source is taken offline by the request it owns, so the failure lands on that
     source and not on a neighbour that shares a host (Cymru asks the same resolver). */
  const OFFLINE = {
    "Google Public DNS (DoH)": (u) => u.indexOf("dns.google") > -1 && u.indexOf("cymru") === -1,
    "RDAP (rdap.org bootstrap)": (u) => u.indexOf("rdap.org") > -1,
    "Team Cymru IP-to-ASN (DNS)": (u) => u.indexOf("cymru.com") > -1,
    "ipwho.is": (u) => u.indexOf("ipwho.is") > -1,
    "Cert Spotter (SSLMate) CT API": (u) => u.indexOf("certspotter") > -1
  };
  for (const entry of SOURCES) {
    answering();
    const stub = global.fetch;
    const down = OFFLINE[entry.source];
    global.fetch = function (url) {
      if (down(String(url))) return Promise.reject(new Error("offline for this case"));
      return stub(url);
    };
    const ev = await collect.enrich("example.com");
    if (!ev.errors.some((e) => e.source === entry.source)) {
      fail("with " + entry.source + " offline, the evidence names no error from it");
    }
  }

  /* The abuse contact. RDAP sends it as a bare string in the vcard value slot, nested
     inside the registrar's entity for .com, and the page read neither shape - so a
     reader could not tell a registry with no abuse contact from a page that never
     looked. The command line collector had the same bug. */
  answering();
  {
    const ev = await collect.enrich("example.com");
    const abuse = ev.fields.filter((f) => f.key === "rdap.abuse_email")[0];
    if (!abuse) {
      fail("RDAP answered with an abuse contact and the page reported none");
    } else if (!abuse.value || abuse.value[0] !== "abuse@test-registrar.example") {
      fail("the page reported the wrong abuse contact: " + JSON.stringify(abuse.value));
    } else if (!abuse.source_url || !abuse.fetched_at) {
      fail("the abuse contact carries no source URL or no fetch time");
    }
  }

  if (failures) {
    console.error(failures + " source trace(s) missing");
    process.exit(1);
  }
  console.log("all checks passed: " + CASES.length + " inputs, " + SOURCES.length +
              " sources each, every one leaving a trace");
})();
