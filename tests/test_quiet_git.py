"""Every git subprocess this landing starts runs with auto-gc off, and the clone says so too.

dangle saw "file .git/objects/pack/pack-....pack is not a GIT packfile" on every land while its store
was sound and `git fsck` was clean: git starts a detached repack from any command that touches the
object store, and an override passed to the three commands you thought about does not reach the ones
you did not. So the override lives in the environment, which every child inherits, and the clone
config carries it as a backstop for a clone nobody configured by hand.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import quiet_git  # noqa: E402
from temp_root import mkcase  # noqa: E402


class QuietGitTest(unittest.TestCase):
    def test_the_environment_carries_both_overrides(self):
        env = quiet_git.env()
        pairs = {}
        for index in range(int(env.get("GIT_CONFIG_COUNT", "0"))):
            pairs[env["GIT_CONFIG_KEY_%d" % index]] = env["GIT_CONFIG_VALUE_%d" % index]
        self.assertEqual(pairs.get("gc.auto"), "0")
        self.assertEqual(pairs.get("maintenance.auto"), "false")

    def test_a_clone_that_has_never_run_a_landing_gets_the_backstop_from_the_repository(self):
        """The subject is the mechanism, not the clone this test happens to be running in.

        CI's checkout carries the backstop and a hand clone does not, so asserting it on `ROOT`
        described the checkout rather than the tree: a lane that cloned by hand read that red as its
        change being broken. A throwaway clone is a clone nobody configured, which is the clone the
        backstop exists for, and it is the one this can hold.
        """
        tree = mkcase()
        try:
            made = subprocess.run(["git", "init", "--quiet", tree], capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stderr)
            written = quiet_git.configure(tree)
            self.assertEqual(sorted(written), ["gc.auto", "maintenance.auto"],
                             "configure() wrote %r into a fresh clone" % (written,))
            for key, want in (("gc.auto", "0"), ("maintenance.auto", "false")):
                # Read the file, not the environment: with the override in force every read would
                # report the value this module injects and a backstop that was never written would
                # look present.
                read = subprocess.run(["git", "-C", tree, "config", "--local", "--get", key],
                                      capture_output=True, text=True,
                                      env=quiet_git._without_overrides())
                self.assertEqual(read.stdout.strip(), want,
                                 "%s is %r in a fresh clone after configure(); a clone without it "
                                 "repacks under a landing" % (key, read.stdout.strip()))
            self.assertEqual(quiet_git.configure(tree), [],
                             "a second call rewrote a config that already held the values")
        finally:
            shutil.rmtree(tree, ignore_errors=True)

    def test_the_landing_writes_the_backstop_into_the_clone_it_lands_in(self):
        with open(os.path.join(ROOT, "scripts", "land.py"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("quiet_git.configure(ROOT)", text,
                      "scripts/land.py installs the environment but never writes the clone's backstop")

    def test_the_scripts_that_start_git_install_it(self):
        for name in ("land.py", "stamp_build.py", "check_all.py", "check_pushed.py"):
            with open(os.path.join(ROOT, "scripts", name), encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("quiet_git.install()", text,
                          "%s starts git and does not install the quiet environment" % name)


if __name__ == "__main__":
    unittest.main()
