"""The harness that proves guards can fail must itself be seen failing.

`scripts/check_guards_fail.py` copies the tracked tree, checks the guard passes it, mutates one file,
and checks the guard rejects it. A harness that reported success without doing that would be the same
defect it exists to find - so these cases give it a guard that cannot fail and a guard that fails
before the mutation, and require it to name both.
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402
HARNESS = os.path.join(ROOT, "scripts", "check_guards_fail.py")

PAGE = "<!doctype html>\n<html>\n<body>\n</body>\n</html>\n"


def tree(guards: dict, files: dict | None = None) -> str:
    root = mkcase(prefix="guardtest-")
    os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
    for name, body in guards.items():
        with open(os.path.join(root, "scripts", name), "w", encoding="utf-8") as fh:
            fh.write(body)
    for name, body in (files or {"index.html": PAGE}).items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
            fh.write(body)
    subprocess.run(["git", "init", "-q"], cwd=root, check=False)
    subprocess.run(["git", "add", "-A"], cwd=root, capture_output=True)
    return root


def run(root: str, floor: int | None = None) -> subprocess.CompletedProcess:
    args = [sys.executable, HARNESS, "--root", root]
    if floor is not None:
        args += ["--floor", str(floor)]
    return subprocess.run(args, capture_output=True, text=True)


def harness_module():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import check_guards_fail
    return check_guards_fail


class GuardsFailHarnessTest(unittest.TestCase):
    def test_a_guard_that_always_passes_is_reported(self):
        # The exact fault this harness exists to find: a guard that exits 0 whatever the tree says.
        root = tree({"check_page_complete.py": "import sys\nprint('page complete: fine')\nsys.exit(0)\n"})
        result = run(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("passed a tree it should reject", result.stderr)

    def test_a_guard_that_fails_before_the_mutation_is_reported(self):
        # If the clean copy fails, its rejection of the mutation proves nothing about the mutation.
        # Exit 1 is a failure; exit 3 is "could not decide" and is counted apart (see
        # CannotDecideIsNotAFaultTests), so this case plants the failure it is about.
        root = tree({"check_page_complete.py": "import sys\nsys.exit(1)\n"})
        result = run(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("fails on an unmodified copy", result.stderr)

    def test_a_guard_that_rejects_its_mutation_passes_and_the_ratchet_is_printed(self):
        # A guard that reads the page and rejects a page missing </html>: the honest case.
        honest = ("import sys, os\n"
                  "text = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"
                  " 'index.html'), encoding='utf-8').read()\n"
                  "if '</html>' not in text:\n"
                  "    print('FAIL index.html does not end with </html>', file=sys.stderr)\n"
                  "    sys.exit(1)\n"
                  "print('page complete: 1 page')\n")
        root = tree({"check_page_complete.py": honest})
        result = run(root, floor=1)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("have a case", result.stdout)


    def test_a_case_covers_one_guard_and_not_a_sibling_with_a_shared_prefix(self):
        # dangle's finding, one repo over: this repository has check_page_complete.py and
        # check_page_weight.py side by side, which is the pair a stem or prefix match conflates. A case
        # written for one must not count the other as covered - an over-counting census is the same
        # fault as a guard that cannot fail, in the other direction.
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import check_guards_fail as harness
        found = ["check_page_complete.py", "check_page_weight.py"]
        with unittest.mock.patch.dict(harness.CASES, {"check_page_complete.py": ("index.html", str, "")},
                                      clear=True):
            applicable = harness.cases_for(found)
        self.assertEqual(list(applicable), ["check_page_complete.py"])
        self.assertEqual(harness.cases_for([]), {})

    def test_the_real_census_names_each_guard_by_its_own_file(self):
        # The number that goes into the fleet table: every case key is a guard that exists, and no two
        # guards share a case.
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import check_guards_fail as harness
        present = set(harness.guards())
        for key in harness.CASES:
            self.assertIn(key, present, "a case names %s, which is not a guard in the tree" % key)
        self.assertEqual(len(harness.cases_for(harness.guards())), len(harness.CASES))

    def test_a_guard_that_takes_root_is_pointed_at_the_copy(self):
        # On 30 Dec a probe mutated cases/example-com.json in a copy and check_case_value_types passed;
        # the same guard failed once given --root. A guard left to work out the tree for itself can read
        # a different tree than the one that was broken.
        root = tree({"check_plain.py": "import sys\nsys.exit(0)\n",
                     "check_rooted.py": 'import argparse\nparser = argparse.ArgumentParser()\n'
                                        'parser.add_argument("--root", default=".")\n'})
        self.assertNotIn("--root", harness_module()._command(root, "check_plain.py"))
        command = harness_module()._command(root, "check_rooted.py")
        self.assertEqual(command[-2:], ["--root", root])


    def test_the_sweep_removes_only_this_harnesss_old_trees(self):
        # /tmp is shared. A cleanup that matches loosely can delete another lane's work in progress, and
        # one that ignores age can delete a tree another run of this harness is working in - which is
        # exactly how cross-platform went red on 31 Dec. So: old and ours goes, young stays, theirs stays.
        import time
        folder = mkcase(prefix="sweep-")
        mine_old = os.path.join(folder, harness_module().TREE_PREFIX + "old")
        mine_young = os.path.join(folder, harness_module().TREE_PREFIX + "young")
        theirs = os.path.join(folder, "some-other-lane-old")
        for path in (mine_old, mine_young, theirs):
            os.makedirs(path)
        long_ago = time.time() - 3600
        for path in (mine_old, theirs):
            os.utime(path, (long_ago, long_ago))
        removed = harness_module().sweep_stale_trees(folder)
        self.assertEqual(removed, [harness_module().TREE_PREFIX + "old"])
        self.assertFalse(os.path.exists(mine_old), "an old tree of ours was not swept")
        self.assertTrue(os.path.exists(mine_young), "a tree another run may be using was swept")
        self.assertTrue(os.path.exists(theirs), "the sweep removed a directory it does not own")

    def test_each_run_creates_trees_under_its_own_pid(self):
        self.assertIn(str(os.getpid()), harness_module()._own_prefix())
        self.assertTrue(harness_module()._own_prefix().startswith(harness_module().TREE_PREFIX))

    def test_the_slow_names_are_cases_and_split_the_run_in_two(self):
        # A local run splits by name so each half fits a command window. If a name in SLOW stops being a
        # case, --only slow runs nothing and says it ran nothing - so the names are held to the cases
        # here, and the two halves are held to partitioning every case exactly once.
        module = harness_module()
        for guard in module.SLOW:
            self.assertIn(guard, module.CASES, "%s is named slow and has no case" % guard)
        fast = [g for g in module.CASES if g not in module.SLOW]
        slow = [g for g in module.CASES if g in module.SLOW]
        self.assertEqual(sorted(fast + slow), sorted(module.CASES))
        self.assertTrue(fast and slow)

    def test_a_single_case_can_be_named_and_an_unknown_name_is_not_a_pass(self):
        # The slow half grew past one command window on 31 Dec - five cases, the largest at 48s - so a
        # single case has to be runnable alone. A name with no case is a refusal, not an empty pass.
        module = harness_module()
        self.assertTrue(module.CASES)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = module.main(["--case", "not-a-guard.py"])
        self.assertEqual(code, 2)
    def test_a_decided_case_is_remembered_for_this_tree_and_only_this_tree(self):
        # The harness cannot finish inside one command window - 59 cases, each copying the tree and
        # running a guard twice - so a lane runs it in slices, and a slice is only honest if what it
        # already decided is remembered for THIS tree. A verdict remembered for another tree is the
        # stale number this repository keeps having to remove.
        module = harness_module()
        state = mkcase(prefix="guardstate-")
        try:
            module.remember(state, {}, "check_x.py", "proved")
            cache = module.load_cache(state)
            self.assertEqual(cache, {"check_x.py": {"verdict": "proved"}})
            module.remember(state, cache, "check_y.py", "problem", detail="said nothing")
            cache = module.load_cache(state)
            self.assertEqual(sorted(cache), ["check_x.py", "check_y.py"])
            self.assertEqual(cache["check_y.py"]["detail"], "said nothing")
        finally:
            import shutil
            shutil.rmtree(state, ignore_errors=True)

    def test_a_shard_that_is_not_a_shard_is_a_usage_error(self):
        module = harness_module()
        for bad in ("0/8", "9/8", "half", "1"):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(module.main(["--shard", bad]), 2, "--shard %r was accepted" % bad)

    def test_require_complete_is_red_when_a_case_was_decided_by_no_shard(self):
        # The failure mode a shard cache hides: two shards can each believe a case belongs to the other,
        # neither runs it, and every shard still says it decided what it was given. The union is the only
        # thing that can tell a complete set from pieces that happened not to overlap, so a gap is a red
        # rather than a partial run.
        #
        # The clock is mocked rather than given a budget of a millionth of a second: Windows' monotonic
        # clock is coarse enough that a real budget can read as zero elapsed, and this test then ran the
        # case and passed on that platform while passing here - a test that depends on the resolution of
        # the clock is testing the clock.
        module = harness_module()
        ticks = {"n": 0}

        def clock():
            ticks["n"] += 1
            return 0.0 if ticks["n"] == 1 else 1000.0

        with unittest.mock.patch.object(module.time, "monotonic", clock):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                gap = module.main(["--case", "check_same_phrases.py", "--no-cache", "--budget", "1",
                                   "--require-complete"])
        self.assertEqual(gap, 1, "a case no shard decided was not a red")

    def test_require_complete_passes_when_the_one_case_it_applies_to_is_decided(self):
        module = harness_module()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            done = module.main(["--case", "check_same_phrases.py", "--no-cache", "--require-complete"])
        self.assertEqual(done, 0)

    def test_a_run_that_stops_at_its_budget_is_cannot_decide(self):
        # A budget stop is not a pass and not a fault: the cases it never started are cases nothing is
        # claimed about, so the verdict is 3 and the next run continues from what this one decided.
        module = harness_module()
        with open(os.path.join(ROOT, "scripts", "check_guards_fail.py"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("if ran_out:\n        return 3", text,
                      "the budget path does not return 3, so a stopped run would read as a pass or a red")

    def test_a_no_case_reason_nothing_checks_is_reported(self):
        # PhishScope found half its environment-bound reasons false on 31 Dec. A reason with no check
        # behind it is the same fault as a guard that cannot fail: it protects nothing and reads as
        # honest. Every named reason must have a verifier, and a new name without one must fail.
        harness = harness_module()
        with unittest.mock.patch.dict(harness.NO_CASE, {"check_nothing.py": "it needs a moon"}, clear=False):
            problems = harness.verify_reasons()
        self.assertTrue(any("no verifier exists" in problem and "check_nothing.py" in problem
                            for problem in problems), problems)

    def test_a_no_case_reason_whose_check_fails_is_reported(self):
        # The verifier is what makes the reason a claim rather than a sentence, so a verifier that says
        # no must fail the run and name the guard.
        harness = harness_module()
        with unittest.mock.patch.dict(harness.REASON_VERIFIERS,
                                      {"check_all.py": lambda: (False, "the runner is not invoked")},
                                      clear=False):
            problems = harness.verify_reasons()
        self.assertTrue(any("check_all.py" in problem and "reason is false" in problem
                            for problem in problems), problems)

    def test_a_verifier_that_crashes_is_unproven_rather_than_a_pass(self):
        # A crash is not a verdict: it must fail, not count as a verified reason.
        harness = harness_module()
        def boom():
            raise KeyError("planted")
        with unittest.mock.patch.dict(harness.REASON_VERIFIERS, {"check_all.py": boom}, clear=False):
            problems = harness.verify_reasons()
        self.assertTrue(any("crashed" in problem and "unproven" in problem for problem in problems),
                        problems)

    def test_the_reasons_this_repository_states_hold(self):
        # The two reasons are checked against the tree as it is now, not against what was measured when
        # they were written.
        self.assertEqual(harness_module().verify_reasons(), [])


class OneFaultNotTwoTests(unittest.TestCase):
    """A guard that fails on a clean tree is one fault, and the harness says so once.

    On 1 January check_bounds failed on an unmodified copy - a bound the batch work had added without a
    registry entry - and check_guards_fail went red beside it saying its case "would prove nothing". True,
    and not a second fault: one broken guard, two reds, and a proof disabled for a run. The harness names
    the case as not run now and exits 3, which is cannot-decide about that guard rather than a fault of its
    own; the guard's own run is where the failure is read.
    """

    def test_a_guard_that_fails_on_a_clean_copy_is_named_as_not_run(self):
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as work:
            tree = os.path.join(work, "tree")
            # A clone, not a copy: the harness reads the tracked tree with git, and a copy without .git is
            # a tree it refuses to judge at all.
            subprocess.run(["git", "clone", "-q", ROOT, tree], check=True, timeout=120)
            guard = os.path.join(tree, "scripts", "check_bounds.py")
            with open(guard, encoding="utf-8") as fh:
                source = fh.read()
            with open(guard, "w", encoding="utf-8") as fh:
                fh.write(source.replace("def main() -> int:",
                                        "def main() -> int:\n    print('BOUNDS: planted', "
                                        "file=sys.stderr)\n    return 1\n\ndef _unused() -> int:", 1))
            done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_guards_fail.py"),
                                   "--root", tree, "--case", "check_bounds.py"],
                                  capture_output=True, text=True, timeout=300)
        said = (done.stdout or "") + (done.stderr or "")
        self.assertEqual(done.returncode, 3, said[-600:])
        self.assertIn("was not run", said)
        self.assertIn("cannot decide about 1 guard", said)
        self.assertNotIn("would prove nothing", said,
                         "the harness still counts the guard's own failure as its own")


class CannotDecideIsNotAFaultTests(unittest.TestCase):
    """A guard that could not decide in the copy is not a guard that failed, and the line names it.

    On 1 January the exhaustive CI job went red with every guard printing ok: check_guards_fail had a guard
    whose own run exited 3 inside its copy, and it counted that as the guard failing, then printed the
    sentence to stderr - so the runner's one-line summary named no guard at all. 3 is the fleet's "cannot
    decide", which is not a fault, and the line a reader sees has to name the guard either way.
    """

    def test_a_guard_that_cannot_decide_in_the_copy_is_named_on_stdout(self):
        with tempfile.TemporaryDirectory() as work:
            tree = os.path.join(work, "tree")
            subprocess.run(["git", "clone", "-q", ROOT, tree], check=True, timeout=120)
            path = os.path.join(tree, "scripts", "check_bounds.py")
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            planted = text.replace("def main() -> int:",
                                   "def main() -> int:\n    return 3  # planted: cannot decide here", 1)
            self.assertNotEqual(planted, text, "the mutation was not applied, so the case proves nothing")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(planted)
            # The harness runs from this working tree and judges the clone, so the test exercises the
            # code as it is here rather than the code at the last commit.
            done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check_guards_fail.py"),
                                   "--root", tree, "--case", "check_bounds.py"],
                                  capture_output=True, text=True, timeout=600)
        self.assertEqual(done.returncode, 3, done.stderr[-600:])
        self.assertIn("check_bounds.py", done.stdout,
                      "the line a runner prints must name the guard it could not decide about")
        self.assertIn("could not decide in this copy of the tree (exit 3)", done.stdout)
        self.assertNotIn("fails on an unmodified copy", done.stdout)
        # The retry is counted: a pass that includes a second attempt has to say so, or the summary
        # means something other than what it says.
        self.assertIn("0 guard(s) needed a second attempt", done.stdout)


class RetryLimitTests(unittest.TestCase):
    """More than two guards needing a second attempt in one sweep is a red, from that run's own evidence.

    A threshold on the single run rather than a stored history: the count belongs to a machine and a sweep,
    and a recorded past would be a number nothing re-measures. Two is a busy box; a third is a pattern.
    """

    def test_the_count_is_the_last_line_of_a_passing_sweep(self):
        # A runner shows the last line, and a passing sweep is the one nobody reads: the count has to be in it.
        source = open(os.path.join(ROOT, "scripts", "check_guards_fail.py"), encoding="utf-8").read()
        tail = source[source.index("guards fail when broken: %d of %d guard(s) have a case (floor %d)"):]
        self.assertIn("needed a second attempt", tail,
                      "the count must print after the pass summary, or a runner's last line will not carry it")

    def test_the_limit_is_two_and_the_line_names_what_exceeded_it(self):
        module = harness_module()
        self.assertEqual(module.RETRY_LIMIT, 2)
        source = open(os.path.join(ROOT, "scripts", "check_guards_fail.py"), encoding="utf-8").read()
        self.assertIn("needed a second attempt in this sweep and the limit is", source,
                      "the sweep must turn an exceeded retry count into a problem it reports")


if __name__ == "__main__":
    unittest.main()
