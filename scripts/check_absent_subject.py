#!/usr/bin/env python3
"""A guard whose subject has moved out of the document passes forever.

check_source_count.py accepted a broken README on 31 December because the claim it reads had moved from
the sample block into the sentence above it. The guard had nothing to break and exited 0. The same shape
arrived again the same evening in check_readme_figures.py: empty README.md and it reported "0 claim(s)
match" and passed.

So this copies the tree and asks two questions of two sets of guards:

  - a guard whose subject is a CLAIM IN A DOCUMENT: empty every document, and it must refuse;
  - a guard whose subject is an ARTEFACT IN THE TREE: delete that file, and it must refuse.

Refuse means exit 1 (it found a fault) or 3 (it could not decide). An exit 0 means the guard would not
notice its subject disappearing, which is the fault this file exists for. The second sweep is here
because check_ci_parity.py did exactly that until 1.1.386: with scripts/check_all.json deleted it
printed "CI runs 21 check(s) ... 0 declared; 0 unproven" and exited 0, so the one place a check could be
declared unable to run locally had vanished and the guard reported a pass.

Guards whose subject is the code rather than a document or an artefact are listed with that reason and
not run here; their absence is a missing file, which they already refuse.

    python3 scripts/check_absent_subject.py

Exit: 0 every listed guard refused, 1 one of them passed with its subject gone, 3 this could not run.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Guards whose subject is a claim in a document: empty the documents, and each must refuse.
DOCUMENT_GUARDS = [
    "check_browser_capture.py", "check_cta_hover.py", "check_evidence_table.py", "check_hero_stamp.py",
    "check_input_bounds.py", "check_limits_backed.py", "check_page_citations.py", "check_readme_figures.py",
    "check_source_count.py", "check_stage_names.py",
    # Added in 1.1.388, each after being measured: deleting index.html from a copy left the first three
    # printing "0 figure(s)", "0 grid(s)" and "0 section(s)" and exiting 0 - a measurement of nothing
    # reported as a pass. They refuse now, and the sweep holds them to it.
    "check_chart_text.py", "check_column_balance.py", "check_section_badges.py", "check_test_count.py",
]

# Guards whose subject is an artefact in the tree: delete the file, and each must refuse. The artefact
# named is the one this sweep removes; a guard that reads several is listed once against the first.
ARTEFACT_GUARDS = [
    ("check_bounds.py", "bounds.json"),
    ("check_test_delta.py", os.path.join("results", "test_counts.json")),
    ("check_page_weight.py", os.path.join("results", "page_weight.json")),
    ("check_figures_stale.py", os.path.join("results", "figures.json")),
    ("check_svg_claims.py", os.path.join("results", "figures.json")),
    ("check_cited_freshness.py", os.path.join("results", "figures.json")),
    ("check_readme_figures.py", os.path.join("bench", "results", "summary.json")),
    ("check_ci_parity.py", os.path.join("scripts", "check_all.json")),
    ("check_exclusion_route.py", os.path.join("scripts", "check_all.json")),
]

# Guards whose subject is a DIRECTORY: rename it away and each must refuse. Deleting a directory is the
# same question as deleting a file, and these five answer it the same way - proved by hand on 31 Dec
# before they were listed, so the table is a record of a measurement and not a guess.
DIRECTORY_GUARDS = [
    ("check_assets.py", os.path.join("docs", "img")),
    ("check_screenshots.py", os.path.join("docs", "img")),
    ("check_js_tests.py", "tests"),
    ("check_bench_split.py", os.path.join("bench", "results", "rows.csv")),
    ("check_page_sources.py", os.path.join("ioctrace", "sources")),
]

# Guards that read a document but whose subject is elsewhere, with the reason they are not run here.
NOT_DOCUMENT_SUBJECTS = {
    "check_bounds.py": "its subject is the bound-shaped lines in the code; bounds.json is the registry",
    "check_page_sources.py": "its subject is the source constants in the code",
    "check_type_scale.py": "its subject is the font sizes in style.css",
    "check_no_telemetry.py": "its subject is the host names in the shipped scripts",
    "check_list_markup.py": "it reads two pages, so emptying one leaves the other's lists",
    "check_svg_claims.py": "it reads every svg on both pages, so emptying one leaves the other",
    "check_readme_row_numbers.py": "its subject is README.md at HEAD, which a copied tree cannot show",
    "check_cited_freshness.py": "its citations live in several documents, not one",
}

DOCUMENTS = ["README.md", "index.html", "FACTS.md", "BOUNDS.md", os.path.join("docs", "SCORES.md")]
SKIP = (".git", "__pycache__", "cases")


def _copy(work: str, name: str) -> str:
    """A copy of this tree to break one thing in, with the paths that make a copy slow left out."""
    tree = os.path.join(work, name)
    shutil.copytree(ROOT, tree, ignore=shutil.ignore_patterns(*SKIP))
    return tree


def _run(tree: str, guard: str) -> subprocess.CompletedProcess:
    script = os.path.join(tree, "scripts", guard)
    if not os.path.exists(script):
        raise FileNotFoundError(guard)
    return subprocess.run([sys.executable, script], cwd=tree, capture_output=True, text=True)


def _last_line(done: subprocess.CompletedProcess) -> str:
    return ((done.stdout or done.stderr).strip().splitlines() or ["(no output)"])[-1]


def main() -> int:
    if not os.path.isdir(os.path.join(ROOT, "scripts")):
        print("absent subject: no scripts directory to run from", file=sys.stderr)
        return 3
    work = tempfile.mkdtemp(prefix="ioctrace-absent-")
    try:
        # Sweep 1: every document emptied, in its own copy.
        tree = _copy(work, "documents")
        emptied = []
        for name in DOCUMENTS:
            path = os.path.join(tree, name)
            if os.path.exists(path):
                with open(path, "w", encoding="utf-8"):
                    pass
                emptied.append(name)
        if len(emptied) < len(DOCUMENTS):
            print("absent subject: only %d of %d documents exist, so this cannot decide"
                  % (len(emptied), len(DOCUMENTS)), file=sys.stderr)
            return 3
        passed = []
        for guard in DOCUMENT_GUARDS:
            done = _run(tree, guard)
            if done.returncode == 0:
                passed.append((guard, _last_line(done)))
        # Sweep 2: one artefact deleted, in an UNTOUCHED copy - the emptied documents above would let a
        # guard fail for the wrong reason and prove nothing about the file it reads.
        artefacts = _copy(work, "artefacts")
        for guard, artefact in ARTEFACT_GUARDS:
            target = os.path.join(artefacts, artefact)
            if not os.path.exists(target):
                print("absent subject: %s names %s, which is not in this tree, so this cannot decide"
                      % (guard, artefact), file=sys.stderr)
                return 3
            hidden = target + ".absent-subject"
            os.rename(target, hidden)
            try:
                done = _run(artefacts, guard)
            finally:
                os.rename(hidden, target)
            if done.returncode == 0:
                passed.append(("%s (without %s)" % (guard, artefact), _last_line(done)))
        # Sweep 3: the same question for a guard whose subject is a directory.
        for guard, directory in DIRECTORY_GUARDS:
            target = os.path.join(artefacts, directory)
            if not os.path.exists(target):
                print("absent subject: %s names %s, which is not in this tree, so this cannot decide"
                      % (guard, directory), file=sys.stderr)
                return 3
            hidden = target + ".absent-subject"
            os.rename(target, hidden)
            try:
                done = _run(artefacts, guard)
            finally:
                os.rename(hidden, target)
            if done.returncode == 0:
                passed.append(("%s (without %s)" % (guard, directory), _last_line(done)))
        if passed:
            for guard, line in passed:
                print("ABSENT SUBJECT: %s passed with its subject gone: %s" % (guard, line),
                      file=sys.stderr)
            print("ABSENT SUBJECT: %d of %d guard(s) would not notice their subject disappearing"
                  % (len(passed), len(DOCUMENT_GUARDS) + len(ARTEFACT_GUARDS) + len(DIRECTORY_GUARDS)),
                  file=sys.stderr)
            return 1
        print("absent subject: %d document guard(s) run against %d emptied document(s), %d artefact "
              "guard(s) run with their file deleted and %d with their directory renamed away, and every "
              "one refused; %d guard(s) are listed with the reason their subject is none of those"
              % (len(DOCUMENT_GUARDS), len(emptied), len(ARTEFACT_GUARDS), len(DIRECTORY_GUARDS),
                 len(NOT_DOCUMENT_SUBJECTS)))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
