#!/usr/bin/env python3
"""The README's screenshots name a commit, and that commit's figures are the ones recorded.

A screenshot is a number no guard can read: the landing page's figures are baked into the
pixels of `docs/img/*.png`, so `check_page.py`, `render_page.py`, `render_figures.py` and
`check_header_svg.py` all read past them. `scripts/render_screenshots.py` renders them and
writes `docs/img/screenshots.json` beside them, recording the commit each was rendered from
and the figures that commit's `results/figures.json` held.

A sidecar is only as good as what reads it, so this checks three things and says plainly
what it does not check:

  * every image the sidecar names exists, and every image in `docs/img` that the README
    shows is named by the sidecar (a new screenshot cannot arrive unrecorded);
  * the named commit is in this repository and on the branch being checked - a commit that exists
    only because a rewrite left it behind, or that a shallow clone never fetched, is not something a
    reader can look up;
  * the figures the sidecar records are what `results/figures.json` held at that commit,
    and what it holds now - so the day a capture moves a figure, this fails and names the
    PNG that is behind instead of letting the image go quietly stale.

What it cannot do is look at the pixels. A sidecar that names a commit is a claim about
provenance, not proof of content, and the report says so in as many words rather than
leaving a reader to assume the image was verified.

    python3 scripts/check_screenshots.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDECAR = os.path.join(ROOT, "docs", "img", "screenshots.json")
README = os.path.join(ROOT, "README.md")
FIGURES = os.path.join(ROOT, "results", "figures.json")


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)


def figures_at(commit: str) -> dict | None:
    """{name: value} from results/figures.json at that commit, or None if it is not there."""
    shown = _git("show", "%s:results/figures.json" % commit)
    if shown.returncode != 0:
        return None
    try:
        payload = json.loads(shown.stdout)
    except ValueError:
        return None
    return {item["name"]: item["value"] for item in payload.get("figures", [])}


def figures_now() -> dict:
    with open(FIGURES, encoding="utf-8") as fh:
        payload = json.load(fh)
    return {item["name"]: item["value"] for item in payload["figures"]}


def shown_in_readme() -> list:
    with open(README, encoding="utf-8") as fh:
        text = fh.read()
    return sorted({name for name in os.listdir(os.path.join(ROOT, "docs", "img"))
                   if name.endswith(".png") and name in text})


def check() -> list:
    problems = []
    if not os.path.exists(SIDECAR):
        return ["docs/img/screenshots.json is missing: the screenshots have no record of the "
                "commit they were rendered from (run scripts/render_screenshots.py)"]
    with open(SIDECAR, encoding="utf-8") as fh:
        sidecar = json.load(fh)
    recorded = sidecar.get("figures") or {}
    images = sidecar.get("images") or []
    if not recorded:
        problems.append("the sidecar records no figures, so there is nothing to compare")
    if not images:
        problems.append("the sidecar names no images")

    for image in images:
        path = os.path.join(ROOT, "docs", "img", image.get("file", ""))
        if not os.path.exists(path):
            problems.append("the sidecar names docs/img/%s, which is not there" % image.get("file"))
    for name in shown_in_readme():
        if name not in [image.get("file") for image in images]:
            problems.append("the README shows docs/img/%s and the sidecar does not record where it "
                            "came from (run scripts/render_screenshots.py)" % name)

    commit = sidecar.get("commit", "")
    if not commit:
        problems.append("the sidecar names no commit")
        return problems
    branch = _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "HEAD"
    exists = _git("cat-file", "-e", "%s^{commit}" % commit)
    if exists.returncode != 0:
        shallow = _git("rev-parse", "--is-shallow-repository").stdout.strip() == "true"
        if shallow:
            fetched = _git("rev-list", "--count", "HEAD").stdout.strip()
            # "Cannot decide" is not a failure: a shallow clone cannot say whether the commit was
            # never here or merely unfetched, and calling that a fault accuses the screenshots of
            # something this run could not check. It exits 3, and main() reads the prefix.
            problems.append("CANNOT DECIDE: the sidecar names commit %s, which this clone does not carry, and this "
                            "clone is shallow (%s commit(s) reachable on %s): either the commit was "
                            "never here or it sits beyond what was fetched, and this run cannot tell "
                            "which. Fetch the full history (actions/checkout fetch-depth: 0) and run "
                            "again before trusting this check" % (commit[:7], fetched, branch))
        else:
            problems.append("the sidecar names commit %s, which is not in this repository - the "
                            "screenshots were rendered from something a reader cannot look up"
                            % commit[:7])
        return problems
    on_branch = _git("merge-base", "--is-ancestor", commit, "HEAD")
    if on_branch.returncode != 0:
        problems.append("the sidecar names commit %s, which is in this repository but not on %s - "
                        "a reader following the record would not find the page it describes"
                        % (commit[:7], branch))
        return problems

    at_commit = figures_at(commit)
    if at_commit is None:
        problems.append("results/figures.json cannot be read at %s, so the figures the sidecar "
                        "records cannot be checked against the commit it names" % commit[:7])
        return problems
    now = figures_now()
    for name, value in recorded.items():
        if name not in at_commit:
            problems.append("the sidecar records %r, which results/figures.json at %s does not hold"
                            % (name, commit[:7]))
        elif str(at_commit[name]) != str(value):
            problems.append("the sidecar says %r was %s when the screenshots were rendered; at %s "
                            "it was %s, so the sidecar and the commit it names disagree"
                            % (name, value, commit[:7], at_commit[name]))
        if name not in now:
            problems.append("%r is no longer a figure in results/figures.json" % name)
        elif str(now[name]) != str(value):
            problems.append("the screenshots in docs/img show %r as %s, and the committed results "
                            "now say %s: every PNG in docs/img is behind (re-render with "
                            "scripts/render_screenshots.py)" % (name, value, now[name]))
    return problems


def verdict(problems: list) -> int:
    """The exit code for this run: 0 nothing wrong, 1 something is wrong, 3 it could not decide.

    A shallow clone that cannot see the sidecar's commit is the third, not the second: "the commit is
    not in this repository" would be a claim this run cannot make.
    """
    if not problems:
        return 0
    undecided = [p for p in problems if p.startswith("CANNOT DECIDE: ")]
    return 3 if undecided and len(undecided) == len(problems) else 1


def main() -> int:
    problems = check()
    if problems:
        for problem in problems:
            print("screenshots: " + problem.replace("CANNOT DECIDE: ", ""), file=sys.stderr)
        return verdict(problems)
    with open(SIDECAR, encoding="utf-8") as fh:
        sidecar = json.load(fh)
    branch = _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "HEAD"
    print("screenshots: %d image(s) recorded as rendered from %s, a commit on %s, and the %d "
          "figure(s) the record names are what results/figures.json held there and holds now. This "
          "checks provenance, not pixels: nothing here reads the images themselves."
          % (len(sidecar.get("images") or []), sidecar["commit"][:7], branch,
             len(sidecar.get("figures") or {})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
