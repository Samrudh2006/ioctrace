#!/usr/bin/env python3
"""The served page names its build, and build.json is the list of files that build is.

GitHub Pages serves this repository from a branch, so no deploy step can write the commit
into the page. What a checker can do without the repo is confirm the served files are this
release's files: build.json records the version and the sha256 of every served file, and
both pages carry a meta tag naming the version.

This is the guard form of scripts/stamp_build.py --check, discovered by check_all.py with
the other scripts/check_*.py guards. It examines every served file and fails when one
differs, when build.json names a different version than the page, or when a page carries no
build tag.

    python3 scripts/check_build.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from stamp_build import check  # noqa: E402  (the guard and the writer share one implementation)

if __name__ == "__main__":
    raise SystemExit(check())
