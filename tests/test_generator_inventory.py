"""Every script that offers --write is checked by something the landing gate runs, or exempt with a reason.

On 1 January the landing gate ran four generator checks, then five, then eight, each added after a branch run
went red on a generator nobody had listed: the test count, the figures, the asset hashes. Adding them one at a
time is the fault - the class is "a script that writes a committed artefact", and the list has to be built from
that class rather than from the last red.

So this test reads the same set the operator's grep reads (`grep -ln '\-\-write' scripts/*.py`), reads the two
places a check can live - scripts/land_fast.py's generator stage, which runs scripts/regenerate.py --check, and
scripts/regenerate.py's own check list - and fails when a script that writes is in neither, unless
tests/generator_exemptions.json says why it cannot be.
"""

from __future__ import annotations

import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "scripts", "land_fast.py")
CHAIN = os.path.join(ROOT, "scripts", "regenerate.py")
EXEMPTIONS = os.path.join(ROOT, "tests", "generator_exemptions.json")


def writers() -> dict:
    """Every script under scripts/ and bench/ whose text offers --write, keyed by repo-relative path."""
    found = {}
    for folder in ("scripts", "bench"):
        for path in sorted(glob.glob(os.path.join(ROOT, folder, "*.py"))):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            if "--write" in text:
                found[os.path.relpath(path, ROOT).replace(os.sep, "/")] = text
    return found


def gate_commands() -> list:
    """The commands in the gate's generator stage, as (path, args) pairs, read from its own source."""
    with open(GATE, encoding="utf-8") as handle:
        text = handle.read()
    block = re.search(r"generators = \[(.*?)\]\n", text, re.S)
    if not block:
        return []
    return re.findall(r'\["([^"]+)"((?:, "[^"]+")*)\]', block.group(1))


def chain_checks() -> list:
    """The scripts scripts/regenerate.py --check runs."""
    with open(CHAIN, encoding="utf-8") as handle:
        text = handle.read()
    block = re.search(r"CHECKS = \((.*?)\n\)", text, re.S)
    if not block:
        return []
    return re.findall(r'\("([^"]+)"', block.group(1))


class GeneratorInventoryTest(unittest.TestCase):
    def test_every_script_that_writes_has_a_check_the_gate_runs(self):
        commands = gate_commands()
        self.assertTrue(commands, "the gate's generator stage could not be read, so this test proves nothing")
        ran = {path for path, _ in commands}
        # A gate that runs one driver is only as good as the driver's list, so follow it.
        self.assertIn("scripts/regenerate.py", ran,
                      "the gate no longer runs regenerate.py --check, so this test cannot follow its list")
        regenerate_args = [args for path, args in commands if path == "scripts/regenerate.py"]
        self.assertEqual(len(regenerate_args), 1, "the gate names regenerate.py %d times" % len(regenerate_args))
        self.assertIn("--check", regenerate_args[0],
                      "the gate runs regenerate.py without --check, so it would rewrite the tree instead of "
                      "comparing it")
        covered = set(chain_checks())
        self.assertIn("scripts/stamp_assets.py", covered,
                      "the asset stamp is a generator the chain does not check")
        self.assertIn("scripts/stamp_build.py", covered,
                      "the build stamp is a generator the chain does not check")

        with open(EXEMPTIONS, encoding="utf-8") as handle:
            exempt = {key: value for key, value in json.load(handle).items() if not key.startswith("_")}

        missing = sorted(path for path in writers() if path not in covered and path not in exempt)
        self.assertEqual(missing, [], "these scripts offer --write and nothing in the landing path checks them, "
                                      "and no exemption says why: %s" % missing)
        for path, reason in exempt.items():
            self.assertTrue(reason.strip(), "%s is exempt with no reason" % path)
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)),
                            "%s is exempt and not in the tree, so the exemption outlived what it excuses" % path)
        for path in covered:
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)),
                            "the chain names %s, which is not in the tree" % path)

    def test_the_exemption_file_names_the_rule_it_is_an_exception_to(self):
        with open(EXEMPTIONS, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertIn("_note", data, "the exemption file does not say what it exempts from")
        self.assertGreater(len([key for key in data if not key.startswith("_")]), 0)


if __name__ == "__main__":
    unittest.main()
