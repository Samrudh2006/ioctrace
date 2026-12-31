#!/usr/bin/env python3
"""A guard whose subject has moved out of the document passes forever.

check_source_count.py accepted a broken README on 31 December because the claim it reads had moved from
the sample block into the sentence above it. The guard had nothing to break and exited 0. The same shape
arrived again the same evening in check_readme_figures.py: empty README.md and it reported "0 claim(s)
match" and passed.

So this copies the tree, empties every document a guard reads, and runs the guards whose subject lives in
one. Each must refuse: exit 1 (it found a fault) or 3 (it could not decide). An exit 0 means the guard
would not notice its subject disappearing, which is the fault this file exists for.

Guards whose subject is the code rather than a document are listed with that reason and not run here;
their absence is a missing file, which they already refuse.

    python3 scripts/check_absent_subject.py

Exit: 0 every listed guard refused, 1 one of them passed on an empty document, 3 this could not run.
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
]

# Guards that read a document but whose subject is elsewhere, with the reason they are not run here.
NOT_DOCUMENT_SUBJECTS = {
    "check_bounds.py": "its subject is the bound-shaped lines in the code; bounds.json is the registry",
    "check_page_sources.py": "its subject is the source constants in the code",
    "check_type_scale.py": "its subject is the font sizes in style.css",
    "check_no_telemetry.py": "its subject is the host names in the shipped scripts",
    "check_list_markup.py": "it reads two pages, so emptying one leaves the other's lists",
    "check_svg_claims.py": "it reads every svg on both pages, so emptying one leaves the other",
    "check_readme_row_numbers.py": "it reads the measured section and the FACTS table, which are two copies",
    "check_cited_freshness.py": "its citations live in several documents, not one",
}

DOCUMENTS = ["README.md", "index.html", "FACTS.md", "BOUNDS.md", os.path.join("docs", "SCORES.md")]


def main() -> int:
    if not os.path.isdir(os.path.join(ROOT, "scripts")):
        print("absent subject: no scripts directory to run from", file=sys.stderr)
        return 3
    work = tempfile.mkdtemp(prefix="ioctrace-absent-")
    try:
        tree = os.path.join(work, "tree")
        shutil.copytree(ROOT, tree, ignore=shutil.ignore_patterns(".git", "__pycache__", "cases"))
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
            script = os.path.join(tree, "scripts", guard)
            if not os.path.exists(script):
                print("absent subject: %s is listed and not there" % guard, file=sys.stderr)
                return 3
            done = subprocess.run([sys.executable, script], cwd=tree, capture_output=True, text=True)
            if done.returncode == 0:
                passed.append((guard, (done.stdout or done.stderr).strip().splitlines()[-1:]))
        if passed:
            for guard, line in passed:
                print("ABSENT SUBJECT: %s passed with every document empty: %s"
                      % (guard, line[0] if line else "(no output)"), file=sys.stderr)
            print("ABSENT SUBJECT: %d of %d guard(s) would not notice their subject disappearing"
                  % (len(passed), len(DOCUMENT_GUARDS)), file=sys.stderr)
            return 1
        print("absent subject: %d guard(s) run against %d emptied document(s), and every one refused; "
              "%d guard(s) are listed with the reason their subject is not a document"
              % (len(DOCUMENT_GUARDS), len(emptied), len(NOT_DOCUMENT_SUBJECTS)))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
