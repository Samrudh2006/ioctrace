#!/usr/bin/env python3
"""Is this checkout's HEAD the commit the remote branch points at?

Every other guard here reads this repository, and a commit on this disk is not a commit anyone else
has. On 31 Dec a lane committed and only then discovered it could not push, which leaves a real commit
that exists nowhere but locally - the state that must never exist, because the work reads as done.

The local refs cannot answer this question in this repository: pushes go to an explicit URL, so
`origin/main` is dozens of commits stale and `git rev-list origin/main..HEAD` reports work that is
already on the remote. So this asks the remote itself with `git ls-remote`, and compares the sha.

A remote that cannot be reached is **cannot decide**, exit 2, naming what was missing: no network is
not a matching branch, and it is not a mismatch either.

What this proves, and what it does not: this is a READ. It answers "is my commit the one the branch
points at", and it needs no credential, so it cannot prove you are able to write. A dry-run push is the
smallest thing that authenticates for write (`git push --dry-run`), and it belongs before a commit, not
after one. Both checks have their place and they are not the same check: chainfish found on 31 Dec that
an `ls-remote` preflight passed with a deliberately broken askpass, because a public repository needs no
credential to be read.

On a CI runner, where the checkout is by construction a pushed commit, this proves the commit under test
is the tip of the branch it claims to be - a run whose checkout has drifted would say so instead of
testing something nobody has. It does not prove the working tree is clean (check_staged does that), or
that a commit made earlier was ever pushed (nothing on the runner can see a disk it does not have). The
local landing is where it earns its keep.

    python3 scripts/check_pushed.py                     # HEAD against the default remote and branch
    python3 scripts/check_pushed.py --remote URL --branch main
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:  # a copy of this script in a temp directory has no sibling module; the clone config is the backstop
    import quiet_git

    quiet_git.install()
except ImportError:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REMOTE = "https://github.com/Samrudh2006/ioctrace.git"
DEFAULT_BRANCH = "main"


def local_head() -> str:
    out = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def remote_head(remote: str, branch: str) -> tuple:
    """(sha, None) or ("", why it could not be read)."""
    out = subprocess.run(["git", "-C", ROOT, "ls-remote", remote, "refs/heads/" + branch],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return "", ("could not ask %s for refs/heads/%s (%s)"
                    % (remote, branch, (out.stderr or out.stdout).strip().splitlines()[-1:][0]
                       if (out.stderr or out.stdout).strip() else "no answer"))
    for line in out.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "refs/heads/" + branch:
            return parts[0], None
    return "", "%s has no refs/heads/%s" % (remote, branch)


def current_ref() -> str:
    """The branch this checkout is on: the CI runner's own name for it, otherwise the local branch.

    On 1 January this guard went red on a landing branch: it asked whether HEAD was the tip of
    refs/heads/main, which on a branch checkout is false, and a lane that pushes a branch for CI to judge
    would have had to skip the guard to land at all. The question it exists to ask is "is every commit on
    this disk on the remote", and on a branch the ref that answers it is that branch. GitHub names the ref
    in GITHUB_REF_NAME, which is the branch even on a detached checkout; a person's clone answers with the
    branch it has checked out.
    """
    named = os.environ.get("GITHUB_REF_NAME", "").strip()
    if named:
        return named
    out = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"],
                         capture_output=True, text=True)
    name = out.stdout.strip()
    return name if out.returncode == 0 and name and name != "HEAD" else ""


def unpushed(sha: str) -> str:
    """How many commits this checkout has that the remote's sha does not, when it can be counted."""
    if not sha:
        return ""
    counted = subprocess.run(["git", "-C", ROOT, "rev-list", "--count", sha + "..HEAD"],
                             capture_output=True, text=True)
    if counted.returncode != 0:
        return ""
    return "%s commit(s) on this checkout are not on the remote" % counted.stdout.strip()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", default=DEFAULT_REMOTE)
    parser.add_argument("--branch", default=None,
                        help="the branch to compare HEAD with; defaults to the branch this checkout is on "
                             "(GITHUB_REF_NAME in CI), and to %s when that cannot be read" % DEFAULT_BRANCH)
    args = parser.parse_args(argv)

    if not args.branch:
        args.branch = current_ref() or DEFAULT_BRANCH
        print("pushed: the ref this checkout is on is refs/heads/%s, so that is the ref compared"
              % args.branch)
    head = local_head()
    if not head:
        print("pushed: cannot decide - this is not a git checkout, so there is no HEAD to compare "
              "with a remote, and nothing was checked")
        return 3
    sha, why = remote_head(args.remote, args.branch)
    if not sha:
        print("pushed: cannot decide - %s, so nothing was compared and this is not a pass" % why)
        return 3
    if sha == head:
        print("pushed: HEAD %s is the tip of %s refs/heads/%s, so every commit in this checkout is "
              "on the remote" % (head[:12], args.remote, args.branch))
        return 0
    # The remote can move PAST this checkout while a job runs: on 31 Dec the guards job for d7183b3 read
    # a remote already at e6d5943 and called it "work nobody else has", which is the opposite of true -
    # d7183b3 was on the remote and e6d5943 was newer. Ask the question that matters: is HEAD an ancestor
    # of the remote tip? If it is, every commit here is published, and the remote simply moved on.
    ancestor = subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", head, sha],
                              capture_output=True)
    if ancestor.returncode == 0:
        print("pushed: HEAD %s is on %s refs/heads/%s, which has moved on to %s - every commit in this "
              "checkout is published" % (head[:12], args.remote, args.branch, sha[:12]))
        return 0
    # A shallow clone cannot answer the ancestry question at all: it does not hold the remote's
    # newer commit, so `merge-base` fails for want of the object rather than because HEAD is off the
    # remote. On 31 Dec the guards job for 14eae59 went red exactly here - the clone was depth 1, the
    # remote had moved to 0ff2590, and the guard called a published commit "work nobody else has".
    # Cannot decide is not a verdict, so it says so and exits 3.
    if subprocess.run(["git", "-C", ROOT, "cat-file", "-e", sha + "^{commit}"],
                      capture_output=True).returncode != 0:
        # The remote's newer commit is not in this clone. TWO different situations produce that, and
        # this branch used to handle one of them: a shallow clone, and a complete clone whose remote
        # moved on after the checkout was taken. On 31 Dec the exhaustive job for 77be9f8 was the
        # second - fetch-depth 0, the remote already at 63be865 - and the fetch was gated on being
        # shallow, so it never ran, and the guard answered cannot-decide for a commit that was pushed.
        # Ask for the object either way, and if it still cannot be had, say what the fetch said and
        # name the command that would answer it here. "Fetch more history" is not a remedy; a command
        # is.
        shallow = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                                 capture_output=True, text=True).stdout.strip() == "true"
        attempts = []
        commands = []
        if shallow:
            # A depth-1 tip arrives with its parents cut off, so the ancestry question is still
            # unanswerable with one shallow fetch; complete the history instead. This repository is
            # small, and a clone that cannot fetch keeps its cannot-decide.
            commands.append(["fetch", "--unshallow", args.remote, args.branch])
        commands.append(["fetch", args.remote, args.branch])
        for command in commands:
            done = subprocess.run(["git", "-C", ROOT] + command, capture_output=True, text=True)
            said = (done.stderr or done.stdout).strip().splitlines()
            attempts.append("`git %s` exited %d%s" % (" ".join(command), done.returncode,
                                                      ": " + said[-1] if said else ""))
            if subprocess.run(["git", "-C", ROOT, "cat-file", "-e", sha + "^{commit}"],
                              capture_output=True).returncode == 0:
                break
        if subprocess.run(["git", "-C", ROOT, "cat-file", "-e", sha + "^{commit}"],
                          capture_output=True).returncode == 0:
            if subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", head, sha],
                              capture_output=True).returncode == 0:
                print("pushed: HEAD %s is on %s refs/heads/%s, which has moved on to %s - every "
                      "commit in this checkout is published (a fetch answered it)"
                      % (head[:12], args.remote, args.branch, sha[:12]))
                return 0
            behind = unpushed(sha)
            print("pushed: HEAD %s is not %s refs/heads/%s, which is %s%s - a commit that exists only "
                  "on this disk is work nobody else has" % (head[:12], args.remote, args.branch,
                                                            sha[:12], "; " + behind if behind else ""))
            return 1
        print("pushed: cannot decide - the remote tip %s is not in this clone, so whether HEAD %s is on "
              "the remote was not decided. %s. Run `git fetch %s %s` and then this guard again; if the "
              "fetch fails, the fetch is the thing to fix."
              % (sha[:12], head[:12], "; ".join(attempts), args.remote, args.branch))
        return 3
    behind = unpushed(sha)
    print("pushed: HEAD %s is not %s refs/heads/%s, which is %s%s - a commit that exists only on "
          "this disk is work nobody else has" % (head[:12], args.remote, args.branch, sha[:12],
                                                 "; " + behind if behind else ""))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
