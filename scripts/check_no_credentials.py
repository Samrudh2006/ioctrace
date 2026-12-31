#!/usr/bin/env python3
"""No credential is read anywhere, which is what "no paid service" rests on.

FACTS.md says "No paid service is required at any point. The only network calls are to
the twelve keyless sources listed in the README. No code path reads a key, a token or an
account." Nothing read the code to check it. One added `os.environ["VT_API_KEY"]` would
make that sentence false while every other check stayed green, because the sources would
still be twelve and the pages would still load.

What is checked:

* no credential-shaped read anywhere in `ioctrace/`: an environment variable whose name
  looks like a secret, an `Authorization` header, an `api_key`/`apikey`/`token` parameter
  in a request, or a URL carrying a key in its query string;
* every environment read that does exist is named in `ALLOWED` with what it is for, so a
  new one has to be declared rather than slipping in behind "it's only a path";
* no source module imports a credential library (`keyring`, `dotenv`, `boto3` and the
  like), which would be a way to read a key without any of the patterns above;
* the same holds for the shipped scripts the page loads. The headline says "anywhere" and
  until 30 December the scan read only `ioctrace/`, so a token read in `app.js` would have
  been outside it - a guard whose name promised more than its scope delivered. A probe
  appending a token-shaped literal to `app.js` passed, which is how the gap was found.

    python3 scripts/check_no_credentials.py
"""

from __future__ import annotations

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "ioctrace")

# Every environment read in the package, with what it is. An entry here is a claim that
# the variable is not a credential; the check prints this list so a reader can disagree.
ALLOWED = {
    "IOCTRACE_CACHE": "where the downloaded blocklists are cached; a path, not a secret",
    "IOCTRACE_BREAKER": "on/off: whether this run may skip a source that keeps refusing; a switch, not a secret",
    "IOCTRACE_BREAKER_STATE": "where the breaker remembers across runs, so a test can own the file; a path",
}

SECRET_NAME = re.compile(
    r"(?:api[_-]?key|apikey|secret|token|passw(?:or)?d|credential|auth[_-]?key|access[_-]?key)",
    re.IGNORECASE)
ENV_READ = re.compile(
    r"os\.environ(?:\.get\(\s*|\[\s*)\s*[\"']([A-Za-z0-9_]+)[\"']|getenv\(\s*[\"']([A-Za-z0-9_]+)[\"']")
HEADER = re.compile(r"[\"']Authorization[\"']\s*:|X-Auth-Key|X-API-Key", re.IGNORECASE)
QUERY_KEY = re.compile(r"[?&](?:api[_-]?key|apikey|key|token|access[_-]?token)=", re.IGNORECASE)
CREDENTIAL_IMPORT = re.compile(r"^\s*(?:import|from)\s+(keyring|dotenv|boto3|google\.oauth2|msal)\b", re.M)
# The shipped scripts are not Python, so the reads a page can do are its own: a secret-shaped
# variable holding a literal, or a secret-shaped key in local or session storage.
JS_SECRET_LITERAL = re.compile(r"""(?:var|let|const)\s+([A-Za-z0-9_$]+)\s*=\s*["'][^"']{8,}["']""")
JS_STORAGE = re.compile(r"""(?:local|session)Storage\.(?:get|set)Item\(\s*["']([^"']+)["']""")


def scan(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    problems = []
    # On Windows a path on another drive has no relative form: `relpath` raises ValueError, and the
    # first version of this let that escape from `scan()` - which is how 1.1.255 and 1.1.256 both went
    # red on windows-latest, in the test that calls this with a file outside the repository. A guard
    # asked about a file it cannot place still names the file.
    try:
        relative = os.path.relpath(path, ROOT)
    except ValueError:
        relative = path
    for match in ENV_READ.finditer(text):
        name = match.group(1) or match.group(2)
        if name in ALLOWED:
            continue
        if SECRET_NAME.search(name):
            problems.append("%s reads the environment variable %s, and the pages say no key is "
                            "ever read" % (relative, name))
        else:
            problems.append("%s reads %s, which is not declared in ALLOWED with what it is for"
                            % (relative, name))
    for match in HEADER.finditer(text):
        problems.append("%s sends %s, which is a credential header"
                        % (relative, match.group(0).strip()))
    for match in QUERY_KEY.finditer(text):
        problems.append("%s builds a URL with %s in it, which is a key in a query string"
                        % (relative, match.group(0)))
    for match in CREDENTIAL_IMPORT.finditer(text):
        problems.append("%s imports %s, which exists to hold credentials"
                        % (relative, match.group(1)))
    for match in JS_SECRET_LITERAL.finditer(text):
        if SECRET_NAME.search(match.group(1)):
            problems.append("%s holds a literal in %s, whose name says it is a credential"
                            % (relative, match.group(1)))
    for match in JS_STORAGE.finditer(text):
        if SECRET_NAME.search(match.group(1)):
            problems.append("%s stores or reads %r in browser storage, and its name says it is a "
                            "credential" % (relative, match.group(1)))
    return problems


def shipped_scripts() -> list:
    """The JavaScript the pages load, from the repository root. Listed, never guessed."""
    return sorted(glob.glob(os.path.join(ROOT, "*.js")))


def main() -> int:
    problems = []
    files = 0
    for path in sorted(glob.glob(os.path.join(SOURCES, "**", "*.py"), recursive=True)):
        files += 1
        problems.extend(scan(path))
    scripts = shipped_scripts()
    if not scripts:
        print("no credentials: cannot decide - no shipped script was found at %s, so the page's own "
              "reads were not examined" % os.path.relpath(ROOT, ROOT), file=sys.stderr)
        return 3
    for path in scripts:
        problems.extend(scan(path))
    if problems:
        for problem in problems:
            print("no credentials: " + problem, file=sys.stderr)
        return 1
    print("no credentials: %d module(s) in ioctrace/ and %d shipped script(s) read no key, token or "
          "account; the only environment read is %s (%s)"
          % (files, len(scripts), ", ".join(sorted(ALLOWED)), ALLOWED["IOCTRACE_CACHE"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
