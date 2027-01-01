"""The environment every git command runs with in this fleet, children included.

A landing that switches auto-gc off for the three commands it was thinking about has switched it
off for three commands. git starts a detached repack from any command that touches the object
store, and the next read of a pack catches it mid-write: dangle saw "file
.git/objects/pack/pack-....pack is not a GIT packfile" on every land while its store was sound and
`git fsck` was clean. The override has to hold for commands nobody remembered, so it goes in the
environment rather than at call sites: git reads GIT_CONFIG_COUNT/KEY_n/VALUE_n as if they were
`-c` flags, and every child process inherits them.

The repo config is still set as a backstop (a clone somebody runs by hand has no such env), and
maintenance stays available to whoever runs it deliberately at a quiet moment.
"""

from __future__ import annotations

import os

QUIET = (("gc.auto", "0"), ("maintenance.auto", "false"))


_installed = False


def install() -> None:
    """Put the overrides in this process's environment, so every child process inherits them.

    Called at import by the scripts that start git subprocesses and by the runner that starts the guards:
    a landing that remembered three call sites would be a landing with a hole in it, and the hole is what
    the fleet saw on dangle - a sound store and a packfile error on every land.
    """
    global _installed
    if _installed:
        return
    os.environ.update(env())
    _installed = True


def env(extra: dict = None) -> dict:
    """os.environ plus the quiet-git overrides, plus `extra` if given."""
    out = dict(os.environ)
    count = int(out.get("GIT_CONFIG_COUNT", "0") or 0)
    for key, value in QUIET:
        out["GIT_CONFIG_KEY_%d" % count] = key
        out["GIT_CONFIG_VALUE_%d" % count] = value
        count += 1
    out["GIT_CONFIG_COUNT"] = str(count)
    if extra:
        out.update(extra)
    return out
