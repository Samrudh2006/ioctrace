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
import subprocess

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


def configure(root: str) -> list:
    """Write the overrides into a repository's own config, as the backstop for a clone nobody set up.

    install() covers this process and every child it starts. This covers every later git command run in
    that repository by anything at all - a lane that cloned by hand, a worktree, a script that never
    imported this module - and it is what the module docstring means by "the repo config is still set
    as a backstop".

    It exists because a test was asserting the backstop on whatever clone it happened to be running in:
    CI's checkout carries it and a hand clone does not, so a lane saw a red that named the tree when it
    was describing the checkout. A clone that has never run a landing is now something this can fix
    rather than something it fails on.

    Returns the keys it wrote, so a caller (and a test) can say what changed instead of guessing.
    Idempotent: a key that already holds the value is left alone, so a landing does not rewrite
    .git/config on every run.
    """
    written = []
    for key, value in QUIET:
        # Read the repository's own file, with the environment override taken back out: asking with
        # env() in force returns the value this module injects, so every read would say the backstop
        # was already there and it would never be written.
        done = subprocess.run(["git", "-C", root, "config", "--local", "--get", key],
                              capture_output=True, text=True, env=_without_overrides())
        if done.returncode == 0 and done.stdout.strip() == value:
            continue
        subprocess.run(["git", "-C", root, "config", "--local", key, value],
                       capture_output=True, text=True, env=_without_overrides())
        written.append(key)
    return written


def _without_overrides() -> dict:
    """The environment with the GIT_CONFIG_* override removed, so a read sees the file, not the env."""
    out = {name: value for name, value in os.environ.items()
           if name != "GIT_CONFIG_COUNT"
           and not (name.startswith("GIT_CONFIG_KEY_") or name.startswith("GIT_CONFIG_VALUE_"))}
    return out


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
