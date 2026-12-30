#!/usr/bin/env python3
"""No literal POSIX temporary path in the code, because CI runs on Windows too.

Two CI legs went red tonight for the same reason in two repositories: a test that wrote to "/tmp/..." and
passed on Linux. On windows-latest the directory does not exist, and the failure arrives as
FileNotFoundError from a test that looked fine locally. ioctrace's was tests/test_commit_script.py on
2576190, and the fix was tempfile.mkdtemp(); the class is the fault, not that one line.

This reads every Python file in the tool and its tests with tokenize, so it sees string literals and
ignores comments, and it flags a literal that names a path under /tmp. A docstring is allowed to mention
/tmp - that is prose about where a copy goes, not a path the code opens - so a string containing a space or
a newline is skipped. Anything else that hardcodes /tmp must be listed in ALLOWED with its reason, and the
pass line says how many files were read and how many exceptions are standing.

    python3 scripts/check_no_tmp_paths.py
"""

from __future__ import annotations

import io
import os
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# path -> why this file may name /tmp in code. An entry is a decision, and it is printed every run.
ALLOWED = {
    "scripts/check_no_tmp_paths.py": "this guard names the path it forbids",
    "scripts/check_generators_fail.py": "its mutation for this guard has to write a literal /tmp path into "
                                        "a copy of a test, because that is the fault being proved",
}

SCAN = ("ioctrace", "scripts", "tests", "bench")


def files() -> list:
    found = []
    for folder in SCAN:
        base = os.path.join(ROOT, folder)
        for dirpath, _dirnames, names in os.walk(base):
            if "__pycache__" in dirpath:
                continue
            for name in sorted(names):
                if name.endswith(".py"):
                    found.append(os.path.join(dirpath, name))
    for name in sorted(os.listdir(ROOT)):
        if name.endswith(".py"):
            found.append(os.path.join(ROOT, name))
    return found


def literals(text: str) -> list:
    """Every string literal that could be a path: no space, no newline, and it names /tmp."""
    hits = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type != tokenize.STRING:
                continue
            body = token.string
            for prefix in ("r", "b", "f", "u", "R", "B", "F", "U"):
                if body[:1] in (prefix,) and body[1:2] in ("'", '"'):
                    body = body[1:]
                    break
            body = body.strip("'\"")
            if "/tmp/" not in body and not body.startswith("/tmp"):
                continue
            if " " in body or "\n" in body:
                continue  # prose in a docstring, not a path the code opens
            hits.append((token.start[0], body))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return hits
    return hits


def main() -> int:
    read = files()
    if not read:
        print("TMP PATHS: no Python file was found to read, so this guard examined nothing", file=sys.stderr)
        return 1
    problems = []
    examined = 0
    for path in read:
        relative = os.path.relpath(path, ROOT).replace(os.sep, "/")
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            problems.append("%s: cannot be read (%s)" % (relative, exc.strerror))
            continue
        examined += 1
        hits = literals(text)
        if not hits:
            continue
        if relative in ALLOWED:
            continue
        source = text.splitlines()
        for line, body in hits:
            around = source[line - 1].strip() if 0 < line <= len(source) else ""
            problems.append("%s:%d names the temporary path %r in code; use tempfile.mkdtemp() or "
                            "tempfile.gettempdir(), because CI runs this suite on Windows where /tmp "
                            "does not exist. The line reads: %s - a read of a temporary path in a test "
                            "that asserts its absence is a different decision from a write, and this "
                            "guard reports the line rather than deciding which it is"
                            % (relative, line, body, around[:160]))
    if problems:
        for problem in problems:
            print("FAIL " + problem, file=sys.stderr)
        print("TMP PATHS: %d literal path(s) in %d of %d file(s) read" % (len(problems), len(problems),
                                                                          examined), file=sys.stderr)
        return 1
    print("tmp paths: %d file(s) read, %d exception(s) standing (%s), and no literal /tmp path in code "
          "outside them" % (examined, len(ALLOWED), ", ".join(sorted(ALLOWED))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
