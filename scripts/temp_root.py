"""One temporary root per run, one directory per case under it.

Why this exists: a run that calls tempfile.mkdtemp() once per case leaves thousands of directories
behind, and the box eventually answers the next mkdir with `cannot create directory '/tmp/...': Too
many links`. Nothing in the change under test caused that, and the failure reads exactly like a
broken change. One root per run, one numbered directory per case under it, removed once when the
process exits, keeps a long run flat however many cases it makes.

    from temp_root import mkcase
    root = mkcase(prefix="cdp-theme-")

The prefix stays on the directory, so a case is still identifiable in a listing of the run's root:
`cdp-theme-case-0007`. This module lives in scripts/ because the guards here are run as scripts
(`python3 scripts/check_x.py` puts this directory on sys.path) and the tests reach it by inserting
scripts/ on their own path.
"""
from __future__ import annotations

import atexit
import itertools
import os
import shutil
import tempfile

_RUN_ROOT = tempfile.mkdtemp(prefix="ioctrace-")
atexit.register(shutil.rmtree, _RUN_ROOT, True)

_CASES = itertools.count(1)


def mkcase(prefix: str = "") -> str:
    """Return a fresh, empty directory for one case, under this run's one root."""
    name = "case-%04d" % next(_CASES)
    if prefix:
        name = "%s%s" % (prefix, name)
    path = os.path.join(_RUN_ROOT, name)
    os.makedirs(path)
    return path


def run_root() -> str:
    """The one root this run's case directories live under."""
    return _RUN_ROOT
