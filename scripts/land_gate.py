#!/usr/bin/env python3
"""Run this lane's sweep in shards, remembering the shards already decided for this exact tree.

The landing gate (scripts/land.py, adopted from soc-suite) runs one command and reads its verdict. This
sandbox caps a single command at two minutes, and the full ci profile takes about eight - so the gate's own
command would always be killed before it could answer, and a gate that is killed is a gate a lane stops using.

This runs the same sweep in shards, keyed to the tree it is judging: HEAD, the porcelain status and the hash of
every changed or untracked file. A shard decided for this tree is reused; a shard decided for any other tree is
not, because a cached pass from a different tree is the stale number this repository keeps having to remove.

    python3 scripts/land_gate.py --failed-file F --undecided-file U

Exit 0 every shard passed, 1 a guard failed or could not decide and is not declared in land_skip.json, 3 the
sweep is not finished for this tree yet - run it again, and it continues where it stopped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHARDS = 32
STATE = os.path.join(tempfile.gettempdir(), "land-state")
BUDGET_SECONDS = 85
PARALLEL = 2
SHARD_TIMEOUT = 70
# Shards that hold a guard that is genuinely slow, with the time it actually needs. A slow guard is a fact
# about the guard, not a reason to stop checking it: shard 24 holds check_replay_claim.py, which drives the
# page at two widths, clicks copy buttons and reads the clipboard, and measured 81 s on its own on 1 January.
# It runs alone with its own allowance rather than being declared away in land_skip.json - a declaration
# would excuse every guard in the shard, for good.
SLOW_SHARDS = {24: 110, 11: 115}
# Shard 11 is the wall this gate hit on 1 January: check_generator_fixtures.py (44 mutation cases, each in its
# own copy of the tree) and check_guards_fail.py (which plants faults and re-runs the guard it is proving). Both
# exceed the sandbox's two-minute command limit on their own, so no allowance makes this shard answer here - the
# allowance is the most the environment can give, and the shard is reported as undecided when it runs out.


def tree_key() -> str:
    """A hash of the bytes this gate would judge: HEAD, the status, and every changed file's content."""
    digest = hashlib.sha256()
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    digest.update(head.encode())
    status = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True).stdout
    # Every file is in the key, the gate's own included. The first version left the gate's files out so an edit
    # to the wrapper would not throw away decided shards - and then a fix to this file left a shard verdict
    # standing that had judged the old file, which is the stale-verdict fault the whole repository is about.
    # A shard is a decision about a tree; change any byte of that tree and the decision is about a tree that no
    # longer exists.
    for line in status.splitlines():
        path = line[3:].strip()
        digest.update(line.encode())
        full = os.path.join(ROOT, path)
        if os.path.isfile(full):
            with open(full, "rb") as handle:
                digest.update(hashlib.sha256(handle.read()).digest())
    return "%s-n%d" % (digest.hexdigest()[:16], SHARDS)


def shard_path(key: str, index: int) -> str:
    return os.path.join(STATE, key, "shard-%d.json" % index)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--failed-file", default="")
    parser.add_argument("--undecided-file", default="")
    args = parser.parse_args(argv)

    key = tree_key()
    os.makedirs(os.path.join(STATE, key), exist_ok=True)
    started = time.monotonic()
    pending = []
    for index in range(1, SHARDS + 1):
        path = shard_path(key, index)
        if not os.path.exists(path):
            pending.append(index)
            continue
        with open(path, encoding="utf-8") as handle:
            record = json.load(handle)
        # A shard that ran out of its own time is retried, not remembered: the next run may have the window
        # for it. A shard whose guard genuinely could not decide keeps its verdict, because that is a fact
        # about the guard rather than about the clock.
        if record.get("code") == 3 and any("did not finish" in name for name in record.get("undecided", [])):
            pending.append(index)
    # Two at a time: four in parallel saturated the box and took longer than the sandbox's two-minute
    # command cap, and one at a time cannot finish a shard inside it either.
    while pending:
        if time.monotonic() - started > BUDGET_SECONDS:
            print("land gate: %d of %d shard(s) decided for this tree; run it again and it continues"
                  % (SHARDS - len(pending), SHARDS), flush=True)
            return 3
        if pending[0] in SLOW_SHARDS:
            # Alone, with the time it measured: running it beside another shard is what made it miss a
            # smaller budget, and a shard that keeps missing is a guard that quietly stops being checked.
            batch, pending = pending[:1], pending[1:]
        else:
            batch, pending = pending[:PARALLEL], pending[PARALLEL:]
        running = []
        for index in batch:
            failed = os.path.join(STATE, key, "f%d" % index)
            undecided = os.path.join(STATE, key, "u%d" % index)
            for stale in (failed, undecided):
                if os.path.exists(stale):
                    os.unlink(stale)
            running.append((index, failed, undecided, subprocess.Popen(
                [sys.executable, os.path.join(HERE, "check_all.py"), "--profile", "ci",
                 "--shard", "%d/%d" % (index, SHARDS), "--quiet",
                 "--failed-file", failed, "--undecided-file", undecided],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
        for index, failed, undecided, process in running:
            allowance = SLOW_SHARDS.get(index, SHARD_TIMEOUT)
            try:
                output = process.communicate(timeout=allowance)[0] or ""
            except subprocess.TimeoutExpired:
                # One guard in this shard takes longer than this sandbox allows a command to live, so the
                # shard cannot be decided here. Recorded as undecided - the gate refuses - rather than as a
                # pass, and named, so the next run knows which shard to split further.
                process.kill()
                process.communicate()
                with open(shard_path(key, index), "w", encoding="utf-8") as handle:
                    json.dump({"code": 3, "failed": [],
                               "undecided": ["shard %d/%d did not finish in %ds in this environment"
                                             % (index, SHARDS, allowance)], "tail": []}, handle)
                print("shard %d/%d: undecided, it did not finish in %ds"
                      % (index, SHARDS, allowance), flush=True)
                continue
            record = {"code": process.returncode,
                      "failed": [l.strip() for l in open(failed, encoding="utf-8") if l.strip()]
                      if os.path.exists(failed) else [],
                      "undecided": [l.strip() for l in open(undecided, encoding="utf-8") if l.strip()]
                      if os.path.exists(undecided) else [],
                      "tail": output.strip().splitlines()[-1:]}
            with open(shard_path(key, index), "w", encoding="utf-8") as handle:
                json.dump(record, handle)
            print("shard %d/%d: exit %d, %d failed, %d undecided"
                  % (index, SHARDS, record["code"], len(record["failed"]),
                     len(record["undecided"])), flush=True)

    failed, undecided = [], []
    for index in range(1, SHARDS + 1):
        with open(shard_path(key, index), encoding="utf-8") as handle:
            record = json.load(handle)
        failed.extend(record["failed"])
        undecided.extend(record["undecided"])
    if args.failed_file:
        with open(args.failed_file, "w", encoding="utf-8") as handle:
            handle.write("".join(name + "\n" for name in failed))
    if args.undecided_file:
        with open(args.undecided_file, "w", encoding="utf-8") as handle:
            handle.write("".join(name + "\n" for name in undecided))
    if failed:
        print("FAIL %s" % failed[0], file=sys.stderr)
    for name in undecided:
        print("cannot decide %s" % name, file=sys.stderr)
    if failed:
        return 1
    if undecided:
        return 3
    print("land gate: all %d shard(s) decided and passed for tree %s" % (SHARDS, key))
    return 0


if __name__ == "__main__":
    sys.exit(main())
