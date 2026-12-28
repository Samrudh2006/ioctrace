"""One version, stated the same way in every place it appears.

The version is written down four times: `ioctrace/__init__.py` (what `--version` and
every case file records), `pyproject.toml` (what a package install reports), the newest
heading in `CHANGELOG.md` (what a reader takes the release to be), and `app.js`, which
the page prints in its footer and writes into the `tool.version` of every case file it
exports. Tonight the first three disagreed by ten releases - the code said 1.1.1 while
the changelog was at 1.1.10 - and nothing noticed, because each copy was only ever
checked by a person reading it. The fourth was found later, fifteen releases behind: the
live page said 1.1.7 and stamped that into the case files it produced.

A case file records the version it was produced by, so a wrong one is not cosmetic: it
attributes evidence to a build that did not make it.

The user agent builds its version from `__version__` rather than repeating it, so there
is nothing to drift there.

    python3 scripts/check_version.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = os.path.join(ROOT, "ioctrace", "__init__.py")
PYPROJECT = os.path.join(ROOT, "pyproject.toml")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
APP = os.path.join(ROOT, "app.js")

VERSION = r"\d+\.\d+\.\d+"


def init_version() -> str | None:
    with open(INIT, encoding="utf-8") as fh:
        match = re.search(r'^__version__\s*=\s*"(' + VERSION + r')"', fh.read(), re.MULTILINE)
    return match.group(1) if match else None


def pyproject_version() -> str | None:
    with open(PYPROJECT, encoding="utf-8") as fh:
        text = fh.read()
    match = re.search(r'^version\s*=\s*"(' + VERSION + r')"', text, re.MULTILINE)
    return match.group(1) if match else None


def changelog_version() -> str | None:
    with open(CHANGELOG, encoding="utf-8") as fh:
        for line in fh:
            match = re.match(r"^##\s+(" + VERSION + r")\s", line)
            if match:
                return match.group(1)
    return None


def app_version() -> str | None:
    """The page's own copy, printed in the footer and written into every case file."""
    with open(APP, encoding="utf-8") as fh:
        match = re.search(r'^\s*var VERSION = "(' + VERSION + r')";', fh.read(), re.MULTILINE)
    return match.group(1) if match else None


def main() -> int:
    copies = {
        "ioctrace/__init__.py": init_version(),
        "pyproject.toml": pyproject_version(),
        "CHANGELOG.md (newest heading)": changelog_version(),
        "app.js": app_version(),
    }
    missing = [where for where, value in copies.items() if not value]
    if missing:
        print("no version found in: %s" % ", ".join(missing), file=sys.stderr)
        return 1
    distinct = sorted(set(copies.values()))
    if len(distinct) > 1:
        print("the version is stated %d ways - %s" % (
            len(distinct), ", ".join("%s says %s" % (where, value) for where, value in copies.items())),
            file=sys.stderr)
        print("a case file records the version that produced it, so a stale one attributes "
              "evidence to a build that did not make it", file=sys.stderr)
        return 1
    print("version %s in all %d places (%s)" % (distinct[0], len(copies), ", ".join(copies)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
