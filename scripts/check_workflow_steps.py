#!/usr/bin/env python3
"""A workflow step that reads a status has to survive `bash -e`.

GitHub runs a `run:` block under `bash -e`. So a line that runs a command and then reads its status -
`python3 scripts/check_live.py; rc=$?` - ends the step on the non-zero exit, and `rc` is never read.
A retry loop written that way runs once and gives up, which is a false red generator: the loop exists to
wait for something that is behind, and instead it fails immediately for the thing it was waiting for.

That happened twice on 30 December. `post-deploy.yml` failed its first real run with "unverified: the
deployment is behind", and `nightly.yml` had the same line written an hour earlier - it would have failed
every night for the deploy's timing. Both read `rc=0` then `cmd || rc=$?` now, which is exempt from `-e`.

This reads every `run:` block in every workflow and fails on either shape:

  * a command followed on the same line by `; rc=$?` - the command's failure ends the step first;
  * a bare `rc=$?` on its own line - the command above it ended the step before this line ran.

It reads the workflow text rather than importing YAML, so it needs nothing installed.

    python3 scripts/check_workflow_steps.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, ".github", "workflows")
RUN_BLOCK = re.compile(r"^(\s*)run:\s*[|>]\s*$")
SAME_LINE = re.compile(r"^(?P<before>.*?);\s*rc=\$\?\s*$")
BARE_RC = re.compile(r"^\s*rc=\$\?\s*$")


def scripts_in(text: str) -> list[tuple[int, str]]:
    """Every line of every `run:` block, with its line number in the workflow."""
    lines = text.splitlines()
    found: list[tuple[int, str]] = []
    index = 0
    while index < len(lines):
        match = RUN_BLOCK.match(lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        index += 1
        while index < len(lines):
            line = lines[index]
            if line.strip() and (len(line) - len(line.lstrip())) <= indent:
                break
            found.append((index + 1, line))
            index += 1
    return found


def examine(text: str, name: str) -> tuple[list[str], int]:
    """Problems with the status reads in one workflow, and how many lines were read."""
    problems: list[str] = []
    lines = scripts_in(text)
    for number, line in lines:
        same = SAME_LINE.match(line.strip())
        if same and "||" not in same.group("before") and "&&" not in same.group("before"):
            problems.append("%s:%d reads a status after a bare command under bash -e, so a failure "
                            "ends the step before rc is read: %s" % (name, number, line.strip()[:90]))
        elif BARE_RC.match(line):
            problems.append("%s:%d reads rc on its own line under bash -e, so the command above it "
                            "ended the step first: %s" % (name, number, line.strip()[:90]))
    return problems, len(lines)


def main() -> int:
    if not os.path.isdir(FOLDER):
        print("workflow steps: cannot decide - %s does not exist, so no workflow was read and this "
              "is not a pass" % os.path.relpath(FOLDER, ROOT), file=sys.stderr)
        return 2
    names = sorted(n for n in os.listdir(FOLDER) if n.endswith((".yml", ".yaml")))
    if not names:
        print("workflow steps: cannot decide - %s holds no workflow, so nothing was read and this is "
              "not a pass" % os.path.relpath(FOLDER, ROOT), file=sys.stderr)
        return 2
    problems: list[str] = []
    examined = 0
    for name in names:
        with open(os.path.join(FOLDER, name), encoding="utf-8") as fh:
            text = fh.read()
        found, read = examine(text, name)
        problems.extend(found)
        examined += read
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("WORKFLOW STEPS: %d problem(s) across %d line(s) in %d workflow(s)"
              % (len(problems), examined, len(names)), file=sys.stderr)
        return 1
    print("workflow steps: %d line(s) of run blocks in %d workflow(s), every status is read in a way "
          "that survives bash -e" % (examined, len(names)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
