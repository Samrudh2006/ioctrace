"""A source that keeps refusing is skipped for a while, and the case says so.

The 31 December capture asked Cert Spotter's CT API 75 times and was refused with HTTP 429 every
time; it answered one field in the whole capture and fired no signal in any verdict. Every ask costs
a wait, and the wait is charged to every indicator in the pass. A per-pass breaker would reset with
the pass and pay it again, so this one is written to a file beside the blocklist cache: it remembers
across runs.

The rules, and why each one is there:

  * a cooldown has to be earned: three refusals in a row AND an answer rate under a quarter over at
    least eight asks. The first rule alone silenced RDAP - a source answering two times in three -
    for six hours and removed its evidence from 66 of 75 indicators, which is the trade this tool
    exists to refuse. Cert Spotter answered 1 of 76: that source qualifies, and RDAP never does.
  * the skip lasts six hours, stated in the case, not implied. A reader has to be able to see how
    long the source has been out and how often it answered before that.
  * when the cooldown expires the source is probed once, not resumed at full rate. A source that is
    still refusing costs one wait, not a pass of them.
  * only a refusal (429 or 503) counts. A timeout or an unparseable body is a fault to be seen, not
    a reason to stop asking.
  * the answer rate is kept over everything this machine has asked, so the case can say "answered 1
    of 76" rather than "skipped".
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

from .sources.blocklists import cache_dir  # noqa: E402

SOURCE = "ioctrace itself (source breaker)"
REFUSALS_BEFORE_COOLDOWN = 3
MIN_ASKS_BEFORE_JUDGING = 8
# Set from the data, not by taste: in the 31 December captures the sources that work answered 45 of
# 57, 54 of 57, 61 of 75, 72 of 74 and 75 of 75, and the one that does not answered 1 of 75. A
# quarter sits in the gap with room on both sides.
LOW_ANSWER_RATE = 0.25
COOLDOWN = timedelta(hours=6)
REFUSAL_MARKS = ("429", "503")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def state_path() -> str:
    """Where the breaker remembers. `IOCTRACE_BREAKER_STATE` lets a test own the file."""
    return os.environ.get("IOCTRACE_BREAKER_STATE") or os.path.join(cache_dir(), "breaker.json")


def enabled() -> bool:
    """Whether this run may skip a source.

    OFF, and it stays off by default. It was turned on for one landing and measured: the median fell a
    fifth, and four of the fifty blocklisted indicators came back unflagged, because certificate
    transparency was the evidence that flagged them. A speed win that costs four detections in fifty is
    not a trade this tool makes. IOCTRACE_BREAKER=on still runs it, for a capture whose question is
    latency rather than detection.
    """
    return os.environ.get("IOCTRACE_BREAKER", "").lower() in ("on", "1", "true")


def load(path: str | None = None) -> dict:
    """The breaker's memory, or an empty one. A file that cannot be read is not fatal."""
    path = path or state_path()
    try:
        with open(path, encoding="utf-8") as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        return {"sources": {}}
    if not isinstance(state, dict) or not isinstance(state.get("sources"), dict):
        return {"sources": {}}
    return state


def save(state: dict, path: str | None = None) -> None:
    """Best effort: a breaker that cannot be written is a slower run, not a failed one.

    Written here rather than through scripts/atomic_io.py, which ships with the repository and not
    with the package: importing it at module level made `pip install ioctrace` succeed and the
    console script fail with ModuleNotFoundError, on every platform, in CI.
    """
    path = path or state_path()
    temporary = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(state, indent=1, sort_keys=True) + "\n")
        os.replace(temporary, path)
    except OSError:
        try:
            os.remove(temporary)
        except OSError:
            pass


def is_refusal(errors: list) -> bool:
    """Whether a collector's own errors say the source refused us, rather than failed."""
    for error in errors or []:
        text = str(error.get("error") or "")
        if any(mark in text for mark in REFUSAL_MARKS):
            return True
    return False


def _stamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def decide(state: dict, source: str, now: datetime) -> str | None:
    """None to run the collector, or the sentence that says why it was skipped."""
    entry = (state.get("sources") or {}).get(source) or {}
    until = _stamp(entry.get("cooldown_until"))
    if not until or now >= until:
        return None
    answered = int(entry.get("answered") or 0)
    asked = int(entry.get("asked") or 0)
    return (
        f"{source} was not asked: it refused {int(entry.get('refusals') or 0)} times in a row and is "
        f"skipped until {until.strftime('%Y-%m-%dT%H:%M:%SZ')}. It has answered {answered} of {asked} "
        f"asks from this machine, so a field from it would have been a cache of one answer rather "
        f"than an observation of this indicator"
    )


def record(state: dict, source: str, refused: bool, now: datetime) -> None:
    """One ask, answered or refused. Three refusals in a row start a cooldown."""
    sources = state.setdefault("sources", {})
    entry = sources.setdefault(source, {"refusals": 0, "answered": 0, "asked": 0})
    entry["asked"] = int(entry.get("asked") or 0) + 1
    entry["last_asked"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    if refused:
        entry["refusals"] = int(entry.get("refusals") or 0) + 1
        asked, answered = int(entry["asked"]), int(entry.get("answered") or 0)
        rate = answered / asked if asked else 1.0
        if (entry["refusals"] >= REFUSALS_BEFORE_COOLDOWN and asked >= MIN_ASKS_BEFORE_JUDGING
                and rate < LOW_ANSWER_RATE):
            entry["cooldown_until"] = (now + COOLDOWN).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        entry["answered"] = int(entry.get("answered") or 0) + 1
        entry["refusals"] = 0
        entry.pop("cooldown_until", None)


def skipped_field(entry: dict) -> dict:
    """What the case records when a source is skipped, so the page can state it."""
    return {
        "skipped_until": entry.get("cooldown_until"),
        "answered": int(entry.get("answered") or 0),
        "asked": int(entry.get("asked") or 0),
        "refusals_in_a_row": int(entry.get("refusals") or 0),
    }
