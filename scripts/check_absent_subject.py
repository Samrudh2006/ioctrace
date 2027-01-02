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

import glob
import os
import shutil
import subprocess
import sys

from temp_root import mkcase  # noqa: E402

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
    # Added in 1.1.389 from the same measurement: each exited 1 with its document deleted, so each is a
    # document subject the sweep can hold.
    "check_cli_page_parity.py", "check_page_search.py", "check_readme_render.py", "check_replay_claim.py",
    # 1.1.392: it reads the field count out of both pages, so emptying them leaves it nothing to check.
    "check_page_fields.py",
    # 1.1.395: it reads the durability sentence out of index.html.
    "check_page_durability.py",
    # 1.1.415: it reads the replay claim out of index.html, and an emptied page leaves it nothing to compare.
    "check_page_replay_claim.py",
]

# Guards whose subject is the repository, the installed package or the network rather than a file in the
# tree: there is nothing to delete, and the honest line is the reason. Each was checked to refuse when
# its subject is absent - a missing repository, an unreachable remote, a package that will not start -
# and the reason names what it would take to measure it by deletion, which is nothing.
REPOSITORY_SUBJECTS = {
    "check_absent_subject.py": "it is the sweep itself; its subject is the other guards' subjects",
    "check_all.py": "it runs every guard; its subject is the registry of guards, and a missing one is a "
                    "missing file it reports",
    "check_commit_identity.py": "its subject is the commits' author and committer, which live in git "
                                "history rather than in a file",
    "check_generators_fail.py": "it is the mutation harness for the generators; its subject is the other "
                                "scripts' cases",
    "check_guards_fail.py": "it is the mutation harness for the guards; its subject is the other guards",
    "check_history_window.py": "its subject is how far back this clone can see, which is the clone",
    "check_served_files.py": "its subject is the deployed site over HTTP: a copied tree is not a website, so there "
                             "is nothing to delete, and it already exits 3 when the site cannot be reached",
    "check_standard.py": "its subject is the served page's computed styles in a browser: a copied tree has no "
                         "server and no browser, and it already exits 3 when neither is there",
    "check_install.py": "its subject is the package installed into a throwaway environment, and it fails "
                        "when that package will not import or start",
    "check_live.py": "its subject is the served site, which no deletion in this tree can remove",
    "check_pushed.py": "its subject is the remote branch; an unreachable remote exits 3 and is covered by "
                       "tests/test_check_pushed_fetch.py",
    "check_cannot_decide.py": "its subject is the exit status of the other guards when their tools are "
                              "hidden, which a copied tree still produces: it runs them rather than "
                              "reading a file",
}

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


def coverage() -> tuple:
    """(counts per bucket, guards with no line at all).

    The point of this function is the second half: a guard added tomorrow must not be silent. Every
    guard file has to be in at least one bucket - measured by deletion here, measured by mutation in
    scripts/check_guards_fail.py, or named with a reason - and one that is in none is a red build rather
    than a number nobody reads.
    """
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import check_guards_fail  # the mutation cases, from the harness that runs them

    buckets = {
        "document": set(DOCUMENT_GUARDS),
        "artefact": {guard for guard, _ in ARTEFACT_GUARDS},
        "directory": {guard for guard, _ in DIRECTORY_GUARDS},
        "mutation": set(check_guards_fail.CASES),
        "repository": set(REPOSITORY_SUBJECTS),
        "named": set(NOT_DOCUMENT_SUBJECTS),
    }
    everything = set()
    for members in buckets.values():
        everything |= members
    guards = sorted(os.path.basename(path)
                    for path in glob.glob(os.path.join(ROOT, "scripts", "check_*.py")))
    unlined = [guard for guard in guards if guard not in everything]
    return buckets, guards, unlined


def main() -> int:
    if not os.path.isdir(os.path.join(ROOT, "scripts")):
        print("absent subject: no scripts directory to run from", file=sys.stderr)
        return 3
    work = mkcase(prefix="ioctrace-absent-")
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
        # What RAN, not what was asked for: the summary at the end counts these lists, so the line is a
        # claim about work performed rather than about the tables. A lane in this fleet printed "no
        # commit carries a co-author trailer" from its arguments while the scan it described had never
        # executed, and the message was what made the hole invisible.
        ran = {"document": [], "artefact": [], "directory": []}
        for guard in DOCUMENT_GUARDS:
            done = _run(tree, guard)
            ran["document"].append(done.returncode)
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
            ran["artefact"].append(done.returncode)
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
            ran["directory"].append(done.returncode)
            if done.returncode == 0:
                passed.append(("%s (without %s)" % (guard, directory), _last_line(done)))
        if passed:
            for guard, line in passed:
                print("ABSENT SUBJECT: %s passed with its subject gone: %s" % (guard, line),
                      file=sys.stderr)
            print("ABSENT SUBJECT: %d of %d guard(s) would not notice their subject disappearing"
                  % (len(passed), sum(len(codes) for codes in ran.values())), file=sys.stderr)
            return 1
        buckets, guards, unlined = coverage()
        if unlined:
            print("ABSENT SUBJECT: %d guard(s) have no line in this sweep and no mutation case: %s. Every "
                  "guard needs one - a case here, a case in scripts/check_guards_fail.py, or a reason - "
                  "because a guard nobody asked about is a guard nobody checked"
                  % (len(unlined), ", ".join(unlined)), file=sys.stderr)
            return 1
        def _codes(name: str) -> str:
            """What the runs in one bucket actually exited with, counted from the runs themselves."""
            codes = ran[name]
            ones = codes.count(1)
            threes = codes.count(3)
            return "%d refused (%d said the thing was wrong, %d said it could not decide)" % (
                len(codes), ones, threes)

        # Every number below is counted from a run that happened. The registry - which guard is listed
        # where - is reported after it, and labelled as the registry, because a line assembled from the
        # tables would be a claim about what was requested.
        print("absent subject: %d document guard(s) run against %d emptied document(s), %d artefact "
              "guard(s) run with their file deleted and %d with their directory renamed away: %s; %s; %s"
              % (len(ran["document"]), len(emptied), len(ran["artefact"]), len(ran["directory"]),
                 _codes("document"), _codes("artefact"), _codes("directory")))
        print("absent subject registry: %d of the %d guard files in the tree are listed for deletion "
              "here, %d carry a mutation case in scripts/check_guards_fail.py, %d are named as repository "
              "or network subjects, %d are named as neither; every one of the %d has a line"
              % (len(buckets["document"] | buckets["artefact"] | buckets["directory"]),
                 len(guards), len(buckets["mutation"]), len(buckets["repository"]),
                 len(buckets["named"]), len(guards)))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
