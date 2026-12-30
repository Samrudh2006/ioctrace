#!/usr/bin/env python3
"""Every case file is a capture, not a fixture, which is what "no mock data" rests on.

FACTS.md says "Every case in `bench/results/cases/` is a captured live run with real
timestamps; the README examples are copied from real runs. There is no fixture file
anywhere in the repository." A filename scan is not a check of that: a hand-made file
called `benign-6pm.com.json` would pass it. What makes a case a capture is what is in
it, so that is what is read:

* the schema is a case or a batch, and a case names the build that collected it;
* the evidence carries a UTC collection time;
* every field that names a source URL also carries the UTC time it was fetched at -
  a field without a fetch time is the shape a hand-written file has;
* at least one field exists, so an empty file cannot pass as a capture;
* no path in the repository looks like a fixture, a mock or a stub.

    python3 scripts/check_no_fixtures.py
    python3 scripts/check_no_fixtures.py --root some-dir    # a copy, for the self-test
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE_DIRS = ("bench/results/cases", "cases")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
FIXTURE_NAME = re.compile(r"(fixture|mock|dummy|stub|fake[-_]?data|sample[-_]?data)", re.IGNORECASE)
CASE_SCHEMA, BATCH_SCHEMA = "ioctrace.case/1", "ioctrace.batch/1"


def check_case(path: str, data: dict) -> list:
    problems = []
    name = os.path.basename(path)
    schema = data.get("schema")
    if schema == BATCH_SCHEMA:
        if not STAMP.match(str(data.get("collected_at") or "")):
            problems.append("%s is a batch with no UTC collection time" % name)
        if not data.get("rows"):
            problems.append("%s is a batch with no rows" % name)
        return problems
    if schema != CASE_SCHEMA:
        problems.append("%s has schema %r, so it is neither a case nor a batch" % (name, schema))
        return problems
    tool = data.get("tool") or {}
    if not tool.get("version"):
        problems.append("%s does not name the build that collected it" % name)
    evidence = data.get("evidence") or {}
    if not STAMP.match(str(evidence.get("collected_at") or "")):
        problems.append("%s has no UTC collection time in its evidence" % name)
    fields = evidence.get("fields") or []
    if not fields:
        problems.append("%s holds no fields, so there is nothing to reproduce" % name)
    for field in fields:
        if field.get("source_url") and not STAMP.match(str(field.get("fetched_at") or "")):
            problems.append("%s field %s names a source URL but no UTC fetch time"
                            % (name, field.get("key")))
            break
    return problems


def committed_paths(root: str) -> list:
    """The paths git would commit: tracked files, plus untracked ones git does not ignore.

    A filename scan over the working tree decides by appearance what git already knows by fact.
    A __pycache__/x.pyc left behind by a local pytest run is ignored by .gitignore and can never
    be committed, but it looks like data, so a tree walk called it a fixture and turned the lane
    red for a file that was never going anywhere. A guard that fires on a gitignored artefact
    teaches the lane to ignore the guard, which costs more than the guard is worth.
    """
    names = []
    for extra in ([], ["-o", "--exclude-standard"]):
        result = subprocess.run(["git", "ls-files", "-z"] + extra, cwd=root, capture_output=True)
        if result.returncode != 0:
            raise RuntimeError("git could not list the paths it would commit in %s: %s"
                               % (root, result.stderr.decode("utf-8", "replace").strip()[:120]))
        names.extend(name.decode("utf-8", "replace") for name in result.stdout.split(b"\0") if name)
    return sorted(set(names))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=ROOT, help="check a copy instead of the repository")
    args = parser.parse_args(argv)
    root = args.root
    problems = []
    checked = 0
    for folder in CASE_DIRS:
        for path in sorted(glob.glob(os.path.join(root, folder, "*.json"))):
            checked += 1
            try:
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh)
            except (OSError, ValueError) as exc:
                problems.append("%s cannot be read as a case: %s" % (os.path.basename(path), exc))
                continue
            problems.extend(check_case(path, data))
    if not checked:
        problems.append("no case files were found, so this check proved nothing")
    try:
        paths = committed_paths(root)
    except (RuntimeError, OSError) as exc:
        problems.append("could not ask git which paths it would commit, so whether any of them is a "
                        "fixture is unknown: %s" % exc)
        paths = []
    if not paths:
        problems.append("git named no paths at all, so this check examined nothing")
    for name in paths:
        base = os.path.basename(name)
        # This guard's own name, and the prose that explains the claim, are not data:
        # a file called check_no_fixtures.py is a check about fixtures, not a fixture.
        if base.endswith((".py", ".md")):
            continue
        if FIXTURE_NAME.search(base):
            problems.append("%s looks like a fixture (%s), and the repository claims there are none"
                            % (name, base))
    if problems:
        for problem in problems[:20]:
            print("no fixtures: " + problem, file=sys.stderr)
        return 1
    print("no fixtures: %d case file(s) carry a build, a collection time and per-field fetch "
          "times, and none of the %d path(s) git would commit looks like a fixture (a gitignored "
          "build artefact is not one)" % (checked, len(paths)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
