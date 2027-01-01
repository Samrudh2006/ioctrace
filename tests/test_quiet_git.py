"""Every git subprocess this landing starts runs with auto-gc off, and the clone says so too.

dangle saw "file .git/objects/pack/pack-....pack is not a GIT packfile" on every land while its store
was sound and `git fsck` was clean: git starts a detached repack from any command that touches the
object store, and an override passed to the three commands you thought about does not reach the ones
you did not. So the override lives in the environment, which every child inherits, and the clone
config carries it as a backstop for a clone nobody configured by hand.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import quiet_git  # noqa: E402


class QuietGitTest(unittest.TestCase):
    def test_the_environment_carries_both_overrides(self):
        env = quiet_git.env()
        pairs = {}
        for index in range(int(env.get("GIT_CONFIG_COUNT", "0"))):
            pairs[env["GIT_CONFIG_KEY_%d" % index]] = env["GIT_CONFIG_VALUE_%d" % index]
        self.assertEqual(pairs.get("gc.auto"), "0")
        self.assertEqual(pairs.get("maintenance.auto"), "false")

    def test_the_clone_config_carries_them_as_a_backstop(self):
        for key, want in (("gc.auto", "0"), ("maintenance.auto", "false")):
            done = subprocess.run(["git", "-C", ROOT, "config", "--get", key],
                                  capture_output=True, text=True)
            self.assertEqual(done.stdout.strip(), want,
                             "%s is %r in this clone; a clone without it repacks under a landing"
                             % (key, done.stdout.strip()))

    def test_the_scripts_that_start_git_install_it(self):
        for name in ("land.py", "stamp_build.py", "check_all.py", "check_pushed.py"):
            with open(os.path.join(ROOT, "scripts", name), encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("quiet_git.install()", text,
                          "%s starts git and does not install the quiet environment" % name)


if __name__ == "__main__":
    unittest.main()
