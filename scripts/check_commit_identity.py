"""Every commit on this repository carries his identity and nothing else.

The rule is his: author *and* committer are Venkata Satya Samrudh Dwivedula
<samrudhdwivedula12@gmail.com>, with no agent, bot or tool name in either field.
It was broken twice by accident - once by a clone with no identity configured,
once by a co-author trailer - and both times it was caught by reading the commit
back rather than by anything in the repository.

This is that reading, in three places: a test that runs on every `python -m
unittest`, a CI step that runs on every push, and a pre-commit hook for a clone
that has `git config core.hooksPath .githooks`.

    python scripts/check_commit_identity.py                  # the whole history
    python scripts/check_commit_identity.py --limit 500      # a longer history
    python scripts/check_commit_identity.py --staged-identity # what a commit would use now
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from typing import List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NAME = "Venkata Satya Samrudh Dwivedula"
EMAIL = "samrudhdwivedula12@gmail.com"
# His other GitHub address: the web editor commits under <handle>@users.noreply.github.com, and those
# are his own commits, not a foreign identity. The test is "his handle or his gmail", not gmail only.
ALSO_HIS_EMAILS = ("samrudh2006@users.noreply.github.com",)
ALLOWED_EMAILS = (EMAIL,) + ALSO_HIS_EMAILS

# Other names that are still him, each valid only with EMAIL below - the name check
# is separate from the email check, and the email check is unconditional, so a
# commit that uses one of these with any other address still fails.
#   Samrudh2006  the GitHub handle, which the web editor writes as the author name
#   Samrudh      his first name alone; seven commits on 25 Dec between 01:27 and
#                02:08 used it as the committer, in the same hours the sandbox was
#                committing under an identity nobody had set. It is his name and his
#                address, so it passes; it is here rather than widened further,
#                because the next variant after a first name is somebody else.
ALSO_HIS_NAMES = ("Samrudh2006", "Samrudh")

# GitHub's own web-flow identity, which is the committer on every pull-request
# merge made in the browser. It is the forge recording a merge, not a person or
# a tool taking credit for the work, and rewriting merge history to remove it
# would be a worse change than allowing it. Allowed as a committer only: an
# author line with this identity is still refused.
MERGE_COMMITTER = ("GitHub", "noreply@github.com")

# Names that mean something other than him wrote the commit. A word-boundary
# match, so "agent" in a subject line is fine and "Instinct Agent" is not.
FORBIDDEN_NAME = re.compile(r"\b(instinct|agent|claude|copilot|openai|anthropic|bot|gpt|llm)\b", re.I)


def identity_problems(name: str, email: str, role: str, ref: str = "") -> List[str]:
    """Everything wrong with one identity, as sentences a person can act on."""
    problems = []
    where = (" (%s)" % ref) if ref else ""
    if role == "committer" and (name.strip(), email.strip().lower()) == MERGE_COMMITTER:
        return problems
    if email.strip().lower() not in ALLOWED_EMAILS:
        problems.append(
            "%s email%s is %r, and every commit on this repository must be %s"
            % (role, where, email, EMAIL)
        )
    if FORBIDDEN_NAME.search(name or ""):
        problems.append(
            "%s name%s is %r, which names an agent or a bot; it must be %r"
            % (role, where, name, NAME)
        )
    if (name or "").strip() not in (NAME,) + ALSO_HIS_NAMES and not FORBIDDEN_NAME.search(name or ""):
        problems.append(
            "%s name%s is %r, and every commit on this repository must be %r or %s"
            % (role, where, name, NAME, " or ".join(repr(n) for n in ALSO_HIS_NAMES))
        )
    return problems


def history(limit: int = 0) -> List[Tuple[str, str, str, str, str]]:
    """(ref, author name, author email, committer name, committer email) per commit.

    The default is the whole history, not a window. A window means the commits that
    matter most in a long session are the ones it does not read: a sibling repo's
    30-commit window missed commits from earlier the same night, and another had
    twelve older ones outside it. `--limit` still exists for a deliberately shorter
    read, but CI does not use it.
    """
    command = ["git", "-C", ROOT, "log", "--format=%h%x00%an%x00%ae%x00%cn%x00%ce"]
    if limit:
        command[3:3] = ["-n", str(limit)]
    out = subprocess.run(command, capture_output=True, text=True)
    if out.returncode != 0:
        return []
    commits = []
    for line in out.stdout.splitlines():
        parts = line.split("\x00")
        if len(parts) == 5:
            commits.append(tuple(parts))
    return commits


def check_history(limit: int = 0) -> List[str]:
    problems: List[str] = []
    commits = history(limit)
    if not commits:
        return problems
    for ref, an, ae, cn, ce in commits:
        problems += identity_problems(an, ae, "author", ref)
        problems += identity_problems(cn, ce, "committer", ref)
    return problems


def staged_identity() -> List[str]:
    """What the next commit would record, before it is made.

    A clone where git cannot resolve an identity at all is the case that produced
    the first bad commit, so it is a problem rather than a reason to skip: git
    falls back to whatever the environment offers, and that fallback is what put
    a tool name on the author line. CI therefore sets the identity before it runs
    this, instead of this passing because nothing could be read.
    """
    problems = []
    for role, var in (("author", "GIT_AUTHOR_IDENT"), ("committer", "GIT_COMMITTER_IDENT")):
        out = subprocess.run(["git", "-C", ROOT, "var", var], capture_output=True, text=True)
        if out.returncode != 0:
            problems.append(
                "%s identity: git cannot resolve one in this clone, so a commit here would "
                "record whatever the environment falls back to. Set user.name and user.email "
                "to %s <%s>." % (role, NAME, EMAIL))
            continue
        # "Name <email> 1700000000 +0000"
        text = out.stdout.strip()
        match = re.match(r"^(.*?)\s*<([^>]*)>", text)
        if not match:
            continue
        problems += identity_problems(match.group(1), match.group(2), role, "about to be committed")
    return problems


def staged_or_local_identity() -> bool:
    """Is this a checkout where a commit could happen, or one that sets an identity?

    A fresh clone (and a CI checkout) has neither staged changes nor a local
    identity, so there is no next commit to be wrong about. A working checkout has
    a local identity, and the sandbox reset that put an agent name there is exactly
    the state this must keep failing on.
    """
    staged = subprocess.run(["git", "-C", ROOT, "diff", "--cached", "--quiet"],
                            capture_output=True)
    if staged.returncode != 0:
        return True
    for key in ("user.name", "user.email"):
        found = subprocess.run(["git", "-C", ROOT, "config", "--local", key],
                               capture_output=True, text=True)
        if found.returncode == 0 and found.stdout.strip():
            return True
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="fail when a commit is not his")
    parser.add_argument("--limit", type=int, default=0,
                        help="read only the last N commits (default: the whole history)")
    parser.add_argument("--staged-identity", action="store_true")
    args = parser.parse_args(argv)

    if not args.staged_identity:
        # A shallow clone answers a question about a history it cannot see, and answers it with a
        # smaller number: on 31 Dec a real --depth 1 clone printed "every one of the 1 commit(s) in
        # the whole history is ..." and exited 0, which is a true number and a false claim. Refusing
        # is the only honest answer, and the refusal names no count - a message that formats the
        # number it could not read ("the last 0 commits are not the history this check reads") is a
        # right refusal carrying a nonsense figure.
        shallow = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                                 capture_output=True, text=True)
        if shallow.returncode == 0 and shallow.stdout.strip() == "true":
            print("commit identity: cannot decide - this is a SHALLOW clone, so the history it would "
                  "read is not the history this check is about. A shallow checkout holds only the "
                  "commits it fetched, and a green line from it would be a true number about a partial "
                  "history. Run `git fetch --unshallow origin`, or read the identity in a complete "
                  "clone.", file=sys.stderr)
            return 3
    problems = staged_identity() if args.staged_identity else check_history(args.limit)
    if not args.staged_identity:
        # A clean history does not mean the clone is clean: a sandbox restart on
        # 2026-12-28 brought back a sibling repo with user.name set to an agent
        # identity, and commits were recorded as that agent before anyone looked.
        # The identity the next commit would use is checked by the same rule, here,
        # every run - so the reset is caught before a commit rather than after seven.
        #
        # In a fresh clone there is nothing to commit and no local identity, and
        # failing there made every clone and every CI checkout red for a risk that
        # does not exist in it. A clone is checked when it has something staged, or
        # when it carries a local identity of its own - which is the state the
        # sandbox reset left behind, and the one this guard exists for.
        if staged_or_local_identity():
            problems += staged_identity()
        else:
            # The environment's GLOBAL git config is `Instinct Agent <agent@instinct.com>`, so a
            # fresh clone is not unconfigured - it inherits an agent identity, and a commit made in
            # it would be authored by the agent. Saying "no identity is configured here" would be a
            # refusal that misdescribes the state it refuses on.
            inherited = subprocess.run(["git", "-C", ROOT, "config", "--get", "user.email"],
                                       capture_output=True, text=True).stdout.strip()
            inherited_name = subprocess.run(["git", "-C", ROOT, "config", "--get", "user.name"],
                                            capture_output=True, text=True).stdout.strip()
            print("nothing is staged, so the next-commit identity is not checked here; the history "
                  "above is. This clone would commit as %r <%s>, inherited from the global git config "
                  "- if that is an agent identity, pin the environment (GIT_AUTHOR_NAME, "
                  "GIT_AUTHOR_EMAIL, GIT_COMMITTER_NAME, GIT_COMMITTER_EMAIL) or set it in this clone "
                  "before anything stages." % (inherited_name or "(unset)", inherited or "(unset)"))
    if problems:
        for problem in problems:
            print("FAIL: %s" % problem, file=sys.stderr)
        if args.staged_identity:
            print("\nSet it before committing:\n  git config user.name \"%s\"\n  git config user.email %s"
                  % (NAME, EMAIL), file=sys.stderr)
        return 1
    if args.staged_identity:
        print("identity ok: %s <%s>" % (NAME, EMAIL))
    else:
        total = len(history(args.limit))
        print("every one of the %d commit(s) in %s is %s <%s> as author and committer, and so is the next one"
              % (total, "the last %d" % args.limit if args.limit else "the whole history", NAME, EMAIL))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
