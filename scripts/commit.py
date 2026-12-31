#!/usr/bin/env python3
"""Commit with his identity, having proved the identity and the staged tree first.

Two faults on this repository came from the commit step rather than from the code:

  * a clone with no identity configured, which committed under whatever the sandbox had set;
  * a co-author trailer, which added a second author to a commit he wrote.

Both were caught afterwards by reading the commit back. Reading back is not enforcement: by the time it
fails, the commit is on the remote. And the pre-commit hook cannot be relied on here at all - this
environment runs every git command with `core.hooksPath=/dev/null` on the command line, which beats
`.git/config`, so a hook wired in `.githooks/` never runs. Proved on 30 Dec: a scratch repository with a
pre-commit hook that echoes its own name committed without printing anything.

So the identity is not typed anywhere. This script sets GIT_AUTHOR_NAME, GIT_AUTHOR_EMAIL,
GIT_COMMITTER_NAME and GIT_COMMITTER_EMAIL in the environment it commits with, which beats both the
repository config and anything already exported in the shell. Then, before committing:

  * it refuses if IOCTRACE_COMMIT_AS names anyone other than him, and prints the value it refused;
  * it refuses a message that carries a co-author or another author trailer;
  * it refuses a message that is empty or says nothing on its first line;
  * it runs scripts/check_staged.py --intends-all and refuses if that fails, printing its own output.

After committing it reads the commit back and fails loudly if any of the four identity fields is not his.
The hook in `.githooks/pre-commit` stays wired for clones where hooks do run.

    python3 scripts/commit.py --message-file /tmp/msg.txt
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NAME = "Venkata Satya Samrudh Dwivedula"
EMAIL = "samrudhdwivedula12@gmail.com"
TRAILERS = ("co-authored-by:", "co-author:", "authored-by:", "signed-off-by:", "co-committed-by:")


def identity_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """The environment a commit is made in: his identity, whatever the shell already exported."""
    env = dict(os.environ if base is None else base)
    for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        env[key] = NAME
    for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        env[key] = EMAIL
    for key in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
        env.pop(key, None)
    return env


def message_problem(message: str) -> str | None:
    """Why this message may not be committed, or None when it may."""
    if not message.strip():
        return "the message is empty"
    first = message.strip().splitlines()[0]
    if len(first.strip()) < 8:
        return "the first line reads %r, which says nothing about the change" % first
    for line in message.splitlines():
        lowered = line.strip().lower()
        for trailer in TRAILERS:
            if lowered.startswith(trailer):
                return ("the message carries a %r trailer (%r); every commit here has one author and one "
                        "committer" % (trailer.rstrip(":"), line.strip()))
    return None


def run(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True)


def missing_from_commit(staged_blobs: dict, committed_set: list, blob_in_commit) -> list:
    """What the commit did not carry, given what the index said it would.

    A commit can come out without a file that was staged, and nothing downstream notices until someone
    reads the tree. On 31 Dec 1.1.332 was pushed without the two new files it added and the changelog
    named them; this is the check that makes that a refusal instead of a discovery.
    """
    absent = []
    for path in committed_set:
        wanted = staged_blobs.get(path)
        if wanted is None:
            absent.append("%s was in the staged set and has no index entry" % path)
            continue
        got = blob_in_commit(path)
        if not got:
            absent.append("%s is not in the commit at all" % path)
        elif got != wanted:
            absent.append("%s is in the commit as %s, and the staged blob was %s"
                          % (path, got[:8], wanted[:8]))
    return absent


def refuse(lines: list[str]) -> int:
    for line in lines:
        print(line, file=sys.stderr)
    print("COMMIT REFUSED: nothing was committed", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Commit with the identity this repository requires.")
    parser.add_argument("--message-file", required=True, help="a file holding the commit message")
    args = parser.parse_args(argv)

    # 1. Who would be committing. There is no flag for this: the only way to ask for someone else is
    #    to say so in the environment, and the answer is no.
    asked = os.environ.get("IOCTRACE_COMMIT_AS")
    if asked is not None and asked.strip() != NAME:
        return refuse([
            "COMMIT IDENTITY: IOCTRACE_COMMIT_AS asks for %r; every commit on this repository carries %s <%s>."
            % (asked, NAME, EMAIL),
            "The author and committer are set by this script, not by the shell or by .git/config.",
        ])

    env = identity_env()

    # 2. The message.
    try:
        with open(args.message_file, encoding="utf-8") as fh:
            message = fh.read()
    except OSError as exc:
        return refuse(["COMMIT MESSAGE: cannot read %s (%s)" % (args.message_file, exc.strerror)])
    problem = message_problem(message)
    if problem is not None:
        return refuse(["COMMIT MESSAGE: %s" % problem])

    # 3. Nothing staged is nothing to commit.
    staged = run(["git", "diff", "--cached", "--name-only"], env)
    if staged.returncode != 0:
        return refuse(["COMMIT STAGING: git diff --cached failed: %s" % staged.stderr.strip()])
    files = [line for line in staged.stdout.splitlines() if line.strip()]
    if not files:
        return refuse(["COMMIT STAGING: nothing is staged, so there is no commit to make"])

    # 4. The staging guard the hook would have run, run here because the hook does not run here.
    guard = os.path.join(ROOT, "scripts", "check_staged.py")
    if not os.path.exists(guard):
        return refuse(["COMMIT STAGING: scripts/check_staged.py is missing, so this script cannot tell "
                       "whether the staged tree is the one that was generated"])
    checked = run([sys.executable, guard, "--intends-all"], env)
    for stream in (checked.stdout, checked.stderr):
        if stream.strip():
            print(stream.rstrip())
    if checked.returncode != 0:
        return refuse(["COMMIT STAGING: check_staged.py --intends-all exited %d on the staged tree"
                       % checked.returncode])

    # 4b. What the commit is supposed to carry, taken from the index before it is made. A commit can
    # come out without a file that was staged - on 31 Dec 1.1.332 was pushed without the two new files
    # it added, and the changelog claimed them - so the set is captured here and checked against the
    # commit itself below, rather than trusted.
    staged_blobs = {}
    for line in run(["git", "ls-files", "-s"], env).stdout.splitlines():
        meta, path = line.split("\t", 1)
        _mode, sha, _stage = meta.split()
        staged_blobs[path] = sha
    committed_set = [p for p in run(["git", "diff", "--cached", "--name-only"], env).stdout.splitlines()
                     if p]

    # 5. Commit.
    done = run(["git", "commit", "-F", args.message_file], env)
    for stream in (done.stdout, done.stderr):
        if stream.strip():
            print(stream.rstrip())
    if done.returncode != 0:
        return refuse(["COMMIT: git commit exited %d" % done.returncode])

    # 6. Read it back, because the environment is not the commit.
    back = run(["git", "log", "-1", "--format=%h%n%an%n%ae%n%cn%n%ce%n%s"], env)
    if back.returncode != 0:
        return refuse(["COMMIT READBACK: git log failed: %s" % back.stderr.strip()])
    sha, an, ae, cn, ce, subject = (back.stdout.splitlines() + [""] * 6)[:6]
    wrong = []
    if an != NAME:
        wrong.append("author name is %r" % an)
    if ae != EMAIL:
        wrong.append("author email is %r" % ae)
    if cn != NAME:
        wrong.append("committer name is %r" % cn)
    if ce != EMAIL:
        wrong.append("committer email is %r" % ce)
    # 6b. The commit must carry what the index said it would. This is the check that would have caught
    # 1.1.332 going out without the files its changelog named.
    def blob_in_commit(path: str) -> str:
        got = run(["git", "rev-parse", "HEAD:" + path], env)
        return "" if got.returncode != 0 else got.stdout.strip()

    absent = missing_from_commit(staged_blobs, committed_set, blob_in_commit)
    if absent:
        return refuse([
            "COMMIT READBACK: commit %s does not carry the tree that was staged:" % sha,
            "  " + "\n  ".join(absent[:10]),
            "The commit exists. Fix it with: git add -A && git commit --amend -F %s"
            % args.message_file,
        ])
    if wrong:
        return refuse([
            "COMMIT READBACK: commit %s carries %s." % (sha, "; ".join(wrong)),
            "The commit exists. Fix it with: git commit --amend --reset-author -F %s" % args.message_file,
        ])

    print("commit: %s carries %s <%s> as author and committer, %d staged file(s) passed check_staged, "
          "and the commit carries all %d of them, subject %r"
          % (sha, an, ae, len(files), len(committed_set), subject))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
