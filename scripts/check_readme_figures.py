"""The README's figures are read, not only the test count.

Two kinds of hand-stated number live in the README and nothing looked at either:

- the header image's alt text repeats the headline claims - "50 of 50 listed indicators
  flagged, 0 of 25 popular domains flagged, p95 8.978 s per indicator" - and an alt text
  is a copy like any other, invisible on the page and easy to leave behind when the bench
  is re-measured;
- any "N of M" in prose whose denominator is one the committed run produces. The table in
  the measured section is generated from `bench/results/summary.json`, so it cannot drift;
  a sentence beside it can.

The badge is the third copy of the test count, and `scripts/check_test_count.py` reads it
now. This guard covers what is left: the alt text and any "N of M" that claims to be a
measured figure.

    python3 scripts/check_readme_figures.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
SUMMARY = os.path.join(ROOT, "bench", "results", "summary.json")

PAIR = re.compile(r"\b(\d{1,6}) of (\d{1,6})\b")

# The README quotes a wrong figure on purpose, to explain the check that caught it:
# 'changing one of the four copies of "50 of 50" to "51 of 50" passed'. That is exempt
# only in that sentence - the marker is the phrase "copies of" before the number on the
# same line - because exempting the pair itself would also exempt the header alt, which
# is exactly where a stale claim hides.
ILLUSTRATION = re.compile(r"copies of")
P95 = re.compile(r"p95\s+([\d.]+)\s*s")


def runs() -> list:
    """(label, numerator, denominator) for the committed run and every older one."""
    out = []
    for path in [SUMMARY] + sorted(glob.glob(os.path.join(ROOT, "bench", "results", "summary-*.json"))):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        out.append(("%s malicious flagged" % os.path.basename(path),
                    data["detection"]["malicious_flagged"], data["sample"]["malicious_total"]))
        out.append(("%s benign flagged" % os.path.basename(path),
                    data["detection"]["benign_flagged"], data["sample"]["benign_total"]))
        out.append(("%s fields with provenance" % os.path.basename(path),
                    data["provenance"]["fields_with_provenance"], data["provenance"]["fields"]))
        out.append(("%s replayed cases" % os.path.basename(path),
                    data["replay"]["matched"], data["replay"]["cases"]))
    return out


def check(text: str) -> tuple:
    """(problems, claims checked) for a README's text, against the committed runs."""
    committed = runs()
    denominators = {}
    for label, num, den in committed:
        denominators.setdefault(den, set()).add(num)

    # The sentence that reports the generator self-test states its own case count as "N of N",
    # and that count is not a detection figure: comparing it with the run's 0 of 25 says
    # nothing. It is declared in docs/readme-claims.json under not_detection_figures for the
    # shared check_readme_numbers.py, and dropped here for the same reason - a true sentence
    # should not have to be reworded to get past a guard.
    text = re.sub(r"requires it to fail[^.]*\.", " ", text)
    problems = []
    checked = 0
    for match in PAIR.finditer(text):
        num, den = int(match.group(1)), int(match.group(2))
        if den not in denominators:
            continue  # not a claim about a committed run
        line_start = text.rfind("\n", 0, match.start()) + 1
        if ILLUSTRATION.search(text[line_start:match.start()]):
            continue  # a quoted example of a wrong figure, on purpose
        checked += 1
        if num not in denominators[den]:
            problems.append("the README says %d of %d, and no committed run produces that "
                            "(%s)" % (num, den, ", ".join(
                                "%d of %d" % (n, den) for n in sorted(denominators[den]))))

    with open(SUMMARY, encoding="utf-8") as fh:
        summary = json.load(fh)
    latency = summary.get("latency_seconds") or {}
    # The README states three p95 figures now: the whole run, and the two halves of the
    # source-state split. Each has to be one of those three - a stale or mistyped p95
    # still fails, and the split cannot be quoted as if it were the overall figure.
    allowed = [latency.get("p95")]
    split = summary.get("latency_by_source_state") or {}
    for group in ("every_source_answered", "a_source_failed_or_refused"):
        allowed.append((split.get(group) or {}).get("p95"))
    allowed = [float(v) for v in allowed if v is not None]
    stated = P95.findall(text)
    if stated:
        if not allowed:
            problems.append("the README states a p95 latency and the committed run has none")
        else:
            for value in stated:
                checked += 1
                if not any(abs(float(value) - want) <= 0.0005 for want in allowed):
                    problems.append("the README states p95 %s s, and the committed run's p95 figures "
                                    "are %s" % (value, ", ".join("%.3f s" % w for w in allowed)))

    return problems, checked


def main() -> int:
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    problems, checked = check(text)
    if problems:
        for problem in problems:
            print("readme figures: " + problem, file=sys.stderr)
        return 1
    if not checked:
        # A guard whose subject has moved out of the document passes forever. Found by emptying every
        # document in a copy of the tree and running the guards that read them: this one reported
        # "0 claim(s) match" and exited 0, which is cannot-decide wearing a pass.
        print("README figures: found no p95 or field-count claim in README.md to check, so nothing was "
              "decided. Either the sentence moved - point this guard at its new home - or it was "
              "removed, which is the fault.", file=sys.stderr)
        return 3
    print("README figures: %d claim(s) match the committed run" % checked)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
