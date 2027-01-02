#!/usr/bin/env python3
"""Install the package the way a stranger would, and start it.

`pip install ioctrace` succeeded and the console script then failed on every platform with
ModuleNotFoundError: No module named 'atomic_io', because one module imported a sibling that ships
with the repository and not with the package. CI caught it. A stranger would have caught it after
trusting us enough to install.

So this builds a throwaway environment, installs the package into it, imports every module in it and
runs the console script. It is the check that would have caught that fault locally, and it is slow
enough (a few seconds) that it belongs before a push rather than in the artefact chain.

    python3 scripts/check_install.py

Exit: 0 the installed package starts, 1 it does not, 3 it could not be built here (no venv, no pip,
no network for build dependencies) - which is a different answer from "it is broken".
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

IMPORT_ALL = (
    "import pkgutil, ioctrace;"
    "mods = [m.name for m in pkgutil.walk_packages(ioctrace.__path__, 'ioctrace.')];"
    "[__import__(name) for name in mods];"
    "print(len(mods) + 1, 'module(s) imported')"
)


def run(argv: list, cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True)


def main() -> int:
    python = sys.executable
    folder = mkcase(prefix="ioctrace-install-")
    try:
        environment = os.path.join(folder, "venv")
        made = run([python, "-m", "venv", environment], folder)
        if made.returncode != 0:
            print("INSTALL: cannot create a virtual environment here, so nothing was decided:\n%s"
                  % (made.stderr.strip()[-400:]), file=sys.stderr)
            return 3
        bindir = os.path.join(environment, "Scripts" if os.name == "nt" else "bin")
        pip = os.path.join(bindir, "pip")
        installed = run([pip, "install", "--quiet", ROOT], folder)
        if installed.returncode != 0:
            print("INSTALL: the package did not build or install:\n%s"
                  % (installed.stderr.strip()[-800:]), file=sys.stderr)
            return 1
        imported = run([os.path.join(bindir, "python"), "-c", IMPORT_ALL], folder)
        if imported.returncode != 0:
            print("INSTALL: the installed package cannot import its own modules:\n%s"
                  % (imported.stderr.strip()[-800:]), file=sys.stderr)
            return 1
        console = os.path.join(bindir, "ioctrace.exe" if os.name == "nt" else "ioctrace")
        started = run([console, "--version"], folder)
        if started.returncode != 0:
            print("INSTALL: the console script installed and did not start:\n%s"
                  % (started.stderr.strip()[-800:]), file=sys.stderr)
            return 1
        print("install: %s, and the console script starts it: %s"
              % (imported.stdout.strip(), started.stdout.strip()))
        return 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
