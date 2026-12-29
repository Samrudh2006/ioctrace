#!/usr/bin/env python3
"""The served page names its own build, and build.json proves which files that is.

GitHub Pages serves this repository from a branch, so there is no deploy job to write a
commit into the page at publish time. What a checker can still do without the repo is
confirm that the files a page is made of are the files this release committed: build.json
records the version and the sha256 of every served file, and the page carries a meta tag
naming the version.

    python3 scripts/stamp_build.py --write    # after any change to a served file
    python3 scripts/stamp_build.py --check    # fail when build.json is behind
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build.json")

# Everything a visitor's browser can fetch from the published site.
SERVED = [
    "index.html",
    "console.html",
    "app.js",
    "batch.js",
    "score.js",
    "collect.js",
    "extract.js",
    "mech.js",
    "style.css",
    "favicon.svg",
    "docs/img/console-verdict-8.8.8.8.png",
    "docs/img/console-verdict-8.8.8.8-390.png",
    "docs/img/console-hash-card.png",
    "docs/img/console-hash-card-390.png",
]

PAGES = ("index.html", "console.html")
META = re.compile(r'<meta name="ioctrace-build" content="[^"]*">')


def version() -> str:
    with open(os.path.join(ROOT, "app.js"), encoding="utf-8") as fh:
        found = re.search(r'var VERSION = "([0-9.]+)"', fh.read())
    if not found:
        raise SystemExit("app.js has no VERSION line")
    return found.group(1)


def digest(path: str) -> str:
    with open(os.path.join(ROOT, path), "rb") as fh:
        data = fh.read()
    # Line endings are not content: a Windows checkout writes CRLF into files whose
    # committed blobs hold LF, and hashing the checkout made every page look stale there.
    return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def stamp_meta(version_text: str) -> str:
    return '<meta name="ioctrace-build" content="ioctrace %s">' % version_text


def write() -> int:
    version_text = version()
    tag = stamp_meta(version_text)
    for page in PAGES:
        path = os.path.join(ROOT, page)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if META.search(text):
            text = META.sub(tag, text, count=1)
        else:
            if "</head>" not in text:
                raise SystemExit("%s has no </head>" % page)
            text = text.replace("</head>", "  " + tag + "\n</head>", 1)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    record = {
        "_comment": ("Written by scripts/stamp_build.py. GitHub Pages serves this repository "
                     "from a branch, so there is no deploy step to stamp the commit into the "
                     "page. This records the version the page names and the sha256 of every "
                     "served file, so a checker can confirm the served files are this "
                     "release's files; scripts/check_build.py fails when they drift."),
        "version": version_text,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": {name: digest(name) for name in SERVED},
    }
    with open(BUILD, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(record, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("build.json: version %s, %d served file(s) hashed" % (version_text, len(record["files"])))
    return 0


def check() -> int:
    with open(BUILD, encoding="utf-8") as fh:
        record = json.load(fh)
    problems = []
    version_text = version()
    if record.get("version") != version_text:
        problems.append("build.json names %s, the page is %s" % (record.get("version"), version_text))
    checked = 0
    for name in SERVED:
        want = record.get("files", {}).get(name)
        if want is None:
            problems.append("%s is served but not in build.json" % name)
            continue
        got = digest(name)
        checked += 1
        if got != want:
            problems.append("%s differs from build.json" % name)
    for page in PAGES:
        with open(os.path.join(ROOT, page), encoding="utf-8") as fh:
            text = fh.read()
        found = META.search(text)
        if not found:
            problems.append("%s carries no ioctrace-build meta tag" % page)
        elif version_text not in found.group(0):
            problems.append("%s names a different build: %s" % (page, found.group(0)))
    if problems:
        for problem in problems:
            print("BUILD: %s" % problem, file=sys.stderr)
        print("BUILD: %d problem(s) across %d served file(s)" % (len(problems), checked), file=sys.stderr)
        return 1
    print("build: %s, %d served file(s) match build.json and both pages name the build"
          % (version_text, checked))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        return write()
    if args.check:
        return check()
    parser.error("one of --write or --check")


if __name__ == "__main__":
    raise SystemExit(main())
