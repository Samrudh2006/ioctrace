#!/usr/bin/env python3
"""The same verdict, in two languages, has to be the same sentence.

`ioctrace/score.py` and `score.js` are two implementations of one scorer, because the page runs in a
browser and the command line runs on a machine and neither can import the other. Both render the
sentence a reader pastes into a report. On 2 January 1.1.481 shipped a lower-bound clause written
twice by hand, and the two did not say the same thing: the command line said "The score is therefore a
lower bound: the signal that source owns could only have raised it." and the page said "The score is a
lower bound: a signal from that source could only have raised it." Measured over the committed bench,
378 of 440 cases produced two different sentences for the same evidence, and every one of them was
this clause. tests/test_verdict_statement.py pinned the Python words; nothing pinned the page's, and
bench/parity.js compares score, band and signal ids - never the sentence.

So this guard compares the sentence itself, on every committed case and on the edge cases the bench
does not contain: no failure, one failed source that owns a signal, three of them, a failed source
that owns no signal at all, a hash no source covers, a cached answer, a cooled source, a repeated
field, and the four shapes the lower-bound clause can take.

    python3 scripts/check_statement_parity.py

Exit 0 every bundle produces one sentence on both surfaces, 1 they differ, 3 node is not here, so the
page's scorer could not be run and nothing was compared.
"""

from __future__ import annotations

ANSWERS = (
    ("the verdict sentence for a saved case", "ioctrace/score.py:statement", "score.js:statement",
     "compared on its own"),
    ("the band a score falls in", "ioctrace/score.py:_band", "score.js:band", "compared on its own"),
    ("the score a set of indicators produces", "ioctrace/score.py:evaluate", "score.js:evaluate",
     "compared on its own"),
    # The lower bound is compared on its own by scripts/check_field_parity.py now; a row here would be the
    # same question twice, and the weaker of the two claims would be the one a reader saw.
)


import glob
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.evidence import Evidence  # noqa: E402
from ioctrace.score import evaluate, statement  # noqa: E402

SCORE_JS = os.path.join(ROOT, "score.js")

# One node process for every bundle: the page's scorer is loaded once and asked about all of them.
# It prints one JSON object and nothing else, so a stray log line from a future edit is a failure
# here rather than a silently mangled comparison.
DRIVER = r"""
const fs = require("fs");
const score = require(process.env.IOCTRACE_SCORE_JS);
const payload = JSON.parse(fs.readFileSync(process.env.IOCTRACE_PARITY_PAYLOAD, "utf8"));
const out = {bundles: {}, verdicts: {}};
for (const id of Object.keys(payload.bundles)) {
  const verdict = score.evaluate(payload.bundles[id]);
  out.bundles[id] = {score: verdict.score, band: verdict.band, statement: score.statement(verdict)};
}
for (const id of Object.keys(payload.verdicts)) {
  out.verdicts[id] = score.statement(payload.verdicts[id]);
}
process.stdout.write(JSON.stringify(out));
"""

AT = "2027-01-02T00:00:00Z"


def _field(key, value, source="Direct HTTP request (socket)", url="https://example.test/", at=AT):
    return {"key": key, "value": value, "source": source, "source_url": url, "fetched_at": at}


def _bundle(kind, fields, errors, indicator="example.com", host="example.com"):
    return {"schema": "ioctrace.evidence/1", "indicator": indicator, "kind": kind, "host": host,
            "collected_at": AT, "fields": fields, "errors": errors, "not_checked": []}


def _failed(source, url="https://example.test/x"):
    return {"source": source, "source_url": url, "error": "rate limited by the free API (HTTP 429)"}


def synthetic_bundles() -> dict:
    """The cases the committed bench does not hold, one per branch of the sentence.

    The bench is 440 real runs, which is why the 378 differences were findable at all - but it holds
    no case with three failed sources that own signals, and none where a source that owns nothing
    failed, so those branches would be compared against nothing.
    """
    return {
        # No failure: no partial clause and no lower-bound clause at all.
        "no-failure": _bundle("domain", [_field("web.http_status", 503)], []),
        # One failed source that owns a signal: the singular clause.
        "one-culprit": _bundle("domain", [_field("web.http_status", 503)], [_failed("RDAP")]),
        # Three, each owning a signal: the plural clause, and the one the page got wrong in the
        # same way as the command line until this guard existed.
        "three-culprits": _bundle("domain", [_field("web.http_status", 503)],
                                  [_failed("RDAP"), _failed("Cert Spotter"),
                                   _failed("Direct HTTP request (socket)")]),
        # A failure that owns no signal: geolocation raises none, so the score is not a lower bound.
        "culprit-owns-nothing": _bundle("domain", [_field("web.http_status", 503)],
                                        [_failed("ipwho.is")]),
        # A hash: no keyless source covers it, so nothing was asked and nothing can fail.
        "hash-no-fields": _bundle("sha256", [], [], indicator="d41d8cd98f00b204e9800998ecf8427e",
                                  host=""),
        # No field at all and a failure: "no source answered" rather than a reassuring band.
        "nothing-answered": _bundle("domain", [], [_failed("RDAP")]),
        # A cached answer, whose age the sentence states in the unit a reader would use.
        "cached-answer": _bundle("domain", [
            _field("ct.from_cache", {"cached_at": "2027-01-01T22:50:00Z", "age_seconds": 70},
                   source="Cert Spotter", url="https://api.certspotter.com/v1/issuances"),
            _field("ct.issuances_last_30d", 3, source="Cert Spotter",
                   url="https://api.certspotter.com/v1/issuances", at="2027-01-01T22:50:00Z"),
        ], []),
        # A source the breaker cooled: it was never asked, and the sentence says which and why.
        "cooled-source": _bundle("domain", [
            _field("web.http_status", 503),
            _field("blocklist.skipped", {"skipped_until": "2027-01-02T01:00:00Z",
                                         "source": "Phishing Army", "answered": 1, "asked": 4,
                                         "refusals_in_a_row": 3},
                   source="Phishing Army", url="https://phishing.army/download/phishing_army_blocklist.txt"),
        ], []),
        # One key is one value: a repeated key keeps the first, on both surfaces. Scored as a burst
        # it would be 100 certificates in 30 days on a 30-day-old domain.
        "repeated-key": _bundle("domain", [
            _field("rdap.age_days", 30, source="RDAP", url="https://rdap.org/domain/example.com"),
            _field("ct.issuances_last_30d", 1, source="Cert Spotter",
                   url="https://api.certspotter.com/v1/issuances"),
            _field("ct.issuances_last_30d", 100, source="Cert Spotter",
                   url="https://api.certspotter.com/v1/issuances"),
        ], []),
    }


def synthetic_verdicts() -> dict:
    """Verdicts handed straight to statement(), so every shape of the clause is compared.

    The lower-bound clause has four shapes and the bench reaches one of them: a culprit the failed
    clause already named, because a culprit is always a failed source. The other three exist for a
    verdict that did not come from evaluate() - a case file edited by hand, a future caller - and a
    clause that only two of the three surfaces can render is the fault this guard is for.
    """
    base = {
        "score": 5, "band": "low", "no_answer": False,
        "band_meaning": "one weak signal; treat as unconfirmed",
        "signals": [{"id": "http_server_error", "weight": 5, "label": "Host answers with a 5xx status",
                     "detail": "HTTP 503", "evidence": "web.http_status"}],
        "not_checked": [],
        "basis": {"fields": 1, "fields_with_provenance": 1, "provenance_ratio": 1.0,
                  "sources_answered": 1, "sources_asked": 1, "sources_failed": 0,
                  "failed_sources": [], "cached_answers": [], "skipped_sources": [],
                  "signals_fired": 1, "weight_total": 216, "kind": "domain"},
    }
    named_one = json.loads(json.dumps(base))
    named_one.update({"lower_bound": True, "lower_bound_because": ["RDAP"]})
    named_one["basis"].update({"sources_asked": 2, "sources_failed": 1, "failed_sources": ["RDAP"]})
    named_many = json.loads(json.dumps(base))
    named_many.update({"lower_bound": True,
                       "lower_bound_because": ["RDAP", "Cert Spotter"]})
    named_many["basis"].update({"sources_asked": 3, "sources_failed": 2,
                                "failed_sources": ["Cert Spotter", "RDAP"]})
    unnamed_one = json.loads(json.dumps(base))
    unnamed_one.update({"lower_bound": True, "lower_bound_because": ["RDAP"]})
    unnamed_many = json.loads(json.dumps(base))
    unnamed_many.update({"lower_bound": True, "lower_bound_because": ["RDAP", "Cert Spotter"]})
    no_culprit = json.loads(json.dumps(base))
    no_culprit.update({"lower_bound": True, "lower_bound_because": []})
    return {"named-one": named_one, "named-many": named_many, "unnamed-one": unnamed_one,
            "unnamed-many": unnamed_many, "no-culprit": no_culprit}


def committed_bundles() -> tuple:
    """Every committed case, as (id, evidence). The id is the path a reader can open."""
    found = {}
    for pattern in (os.path.join(ROOT, "cases", "*.json"),
                    os.path.join(ROOT, "bench", "results", "cases", "*.json")):
        for path in sorted(glob.glob(pattern)):
            try:
                with open(path, encoding="utf-8") as handle:
                    payload = json.load(handle)
            except (OSError, ValueError) as problem:
                raise SystemExit("statement parity: %s cannot be read (%s), so the bench this guard "
                                 "compares is not the bench in the tree" % (path, problem))
            if "evidence" in payload:
                found[os.path.relpath(path, ROOT)] = payload["evidence"]
    return found


def python_side(bundles: dict, verdicts: dict) -> dict:
    out = {"bundles": {}, "verdicts": {}}
    for name, evidence in bundles.items():
        verdict = evaluate(Evidence.from_dict(evidence))
        out["bundles"][name] = {"score": verdict["score"], "band": verdict["band"],
                                "statement": statement(verdict)}
    for name, verdict in verdicts.items():
        out["verdicts"][name] = statement(verdict)
    return out


def page_side(bundles: dict, verdicts: dict) -> dict:
    if not shutil.which("node"):
        raise SystemExit("node is not on PATH, so the page's scorer could not be run and nothing was "
                         "compared")
    if not os.path.exists(SCORE_JS):
        raise SystemExit("score.js is not in this tree, so there is no page scorer to compare")
    tree = mkcase()
    try:
        payload_path = os.path.join(tree, "payload.json")
        with open(payload_path, "w", encoding="utf-8") as handle:
            json.dump({"bundles": bundles, "verdicts": verdicts}, handle)
        env = dict(os.environ, IOCTRACE_SCORE_JS=SCORE_JS, IOCTRACE_PARITY_PAYLOAD=payload_path)
        done = subprocess.run(["node", "-e", DRIVER], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=120)
    finally:
        shutil.rmtree(tree, ignore_errors=True)
    if done.returncode != 0:
        raise SystemExit("node exited %d running the page's scorer, so nothing was compared:\n%s"
                         % (done.returncode, (done.stderr or done.stdout).strip()[:2000]))
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise SystemExit("the page's scorer printed something that is not JSON, so nothing was "
                         "compared:\n%s" % (done.stdout or "").strip()[:2000])


def main() -> int:
    bundles = committed_bundles()
    extra = synthetic_bundles()
    verdicts = synthetic_verdicts()
    everything = dict(bundles)
    everything.update(extra)
    if not bundles:
        print("STATEMENT PARITY: the tree holds no committed case to compare, so this guard examined "
              "nothing", file=sys.stderr)
        return 1
    mine = python_side(everything, verdicts)
    theirs = page_side(everything, verdicts)
    problems = []
    for name in sorted(everything):
        ours = mine["bundles"][name]
        page = theirs["bundles"].get(name) or {}
        for key in ("score", "band", "statement"):
            if ours[key] != page.get(key):
                problems.append((name, key, ours[key], page.get(key)))
    for name in sorted(verdicts):
        ours = mine["verdicts"][name]
        page = theirs["verdicts"].get(name)
        if ours != page:
            problems.append((name, "statement", ours, page))
    if problems:
        for name, key, ours, page in problems[:8]:
            print("FAIL %s: the command line says %s and the page says %s"
                  % (name, json.dumps(ours), json.dumps(page)), file=sys.stderr)
        print("STATEMENT PARITY: %d of %d compared value(s) differ, so the page and the command line "
              "do not say the same thing about the same verdict"
              % (len(problems), len(everything) * 3 + len(verdicts)), file=sys.stderr)
        return 1
    print("STATEMENT PARITY: %d committed case(s) and %d synthetic case(s), every one scoring to the "
          "same number, the same band and the same sentence on the command line and on the page"
          % (len(bundles), len(extra) + len(verdicts)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
