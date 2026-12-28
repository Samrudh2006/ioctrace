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
  like), which would be a way to read a key without any of the patterns above.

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
}

SECRET_NAME = re.compile(
    r"(?:api[_-]?key|apikey|secret|token|passw(?:or)?d|credential|auth[_-]?key|access[_-]?key)",
    re.IGNORECASE)
ENV_READ = re.compile(
    r"os\.environ(?:\.get\(\s*|\[\s*)\s*[\"']([A-Za-z0-9_]+)[\"']|getenv\(\s*[\"']([A-Za-z0-9_]+)[\"']")
HEADER = re.compile(r"[\"']Authorization[\"']\s*:|X-Auth-Key|X-API-Key", re.IGNORECASE)
QUERY_KEY = re.compile(r"[?&](?:api[_-]?key|apikey|key|token|access[_-]?token)=", re.IGNORECASE)
CREDENTIAL_IMPORT = re.compile(r"^\s*(?:import|from)\s+(keyring|dotenv|boto3|google\.oauth2|msal)\b", re.M)


def scan(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    problems = []
    relative = os.path.relpath(path, ROOT)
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
    return problems


def main() -> int:
    problems = []
    files = 0
    for path in sorted(glob.glob(os.path.join(SOURCES, "**", "*.py"), recursive=True)):
        files += 1
        problems.extend(scan(path))
    if problems:
        for problem in problems:
            print("no credentials: " + problem, file=sys.stderr)
        return 1
    print("no credentials: %d module(s) in ioctrace/ read no key, token or account; the only "
          "environment read is %s (%s)"
          % (files, ", ".join(sorted(ALLOWED)), ALLOWED["IOCTRACE_CACHE"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
