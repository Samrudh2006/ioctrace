#!/usr/bin/env python3
"""Compare the three fields the two scorers share directly, instead of through the sentence.

docs/TWO-SURFACES.md carried three rows marked `none yet` until this guard existed: the age of a source in
words, the phrase for a condition that lowered the score, and whether a source is listed. The sentence
comparison in check_statement_parity.py reaches them only where a committed case happens to make the
sentence carry the difference, which is the weaker claim the table records as `through the sentence`. This
compares each field on its own, so a disagreement names the field rather than the renderer.

The cases are chosen for the branches no committed case reaches, which is the rule in the document: a
comparison passes because nothing asked it about the branch. The age boundaries are the ones the two
languages disagree on by construction - 70.5 seconds was `70 minutes` here and `71 minutes` on the page
until the Python side stopped using banker's rounding - and the condition phrase's branches (one failed
source against many, a cached answer named for the first time against one already named, one field against
several) are the shapes a saved case rarely holds two of.

    python3 scripts/check_field_parity.py

Exit: 0 every field is the same on both surfaces, 1 one differs, 3 node is not here so the page's scorer
could not be run and nothing was compared.
"""

from __future__ import annotations

ANSWERS = (
    ("the age of a source, in words", "ioctrace/score.py:_age_text", "score.js:ageText",
     "compared on its own"),
    ("the phrase for a condition that lowered the score", "ioctrace/score.py:_condition_phrase",
     "score.js:conditionPhrase", "compared on its own"),
    ("whether a source is listed on a blocklist", "ioctrace/score.py:_listed", "score.js:listed",
     "compared on its own"),
)

import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.score import _age_text, _condition_phrase, _listed  # noqa: E402

SCORE_JS = os.path.join(ROOT, "score.js")

# One node process for every case. It prints one JSON object and nothing else, so a stray log line from a
# future edit is a failure here rather than a silently mangled comparison.
DRIVER = r"""
const score = require(process.env.IOCTRACE_SCORE_JS);
const payload = JSON.parse(process.env.IOCTRACE_FIELDS);
const out = {ages: {}, phrases: {}, listed: {}};
for (const key of Object.keys(payload.ages)) out.ages[key] = score.ageText(payload.ages[key]);
for (const key of Object.keys(payload.phrases)) {
  const c = payload.phrases[key];
  out.phrases[key] = score.conditionPhrase(c.kind, c.value, {});
}
for (const key of Object.keys(payload.listed)) out.listed[key] = score.listed(payload.listed[key]);
process.stdout.write(JSON.stringify(out));
"""

# Boundaries, both sides of each threshold, and the halves that used to round apart.
AGES = {
    "zero": 0, "one": 1, "eighty-nine": 89, "ninety": 90, "ninety-one": 91,
    "seventy-point-five": 70.5, "seventy-one-point-five": 71.5,
    "just-under-an-hour-and-a-half": 5399, "exactly-an-hour-and-a-half": 5400,
    "just-over-an-hour-and-a-half": 5401, "a-day": 86400,
}

PHRASES = {
    "one-failed-source": {"kind": "failed", "value": ["dns"]},
    "two-failed-sources": {"kind": "failed", "value": ["dns", "tls"]},
    "a-cooled-source": {"kind": "skipped",
                        "value": {"source": "dns", "refusals": 3, "answered": 4, "asked": 7}},
    "one-cached-field-named": {"kind": "cached",
                               "value": {"source": "dns", "fields": 1, "age_seconds": 42}},
    "two-cached-fields-named": {"kind": "cached",
                                "value": {"source": "dns", "fields": 2, "age_seconds": 4000}},
    "a-cached-field-with-no-age": {"kind": "cached",
                                   "value": {"source": "dns", "fields": 1, "age_seconds": None}},
}

LISTED = {
    "listed": {"listed": True, "matched": "example.com", "entries": 3},
    "not-listed": {"listed": False, "entries": 0},
    "empty": {},
    "a-string": {"listed": "yes"},
    "a-zero": {"listed": 0},
    "not-a-dict": None,
}


def ours() -> dict:
    return {
        "ages": {key: _age_text(value) for key, value in AGES.items()},
        "phrases": {key: _condition_phrase(case["kind"], case["value"], set())
                    for key, case in PHRASES.items()},
        "listed": {key: _listed(value) for key, value in LISTED.items()},
    }


def theirs() -> dict:
    if shutil.which("node") is None:
        raise SystemExit("FIELD PARITY: cannot decide - node is not here, so the page's scorer could not "
                         "be run and nothing was compared")
    payload = json.dumps({"ages": AGES, "phrases": PHRASES, "listed": LISTED})
    done = subprocess.run(["node", "-e", DRIVER], capture_output=True, text=True,
                          env=dict(os.environ, IOCTRACE_SCORE_JS=SCORE_JS, IOCTRACE_FIELDS=payload))
    if done.returncode != 0:
        raise SystemExit("FIELD PARITY: cannot decide - node exited %d running the page's scorer, so "
                         "nothing was compared:\n%s" % (done.returncode, (done.stderr or "").strip()[-800:]))
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise SystemExit("FIELD PARITY: cannot decide - the page's scorer printed something that is not "
                         "one JSON object, so nothing was compared:\n%s" % done.stdout.strip()[:800])


def main() -> int:
    mine = ours()
    page = theirs()
    problems = []
    compared = 0
    for group in ("ages", "phrases", "listed"):
        for key in sorted(mine[group]):
            compared += 1
            if mine[group][key] != (page.get(group) or {}).get(key):
                problems.append((group, key, mine[group][key], (page.get(group) or {}).get(key)))
    if problems:
        for group, key, ours_value, page_value in problems:
            print("FIELD PARITY: %s %s - the command line says %s and the page says %s"
                  % (group, key, json.dumps(ours_value), json.dumps(page_value)), file=sys.stderr)
        print("FIELD PARITY: %d of %d compared field(s) differ, so the two scorers do not agree on a field "
              "the page shows a reader" % (len(problems), compared), file=sys.stderr)
        return 1
    print("FIELD PARITY: %d field(s) across %d age(s), %d condition phrase(s) and %d listed case(s), every "
          "one the same on the command line and on the page"
          % (compared, len(AGES), len(PHRASES), len(LISTED)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
