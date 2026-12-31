"""The artefact sweep must notice a guard that passes with its subject deleted.

`scripts/check_absent_subject.py` runs nine guards with their artefact renamed away and requires each to
refuse. The proof that it catches the fault was made by hand once - reverting check_ci_parity.py to the
version that swallowed OSError and re-running the sweep - and a proof made by hand is not a proof the
next change keeps. This drives the sweep against a fixture tree of stub guards, so both directions are
held: every stub refusing is a pass, and one stub that exits 0 is a red that names it.

    python3 -m unittest tests.test_absent_subject_artefacts
"""

import os
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_absent_subject  # noqa: E402


def build_tree(work: str, passing: tuple = ()) -> str:
    """A tree holding every artefact and document the sweep needs, and one stub guard per name."""
    tree = os.path.join(work, "tree")
    os.makedirs(os.path.join(tree, "scripts"))
    for name in check_absent_subject.DOCUMENT_GUARDS:
        _stub(tree, name, 0 if name in passing else 1)
    for guard, artefact in check_absent_subject.ARTEFACT_GUARDS:
        _stub(tree, guard, 0 if guard in passing else 1)
        target = os.path.join(tree, artefact)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write("{}\n")
    for guard, directory in check_absent_subject.DIRECTORY_GUARDS:
        _stub(tree, guard, 0 if guard in passing else 1)
        target = os.path.join(tree, directory)
        if os.path.splitext(directory)[1]:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("a file\n")
        else:
            os.makedirs(target, exist_ok=True)
    for name in check_absent_subject.DOCUMENTS:
        path = os.path.join(tree, name)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("a document\n")
    return tree


def _stub(tree: str, name: str, code: int) -> None:
    path = os.path.join(tree, "scripts", name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("raise SystemExit(%d)\n" % code)


def run_sweep(tree: str) -> int:
    with unittest.mock.patch.object(check_absent_subject, "ROOT", tree):
        return check_absent_subject.main()


class ArtefactSweepTests(unittest.TestCase):
    def test_every_guard_refusing_is_a_pass(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(run_sweep(build_tree(work)), 0)

    def test_one_guard_that_passes_with_its_artefact_gone_is_a_red(self):
        with tempfile.TemporaryDirectory() as work:
            tree = build_tree(work, passing=("check_ci_parity.py",))
            self.assertEqual(run_sweep(tree), 1)

    def test_a_guard_that_passes_with_its_documents_empty_is_a_red(self):
        with tempfile.TemporaryDirectory() as work:
            tree = build_tree(work, passing=("check_source_count.py",))
            self.assertEqual(run_sweep(tree), 1)

    def test_a_guard_with_no_line_anywhere_is_a_red(self):
        # The ratchet: every guard in the tree has to be in a bucket - measured by deletion, measured by a
        # mutation case in check_guards_fail.py, or named with a reason. A new guard that is none of those
        # is a silent pass waiting to happen, so it is a red build rather than a number nobody reads.
        with tempfile.TemporaryDirectory() as work:
            tree = build_tree(work)
            _stub(tree, "check_zzz_unlined.py", 1)
            self.assertEqual(run_sweep(tree), 1)

    def test_a_missing_artefact_cannot_decide(self):
        # The sweep's own subject: if the file it means to delete is not there, deleting nothing and
        # calling the guard's exit a verdict would be the same fault one level up.
        with tempfile.TemporaryDirectory() as work:
            tree = build_tree(work)
            os.remove(os.path.join(tree, "bounds.json"))
            self.assertEqual(run_sweep(tree), 3)


if __name__ == "__main__":
    unittest.main()
