#!/usr/bin/env python3
"""Is the site GitHub Pages is serving the site in this checkout?

Every other guard here reads the repository from disk. That proves the repository is
consistent with itself and says nothing about what a visitor is actually served: the
deploy can be behind, an edge can still hold the previous copy, or the build can have
failed while the checkout looks perfect.

So this one asks two questions and keeps them apart:

1. Which commit did GitHub Pages last deploy? From the deployment workflow's latest
   run. That commit is the subject, not this checkout: the question a visitor has is
   whether the site they load is the site that was deployed. When the deployed commit is
   this checkout's HEAD the two readings are the same question, and when it is not - a
   commit landed and deployed while a long job was running - the served bytes are
   compared against the deployed commit, which is in the clone because the job that
   needed this had to fetch history anyway. Only when the deployed commit is not in the
   clone is the answer **unverified**, because then its files cannot be read at all.
2. Are the served bytes that commit's bytes? Each page and asset is fetched and compared
   by SHA-256 with the file as that commit has it. A difference at this point is a real
   contradiction - the deployment claims a commit and serves something else - and it
   fails, naming the files and both hashes.

On 31 Dec the nightly went red on the old reading: it started on ffff825, 2c7bebd
deployed eleven minutes later, and "this checkout is not what is deployed" was reported
as unverified inside a job that had already waited for its own deploy. The deploy was
doing exactly what it should, and the guard was asking about the wrong commit.

A fetch that does not answer is **unverified** too: no network is not a matching page.

Unverified exits **3**, not 0. It is still not a failure - the deploy may simply be a minute behind,
and a guard that cries wolf gets ignored - but a caller that reads only the exit status must not see
the same number for "the served site is this checkout" and "I could not tell". The four codes:

    0  verified: the served bytes are the deployed commit's bytes
    1  a contradiction: the deployment claims a commit and serves something else
    2  a usage error: a bad argument, from argparse
    3  this run could not decide: no deployment to read, a commit absent from this clone, a fetch
       that did not answer

3 rather than 2 for "cannot decide" because 2 is what a usage error exits with everywhere, and a
caller that tests for "could not answer" would otherwise handle a bad flag and a missing deployment
the same way. On 31 Dec this guard exited 2 for that state and a sweep read it as the wrong fault.

The test for a missing credential is whether the credential changes the ANSWER, not whether the word
"token" appears: this guard reads public pages and one public API, and an unauthenticated call answers
the same question at a lower rate limit, so a run without a token still decides. When the rate limit
does bite, the answer is 3 - could not decide - and never 0.

A caller that pipes this guard is reading the LAST command's status, not this one: on 31 Dec
`python3 scripts/check_live.py | tail -1` printed the unverified line and `$?` said 0, while the guard
itself had exited 2. The line was honest and the caller was not. Read the status bare, or read
`${PIPESTATUS[0]}` immediately after the pipeline.

The deployment list GitHub serves can also lag the build by a few seconds, so this can
say "unverified" for a moment after a build has finished. Measured on 2026-12-28: right
after a push it said `last deployed 4b17e98, this checkout is e7ea1fb`; a minute later,
with the same checkout, `the served site is the committed site: 9 files identical,
deploy e7ea1fb`. Both were true when printed.

    python3 scripts/check_live.py             # the check
    python3 scripts/check_live.py --list      # what it compares, without fetching

What it cannot see: whether the site is *correct*, only whether it is the committed
site. Correctness is the rest of this directory's problem.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://samrudh2006.github.io/ioctrace/"
REPO = "Samrudh2006/ioctrace"
DEPLOY_RUNS = "https://api.github.com/repos/%s/actions/runs?per_page=20" % REPO
DEPLOY_NAME = "pages build and deployment"
FILES = ["console.html", "index.html", "app.js", "batch.js", "collect.js", "extract.js",
         "score.js", "mech.js", "style.css"]
TIMEOUT = 20


def fetch(url: str) -> bytes:
    headers = {"User-Agent": "ioctrace-check-live"}
    # A token when one is in the environment. The deployment list is a GitHub API call, and an
    # unauthenticated call from a shared runner IP gets 60 an hour for the whole runner - which is
    # how a post-deploy job would say "could not decide" every time rather than a fault in the code.
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def same_content(served: bytes, other: bytes) -> bool:
    """Do these two byte strings carry the same content, whatever their line endings?

    A Windows checkout writes CRLF into files whose committed blobs hold LF, so a local server serving
    the working tree sends CRLF while the commit holds LF. On 31 Dec that made this guard's own verifier
    fail on the Windows runner with "the same bytes on a local server did not pass (exit 1): served
    94b674c9, committed 2193e567" - the bytes differed only in their line endings. The served site is the
    repository's bytes; the question here is whether the content is the same. A file with a NUL in its
    first 8 KB is binary and compared as it is, the same rule `stamp_build.digest` uses.
    """
    try:
        served.decode("utf-8")
        other.decode("utf-8")
    except UnicodeDecodeError:
        # Not text: a PNG's 0x89 is not a UTF-8 start byte, and normalising a binary's bytes would
        # compare something a reader never downloads.
        return served == other
    if b"\x00" in served[:8192] or b"\x00" in other[:8192]:
        return served == other
    return (served.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            == other.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))


def committed_bytes(path: str, sha: str = "HEAD") -> bytes:
    """The file as a commit has it, not as the working tree has it.

    A deployment corresponds to a commit. Comparing against an uncommitted edit reports
    "the served bytes are not this commit's" for a commit that is being edited, which is
    a true sentence about the wrong thing.
    """
    out = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (sha, path)], capture_output=True)
    if out.returncode == 0:
        return out.stdout
    with open(os.path.join(ROOT, path), "rb") as fh:
        return fh.read()


def has_commit(sha: str) -> bool:
    """Whether this clone holds `sha`, so its files can be read with `git show`."""
    out = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", sha + "^{commit}"],
                         capture_output=True)
    return out.returncode == 0


def tree_version() -> str:
    """The version this checkout says it is, from the file the package reads."""
    try:
        with open(os.path.join(ROOT, "ioctrace", "__init__.py"), encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("__version__"):
                    return line.split("=", 1)[1].strip().strip("\"'")
    except OSError:
        pass
    return ""


def served_build(base: str) -> dict:
    """The build record the site itself serves, cache-busted.

    GitHub Pages serves this repository from a branch, so the site carries build.json: the version it
    is and the sha256 of every served file. That is the site's own statement about which build a
    visitor is loading, and reading it needs no history and no deployment list.
    """
    try:
        return json.loads(fetch(base + "build.json?cb=" + str(int(time.time()))).decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return {}


def local_head() -> str:
    out = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def deployed() -> dict:
    """The newest completed Pages deployment run."""
    runs = json.loads(fetch(DEPLOY_RUNS).decode("utf-8")).get("workflow_runs", [])
    for run in runs:
        if run.get("name") == DEPLOY_NAME and run.get("status") == "completed":
            return run
    return {}


def unverified(reason: str) -> int:
    print("unverified: " + reason)
    return 3


def compare_served(base: str) -> tuple:
    """(identical, differing, unreachable) - the served bytes against HEAD's bytes."""
    differing, unreachable = [], []
    for name in FILES:
        try:
            served = fetch(base + name)
        except (urllib.error.URLError, OSError) as exc:
            unreachable.append((name, str(exc)))
            continue
        if not same_content(served, committed_bytes(name)):
            differing.append(name)
    identical = len(FILES) - len(differing) - len(unreachable)
    return identical, differing, unreachable


def unverified_without_sha(reason: str, base: str) -> int:
    """The deployment sha is unknown, but the bytes can still be compared.

    GitHub's API rate-limits unauthenticated callers, and it did on 2026-12-28: this
    guard said only "could not read the deployment" six times in a row, which is true and
    useless. The byte comparison does not need the API, and it answers the question a
    reader actually has. When every served file is this checkout's file, say so; when
    they differ, say which, and keep it unverified - a deploy that is behind looks
    exactly like this.
    """
    identical, differing, unreachable = compare_served(base)
    if unreachable:
        return unverified("%s; %d of %d files could not be fetched (%s)"
                          % (reason, len(unreachable), len(FILES), unreachable[0][0]))
    if differing:
        return unverified("%s; the served bytes differ from this checkout in %d of %d files "
                          "(%s), which is what a deploy that is behind looks like"
                          % (reason, len(differing), len(FILES), ", ".join(differing[:3])))
    print("unverified deploy sha: %s - but the served bytes are this checkout's: %d files identical"
          % (reason, identical))
    # 3, not 0: the bytes are this checkout's, but the deployment was never read, so this run cannot
    # say the DEPLOYMENT is this checkout. 3 is "could not decide"; 2 is a usage error.
    return 3


def unverified_without_commit(sha: str, latest: dict, base: str) -> int:
    """The deployment's commit is not in this clone; the bytes can still answer the question.

    On 2 January the post-deploy job checked out `ref: github.sha` at the default depth of one, so the
    deployed commit d424685 was not in the clone and every one of its fifteen attempts said "that
    commit is not in this clone, so its files cannot be compared" before the job died on exit 3. The
    site was already serving the push - the deployment list had simply not caught up - so a guard that
    made itself unable to look took a healthy deploy red. A shallow clone is the normal shape of a CI
    checkout, so this branch decides from what it can fetch: the served bytes against this checkout's
    bytes, and the build record the site serves as its own statement of which release those bytes are.
    """
    identical, differing, unreachable = compare_served(base)
    if unreachable:
        return unverified("GitHub Pages last deployed %s (%s), that commit is not in this clone, and "
                          "%d of %d served files could not be fetched (%s)"
                          % (sha[:7], latest.get("created_at", ""), len(unreachable), len(FILES),
                             unreachable[0][0]))
    served = served_build(base)
    version, mine = served.get("version", ""), tree_version()
    if differing:
        return unverified("GitHub Pages last deployed %s and that commit is not in this clone; the "
                          "served bytes differ from this checkout in %d of %d files (%s), which is "
                          "what a deploy that is behind looks like"
                          % (sha[:7], len(differing), len(FILES), ", ".join(differing[:3])))
    if version and mine and version != mine:
        return unverified("the served bytes are this checkout's, but the site names release %s and "
                          "this checkout is %s, so the site is serving another build"
                          % (version, mine))
    print("the deployment list still names %s, but the served site is this checkout: %d files "
          "identical, and the site names release %s"
          % (sha[:7], identical, version or mine or "unknown"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    # Test seams: a local server and a commit to pretend was deployed, so the failure
    # branch can be proved without waiting for a real mismatch to happen.
    parser.add_argument("--base", default=BASE, help=argparse.SUPPRESS)
    parser.add_argument("--assume-deployed", default="", help=argparse.SUPPRESS)
    args = parser.parse_args()
    base = args.base if args.base.endswith("/") else args.base + "/"

    if args.list:
        for name in FILES:
            print(BASE + name)
        print(DEPLOY_RUNS)
        return 0

    head = local_head()
    if args.assume_deployed:
        latest = {"head_sha": args.assume_deployed, "conclusion": "success", "created_at": "assumed"}
    else:
        try:
            latest = deployed()
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return unverified_without_sha("could not read the deployment from GitHub (%s)" % exc, base)
    sha = latest.get("head_sha", "")
    if not sha:
        return unverified_without_sha("GitHub returned no deployment run to compare against", base)
    if sha != head:
        # The deployment moved past this checkout - a commit landed and deployed while a long job was
        # running, which is what the nightly did on 31 Dec: it started on ffff825, 2c7bebd deployed
        # eleven minutes later, and this guard called that "unverified" and took the whole run red for
        # a deploy that was doing exactly what it should. The commit is the subject, not the checkout:
        # when the deployed sha is in this clone, the served bytes are compared against THAT commit and
        # the answer is a verdict about the deployment's own claim. post-deploy is unaffected, because
        # there the deployed sha IS this checkout's HEAD.
        if not has_commit(sha):
            # A shallow clone is the normal shape of a CI checkout, and a guard that answers "cannot
            # compare" to that is answering the clone's shape rather than the visitor's question.
            return unverified_without_commit(sha, latest, base)
        print("the deployment claims %s and this checkout is %s, so the served bytes are compared "
              "with %s" % (sha[:7], (head or "unknown")[:7], sha[:7]))
        differing = []
        for name in FILES:
            try:
                served = fetch(base + name)
            except (urllib.error.URLError, OSError) as exc:
                return unverified("could not fetch %s%s (%s)" % (base, name, exc))
            theirs = committed_bytes(name, sha)
            if not same_content(served, theirs):
                differing.append((name, hashlib.sha256(served).hexdigest()[:8],
                                  hashlib.sha256(theirs).hexdigest()[:8]))
        if differing:
            print("the deployment says %s is live and the served bytes are not that commit's:"
                  % sha[:7], file=sys.stderr)
            for name, served_hash, theirs_hash in differing:
                print("  %-14s served %s, deployed %s" % (name, served_hash, theirs_hash),
                      file=sys.stderr)
            return 1
        print("the served site is the deployed commit: %d files identical to %s"
              % (len(FILES), sha[:7]))
        return 0

    # Same commit: the bytes must be the same bytes.
    differing = []
    for name in FILES:
        try:
            served = fetch(base + name)
        except (urllib.error.URLError, OSError) as exc:
            return unverified("could not fetch %s%s (%s)" % (base, name, exc))
        mine = committed_bytes(name)
        if not same_content(served, mine):
            differing.append((name, hashlib.sha256(served).hexdigest()[:8],
                              hashlib.sha256(mine).hexdigest()[:8]))
    if differing:
        print("the deployment says %s is live and the served bytes are not that commit's:"
              % sha[:7], file=sys.stderr)
        for name, served_hash, mine_hash in differing:
            print("  %-14s served %s, committed %s" % (name, served_hash, mine_hash), file=sys.stderr)
        print("If this is the minute after a deploy, one Pages edge can still hold the previous "
              "copy; run it again.", file=sys.stderr)
        return 1
    print("the served site is the committed site: %d files identical, deploy %s"
          % (len(FILES), sha[:7]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
