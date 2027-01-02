#!/usr/bin/env python3
"""Every guard here has a failure path that only runs when the tree is broken. This breaks it.

A guard is proved by watching it reject something. The suite runs against a tree that is correct, so
the code that decides "this is a problem" never executes there: on 30 December `trace` showed that
`check_page_complete.main()` had never returned 1 or 2, that `check_test_count --write` had never run
under a test at all - which is why a `.group(1)` on a group-less pattern survived in it until it
crashed on a real stale page - and that two branches of `atomic_io` were dead. Tests covered the
functions and not the verdicts.

So each case here copies the tracked tree to a temporary directory, runs the guard on the copy, and
expects it to pass; then mutates one file through `scripts/mutation.py`, which refuses unless the bytes
really changed, and expects the guard to fail and to say why. A guard with no case has to be named
below with the reason it cannot have one, so a new guard cannot land without either.

    python3 scripts/check_guards_fail.py
    python3 scripts/check_guards_fail.py --shard 1/8 --budget 85   # one slice that fits the window
    python3 scripts/check_guards_fail.py --case check_build.py     # one case, alone

A full run does not fit the command window on the fleet box, and a guard a lane cannot run before pushing
is a guard it meets after. So a case that has been decided for this tree is remembered, and a run that
stops - at its budget, or because it was given one shard - says how many it decided and exits 3. That is
cannot-decide, not a pass: the cases it did not start are cases nothing is claimed about. The ratchet is
printed only by a run that has every case, because a ratchet printed from a partial run is the same lie
as a green from a run that did not look. The memory is keyed to the tree (HEAD, the status and every
changed file's bytes), so a verdict from another tree is never reused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import mutation  # noqa: E402
from temp_root import mkcase  # noqa: E402

# Where a decided case is remembered, and what makes a memory valid. The harness cannot finish inside one
# command window on the fleet box - 59 cases, each copying the tree and running a guard twice - so a lane
# that wants it before a push runs it in slices or across several calls. A slice is only honest if it knows
# what it already decided for THIS tree: a verdict from another tree is the stale number this repository
# keeps having to remove, which is why the key is the tree rather than the clock.
STATE = os.path.join(tempfile.gettempdir(), "guards-fail-state")


def tree_key() -> str:
    """A hash of the bytes this harness would judge: HEAD, the status, and every changed file's content.

    The same key land_gate.py uses for the sweep, for the same reason: a shard or a case is a decision
    about a tree, and change any byte of that tree and the decision is about a tree that no longer exists.
    """
    digest = hashlib.sha256()
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    digest.update(head.encode())
    status = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True).stdout
    for line in status.splitlines():
        path = line[3:].strip()
        digest.update(line.encode())
        full = os.path.join(ROOT, path)
        if os.path.isfile(full):
            with open(full, "rb") as handle:
                digest.update(hashlib.sha256(handle.read()).digest())
    return digest.hexdigest()[:16]


def load_cache(state: str) -> dict:
    path = os.path.join(state, "cases.json")
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def remember(state: str, cache: dict, guard: str, verdict: str, **extra) -> None:
    """Record one decided case for this tree, so a later slice does not pay for it again."""
    entry = {"verdict": verdict}
    entry.update(extra)
    cache[guard] = entry
    save_cache(state, cache)


def save_cache(state: str, cache: dict) -> None:
    path = os.path.join(state, "cases.json")
    with open(path + ".new", "w", encoding="utf-8") as handle:
        json.dump(cache, handle, indent=1, sort_keys=True)
        handle.write("\n")
    os.replace(path + ".new", path)


# The ratchet. Every run prints how many guards have a case; this is the number that must not fall.
# It is 16 because sixteen cases exist. Raising it to the guard count is the end state, and the gap is
# printed on every run so it stays visible: 46 of this repository's guards are still proved only by
# their own green run on a tree that is not broken.
FLOOR = 56

# The prefix every temporary tree this harness creates carries. A sweep only ever removes directories
# with this prefix, because /tmp is shared: a cleanup that matches loosely can delete another lane's work
# in progress, which would make the cleanup the fault.
TREE_PREFIX = "guards-fail-"

# How old a leftover tree must be before the sweep will touch it. Two harness runs can share /tmp - a
# killed run's leftover, a second invocation, two CI jobs on one runner - and a sweep that removes a tree
# another run is in the middle of using turns a cleanup into the fault. On 31 December cross-platform went
# red on exactly that: `guards-fail-_fec6klp/README.md` vanished between the copy and the guard's run.
SWEEP_AGE_SECONDS = 1800


# Guards that read git itself. They get a clone, because in a directory with no .git they answer
# "cannot decide" instead of judging anything; everything else gets the cheaper copy of tracked files.
GIT_GUARDS = ("check_no_fixtures.py", "check_staged.py", "check_hero_current.py",
              "check_cited_sources.py", "check_cited_freshness.py", "check_committed_bytes.py")

# Guards that read their subject at HEAD rather than from the working tree, so a case has to commit its
# mutation before the guard can see it. check_svg_claims.py says why itself: it reads each artefact with
# `git show HEAD:<path>` "so a stale checkout cannot answer for it" - proved on 31 Dec by editing the
# header SVG in a worktree and watching it stay green, 8 numbers checked, 0 stale.
#
# These get their own shallow clone rather than a worktree. A worktree shares this repository's object
# store, and an attempt to isolate the commit with GIT_OBJECT_DIRECTORY and GIT_ALTERNATE_OBJECT_DIRECTORIES
# still left a loose object in /workspace/ioctrace/.git/objects - unexplained, and the route is not used
# again here. A clone cannot write into the store it was cloned from: `git clone --depth 1 file://<root>`
# takes 23 seconds on this mount and its commit writes only its own objects.
COMMITTING = ("check_svg_claims.py", "check_readme_row_numbers.py")


# A "no case because X" is a claim, and a claim with no check behind it is the thing this harness
# exists to remove. PhishScope found half its environment-bound reasons false on 31 Dec, so each of
# ours is verified mechanically here: the reason must name something that exists and something that
# can be looked at. A false exemption is worse than a broken guard - a broken guard fails, and a false
# exemption protects nothing while reading as honest.
def _reason_check_all_is_the_runner() -> tuple:
    """check_all.py has no case because it is the runner: prove CI runs it and the census excludes it."""
    folder = os.path.join(ROOT, ".github", "workflows")
    named = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        names = []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                if "scripts/check_all.py" in handle.read():
                    named.append(name)
        except OSError:
            continue
    if not named:
        return False, ("no workflow invokes scripts/check_all.py, so nothing would run the guards it "
                       "is said to be the runner for")
    if "check_all.py" in guards():
        return False, ("check_all.py is in the census, so it can have a case like any other guard and "
                       "the reason is false")
    return True, "CI invokes it in %d workflow(s) and the census excludes it" % len(named)


def _reason_commit_identity_reads_history() -> tuple:
    """check_commit_identity.py has no case because its subject is history: prove both branches cheaply.

    A one-commit repository is the whole history of one commit, so the guard passes it. Writing that
    commit's sha into `.git/shallow` makes the same repository shallow, which is the state a depth-1
    clone is in - and there the guard must refuse at exit 3, naming the state, with no count in the
    message. Proved on 31 Dec in a real `--depth 1` clone as well: refuses there, green in the complete
    clone at 456 commits.
    """
    tree = mkcase(prefix=_own_prefix())
    try:
        os.makedirs(os.path.join(tree, "scripts"), exist_ok=True)
        shutil.copy2(os.path.join(HERE, "check_commit_identity.py"),
                     os.path.join(tree, "scripts", "check_commit_identity.py"))
        for command in (["git", "init", "-q", "."],
                        # The identity the guard requires, or the fixture's own commit fails the
                        # guard for the fixture's reason: the first version of this verifier committed
                        # as "reason probe" and read that as a broken refusal.
                        ["git", "-c", "user.name=Venkata Satya Samrudh Dwivedula",
                         "-c", "user.email=samrudhdwivedula12@gmail.com",
                         "commit", "-q", "--allow-empty", "-m", "one"]):
            made = subprocess.run(command, cwd=tree, capture_output=True, text=True)
            if made.returncode != 0:
                return False, ("the one-commit tree could not be built (%s), so the reason was not "
                               "verified" % (made.stderr or made.stdout).strip()[-160:])
        run = subprocess.run([sys.executable, os.path.join(tree, "scripts", "check_commit_identity.py")],
                             cwd=tree, capture_output=True, text=True)
        if run.returncode != 0:
            return False, ("over a one-commit tree that is NOT shallow it exits %d, not 0 - a complete "
                           "history of one commit is a history it can read" % run.returncode)
        head = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True,
                              text=True).stdout.strip()
        with open(os.path.join(tree, ".git", "shallow"), "w", encoding="utf-8") as fh:
            fh.write(head + "\n")
        shallow = subprocess.run([sys.executable,
                                  os.path.join(tree, "scripts", "check_commit_identity.py")],
                                 cwd=tree, capture_output=True, text=True)
        output = (shallow.stdout or "") + (shallow.stderr or "")
        if shallow.returncode != 3:
            return False, ("in a shallow repository it exits %d, not 3, so a shallow clone would still "
                           "answer with a number" % shallow.returncode)
        if "SHALLOW" not in output:
            return False, ("in a shallow repository it does not name the state - it reads %r"
                           % output.strip()[-160:])
        if "0 commit" in output or "1 commit" in output:
            return False, ("its refusal formats a count (%r), which is a right refusal carrying a "
                           "number it could not read" % output.strip()[-160:])
        return True, ("a one-commit history passes and the same repository made shallow refuses at exit "
                      "3, naming the state and no count")
    finally:
        shutil.rmtree(tree, ignore_errors=True)


def _reason_pushed_asks_the_remote() -> tuple:
    """check_pushed.py has no case because its subject is the remote: prove it cannot pass without one.

    The reason says a copy has no remote to ask. The failure mode that would make this exemption false
    is a guard that reads a local ref instead and answers anyway, or one that passes when the remote
    does not answer. So this points it at a remote that cannot exist and requires cannot-decide and a
    non-zero exit naming what was missing.
    """
    folder = mkcase(prefix=_own_prefix())
    try:
        nowhere = os.path.join(folder, "no-such-remote.git")
        run = subprocess.run([sys.executable, os.path.join(HERE, "check_pushed.py"),
                              "--remote", nowhere], cwd=ROOT, capture_output=True, text=True)
        output = (run.stdout or "") + (run.stderr or "")
        if run.returncode != 3:
            # 3, not 2: 2 belongs to argparse. This verifier asserted 2 until 31 Dec, when check_pushed
            # moved its cannot-decide branches to 3 - and the verifier then reported its own reason
            # false, which is how the mistake was caught.
            return False, ("against a remote that does not exist it exits %d, not 3, so it answers "
                           "without asking the remote" % run.returncode)
        if "cannot decide" not in output:
            return False, ("against a remote that does not exist it does not say it cannot decide - "
                           "it reads %r" % output.strip()[-160:])
        return True, "a remote that does not answer makes it cannot-decide at exit 3, naming the remote"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _reason_history_window_reads_the_clone() -> tuple:
    """check_history_window.py has no case because its subject is the clone: prove it reads, not recites.

    The failure that would make this exemption false is a guard that prints a fixed sentence instead of
    asking git. So this runs it and requires its answer - shallow or complete - to agree with
    `git rev-parse --is-shallow-repository` for the same directory.
    """
    run = subprocess.run([sys.executable, os.path.join(HERE, "check_history_window.py"), "--root", ROOT],
                         capture_output=True, text=True)
    output = (run.stdout or "") + (run.stderr or "")
    if run.returncode != 0:
        return False, "it exits %d over this clone, so its window was not read" % run.returncode
    answer = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                            capture_output=True, text=True).stdout.strip()
    said = "SHALLOW" if "is SHALLOW" in output else ("complete" if "is complete" in output else "")
    if not said:
        return False, "it does not say whether this clone is shallow or complete - it reads %r" % (
            output.strip()[-160:])
    expected = "SHALLOW" if answer == "true" else "complete"
    if said != expected:
        return False, ("it says %r while git says this clone is %r, so it is not reading the clone"
                       % (said, expected))
    return True, "its window agrees with git's own answer (%s) for this clone" % expected


def _reason_check_live_compares_the_served_bytes():
    """check_live asks the LIVE site, so a mutation copy cannot give it a case: the fault it looks for
    is a difference between the served bytes and the commit, and a copy has no server.

    Its case is built instead, with the seams the guard already carries (`--base` for the host,
    `--assume-deployed` for the commit). A local server serves this tree's files and the guard must
    pass; one byte changed on the server and it must fail naming that file; and a commit that is not
    in this clone must be decided from the served bytes rather than refused. That last answer changed on
    2 January: the guard used to refuse, which is what the post-deploy job died on at 1bde363 while the
    site was already serving the push, and the reason it refused was the depth of a CI checkout rather
    than anything about the site.
    """
    import functools
    import http.server
    import threading

    site = mkcase(prefix="live-serve-")
    try:
        for name in sorted(os.listdir(ROOT)):
            if name in (".git",):
                continue
            source = os.path.join(ROOT, name)
            target = os.path.join(site, name)
            if os.path.isdir(source):
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a, **k):
                pass  # a verifier's own HTTP chatter is not a finding

        handler = functools.partial(Quiet, directory=site)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:%d/" % server.server_address[1]
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        guard = os.path.join(ROOT, "scripts", "check_live.py")

        def run(commit: str):
            return subprocess.run([sys.executable, guard, "--base", base,
                                   "--assume-deployed", commit],
                                  capture_output=True, text=True, timeout=120)

        clean = run(head)
        if clean.returncode != 0:
            return False, ("the same bytes on a local server did not pass (exit %d): %s"
                           % (clean.returncode, (clean.stdout + clean.stderr).strip()[-300:]))
        page = os.path.join(site, "index.html")
        with open(page, "rb") as fh:
            original = fh.read()
        with open(page, "wb") as fh:
            fh.write(original + b"<!-- one byte -->\n")
        broken = run(head)
        with open(page, "wb") as fh:
            fh.write(original)
        if broken.returncode != 1 or "index.html" not in broken.stderr:
            return False, ("one changed byte on the server gave exit %d and %r, so it did not name the "
                           "file it compared" % (broken.returncode, broken.stderr.strip()[-200:]))
        absent = run("0" * 40)
        said = (absent.stdout + absent.stderr).strip()[-200:]
        if absent.returncode != 0 or "the served site is this checkout" not in absent.stdout:
            return False, ("a commit that is not in this clone gave exit %d and %r, so it did not decide "
                           "from the served bytes" % (absent.returncode, said))
        if "the deployment list still names" not in absent.stdout:
            return False, ("a commit absent from this clone was decided without saying what the "
                           "deployment list still claims: %r" % said)
        with open(page, "wb") as fh:
            fh.write(original + b"<!-- one byte -->\n")
        absent_broken = run("0" * 40)
        with open(page, "wb") as fh:
            fh.write(original)
        if absent_broken.returncode != 3 or "index.html" not in absent_broken.stdout:
            return False, ("a commit absent from this clone and a served page that is not this "
                           "checkout's gave exit %d and %r, so it did not stay unverified naming the "
                           "file" % (absent_broken.returncode,
                                     (absent_broken.stdout + absent_broken.stderr).strip()[-200:]))
        return True, ("a local server of this tree passes, one changed byte fails naming index.html at "
                      "exit 1, and a commit absent from this clone is decided from the served bytes at "
                      "exit 0, or stays unverified at exit 3 when a page differs")
    finally:
        try:
            server.shutdown()
        except Exception:
            pass
        shutil.rmtree(site, ignore_errors=True)


def _reason_figures_stale_reads_history() -> tuple:
    """check_figures_stale needs two commits with a known relationship, and a mutation copy is one tree.

    The fault it looks for is "the commit that last touched this line changed the value's text and the
    published value did not move", which needs `git blame` over real history. A copy of the tree has one
    snapshot and no ancestry, so no mutation of a file can produce the condition. Its verifier builds the
    two commits instead: one that rewrites the computing line with the value unmoved, and one that
    changes a different line - the true positive and the false positive the note requires.
    """
    import json as _json

    sys.path.insert(0, HERE)
    import check_figures_stale as guard  # noqa: E402

    repo = mkcase(prefix="figures-stale-reason-")
    try:
        def git(*args):
            return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)

        git("init", "-q")
        git("config", "user.email", "t@example.invalid")
        git("config", "user.name", "t")
        owner = os.path.join(repo, "owner.json")
        with open(owner, "w", encoding="utf-8") as fh:
            fh.write('{\n  "a": 1,\n  "b": 2\n}\n')
        git("add", "-A")
        git("commit", "-qm", "first")

        def rows():
            with open(owner, encoding="utf-8") as fh:
                for number, text in enumerate(fh, start=1):
                    if '"a"' in text:
                        return [("a figure", "owner.json", number, '"a": 1')]
            return []

        keys = {"a figure": ["a"]}
        # false positive: a line outside the computation changes
        with open(owner, "w", encoding="utf-8") as fh:
            fh.write('{\n  "a": 1,\n  "b": 3\n}\n')
        git("add", "-A")
        git("commit", "-qm", "change b")
        quiet, examined, _skipped = guard.check(cwd=repo, mapping=(rows(), []), keys=keys)
        if quiet or examined != 1:
            return False, ("a change outside the computing line was reported (%r) or the figure was not "
                           "examined (%d)" % (quiet, examined))
        # true positive: the computing line is rewritten, the value does not move
        with open(owner, "w", encoding="utf-8") as fh:
            fh.write('{\n  "a": 1.0,\n  "b": 3\n}\n')
        git("add", "-A")
        git("commit", "-qm", "rewrite a, same value")
        loud, examined, _skipped = guard.check(cwd=repo, mapping=(rows(), []), keys=keys)
        if len(loud) != 1 or "did not move" not in loud[0]:
            return False, ("a computing line rewritten with its value unmoved was not reported: %r"
                           % (loud,))
        return True, ("a change outside the computing line stays quiet and a rewrite of it with the value "
                      "unmoved is reported with the commit, the line and the value")
    finally:
        shutil.rmtree(repo, ignore_errors=True)


REASON_VERIFIERS = {
    "check_figures_stale.py": _reason_figures_stale_reads_history,
    "check_live.py": _reason_check_live_compares_the_served_bytes,
    "check_history_window.py": _reason_history_window_reads_the_clone,
    "check_pushed.py": _reason_pushed_asks_the_remote,
    "check_all.py": _reason_check_all_is_the_runner,
    "check_commit_identity.py": _reason_commit_identity_reads_history,
}


# How many guards may need a second attempt in one sweep before the sweep is a red. Two is a busy box; a
# third is a pattern, and a pattern is either the machine or a guard that has started to flake.
RETRY_LIMIT = 2


def verify_reasons() -> list:
    """Run every named reason's own check, and refuse a reason nothing verifies."""
    problems, verified = [], 0
    for guard in sorted(NO_CASE):
        verify = REASON_VERIFIERS.get(guard)
        if verify is None:
            problems.append("%s is named as having no case and no verifier exists for its reason, so "
                            "the reason is a sentence nothing checks" % guard)
            continue
        try:
            ok, detail = verify()
        except Exception as exc:  # a crash is not a verdict: it fails, it does not pass
            problems.append("%s: the check of its reason crashed (%s), so the reason is unproven"
                            % (guard, exc))
            continue
        if not ok:
            problems.append("%s: its no-case reason is false - %s" % (guard, detail))
        else:
            verified += 1
    if verified:
        print("no case reasons: %d of %d named reason(s) verified by their own check"
              % (verified, len(NO_CASE)))
    return problems



def _copy_tree(destination: str, history: bool = False) -> tuple[int, list[str]]:
    """Put a copy of the repository at `destination`, with its history.

    A clone rather than a copy of the tracked files: three guards here read git itself - one compares two
    commits, one reads the index, one lists paths through `git ls-files` - and in a directory with no
    `.git` they answer "cannot decide" instead of judging anything. On 30 December `check_no_fixtures`
    failed on the clean copy with "git named no paths at all", which is the copy's fault, not the tree's.
    """
    if history:
        # A worktree, not a clone: cloning this repository takes 61 seconds here (12 MB on a slow mount)
        # and the harness runs three git-reading cases, so a clone per case blew past the command
        # timeout. A detached worktree shares the object store and is ready in about two seconds.
        added = subprocess.run(["git", "worktree", "add", "--quiet", "--detach", destination, "HEAD"],
                               cwd=ROOT, capture_output=True)
        if added.returncode == 0:
            return len(os.listdir(destination)), []
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
    if listed.returncode != 0:
        raise SystemExit("guards fail: cannot list the tracked tree - git ls-files exited %d"
                         % listed.returncode)
    copied = 0
    missing = []
    for name in listed.stdout.decode("utf-8").split("\0"):
        if not name:
            continue
        source = os.path.join(ROOT, name)
        target = os.path.join(destination, name)
        if not os.path.exists(source):
            # Silently skipping a tracked path makes the copy a different tree from the one the guard
            # will judge, and a guard that reads the missing file then fails for the copy's reason.
            # On 31 Dec a copy without README.md turned check_test_count red on every platform.
            missing.append(name)
            continue
        os.makedirs(os.path.dirname(target) or destination, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1
    return copied, missing


# A case's cost is a property of the environment as much as of the case: check_js_tests takes 3.4s on the
# real tree and 48.5s as a case, because node runs nine files in the clean half and again in the broken one
# on a copy that sits on this mount. So a number measured here is an upper bound elsewhere, and a case that
# shells out to a runtime (node, python, a browser) says below which half it belongs to and why - otherwise
# the next person moves it to the fast half and wonders why the gate doubled.
#
# The cases whose failure paths hold most of this harness's runtime, measured from its own --verbose
# line on 31 Dec: check_cta_hover 104.2s (a real pointer at two widths in two themes, twice on the
# copy), check_chart_text 83.7s (every drawing measured at eight widths, twice), check_console_chips
# 66.9s (six chips pressed at two widths, plus a race against a run in flight), check_no_silent_skips 43.0s, check_ci_parity 43.4s (its guard walks every script and test on a
# copy that sits on this mount, twice), check_console_batch 41.9s, check_no_fixtures 39.3s,
# check_evidence_phone 31.5s,
# everything else under 20s and most under a second. Standalone on the real tree they take 1.6s and
# 0.14s - the cost is in the branches that only run when the tree is broken, which is the coverage,
# not waste. They are named here so a local run can be split into two calls that each fit a command
# window, and CI can run the lot.
#
# A third cost belongs to neither the guard nor the case: the mount's page cache. check_generator_fixtures
# measures 46.9s cold and 0.3s immediately after, and check_section_badges 48.4s cold against 4s of its
# own browser work, because both are dominated by the tree copy. A case is placed by its cold number,
# because the fast half already fills most of a command window - 53s measured on 31 Dec, and it grows
# with every case added, so a count written here would be wrong by the next landing. Splitting is by name, not by a clock: a case that gets slower must be added here by hand,
# which is a decision someone makes rather than a threshold that quietly moves.
SLOW = ("check_no_silent_skips.py", "check_no_fixtures.py", "check_hero_current.py",
        "check_js_tests.py", "check_permalink.py", "check_theme.py",
        "check_controls_hittable.py", "check_evidence_phone.py", "check_ci_parity.py",
        "check_generator_fixtures.py", "check_section_badges.py", "check_cta_hover.py", "check_console_batch.py", "check_console_chips.py", "check_chart_text.py")

def _own_prefix() -> str:
    """The prefix this process creates its trees with, so two runs in one /tmp cannot collide."""
    return "%s%d-" % (TREE_PREFIX, os.getpid())


def sweep_stale_trees(folder: str | None = None, age_seconds: int = SWEEP_AGE_SECONDS) -> list:
    """Remove trees a killed run left behind, and return their names.

    The `finally` removes the tree on any normal exit; a process killed by a command timeout runs no
    `finally`, and on 30 December 285 of these had accumulated. Only names starting with TREE_PREFIX are
    touched, so a shared /tmp cannot lose anything that is not ours.
    """
    folder = folder or tempfile.gettempdir()
    removed = []
    try:
        entries = os.listdir(folder)
    except OSError:
        return removed
    now = time.time()
    for name in entries:
        if not name.startswith(TREE_PREFIX) or name.startswith(_own_prefix()):
            continue
        path = os.path.join(folder, name)
        if not os.path.isdir(path):
            continue
        try:
            age = now - os.path.getmtime(path)
        except OSError:
            continue
        if age < age_seconds:
            # Young enough that another run may still be using it. Leaving one tree behind is cheaper
            # than deleting a tree a case is working in.
            continue
        shutil.rmtree(path, ignore_errors=True)
        removed.append(name)
    return removed


def _commit_case(tree: str) -> None:
    """Commit the case's mutation inside the case's own clone, which shares nothing with this repository."""
    run = subprocess.run(["git", "-c", "user.name=guards fail harness",
                          "-c", "user.email=guards-fail@example.invalid",
                          "commit", "-a", "-m", "the case's mutation"],
                         cwd=tree, capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError("the case could not commit its mutation: %s"
                           % (run.stderr or run.stdout).strip()[-300:])


def _run(tree: str, guard: str) -> subprocess.CompletedProcess:
    """Run the guard against `tree`, telling it so explicitly when it can be told.

    A guard that takes `--root` should be pointed at the copy rather than left to work it out from its
    own `__file__`: on 30 December a probe that mutated `cases/example-com.json` in a copy found
    `check_case_value_types` passing, and the same guard failed once it was given `--root`. Relying on
    cwd or `__file__` resolution means a guard can read a different tree than the one that was broken.
    """
    return subprocess.run(_command(tree, guard), cwd=tree, capture_output=True, text=True)


def _command(tree: str, guard: str) -> list:
    """The argv for one guard run, with `--root` added when the guard accepts it."""
    command = [sys.executable, os.path.join(tree, "scripts", guard)]
    with open(os.path.join(tree, "scripts", guard), encoding="utf-8") as fh:
        if '"--root"' in fh.read():
            command += ["--root", tree]
    return command


def _strip_closing_tag(text: str) -> str:
    if "</html>" not in text:
        raise mutation.MutationNotApplied("the page does not carry </html> to remove")
    return text.replace("</html>", "", 1)


def _non_pixel_step(text: str) -> str:
    broken, count = re.subn(r"(--fs-[\d-]+):\s*[\d.]+px", r"\1: 13pt", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no size step declaration to break")
    return broken


def _wrong_source_count(text: str) -> str:
    # Derived, not typed: the claim moved from the sample block into the sentence above it, and a
    # literal "12 sources" stopped applying the moment it did - the harness said the mutation was not
    # applied while the guard, whose subject had moved, went on passing over a broken document.
    pattern = re.compile(r"\b\d+(?= keyless sources\b)")
    if not pattern.search(text):
        raise mutation.MutationNotApplied("the README does not state the source count to break")
    return pattern.sub(lambda m: str(int(m.group(0)) + 1), text, count=1)


def _wrong_page_weight(text: str) -> str:
    # The weight is a measurement that moves with every landing, so it is DERIVED here, never typed:
    # a typed "126.5 KB" was wrong within the hour and the exhaustive job went red because the
    # mutation stopped applying.
    found = re.search(r"(\d+(?:\.\d+)?) KB of code", text)
    if not found:
        raise mutation.MutationNotApplied("the page does not state its own weight to break")
    wrong = "%.1f KB of code" % (float(found.group(1)) + 0.1)
    return text.replace(found.group(0), wrong, 1)
    return text.replace("126.5 KB of code", "999.9 KB of code", 1)


def _wrong_capture_date(text: str) -> str:
    match = re.search(r"captured (\d{4}-\d{2}-\d{2})", text)
    if not match:
        raise mutation.MutationNotApplied("the page states no capture date to break")
    return text.replace(match.group(0), "captured 2020-01-01", 1)


def _extra_byte_on_a_served_file(text: str) -> str:
    if "</html>" not in text:
        raise mutation.MutationNotApplied("no closing tag to write past")
    return text.rstrip("\n") + "\n<!-- one byte too many -->\n"


def _bound_without_an_id(text: str) -> str:
    # Drop the id from the first entry: before 1.1.251 this made the guard die with KeyError: 'id'
    # instead of naming the malformed entry, which is what this case now holds.
    broken, count = re.subn(r'"id":\s*"[^"]*",?\s*', "", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("bounds.json has no id to remove")
    return broken


def _status_read_after_a_bare_command(text: str) -> str:
    # The shape the guard exists for: `cmd || rc=$?` becomes `cmd; rc=$?`, which under bash -e ends the
    # step on the command's failure before rc is ever read. Only a line that is not a comment: the
    # workflow explains the fault in a comment above the step, and mutating the explanation proves
    # nothing about the step.
    lines = text.splitlines(True)
    for position, line in enumerate(lines):
        if line.lstrip().startswith("#") or "|| rc=$?" not in line:
            continue
        lines[position] = line.replace("|| rc=$?", "; rc=$?", 1)
        return "".join(lines)
    raise mutation.MutationNotApplied("no uncommented `|| rc=$?` line to turn into the unsafe shape")


def _misspelled_exclude_key(text: str) -> str:
    # A typo in the profile key silently disabled the route check until 1.1.253.
    broken, count = re.subn(r'"exclude"(\s*:)', r'"excluded"\1', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("check_all.json has no exclude key to misspell")
    return broken


def _version_mismatch(text: str) -> str:
    broken, count = re.subn(r'__version__ = "[^"]*"', '__version__ = "9.9.9"', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("ioctrace/__init__.py states no version to change")
    return broken


def _undecided_message_that_exits_zero(text: str) -> str:
    # `check_bounds` prints "nothing was decided - this is not a pass" and leaves non-zero. Return 0
    # instead and check_no_silent_skips must name it: until 1.1.256 its list of phrasings did not
    # contain "nothing was decided", so this exact mutation passed.
    #
    # The status is matched as a shape, not as a literal. This case hunted "return 2" until 1.1.399
    # moved that return to 3, and then the harness - correctly - reported that the case proved nothing
    # and the exhaustive job went red. It is the same fault check_generators_fail.py's silent-skip case
    # had, found in the same night; a case that pins a number the code is free to correct will keep
    # breaking every time one is corrected.
    found = re.search(r"so nothing was decided[\s\S]{0,200}?file=sys\.stderr\)\n\s*return (\d+)", text)
    if not found:
        raise mutation.MutationNotApplied("no undecided message with a status to break")
    if int(found.group(1)) == 0:
        raise mutation.MutationNotApplied("check_bounds already returns 0 after saying nothing was "
                                          "decided, so this case would prove nothing")
    return text[:found.start(1)] + "0" + text[found.end(1):]


def _missing_asset(text: str) -> str:
    broken, count = re.subn(r'src="(\.?/?docs/img/[^"]+)"', r'src="docs/img/absent.png"', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no image reference to break")
    return broken


def _literal_tmp_path(text: str) -> str:
    # The fault check_no_tmp_paths exists for: a path that only exists on a POSIX machine.
    return text + '\nCACHE = "/tmp/ioctrace-guards-fail"\n'


def _list_with_a_non_item_child(text: str) -> str:
    broken, count = re.subn(r"<ul>", "<ul><figure></figure>", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no <ul> to break")
    return broken


def _changed_page_limit(text: str) -> str:
    broken, count = re.subn(r"at most ten indicators", "at most twelve indicators", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the console does not state a ten-indicator limit to change")
    return broken


def _stale_asset_token(text: str) -> str:
    broken, count = re.subn(r"\?v=[0-9a-f]{6,}", "?v=deadbeef", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no asset token to make stale")
    return broken


def _missing_no_break_rule(text: str) -> str:
    broken, count = re.subn(r"white-space:\s*nowrap;?", "", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no no-break rule to remove")
    return broken


def _renamed_evidence_field(text: str) -> str:
    # One field name in the page's evidence table changed, so a row no longer matches the case file.
    broken, count = re.subn(r"(\brdap\.found\b)", "rdap.foundx", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the evidence table does not name rdap.found")
    return broken


def _changed_read_limit(text: str) -> str:
    # The read bound the page enforces, moved by one character: the README states it, so the two now
    # disagree. Derived from whatever the number is, so it does not go stale when the bound changes.
    broken, count = re.subn(r"var READ_LIMIT = (\d+);",
                            lambda m: "var READ_LIMIT = %d;" % (int(m.group(1)) + 1), text, count=1)
    if not count:
        raise mutation.MutationNotApplied("app.js states no READ_LIMIT to change")
    return broken


def _value_as_python_source(text: str) -> str:
    # A field's value held as Python source text, which is the fault this guard describes. Aimed at the
    # first value after the evidence fields array, because the file's own first "value" is not
    # necessarily inside it.
    match = re.search(r'"fields":\s*\[', text)
    if not match:
        raise mutation.MutationNotApplied("no evidence fields array")
    head, tail = text[:match.end()], text[match.end():]
    # A lambda, not a replacement string: `re.subn` reads backslashes in a replacement template, so
    # `\'` arrives as a literal backslash and the JSON then holds `{\'listed\': True}` - which is not
    # Python source, so the guard correctly passed the first version of this case.
    broken, count = re.subn(r'("value":\s*)"[^"]*"',
                            lambda m: m.group(1) + '"{\'listed\': True}"', tail, count=1)
    if not count:
        raise mutation.MutationNotApplied("no field value after the fields array")
    return head + broken


def _wrong_cited_figure(text: str) -> str:
    broken, count = re.subn(r"10 of 10", "11 of 10", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page states no '10 of 10' to change")
    return broken


def _eager_capture(text: str) -> str:
    broken, count = re.subn(r'loading="lazy"', 'loading="eager"', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no lazy image to make eager")
    return broken


def _score_row_without_a_build(text: str) -> str:
    # A score row that names a date but not the build it measured. Derived from whatever the row says,
    # so a new build number does not make the case stale.
    broken, count = re.subn(r"(\d{4}-\d{2}-\d{2}), build [\d.]+ \|", r"\1 |", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no dated build row to strip the build from")
    return broken


def _limit_citing_a_missing_script(text: str) -> str:
    """Rename the script a limits-table row cites, so the row names something not in the repository.

    Only a table row: the README also names the same script in prose above the table, and renaming the
    prose proves nothing - that was the first version of this probe, and the guard correctly passed it.
    Derived from whichever row cites a script, so a new limits table does not make the case stale.
    """
    lines = text.splitlines(True)
    for position, line in enumerate(lines):
        if not line.startswith("|") or "`scripts/" not in line:
            continue
        found = re.search(r"`(scripts/[\w./-]+\.py)`", line)
        if not found:
            continue
        lines[position] = line.replace(found.group(1), found.group(1).replace(".py", "_gone.py"), 1)
        return "".join(lines)
    raise mutation.MutationNotApplied("no limits-table row cites a script")


def _field_without_a_fetch_time(text: str) -> str:
    # A case field that names a source URL but carries no UTC fetch time - the shape a hand-written file
    # has, which is what check_no_fixtures exists to refuse.
    broken, count = re.subn(r',\s*"fetched_at":\s*"[^"]*"', "", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("no fetched_at to drop")
    return broken


def _the_pages_age_rounding_changed(text: str) -> str:
    # The page rounds the minutes to the nearest whole number and the command line does the same; a page
    # that floored instead would disagree with the terminal on 70.5 seconds, which is the case this guard
    # exists for. Changing the rounding is the smallest edit that makes the two fields differ.
    broken, count = re.subn(r"Math\.round\(seconds / 60\)", "Math.floor(seconds / 60)", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page does not round its minutes the way the case expects")
    return broken


def _a_table_row_pointing_at_a_symbol_that_is_not_there(text: str) -> str:
    # The table's whole value is that a reader can open the place it names. A row that names a symbol the
    # file does not contain is a citation to nothing, which is the way a table like this rots.
    broken, count = re.subn(r"ioctrace/score\.py:statement", "ioctrace/score.py:statement-that-is-not-there",
                            text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the table names no Python statement to point at nothing")
    return broken


def _a_file_of_zero_bytes(text: str) -> str:
    # The 1.1.491 fault: a writer allocated the file and died before the data landed, so the record keeps
    # its name and its length and holds nothing. Same length on purpose - that is what made it invisible,
    # because the good record written afterwards had the same size and git's stat cache called it unchanged.
    if not text:
        raise mutation.MutationNotApplied("an empty file cannot be made zero bytes")
    return "\0" * len(text)


def _tracked_file_changed_and_left_unstaged(text: str) -> str:
    # A tracked file edited in the worktree and not staged. No commit is made, so nothing is written to
    # the repository's object store - which is the reason this case is safe in a worktree and the
    # two-commit case is not.
    broken, count = re.subn(r"ioctrace", "ioctrace-x", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the file does not name ioctrace")
    return broken


def _a_citation_to_a_file_that_is_not_there(text: str) -> str:
    # A document that cites a results file by name, and the file is not there: the claim points at
    # nothing a reader can open, which is the fault a citation guard exists for. The name is derived
    # from one the document already carries rather than typed, so the case does not go stale when a
    # results file is renamed.
    broken, count = re.subn(r"bench/results/[A-Za-z0-9._-]+\.json",
                            "bench/results/summary-that-is-not-committed.json", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the document cites no results file to point at nothing")
    return broken


def _a_test_deleted(text: str) -> str:
    # One whole test method, taken out of the file the recorded counts expect. The guard's
    # subject is a count that moved, so the case has to move one: nothing else about the file
    # changes, which is exactly how the thirteen tests of the fetch boundary were lost.
    marker = '    def test_a_range_upper_bound_is_not_a_count(self):\n'
    start = text.find(marker)
    if start < 0:
        raise mutation.MutationNotApplied("the test method to delete is not in the file")
    end = text.find("\n    def ", start + len(marker))
    if end < 0:
        raise mutation.MutationNotApplied("the test method to delete has no following method")
    return text[:start] + text[end + 1:]


def _wrong_test_count(text: str) -> str:
    # The count grows every release, so the case derives it rather than naming one: a fixture that
    # names a number that moves is a case that stops testing anything the first time it moves.
    broken, count = re.subn(r"(# )(\d+)( tests, no network)", r"\g<1>999999\g<3>", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the README states no test count in the sentence to break")
    return broken


def _three_test_suite(tree: str) -> None:
    """Give the copy a suite of three tests, and prose that states three.

    check_test_count's clean half ran the whole 452-test suite inside its copy - one case, most of
    the harness's runtime, and the reason a full run stopped fitting the command window. The branch
    under test does not need the real suite: it needs a suite whose count it can compare against the
    prose. Three tests and prose that says three prove it in milliseconds. The numbers are rewritten
    through the guard's own patterns, so a copy the guard reads differently cannot make the fixture
    drift from it.
    """
    sys.path.insert(0, HERE)
    import check_test_count

    tests = os.path.join(tree, "tests")
    shutil.rmtree(tests, ignore_errors=True)
    os.makedirs(tests)
    with open(os.path.join(tests, "test_three.py"), "w", encoding="utf-8") as fh:
        fh.write("import unittest\n\n\nclass Three(unittest.TestCase):\n")
        for name in ("one", "two", "three"):
            fh.write("    def test_%s(self):\n        self.assertTrue(True)\n\n" % name)

    for name in ("README.md", "FACTS.md"):
        path = os.path.join(tree, name)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for pattern in (check_test_count.EVERY_COPY, check_test_count.BADGE_ALT,
                        check_test_count.BADGE_URL):
            text = pattern.sub(lambda m: re.sub(r"\d+", "3", m.group(0)), text)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    page = os.path.join(tree, "index.html")
    if os.path.exists(page):
        with open(page, encoding="utf-8") as fh:
            text = fh.read()
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(check_test_count.PAGE_TAG.sub("3", text))


# guard -> what the copy needs before the clean run, when the real tree's cost is not the point
PREPARE = {
    "check_test_count.py": _three_test_suite,
}


def _no_stage_sentence(text: str) -> str:
    """Take away the page's sentence naming the code's own words for its five stages.

    That sentence is this guard's whole subject: it exists because the page once said "the stage names
    are the ones the code uses" while four of the five were words the code does not use. So the
    mutation aims at the sentence itself rather than at a name inside it - a page that stops saying
    which words are the code's is the fault, whatever else it says.
    """
    broken, count = re.subn(r"The code's own names for the five", "The stage names", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page does not carry the sentence naming the stages")
    return broken


def _wrong_readme_p95(text: str) -> str:
    """Move the README's p95 latency off the committed run's figure by one second.

    The mutation reads the value it breaks out of the README and adds a second to it, rather than
    writing a figure: a fixture that names a latency stops testing anything the first time the bench is
    re-measured, and this guard exists because that exact number went stale once already.
    """
    found = re.search(r"p95\s+([\d.]+)\s*s", text)
    if not found:
        raise mutation.MutationNotApplied("the README states no p95 latency to break")
    wrong = "p95 %.3f s" % (float(found.group(1)) + 1.0)
    broken, count = re.subn(r"p95\s+[\d.]+\s*s", wrong, text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the README's p95 sentence could not be rewritten")
    return broken


def _write_flag_with_no_write(text: str) -> str:
    """Take the writing out of a script that still advertises --write.

    The guard's subject is a script whose --write flag exists and whose code cannot change a file, so the
    mutation removes the writing constructs and leaves the flag alone. It removes every form the guard
    looks for rather than one, because leaving a second one would let the case pass for the wrong reason.
    """
    broken = text
    for pattern in (r"write_text\(", r"json\.dump\(", r"\.write\(", r"os\.replace\(", r"shutil\.copy"):
        broken = re.sub(pattern, lambda m: m.group(0).replace("(", "_disabled(").replace(".", "_"), broken)
    if broken == text:
        raise mutation.MutationNotApplied("the script holds no writing construct to remove")
    return broken


def _wrong_page_coverage(text: str) -> str:
    """Make the page's own coverage token claim one more source than it reads.

    collect.js states `WEB_COVERAGE = { read: N, total: M }` and every downloaded CSV row carries it, so a
    token that disagrees with the page is a row stating a coverage the code does not have. The mutation
    reads N out of the file and adds one, rather than writing a number: both counts move whenever a
    collector is added, and a fixture that names them stops testing anything the first time one is.
    """
    found = re.search(r"var WEB_COVERAGE = \{ read: (\d+), total: (\d+) \}", text)
    if not found:
        raise mutation.MutationNotApplied("collect.js states no WEB_COVERAGE token to break")
    wrong = "var WEB_COVERAGE = { read: %d, total: %s };" % (int(found.group(1)) + 1, found.group(2))
    broken, count = re.subn(r"var WEB_COVERAGE = \{ read: \d+, total: \d+ \}", wrong, text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the coverage token could not be rewritten")
    return broken


def _moved_bench_median(text: str) -> str:
    """Move the committed run's median latency, so the page stops matching the bench it reports.

    The guard's subject is the page agreeing with the file it reports from, so the mutation moves the
    file. It reads the figure out of the JSON and adds a second rather than writing one down: the bench
    is re-measured, and a fixture naming a latency would stop testing anything the first time it was.
    """
    found = re.search(r'"median":\s*([\d.]+)', text)
    if not found:
        raise mutation.MutationNotApplied("the committed summary states no median latency to move")
    broken, count = re.subn(r'("median":\s*)([\d.]+)',
                            lambda m: m.group(1) + "%.3f" % (float(m.group(2)) + 1.0), text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the median could not be rewritten")
    return broken


def _moved_case_value(text: str) -> str:
    """Add a value to a list-valued field in the case file, so every surface disagrees with it.

    The guard's subject is one field spelled the same on the terminal, the report and the page, all
    read from this case file. The mutation changes the file's own value rather than the surfaces, and
    it appends instead of rewriting, so the case cannot depend on what the collector found.
    """
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise mutation.MutationNotApplied("the case file is not JSON: %s" % exc)
    for field in (payload.get("evidence") or {}).get("fields") or []:
        value = field.get("value")
        if isinstance(value, list) and value:
            field["value"] = value + ["not-the-value"]
            return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    raise mutation.MutationNotApplied("the case file holds no non-empty list-valued field to move")


def _moved_derived_block(text: str) -> str:
    """Move one number inside a block bench/derive.py computes, so the summary stops matching its rows.

    The guard's subject is a block in summary.json that is derived from rows.csv rather than typed, so
    the mutation edits the block. It walks to the first numeric leaf and adds one - the numbers move
    with every capture, and a fixture naming one would stop testing anything the first time the bench
    ran again.
    """
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise mutation.MutationNotApplied("the summary is not JSON: %s" % exc)
    for key in ("capture", "latency_by_source_state", "source_availability", "source_reliability"):
        block = payload.get(key)
        if isinstance(block, dict):
            for name, value in block.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    block[name] = value + 1
                    return json.dumps(payload, indent=1) + "\n"
    raise mutation.MutationNotApplied("no derived block with a numeric leaf was found to move")


def _wrong_cited_field_count(text: str) -> str:
    """Make the README's citation of a browser capture state one more field than it holds.

    The guard's subject is a cited capture saying what the README says it says, so the mutation moves
    the number in the citation. It reads the figure out of the README's own sentence and adds one, rather
    than writing a number the capture would have to keep producing.
    """
    found = re.search(r"\*\*(\d+) fields, all \d+ carrying their source URL and fetch time\*\*", text)
    if not found:
        raise mutation.MutationNotApplied("the README carries no cited field count to move")
    broken, count = re.subn(r"(\*\*)(\d+)( fields, all )",
                            lambda m: m.group(1) + str(int(m.group(2)) + 1) + m.group(3), text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the cited field count could not be rewritten")
    return broken


def _cited_path_git_does_not_have(text: str) -> str:
    """Cite a result path in the page that the repository does not track.

    The guard's subject is a citation a reader cannot follow: a page stating a number and naming the file
    that produced it, where that file is not in the repository. The mutation adds exactly that - a
    citation of a path no one has - and leaves the page otherwise intact.
    """
    broken, count = re.subn(r"</body>",
                            "<p>Read from <code>results/not-a-real-file.json</code>.</p>\n</body>",
                            text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page has no </body> to add a citation before")
    return broken


def _layout_change_without_a_picture(text: str) -> str:
    """Change the card's layout in style.css and leave the pictures alone.

    The guard's subject is a picture being older than the layout it shows, so the mutation makes the
    layout newer without touching the picture: a rule that could alter the card, added to the stylesheet
    in the worktree, uncommitted. The guard's own second rule is that a layout file differing from HEAD
    counts as newer than every commit. The first measurement of this case was about a hundred seconds,
    but that was a cold worktree plus a clean run plus the broken one; the isolated broken run is four
    seconds. It sits in the slow half by name until the harness's own per-case line says otherwise.
    """
    broken = text + "\n/* a card change with no picture to go with it */\n.verdict-card { padding-top: 1px; }\n"
    if broken == text:
        raise mutation.MutationNotApplied("the stylesheet could not be extended")
    return broken


def _stale_svg_number(text: str) -> str:
    """Move a number the header SVG draws, so it stops matching the figure its claim names.

    The guard reads the SVG at HEAD, so this mutation is committed before the guard runs - see
    COMMITTING. It moves the drawn figure rather than writing one, because the bench re-measures.
    """
    broken, count = re.subn(r">([\d.]+) s<", lambda m: ">%.3f s<" % (float(m.group(1)) + 1), text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the header SVG draws no p95 latency to move")
    return broken


def _wrong_row_answer_count(text: str) -> str:
    """Move the answered count in one README table row, so the row stops matching the source it names.

    The guard's subject is a row stating a number the file it names does not carry, and it reads both at
    HEAD. This moves the SECOND count in the row - the answered column - by ten, which makes it a
    two-digit number, because the guard does not compare one-digit numbers: on 31 Dec moving the answered
    count from 6 to 7 passed, and that is the guard's documented design (a "1 of 300" appears in half the
    files on a page), now stated in its own line as `7 single-digit number(s) not compared`.

    The failed column was the first thing this mutation moved. Moving the answered column instead proves a
    second column is compared rather than the same one twice.
    """
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if "`bench/results/summary.json`" not in line or not line.lstrip().startswith("|"):
            continue
        cells = line.split("|")
        seen = 0
        for position, cell in enumerate(cells):
            if not cell.strip().isdigit():
                continue
            seen += 1
            if seen == 2:
                cells[position] = " %d " % (int(cell.strip()) + 10)
                lines[index] = "|".join(cells)
                return "".join(lines)
    raise mutation.MutationNotApplied("no README row names a summary.json pointer with two counts")


def _js_test_that_fails(text: str) -> str:
    """Make one JavaScript test file exit non-zero.

    The guard's subject is that every JS test file runs and exits 0, and it exists because nothing ran
    them before 1.1.219. The mutation adds a throw at the end of the file: the test still runs, and node
    exits non-zero, which is the only thing the guard looks at.
    """
    # It costs about 48 seconds: node runs all nine files in the clean half and again in the broken one,
    # on a copy that sits on a slow mount, so the case lives in the slow half by name.
    broken = text + "\nthrow new Error('the case mutation');\n"
    if broken == text:
        raise mutation.MutationNotApplied("the test file could not be extended")
    return broken


def _permalink_without_the_list(text: str) -> str:
    """Make the permalink button copy the page address without the list in its fragment.

    The guard's subject is the sentence the page puts on that button: a colleague opening the link gets
    the same list. It presses the button, reads the clipboard and opens the result, so the mutation takes
    the fragment away at the one place that builds the link. Costs about 28 seconds - the guard drives a
    browser at two widths and opens the link again - so it lives in the slow half.
    """
    broken, count = re.subn(r"return location\.origin \+ location\.pathname \+ EXTRACT\.hashFor\(text\);",
                            "return location.origin + location.pathname;", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the permalink is not built the way this case expects")
    return broken


def _no_theme_control(text: str) -> str:
    """Rename the theme control, so the page offers a visitor no way to ask for the dark palette.

    The guard's subject is that a control exists, exposes its state, stores the choice and paints the
    palette - the first of those is markup, and renaming the id is the smallest change that takes it away.
    Costs about 56 seconds, because the guard drives a browser at two widths for five behaviour cases, so
    it lives in the slow half.
    """
    broken, count = re.subn(r'id="theme-toggle"', 'id="theme-toggle-renamed"', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page carries no theme-toggle id to rename")
    return broken


def _control_under_an_overlay(text: str) -> str:
    """Paint a panel over the whole page, so every control a reader can see is a control they cannot hit.

    The guard's subject is exactly that: a button that renders, reads correctly and even answers a
    scripted click, but has something on top of it. A fixed, opaque element covering the viewport is the
    smallest way to say it, and the guard answers "is covered - the point at ... hits ... instead".
    """
    broken, count = re.subn(r"</body>",
                            '<div style="position:fixed;inset:0;z-index:9999;background:#ffffff">'
                            "</div>\n</body>", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page has no </body> to paint an overlay over")
    return broken


def _evidence_table_wider_than_the_phone(text: str) -> str:
    """Make the evidence table wider than a phone, so its rows sit behind a sideways scroll.

    The guard's subject is the claim that every field carries its source URL and fetch time: at 390px the
    table must show both without a scroll. A minimum width on the table is the smallest way to take that
    away, and the guard answers "the evidence table keeps 611px of sideways scroll even though its rows
    are blocks, so a reader drags a scrollbar over content the blocks already show".
    """
    broken = text + "\n#evidence-section table { min-width: 900px; }\n"
    if broken == text:
        raise mutation.MutationNotApplied("the stylesheet could not be extended")
    return broken


# guard -> (file it reads, transform, the words its own failure line must contain)
def _a_workflow_slice_that_misses_a_case(text: str) -> str:
    """Type a fixed range over the planned slices, so a job runs cases the plan did not give it.

    The slices are derived from the guard's own case list now, so a slice cannot go one case short -
    there is no second list to keep in step. The fault that replaces it is a workflow that plans and
    then ignores the plan: a run line with its own --from and --count runs the first slice on every
    job and leaves the rest of the cases green without anybody running them. check_ci_parity's slice
    read exists for exactly this, and it must notice the plan being typed over.
    """
    broken, count = re.subn(r"--from\s+\$\{\{\s*matrix\.slice\.from\s*\}\}\s+--count\s+"
                            r"\$\{\{\s*matrix\.slice\.count\s*\}\}",
                            "--from 1 --count 8", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the generator run line takes no range from matrix.slice")
    return broken


def _the_verdict_card_rule_renamed(text: str) -> str:
    """Rename the verdict card's selector, so the case that mutates it no longer fits the file.

    The fault check_generator_fixtures exists for is the artefact moving under a case that was written
    against its old shape - on 30 Dec a case mutated a fixed slice block, two cases were added and the
    block moved to 33-44. Here the rule a generator case appends to moves instead: the case raises
    "style.css no longer carries the verdict card's rules", which reads as a product fault and is not.
    """
    # Every occurrence, not the first: the case's own guard asks whether the file still carries the
    # selector anywhere, so renaming one of several leaves the case applying and proves nothing - the
    # first version of this mutation did exactly that and the guard was right to pass it.
    broken, count = re.subn(r"\.replay-result\b", ".replay-outcome", text)
    if not count:
        raise mutation.MutationNotApplied("style.css carries no verdict card rule to rename")
    return broken


def _the_number_moved_onto_the_eyebrow(text: str) -> str:
    """A later media query that moves the section number down onto the section's own words.

    The fault check_section_badges exists for, in its current shape: the badge is a pseudo-element with
    no box in the DOM, so a computed-style check sees nothing when it lands on the text. The rule goes
    inside the last style block - appended after `</style>` it is inert, and the first version of this
    mutation did exactly that and the guard was right to pass it.
    """
    rule = "@media (max-width:820px){section:before{top:50px}}\n"
    closing = text.rfind("</style>")
    if closing < 0:
        raise mutation.MutationNotApplied("the page has no style block to add a phone rule to")
    return text[:closing] + rule + text[closing:]


def _the_hero_hover_rule_deleted(text: str) -> str:
    """Delete the hero buttons' hover rule, so a real pointer over them changes nothing.

    The fault check_cta_hover exists for: the hero buttons shipped with a computed filter of "none" and
    a transition of "0s", and every other browser guard asks whether a control can be pressed, not
    whether it answers a pointer before it is pressed. Derived from whatever rule the page states.
    """
    broken, count = re.subn(r"\.btn:hover\{[^}]*\}\n", "", text, count=1)
    if not count:
        raise mutation.MutationNotApplied("the page states no .btn:hover rule to delete")
    return broken


def _the_partial_run_sentence_silenced(text: str) -> str:
    """Make the page's partial-run note return nothing, so a thinner verdict never says it is thin.

    The promise check_console_partial exists for: the console cannot read the public blocklists or
    another site's TLS headers, so a run missing them must say it is partial and list what was skipped.
    A score without that list is the failure mode the tool exists to avoid. Derived from whatever the
    note function is called, so a rename does not make the case stale.
    """
    broken, count = re.subn(r"(function partialNote\([^)]*\) \{\n)",
                            lambda found: found.group(1) + '    return "";\n', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("batch.js has no partialNote function to silence")
    return broken


def _the_remember_box_ticked_on_load(text: str) -> str:
    """Ship the "remember this list" box already ticked, so a visitor stores their list without asking.

    The promise check_console_batch exists for: the remember box is the only control on the page that
    writes to the visitor's device, and nothing is stored unless it is ticked. Derived from the input
    the page ships, so a renamed id does not make the case stale - it makes it say so.
    """
    broken, count = re.subn(r'(<input id="batch-remember" type="checkbox")',
                            r'\1 checked', text, count=1)
    if not count:
        raise mutation.MutationNotApplied("console.html ships no batch-remember checkbox")
    return broken


def _the_try_chip_that_fills_the_wrong_value(text: str) -> str:
    """Point a Try chip at a different value from the one it is named for.

    The fault check_console_chips exists for: four chips fill the indicator box and start a run, and a
    chip that puts something other than its own label into the box is a reader's click answered with a
    different question. Derived from the markup itself - the wrong value is the label with a suffix - so
    a renamed chip does not make the case stale.
    """
    broken, count = re.subn(r'(<button class="chip" data-value=")([^"]+)(">)([^<]+)(</button>)',
                            lambda found: found.group(1) + found.group(4) + ".invalid"
                            + found.group(3) + found.group(4) + found.group(5), text, count=1)
    if not count:
        raise mutation.MutationNotApplied("console.html ships no Try chip with a data-value")
    return broken


def _the_pages_lower_bound_sentence_with_a_word_moved(text: str) -> str:
    """Move one word in the page's lower-bound clause, so the two surfaces say different sentences.

    The clause is written twice - once in ioctrace/score.py, once in score.js - because the page runs in a
    browser and the command line runs on a machine. On 2 January the two did not say the same thing at
    all: 378 of 440 committed cases rendered two different sentences, and nothing compared them.

    The mutation moves the page's copy rather than the command line's, because the page is the surface
    that was wrong and the one no test pinned. score.js and ioctrace/score.py are both broken files if
    this case ever stops applying, so the mutation refuses rather than silently changing nothing.
    """
    before = "every signal that source owns could only have raised it"
    if before not in text:
        raise mutation.MutationNotApplied("score.js states no singular lower-bound clause to move")
    return text.replace(before, "every signal that source own could only have raised it", 1)


def _the_pages_file_extension_list_with_one_more_entry(text: str) -> str:
    """Add an extension to the page's list that the command line's list does not have.

    The two lists are one rule written twice - a token ending in one of these is a file name in the log,
    not a domain somebody registered - and a rule in two lists drifts one list at a time. On 2 January the
    page had the rule and the command line did not, so `app.log` was a domain on one surface and set aside
    on the other. The mutation adds an entry rather than removing one, so it stays a mutation if the list
    is ever reordered.
    """
    marker = 'crdownload download")'
    if marker not in text:
        raise mutation.MutationNotApplied("extract.js states no FILE_EXTENSIONS list ending in crdownload")
    return text.replace(marker, 'crdownload download zzznotanextension")', 1)


def _the_drawings_labels_under_the_type_floor(text: str) -> str:
    """Shrink every drawing's labels below the page's type floor, with the drawings still shown.

    The fault check_chart_text exists for: a drawing is scaled to its column, so its labels shrink with
    the page, and a band of widths painted them under the 13px floor while the drawing was still shown.
    The rule goes inside the last style block - a presentation attribute on the text loses to any CSS
    rule, which is what makes this reach every drawing at once.
    """
    rule = "svg text{font-size:9px}\n"
    closing = text.rfind("</style>")
    if closing < 0:
        raise mutation.MutationNotApplied("the page has no style block to shrink the labels in")
    return text[:closing] + rule + text[closing:]


CASES = {
    "check_chart_text.py": ("index.html", _the_drawings_labels_under_the_type_floor,
                            "is shown with its smallest label at"),
    "check_console_chips.py": ("console.html", _the_try_chip_that_fills_the_wrong_value,
                               "in the indicator box"),
    "check_console_batch.py": ("console.html", _the_remember_box_ticked_on_load,
                               "the remember box is already ticked"),
    "check_console_partial.py": ("batch.js", _the_partial_run_sentence_silenced,
                                 "nothing on the page says the run is partial"),
    "check_cta_hover.py": ("index.html", _the_hero_hover_rule_deleted, "does not answer the pointer"),
    "check_section_badges.py": ("index.html", _the_number_moved_onto_the_eyebrow,
                                    "paints over the section's own words"),
    "check_generator_fixtures.py": ("style.css", _the_verdict_card_rule_renamed,
                                    "no longer fit the artefact they name"),
    "check_ci_parity.py": (".github/workflows/cross-platform.yml",
                           _a_workflow_slice_that_misses_a_case, "runs a range of its own"),
    "check_page_complete.py": ("index.html", _strip_closing_tag, "does not end with </html>"),
    "check_type_scale.py": ("style.css", _non_pixel_step, "not a pixel step"),
    "check_test_count.py": ("README.md", _wrong_test_count, "README says"),
    "check_test_delta.py": ("tests/test_source_count.py", _a_test_deleted,
                            "no note in results/test_removals.json says why"),
    "check_cited_freshness.py": ("index.html", _a_citation_to_a_file_that_is_not_there,
                                 "the cited file does not exist"),
    "check_readme_figures.py": ("README.md", _wrong_readme_p95, "the README states p95"),
    # The terminal and the report are rendered from the case file at run time, so moving the file moves
    # them with it; the landing page's evidence table is the copy that stands still. The mutation's own
    # first attempt aimed at the terminal and the guard answered about the page instead - which is the
    # right answer, and the marker follows it.
    "check_evidence_phone.py": ("style.css", _evidence_table_wider_than_the_phone, "sideways scroll"),
    "check_controls_hittable.py": ("index.html", _control_under_an_overlay, "is covered"),
    "check_theme.py": ("index.html", _no_theme_control, "no element with id theme-toggle"),
    "check_permalink.py": ("app.js", _permalink_without_the_list, "carries no list in its fragment"),
    "check_js_tests.py": ("tests/csv_test.js", _js_test_that_fails, "exited"),
    "check_readme_row_numbers.py": ("README.md", _wrong_row_answer_count, "does not carry it"),
    "check_svg_claims.py": ("docs/img/ioctrace-header.svg", _stale_svg_number,
                            "and no claim accounts for it"),
    "check_hero_current.py": ("style.css", _layout_change_without_a_picture, "differs from HEAD in"),
    "check_cited_sources.py": ("index.html", _cited_path_git_does_not_have, "is cited at"),
    "check_browser_capture.py": ("README.md", _wrong_cited_field_count, "the paragraph citing"),
    "check_bench_split.py": ("bench/results/summary.json", _moved_derived_block, "summary.json says"),
    "check_value_rendering.py": ("cases/example-com.json", _moved_case_value,
                                 "the landing page shows"),
    "check_page.py": ("bench/results/summary.json", _moved_bench_median,
                      "the page does not show the current run's latency figure"),
    "check_page_sources.py": ("collect.js", _wrong_page_coverage,
                              "so every downloaded row would state the wrong coverage"),
    "check_no_write_flag_without_writing.py": ("scripts/check_page_weight.py", _write_flag_with_no_write,
                                               "accepts --write and contains nothing that writes a file"),
    "check_stage_names.py": ("index.html", _no_stage_sentence,
                             "no longer says which of the code's own words name its five stages"),
    "check_source_count.py": ("README.md", _wrong_source_count, "this guard reads prose it does not own"),
    "check_page_weight.py": ("index.html", _wrong_page_weight, "PAGE WEIGHT:"),
    "check_hero_stamp.py": ("index.html", _wrong_capture_date, "HERO STAMP:"),
    "check_build.py": ("index.html", _extra_byte_on_a_served_file, "BUILD:"),
    "check_bounds.py": ("bounds.json", _bound_without_an_id, "has no id, so a claim in it cannot"),
    "check_version.py": ("ioctrace/__init__.py", _version_mismatch,
                         "the version is stated 2 ways"),
    "check_no_tmp_paths.py": ("scripts/check_bounds.py", _literal_tmp_path, "TMP PATHS:"),
    "check_staged.py": ("README.md", _tracked_file_changed_and_left_unstaged,
                        "differs from the index; a commit now would not include it"),
    "check_no_fixtures.py": ("cases/example-com.json", _field_without_a_fetch_time,
                             "names a source URL but no UTC fetch time"),
    "check_limits_backed.py": ("README.md", _limit_citing_a_missing_script,
                               "which is not in this repository"),
    "check_scores_dated.py": ("docs/SCORES.md", _score_row_without_a_build, "SCORES:"),
    "check_page_citations.py": ("index.html", _wrong_cited_figure, "states the spot check as"),
    "check_lazy_captures.py": ("index.html", _eager_capture, "LAZY:"),
    "check_case_value_types.py": ("cases/example-com.json", _value_as_python_source,
                                  "holds dns.status as Python source text"),
    "check_input_bounds.py": ("app.js", _changed_read_limit, "states the read bound"),
    "check_evidence_table.py": ("index.html", _renamed_evidence_field, "evidence table:"),
    "check_page_limits.py": ("console.html", _changed_page_limit, "says at most 12 indicators per press"),
    "check_asset_versions.py": ("index.html", _stale_asset_token, "asset versions:"),
    "check_no_break_rules.py": ("style.css", _missing_no_break_rule, "NO-BREAK:"),
    "check_list_markup.py": ("index.html", _list_with_a_non_item_child, "LISTS:"),
    "check_same_phrases.py": ("app.js", lambda t: t.replace("no band in the file", "undefined", 1),
                              "PHRASES:"),
    "check_statement_parity.py": ("score.js", _the_pages_lower_bound_sentence_with_a_word_moved,
                                  "STATEMENT PARITY:"),
    "check_token_parity.py": ("extract.js", _the_pages_file_extension_list_with_one_more_entry,
                              "TOKEN PARITY:"),
    "check_no_silent_skips.py": ("scripts/check_bounds.py", _undecided_message_that_exits_zero,
                                 "says it did not decide and then exits 0"),
    "check_assets.py": ("index.html", _missing_asset, "missing"),
    "check_no_credentials.py": ("app.js",
                                lambda t: t + "\nvar apiKey = 'abcdef123456';\n",
                                "whose name says it is a credential"),
    "check_no_telemetry.py": ("app.js", lambda t: t + "\nfetch('https://analytics.example.com/collect');\n",
                              "which is not one of the hosts"),
    "check_phone_layout.py": ("index.html", lambda t: t.replace('<meta name="viewport"',
                                                                 '<meta name="vw"', 1), "PHONE:"),
    "check_committed_bytes.py": ("build.json", _a_file_of_zero_bytes, "a write that never landed"),
    "check_field_parity.py": ("score.js", _the_pages_age_rounding_changed, "FIELD PARITY:"),
    "check_two_surfaces.py": ("docs/TWO-SURFACES.md", _a_table_row_pointing_at_a_symbol_that_is_not_there,
                              "TWO SURFACES:"),
    "check_exclusion_route.py": ("scripts/check_all.json", _misspelled_exclude_key,
                                 "is not a key this guard reads"),
    "check_workflow_steps.py": (".github/workflows/post-deploy.yml",
                                _status_read_after_a_bare_command,
                                "reads a status after a bare command under bash -e"),

}

# A guard with no case says why here. An entry with no reason is a failure, not an exemption.
NO_CASE = {
    "check_all.py": "it is the runner; breaking it is breaking the gate that runs this",
    "check_history_window.py": "it reports how far back this clone can see, which is a fact about the "
                               "clone rather than about the tree: a mutation copy is made from this "
                               "clone's tracked files, so a mutation can neither make it shallow nor "
                               "complete it. Its verifier requires its answer to agree with git's own "
                               "answer for the same directory, so it reads the clone instead of a "
                               "constant.",
    "check_pushed.py": "it asks the remote rather than the tree: a mutation copy has no remote, and the "
                       "fault it looks for - a commit that exists only on this disk - is a fact about the "
                       "remote that no file in the copy can show. Its verifier proves it cannot be turned "
                       "green by a remote that does not answer.",
    "check_figures_stale.py": "it needs two commits with a known relationship - the commit that last "
                              "touched a figure's computing line, and the value before it - and a "
                              "mutation copy is one snapshot with no ancestry, so no file mutation can "
                              "produce the condition. Its verifier builds the two commits and requires "
                              "both cases: a change outside the computing line stays quiet, and a "
                              "rewrite of it with the value unmoved is named.",
    "check_live.py": "it asks the live site, so a mutation copy cannot serve it a case: the fault it "
                      "looks for is a difference between the served bytes and the commit, and a copy "
                      "has no server. Its verifier stands up a local server instead and requires all "
                      "four answers - pass on the same bytes, exit 1 naming the file on one changed "
                      "byte, and for a commit absent from this clone either a decided pass when the "
                      "served bytes are this checkout's or exit 3 when one is not.",
    "check_commit_identity.py": "it reads the repository's history through git, so a case needs a git "
                                "repository and a mutation copy has none; and the refusal it carries now "
                                "needs a SHALLOW repository, which a copy cannot be. Its verifier builds "
                                "both - a one-commit repository that is not shallow, which it passes, "
                                "and the same repository made shallow by writing .git/shallow, which it "
                                "must refuse at exit 3 with the word SHALLOW and no count in the "
                                "message",
}


def guards() -> list:
    return sorted(name for name in os.listdir(HERE)
                  if name.startswith("check_") and name.endswith(".py")
                  and name not in ("check_all.py", "check_guards_fail.py"))


def cases_for(found: list) -> dict:
    """The cases that apply to `found`, matched by exact filename.

    Not by stem, not by prefix: `check_page_complete.py` and `check_page_weight.py` sit next to each
    other here, and a stem match would let a case written for one count the other as covered. An
    over-counting census is the same fault as a guard that cannot fail, in the other direction.
    """
    return {guard: CASES[guard] for guard in found if guard in CASES}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None, help="the repository to examine (a test uses a temp one)")
    ap.add_argument("--probe", metavar="GUARD", default=None,
                    help="run one guard in a fresh copy of the tree and report its exit code and "
                         "output separately, so a probe never needs a pipe: `$?` after a pipe is the "
                         "last command's status, and that produced three false readings on 31 Dec")
    ap.add_argument("--verbose", action="store_true",
                    help="one line per case: whether the guard was pointed at the copy, what the clean "
                         "run exited with, and what the mutation made it say")
    ap.add_argument("--case", action="append", default=[], metavar="GUARD",
                    help="run only these case(s), by guard file name; the slow half grew past one "
                         "command window on 31 Dec, so a single case has to be runnable alone")
    ap.add_argument("--only", choices=("all", "fast", "slow"), default="all",
                    help="run every case, only the fast ones, or only the slow ones - a local run "
                         "that has to fit a command window splits in two; the ratchet is only "
                         "checked on --only all")
    ap.add_argument("--shard", default="", metavar="N/M",
                    help="run only shard N of M, split by guard name over the cases this run applies to; "
                         "each shard prints its own range and a shard that decides every case it was given "
                         "says so")
    ap.add_argument("--budget", type=float, default=0.0, metavar="SECONDS",
                    help="stop starting new cases after this long and say what is left, so a slice fits the "
                         "window it runs in; the default 0 runs without a budget, because a full run in CI "
                         "must never stop at a clock - only a lane that asked for a slice gets one")
    ap.add_argument("--require-complete", action="store_true",
                    help="after this run, require every case this run applies to to be decided for this "
                         "tree by some shard; a case no shard decided is a red, because two shards that "
                         "each thought a case belonged to the other is the failure mode a shard cache "
                         "hides")
    ap.add_argument("--no-cache", action="store_true",
                    help="ignore what this tree has already decided and run every case again")
    ap.add_argument("--reasons", action="store_true",
                    help="verify only the reasons given for the guards that have no case, and exit: a "
                         "reason with nothing checking it is the fault the rest of this harness exists "
                         "to remove")
    ap.add_argument("--floor", type=int, default=FLOOR,
                    help="cases that must exist; the repository's ratchet is the module default")
    args = ap.parse_args(argv)
    global ROOT, HERE
    if args.probe:
        # A probe helper, not a case: the harness's own runner, with the exit code and the output
        # reported apart. It exists because the rule "never pipe a gate" failed three times in one night,
        # and the answer to a rule that keeps being broken is a tool that makes the correct thing easy.
        tree = mkcase(prefix=_own_prefix())
        try:
            if args.probe in GIT_GUARDS or args.probe in COMMITTING:
                shutil.rmtree(tree)
            copied, missing = _copy_tree(tree, history=args.probe in GIT_GUARDS)
            if missing:
                print("probe: %d tracked path(s) are not in the working tree: %s"
                      % (len(missing), ", ".join(sorted(missing)[:5])), file=sys.stderr)
                return 2
            done = _run(tree, args.probe)
            print(done.stdout or "", end="")
            print(done.stderr or "", end="", file=sys.stderr)
            print("probe: %s exited %d" % (args.probe, done.returncode))
            return done.returncode
        finally:
            if args.probe in GIT_GUARDS:
                subprocess.run(["git", "worktree", "remove", "--force", tree], cwd=ROOT,
                               capture_output=True)
            shutil.rmtree(tree, ignore_errors=True)
    if args.root:
        ROOT = args.root
    HERE = os.path.join(ROOT, "scripts")
    if args.reasons:
        found = verify_reasons()
        for problem in found:
            print("REASON: " + problem, file=sys.stderr)
        if found:
            print("REASON: %d reason(s) do not hold" % len(found), file=sys.stderr)
            return 1
        return 0
    swept = sweep_stale_trees()
    if swept and args.verbose:
        print("swept %d tree(s) a killed run left behind: %s"
              % (len(swept), ", ".join(sorted(swept)[:3]) + ("..." if len(swept) > 3 else "")))
    found = guards()
    if not found:
        print("guards fail: examined no guard at all - this is not a pass", file=sys.stderr)
        return 2
    problems = []
    blocked = []
    undecided = []
    retried = []
    covered = 0
    applicable = cases_for(found)
    if args.case:
        unknown = [name for name in args.case if name not in applicable]
        if unknown:
            print("cases: %s has no case, so --case names nothing to run and this is not a pass"
                  % ", ".join(unknown), file=sys.stderr)
            return 2
        held = [guard for guard in applicable if guard not in args.case]
        for guard in held:
            applicable.pop(guard)
        print("cases: --case runs %d of %d case(s), %s. The ratchet is not checked on a partial run."
              % (len(applicable), len(applicable) + len(held), ", ".join(args.case)))
    elif args.only != "all":
        # Held back means "not the half this pass runs": --only fast holds the slow cases back, and
        # --only slow holds the rest back. The first version of this had the comparison inverted, and
        # --only fast ran the two slow cases - the numbers in its own line said 2 of 35 and it took
        # six seconds, which is what caught it.
        held = [guard for guard in applicable if (guard in SLOW) != (args.only == "slow")]
        for guard in held:
            applicable.pop(guard)
        print("cases: --only %s runs %d of %d case(s); %d held back by name (%s). The ratchet is not "
              "checked on a partial run - only the run that has every case can say coverage held."
              % (args.only, len(applicable), len(applicable) + len(held), len(held),
                 ", ".join(sorted(held)[:3]) + ("..." if len(held) > 3 else "")))
    applicable_all = dict(applicable)
    state = os.path.join(STATE, tree_key())
    os.makedirs(state, exist_ok=True)
    cache = {} if args.no_cache else load_cache(state)
    if args.shard:
        try:
            index, total = [int(part) for part in args.shard.split("/")]
        except ValueError:
            print("guards fail: --shard takes N/M, not %r" % args.shard, file=sys.stderr)
            return 2
        if not (1 <= index <= total):
            print("guards fail: --shard %d/%d is not a shard of the list" % (index, total), file=sys.stderr)
            return 2
        ordered = sorted(guard for guard in applicable)
        applicable = {guard: applicable[guard] for position, guard in enumerate(ordered)
                      if position % total == index - 1}
        print("shard %d of %d: %d of %d case(s) run here (%s); a shard decides its own slice and the "
              "ratchet is checked only by a run that has every case"
              % (index, total, len(applicable), len(ordered), ", ".join(sorted(applicable)[:3])
                 + ("..." if len(applicable) > 3 else "")))
    started_run = time.monotonic()
    ran_out = False
    proved_from_cache = 0
    for guard in found:
        if guard in applicable and not ran_out and args.budget:
            if time.monotonic() - started_run > args.budget:
                ran_out = True
                break
        case = applicable.get(guard)
        if case is None:
            if guard in NO_CASE and not NO_CASE[guard].strip():
                problems.append("%s is named as having no case and gives no reason, so the gap is "
                                "unexplained" % guard)
            continue
        target, transform, marker = case
        covered += 1
        remembered = cache.get(guard)
        if remembered:
            verdict = remembered.get("verdict")
            if verdict == "proved":
                proved_from_cache += 1
                continue
            if verdict == "problem":
                problems.append(remembered.get("detail", "%s: remembered problem with no detail" % guard))
                continue
            if verdict == "blocked":
                blocked.append((guard, remembered.get("code", 3), [remembered.get("detail", "")]))
                continue
            if verdict == "undecided":
                undecided.append((guard, [remembered.get("detail", "")]))
                continue
        started = time.monotonic()
        tree = mkcase(prefix=_own_prefix())
        if guard in GIT_GUARDS or guard in COMMITTING:
            shutil.rmtree(tree)  # `git clone` and `git worktree add` create the directory itself
        try:
            if guard in COMMITTING:
                cloned = subprocess.run(["git", "clone", "--quiet", "--depth", "1",
                                         "file://" + ROOT, tree], capture_output=True, text=True)
                copied = len(os.listdir(tree)) if cloned.returncode == 0 else 0
                missing = []
                if cloned.returncode != 0:
                    problems.append("%s: the case could not clone the tree (%s), so it ran nothing"
                                    % (guard, (cloned.stderr or "").strip()[-200:]))
                    continue
            else:
                copied, missing = _copy_tree(tree, history=guard in GIT_GUARDS)
            if copied == 0:
                problem = ("%s: the copy of the tree is empty, so the case would run the guard "
                           "against nothing" % guard)
                problems.append(problem)
                remember(state, cache, guard, "problem", detail=problem)
                continue
            if missing:
                problem = ("%s: %d tracked path(s) are not in the working tree, so the copy the "
                           "case judges is not this repository (%s)"
                           % (guard, len(missing), ", ".join(sorted(missing)[:3])))
                problems.append(problem)
                remember(state, cache, guard, "problem", detail=problem)
                continue
            prepare = PREPARE.get(guard)
            if prepare is not None:
                prepare(tree)
            clean = _run(tree, guard)
            if clean.returncode == 3:
                # A caller retries on 3 and only on 3, and so does this one: a guard that could not decide
                # once - a browser that would not start while the box was busy, a source that did not
                # answer - usually decides on a second try, and a transient red teaches people to ignore
                # red. A guard that cannot decide twice is reported as undecided below.
                clean = _run(tree, guard)
                if clean.returncode == 0:
                    retried.append(guard)
            if clean.returncode == 3:
                # 3 is the fleet's "cannot decide", not a fault: the guard itself could not judge in this
                # copy - a browser that would not start under load, a source that did not answer - and a
                # case built on it would be judging nothing. On 1 January an exhaustive CI run went red on
                # this path with every guard printing ok, and the line a reader saw named no guard at all,
                # because the message went to stderr and the runner prints the last line of stdout.
                last = (clean.stderr or clean.stdout).strip().splitlines()[-1:] or [""]
                undecided.append((guard, last))
                remember(state, cache, guard, "undecided", detail=(last or [""])[-1])
                continue
            if clean.returncode != 0:
                # The guard under test is already failing on an unmodified copy of this tree. That is one
                # fault, and it is the guard's: it reports itself when the gate runs it. Counting it here
                # too made one broken guard two reds and disabled its proof for a run - on 1 January
                # check_bounds failed on a clean tree and this harness went red beside it saying its case
                # "would prove nothing", which is true and is not a second fault. The case is named as not
                # run instead, and the exit status says this harness could not decide about that guard.
                last = (clean.stderr or clean.stdout).strip().splitlines()[-1:] or [""]
                blocked.append((guard, clean.returncode, last))
                remember(state, cache, guard, "blocked", code=clean.returncode,
                         detail=(last or [""])[-1])
                continue
            try:
                with mutation.mutated(os.path.join(tree, target), transform):
                    if guard in COMMITTING:
                        _commit_case(tree)
                    broken = _run(tree, guard)
            except mutation.MutationNotApplied as exc:
                problem = ("%s: the mutation was not applied, so the case proves nothing: %s"
                           % (guard, exc))
                problems.append(problem)
                remember(state, cache, guard, "problem", detail=problem)
                continue
            output = (broken.stderr or "") + (broken.stdout or "")
            if args.verbose:
                # The clean pass is the half a `--root` mistake could have faked: a guard reading the
                # real tree would pass on the copy without ever looking at it. Printing whether the
                # guard was pointed at the copy is what makes the clean pass evidence rather than a
                # coincidence.
                pointed = "--root" in _command(tree, guard)
                # Elapsed time per case: the harness stopped fitting the command window and the
                # slow case was assumed to be the one that ran the real suite. It was not - the
                # number belongs in the line, so the next guess has something to be wrong about.
                print("%-32s pointed_at_copy=%-5s clean_exit=%d broken_exit=%d says_it=%s %5.1fs"
                      % (guard, pointed, clean.returncode, broken.returncode, marker in output,
                         time.monotonic() - started))
            if broken.returncode == 0:
                problem = "%s passed a tree it should reject (%s mutated)" % (guard, target)
            elif marker not in output:
                problem = ("%s rejected the mutation (exit %d) but did not say %r, so a reader "
                           "cannot tell what it found" % (guard, broken.returncode, marker))
            else:
                problem = ""
            if problem:
                problems.append(problem)
                remember(state, cache, guard, "problem", detail=problem)
            else:
                remember(state, cache, guard, "proved")
        finally:
            if guard in GIT_GUARDS:
                subprocess.run(["git", "worktree", "remove", "--force", tree], cwd=ROOT,
                               capture_output=True)
            shutil.rmtree(tree, ignore_errors=True)
    decided_union = [guard for guard in applicable_all if guard in cache]
    missing = [guard for guard in applicable_all if guard not in cache]
    print("guards fail: %d of %d case(s) decided for this tree (%d by this run, %d already remembered)%s"
          % (len(decided_union), len(applicable_all), covered - proved_from_cache, proved_from_cache,
             "" if not missing else "; not decided by any shard yet: " + ", ".join(sorted(missing)[:3])
             + ("..." if len(missing) > 3 else "")))
    if args.require_complete and missing:
        # A shard cache hides its own gap: two shards can each believe a case belongs to the other and
        # neither runs it, and every shard still says "decided what I was given". The union is the only
        # thing that can tell a complete run from a run whose pieces happened not to overlap.
        print("GUARDS FAIL: --require-complete and %d case(s) are decided for this tree by no shard (%s), "
              "so the shards did not cover the set and this is not a pass"
              % (len(missing), ", ".join(sorted(missing)[:5])), file=sys.stderr)
        return 1
    if ran_out:
        # Not a fault and not a pass: the run stopped at its own budget with cases it never started. The
        # verdict is 3 - cannot decide - because a case that was not run is a case nothing is claimed
        # about, and the next run continues from what this one decided for this tree.
        decided = sum(1 for guard in applicable if guard in cache)
        said = ("guards fail: %d of %d case(s) decided for this tree; %d not started because the run "
                "reached its %.0fs budget - run it again to continue, or --shard N/M to give each slice "
                "its own window" % (decided, len(applicable), len(applicable) - decided, args.budget))
        print(said, file=sys.stderr)
        print(said)
    if args.only == "all" and not args.case and not args.root:
        # Only a full run of THIS repository verifies the reasons: a partial run says the ratchet was
        # not checked, and the reasons are about this repository's CI and its own history, so a run
        # pointed at a temp tree with `--root` cannot judge them. A test that plants a tree says so.
        problems.extend(verify_reasons())
    if covered < args.floor and args.only == "all" and not args.case and not args.shard and not ran_out:
        problems.append("%d guard(s) have a case and the floor is %d, so coverage went backwards"
                        % (covered, args.floor))
    for guard, code, last in blocked:
        said = ("GUARDS FAIL: %s was not run: the guard itself fails on an unmodified copy of this tree "
                "(exit %d), so its own failure is the one to read - %s"
                % (guard, code, (last or [""])[-1]))
        print(said, file=sys.stderr)
        print(said)
    for guard, last in undecided:
        said = ("guards fail: %s could not decide in this copy of the tree (exit 3), so its case was not "
                "run and nothing is claimed about it: %s" % (guard, (last or [""])[-1]))
        print(said, file=sys.stderr)
        print(said)
    # A retry that is not counted makes the pass mean something it does not: "58 of 76" would include
    # guards that only passed on their second try. One or two is a busy box; a number that climbs is a
    # guard becoming flaky, and it should be visible before it is a red on a release day.
    print("guards fail: %d guard(s) needed a second attempt%s"
          % (len(retried), (": " + ", ".join(retried)) if retried else ""))
    if len(retried) > RETRY_LIMIT:
        # A threshold on THIS run, not a stored history: the count belongs to a machine and a sweep, and a
        # recorded past would be a number nothing re-measures - the fault this repository spent a night
        # removing. More than two guards needing a second attempt in one sweep is either a box going bad or
        # a guard becoming flaky, and either way the names are in the line above.
        problems.append("%d guard(s) needed a second attempt in this sweep and the limit is %d (%s), so the "
                        "run is not a pass on the evidence it produced"
                        % (len(retried), RETRY_LIMIT, ", ".join(retried)))
    for problem in problems:
        print("GUARDS FAIL: " + problem, file=sys.stderr)
    if problems:
        print("GUARDS FAIL: %d problem(s) across %d guard(s), and %d case(s) not run because their guard "
              "already fails" % (len(problems), len(found), len(blocked)), file=sys.stderr)
        return 1
    if ran_out:
        return 3
    if blocked or undecided:
        # The harness did everything it could; it could not decide about these guards because the guards
        # themselves are failing, and each of those is reported by its own run. Not a pass, and not a
        # second fault: cannot decide, naming which.
        said = ("guards fail: cannot decide about %d guard(s) in this tree (%s), so their cases were not "
                "run and this is not a pass"
                % (len(blocked) + len(undecided),
                   ", ".join([g for g, _, _ in blocked] + [g for g, _ in undecided])))
        print(said, file=sys.stderr)
        print(said)
        return 3
    if args.only != "all" or args.case or args.shard:
        print("guards fail when broken: %d of %d guard(s) ran their case in this partial pass, each "
              "passed the unmodified copy and rejected its own mutation with its own words; %d case(s) "
              "are held back and run in another pass, and the ratchet is checked only on a full run"
              % (covered, len(found), len(found) - covered - len(NO_CASE)))
        return 0
    print("guards fail when broken: %d of %d guard(s) have a case (floor %d), each passes the "
          "unmodified copy and rejects its own mutation with its own words; %d are named with the "
          "reason they cannot have one and %d have no case yet"
          % (covered, len(found), args.floor, len(NO_CASE), len(found) - covered - len(NO_CASE)))
    # Last, because a runner shows the last line and a passing sweep is the one nobody reads: the count has to
    # be in the line that survives. It was printed earlier too, so a red run carries it as well, and the fault's
    # own sentence stays the last line there.
    print("guards fail: %d guard(s) needed a second attempt%s"
          % (len(retried), (": " + ", ".join(retried)) if retried else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
