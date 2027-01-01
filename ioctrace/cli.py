"""Command line interface: enrich one indicator, or replay a saved case."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time

from . import __version__, breaker, render
from .evidence import utc_now
from .evidence import Evidence
from .indicator import IndicatorError, classify
from .score import evaluate
from .sources import asn, blocklists, ct, dns, geo, rdap, webtls

CASE_SCHEMA = "ioctrace.case/1"
BATCH_SCHEMA = "ioctrace.batch/1"
ROW_SCHEMA = "ioctrace.row/1"

# A list is triaged, not harvested. One row asks at most the twelve sources named below, so the cap is a
# politeness bound as much as a memory one: a file over it is refused before the first network call, because
# a run that enriches 499 rows and then refuses the 500th has already made 499 rows of requests.
BATCH_LIMIT = 50
BATCH_SOURCES = 12

COMMON_NOT_CHECKED = (
    "paid reputation services (VirusTotal, AbuseIPDB, GreyNoise): they need a key, "
    "so their opinion is deliberately not part of this verdict",
    "sandbox detonation of a file or a URL",
    "passive DNS history: no keyless source returns per-indicator history",
)

HASH_NOT_CHECKED = (
    "file-hash reputation: abuse.ch retired its keyless file exports and MalwareBazaar "
    "now needs a free Auth-Key, so no keyless feed covers hashes. A hash verdict here is "
    "format-only and is marked no_signal rather than clean"
)

# Keyed on the kinds `classify` actually returns. It used to be keyed on "hash",
# which no indicator ever has, so a hash verdict never carried the line saying why
# it has nothing to say.
NOT_CHECKED_BY_KIND = {
    "md5": HASH_NOT_CHECKED,
    "sha1": HASH_NOT_CHECKED,
    "sha256": HASH_NOT_CHECKED,
}


COLLECTOR_DEADLINE = 8.0   # seconds a single collector may take before it is abandoned
REQUEST_TIMEOUT = 6        # seconds any single HTTP or socket request may take


def _start_collector(ev: Evidence, name: str, func, ind, timeout: int, deadline: float,
                     source_url: str, state: dict, **kwargs) -> dict | None:
    """Start one collector in its own thread and return the job it is running in.

    A collector writes into its own buffer, so if it overruns and is abandoned its late writes are
    discarded instead of landing in the case after scoring. The overrun itself is recorded as a
    sourced field, so the evidence still says what happened and when.

    Returns None when the source breaker skipped it: a source that was not asked has nothing to
    merge later, so its skip is recorded on the evidence at once.
    """
    skip_reason = breaker.decide(state, name, breaker.utc_now()) if breaker.enabled() else None
    if skip_reason:
        ev.not_checked.append(skip_reason)
        entry = (state.get("sources") or {}).get(name) or {}
        recorded = breaker.skipped_field(entry)
        # The human name of the source, so the sentence a reader quotes can say "Cert Spotter was
        # not asked" rather than "ct was not asked".
        module = sys.modules.get(getattr(func, "__module__", "") or "")
        recorded["source"] = getattr(module, "SOURCE", name)
        ev.add(f"breaker.{name}.skipped", recorded, breaker.SOURCE, source_url, fetched_at=utc_now())
        return None

    buffer = Evidence(indicator=ev.indicator, kind=ev.kind, host=ev.host)

    def runner() -> None:
        """Run the collector so that no failure can leave the evidence silent.

        The collectors catch their own request errors, but anything raised outside those blocks - a
        parse, a bug - would end this thread with only a traceback on stderr while the case said
        nothing had gone wrong. A collector that dies is a source that failed, and it is recorded
        as one.
        """
        try:
            func(buffer, ind, timeout, **kwargs)
        except BaseException as exc:  # noqa: BLE001 - recorded, never swallowed
            buffer.fail(name, source_url, f"collector raised {type(exc).__name__}: {exc}")

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    return {"name": name, "source_url": source_url, "buffer": buffer, "thread": thread,
            "deadline": deadline}


def _finish_collector(ev: Evidence, job: dict | None, state: dict) -> None:
    """Wait for one collector, then merge what it found into the evidence.

    The merge happens here, in the order the caller finishes the jobs, which is the order the
    evidence has always had - so starting the collectors together changes when they run, not what
    a case file looks like.
    """
    if job is None:
        return
    thread = job["thread"]
    thread.join(job["deadline"])
    name, source_url, buffer = job["name"], job["source_url"], job["buffer"]
    if thread.is_alive():
        # The source column said "tls_http collector (ioctrace)" beside eleven named
        # third-party sources, which reads as a twelfth source that is the tool itself:
        # a reader cannot resolve that, and assumes the data is wrong. It is ioctrace
        # recording its own deadline, so it says so.
        ev.add(f"collector.{name}.timed_out", True, "ioctrace itself (collector deadline)",
               source_url, fetched_at=utc_now())
        ev.not_checked.append(
            f"{name}: abandoned after {job['deadline']:.0f}s; the partial result was discarded rather than "
            "scored, because a half-finished lookup is not evidence"
        )
        return
    ev.fields.extend(buffer.fields)
    ev.errors.extend(buffer.errors)
    # A collector that skipped work records the reason on its own buffer. Merging
    # only fields and errors dropped it: a --no-lists run said nothing about the
    # blocklists it never read.
    ev.not_checked.extend(buffer.not_checked)
    # Recorded whether or not the skip is enabled. The record is history - how often this source
    # has answered from this machine - and it is what decides whether a refusal is worth a second
    # ask 1.5 s later (sources/base.py:_retry_is_worth_the_pause). Recording it only when the skip
    # was on left that history frozen at the last capture that enabled the breaker, so the retry
    # rule would have judged a source on month-old numbers.
    breaker.record(state, name, refused=breaker.is_refusal(buffer.errors), now=breaker.utc_now())


def _run_collector(ev: Evidence, name: str, func, ind, timeout: int, deadline: float,
                   source_url: str, **kwargs) -> None:
    """Run one collector and merge it at once, for callers that have nothing to overlap."""
    state = breaker.load()
    _finish_collector(ev, _start_collector(ev, name, func, ind, timeout, deadline, source_url,
                                           state, **kwargs), state)
    breaker.save(state)


def enrich(raw: str, timeout: int = REQUEST_TIMEOUT, lists: bool = True,
           refresh_lists: bool = False):
    """Collect every keyless field for one indicator and score it."""
    ind = classify(raw)
    ev = Evidence(indicator=ind.value, kind=ind.kind, host=ind.host, as_typed=ind.as_typed)
    # The standing limits go in first, so a collector that skips work appends its own
    # reason to a list that is never replaced afterwards. Assigning the list at the end
    # of the run used to throw away every reason a collector had recorded: a --no-lists
    # run carried no line saying the blocklists were skipped, and a name that does not
    # resolve lost the note saying CT, TLS and HTTP checks were skipped.
    ev.not_checked.extend(COMMON_NOT_CHECKED)
    if ind.kind in NOT_CHECKED_BY_KIND:
        ev.not_checked.append(NOT_CHECKED_BY_KIND[ind.kind])
    # The command line refuses a --timeout outside 1..REQUEST_TIMEOUT before it gets here
    # (see _timeout_problem), so this clamp only guards a direct call to enrich().
    budget = min(timeout, REQUEST_TIMEOUT)
    # One record for the whole run, loaded once: every collector reads the same history and adds
    # its own ask to it, and it is written once at the end rather than once per collector.
    state = breaker.load()
    # The collectors that need nothing from another source start together, and blocklists starts
    # with them but is merged last, because that is the order the evidence has always had. A run
    # costs the sum of its collectors when they are sequential and the longest of each group when
    # they are not: measured at 2.11 s sequential, 0.67 s once the retry pause was gone, and the
    # remaining 0.67 s was dns plus tls_http plus this.
    jobs: list[dict | None] = []
    # A url whose host is an address is an address with a path on it: the registry record, the
    # reverse lookup and the ASN belong to /ip/, not /domain/. Certificate transparency is a query
    # about a name and has nothing to say about an address, so it is not asked.
    first = [("dns", dns.collect, "https://dns.google/resolve"),
             ("rdap", rdap.collect, f"https://rdap.org/{'ip' if ind.host_is_ip else 'domain'}/{ind.host}")]
    if (ind.is_domain or ind.is_url) and not ind.host_is_ip:
        first.append(("ct", ct.collect, "https://api.certspotter.com/v1/issuances"))
    started = [_start_collector(ev, name, func, ind, budget, COLLECTOR_DEADLINE, url, state)
               for name, func, url in first]
    # Blocklists last in the merge order, first in the start order: it is the slowest to warm and
    # the least dependent on anything else here.
    lists_job = _start_collector(ev, "blocklists", blocklists.collect, ind, max(budget, 15), 25.0,
                                 "https://www.spamhaus.org/drop/drop.txt", state,
                                 refresh=refresh_lists, enabled=lists)
    for job in started:
        _finish_collector(ev, job, state)

    addresses = ev.get("dns.a") or ev.get("dns.aaaa") or []
    if ind.host_is_ip and not addresses:
        # The address is the host itself. There is no A record to resolve, and the ASN, the
        # geolocation and the TLS check are about this address rather than a name pointing at it.
        addresses = [ind.host]
    second = [("asn", asn.collect, "https://dns.google/resolve (Team Cymru origin lookup)"),
              ("geo", geo.collect, "https://ipwho.is")]
    if ind.is_domain or ind.is_url:
        if ind.host_is_ip:
            ev.not_checked.append(
                "certificate transparency covers names, not addresses, so it was not queried "
                "for this indicator"
            )
        # Certificate transparency does not need an address: it is an API query about
        # the name, and a name that no longer resolves can still have issuances, which
        # is often the only evidence that it ever existed. The page queries CT for
        # every domain for that reason. TLS and HTTP do need an address to connect to.
        if addresses:
            second.append(("tls_http", webtls.collect, f"https://{ind.host}/"))
        else:
            ev.not_checked.append(
                "TLS and HTTP response checks were skipped: the name does not resolve to an "
                "address, so there is nothing to connect to. Certificate transparency was "
                "still queried, because it does not need one"
            )
            # ASN and geolocation look up an address, and there is none. Saying so is the
            # difference between "not read" and "read and found nothing": the collectors
            # return silently, so without this the case showed no asn.* or geo.* field and
            # no reason either.
            ev.not_checked.append(
                "ASN and geolocation were not queried: the name does not resolve to an "
                "address, so there is nothing to look up"
            )
    elif ind.host_is_ip:
        ev.not_checked.append(
            "certificate transparency covers names, not addresses, so it was not queried "
            "for this indicator"
        )
    else:
        ev.not_checked.append(
            "ASN, geolocation and certificate transparency do not apply to a file hash, so "
            "they were not queried for this indicator"
        )
    second_jobs = []
    if not (ind.is_domain or ind.is_url) or addresses:
        second_jobs = [_start_collector(ev, name, func, ind, budget, COLLECTOR_DEADLINE, url, state)
                       for name, func, url in second]
    for job in second_jobs:
        _finish_collector(ev, job, state)
    _finish_collector(ev, lists_job, state)
    breaker.save(state)

    return ev, evaluate(ev)


def _row_name(number: int, raw: str) -> str:
    """A file name for one row: its line number and the indicator, stripped to what a filesystem keeps."""
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", raw)[:60].strip("._-") or "row"
    return "row-%03d-%s.json" % (number, safe)


def _write_row(directory: str, number: int, raw: str, row: dict, ev=None, verdict=None) -> str:
    """Write one row's own file, refusal or not.

    A decided row is written as a CASE file - the same schema, the same evidence, the same verdict a single
    run writes - so `--replay` on that one file recomputes the row on its own. A row that could not be decided
    is written too, under `ioctrace.row/1`, because a saved batch that omits its failures makes the batch look
    complete when it is not: the same fault as a guard that examines nothing and reports a pass.
    """
    path = os.path.join(directory, _row_name(number, raw))
    if ev is not None and verdict is not None:
        return save_case(path, ev, verdict)
    payload = dict(row, schema=ROW_SCHEMA, tool={"name": "ioctrace", "version": __version__})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    return path


def read_list(path: str) -> list:
    """(line number, indicator) for every non-blank, non-comment line, in file order."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    out = []
    for number, raw in enumerate(lines, 1):
        text = raw.strip()
        if text and not text.startswith("#"):
            out.append((number, text))
    return out


def batch(path: str, save_dir: str, limit: int, timeout: int, lists: bool,
          refresh_lists: bool, as_json: bool) -> int:
    """Enrich a file of indicators, one row at a time, each row its own case.

    The batch object is `ioctrace.batch/1`, the same schema the console writes, with `surface: "cli"` - so a
    list triaged in the browser and a list triaged here are the same artefact, and a row carries the whole
    evidence object rather than a summary of it. `--save-dir` writes one file per row so a row can be pulled
    out and replayed on its own, which is the guarantee the single-indicator mode gives.
    """
    try:
        wanted = read_list(path)
    except OSError as exc:
        print(f"ioctrace: {path} could not be read ({exc.strerror or exc}), so nothing was asked",
              file=sys.stderr)
        return 1
    if not wanted:
        print(f"ioctrace: {path} holds no indicator - blank lines and # comments do not count, so nothing "
              f"was asked", file=sys.stderr)
        return 1
    if len(wanted) > limit:
        print(f"ioctrace: {path} holds {len(wanted)} indicator(s) and the cap is {limit} - each row asks up "
              f"to {BATCH_SOURCES} free sources, so this file was refused before the first network call. "
              f"Split it, or raise the cap with --limit (the cap is a politeness bound, not a memory one).",
              file=sys.stderr)
        return 1
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)

    started = time.time()
    rows, done, skipped, errors = [], 0, 0, 0
    for number, raw in wanted:
        row = {"indicator": raw, "line": number}
        try:
            ind = classify(raw)
        except IndicatorError as exc:
            row.update({"kind": None, "host": None, "status": "skipped", "reason": str(exc)})
            skipped += 1
        else:
            row.update({"kind": ind.kind, "host": ind.host})
            try:
                ev, verdict = enrich(raw, timeout=timeout, lists=lists, refresh_lists=refresh_lists)
            except Exception as exc:  # a collector fault must not lose the row
                row.update({"status": "error", "reason": f"{type(exc).__name__}: {exc}"})
                errors += 1
            else:
                row.update({"status": "done", "evidence": ev.to_dict(), "verdict": verdict})
                done += 1
        if save_dir:
            row["case_file"] = _write_row(save_dir, number, raw, row,
                                          row.get("status") == "done" and ev or None,
                                          row.get("status") == "done" and verdict or None)
        rows.append(row)
        if not as_json:
            if row["status"] == "done":
                print("%3d  %-40s %3d/100  %s" % (number, raw[:40], row["verdict"].get("score", 0),
                                                  row["verdict"].get("band", "")))
            else:
                print("%3d  %-40s %s: %s" % (number, raw[:40], row["status"],
                                             (row.get("reason") or "")[:80]))

    flagged = sum(1 for r in rows if r["status"] == "done"
                  and r["verdict"].get("band") in ("suspicious", "malicious", "critical"))
    payload = {
        "schema": BATCH_SCHEMA,
        "tool": {"name": "ioctrace", "version": __version__, "surface": "cli"},
        "collected_at": utc_now(),
        "rows": rows,
        "totals": {"indicators": len(rows), "queried": done, "skipped": skipped, "errors": errors,
                   "flagged": flagged, "no_signal": done - flagged},
        "capped": 0,
        "limit": limit,
        "ms": int((time.time() - started) * 1000),
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("\n%d row(s): %d decided, %d skipped, %d error(s), %d flagged, in %.1f s"
              % (len(rows), done, skipped, errors, flagged, payload["ms"] / 1000.0))
    if done == 0:
        print("ioctrace: no row could be decided, so this batch says nothing about any indicator",
              file=sys.stderr)
        return 3
    return 0 if skipped == 0 and errors == 0 else 1


def save_case(path: str, ev: Evidence, verdict: dict) -> str:
    # The verdict carries its own copy of the not-checked list, taken when it was scored. If the
    # evidence gains a reason after that, the saved file holds two lists that disagree and a reader
    # has no way to know which one the run meant; the file's verdict is derived from the evidence it
    # is written beside, so the two cannot drift apart.
    verdict = dict(verdict, not_checked=list(ev.not_checked))
    payload = {
        "schema": CASE_SCHEMA,
        "tool": {"name": "ioctrace", "version": __version__},
        "evidence": ev.to_dict(),
        "verdict": verdict,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    return path


class CaseFileError(ValueError):
    """A saved file that cannot be read, named in the reader's terms.

    A traceback is not a diagnosis. The page's replay control already tells an empty
    file from a truncated one from a UTF-16 file saved without a byte-order mark; the
    command line printed a Python stack trace for all four, which sends a reader looking
    for a bug in the tool instead of at their download.
    """


def load_case(path: str):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except FileNotFoundError:
        raise CaseFileError(f"there is no file at {path}") from None
    except IsADirectoryError:
        raise CaseFileError(f"{path} is a directory, not a case file") from None
    if not raw.strip():
        raise CaseFileError(f"{path} is empty")
    # A byte-order mark says which encoding the file is in, and the page has read UTF-16 case
    # files by that mark since it was written. The command line refused them, so the same
    # file replayed in a browser and not in a terminal - two answers for one input.
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            text = raw.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise CaseFileError(
                f"{path} starts with a UTF-16 byte-order mark but does not decode as UTF-16 "
                f"({exc.reason} at byte {exc.start}); a case file is UTF-8 JSON") from None
        text = text.lstrip("\ufeff")
    else:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise CaseFileError(
                f"{path} is not UTF-8 (byte {raw[exc.start]:#04x} at position {exc.start}); a case "
                f"file is UTF-8 JSON") from None
        if text.startswith("\ufeff"):
            text = text[1:]
    # UTF-16 saved without a byte-order mark decodes as UTF-8 with a NUL between every
    # ASCII character, so it used to be reported as "not JSON ... cut short" - the wrong
    # diagnosis, and the one the page had already stopped giving. Found by the shared
    # case list in bench/case-file-cases.json, which demands both surfaces name it.
    if "\x00" in text:
        raise CaseFileError(
            f"{path} holds {text.count(chr(0))} NUL characters, so it is probably UTF-16 saved "
            f"without a byte-order mark; case files are written as UTF-8")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        tail = text.rstrip()[-1:] if text.strip() else ""
        cut = " - the file ends mid-structure, so it may have been cut short" if tail not in ("}", "]") else ""
        raise CaseFileError(
            f"{path} is not JSON: {exc.msg} at line {exc.lineno} column {exc.colno}{cut}") from None
    schema = payload.get("schema")
    if schema == BATCH_SCHEMA:
        # A batch is replayed row by row, not refused: each row carries its own evidence object, so each
        # row can be recomputed on its own. replay_batch() does that; this reader only hands it over.
        raise BatchFile(path, payload)
    if schema != CASE_SCHEMA:
        raise CaseFileError(f"{path} has schema {schema!r}; a case file is {CASE_SCHEMA}")
    if not isinstance(payload.get("evidence"), dict):
        raise CaseFileError(f"{path} has no evidence object, so there is nothing to replay")
    tool = payload.get("tool")
    return Evidence.from_dict(payload["evidence"]), payload.get("verdict") or {}, (tool if isinstance(tool, dict) else {})


# Exit codes a script can tell apart: 0 reproduced, 4 the same verdict with the signals
# presented in a different order, 3 the saved verdict does not follow from the fields.
REPLAY_MATCH, REPLAY_MISMATCH, REPLAY_REORDERED = 0, 3, 4


def build_note(tool: dict) -> str:
    """Which build collected the case, when it is not the one replaying it.

    A replay proves the saved fields still score the same. It does not prove a fresh run of
    this build would collect the same fields: a source added since would answer and one
    dropped since would not be there. Without this line a case saved by an older build
    reads as a statement about today's tool, which is the substitution this project keeps
    removing. Found on 2026-12-28: the file recorded `tool.version`, `load_case` read the
    payload and threw that field away, and neither surface said a word about it.
    """
    saved = str((tool or {}).get("version") or "").strip()
    if not saved:
        return ("build     the case file does not say which build collected it, so a match says "
                "only that these saved fields still score the same")
    if saved != __version__:
        return (f"build     saved by ioctrace {saved}, replayed by {__version__} - a match says "
                f"these saved fields still score the same, not that a fresh run of {__version__} "
                f"would collect the same fields")
    return ""


# The page has its own copy of these two sentences in app.js (saidScore and saidBand), because one is
# JavaScript served to a browser and one is Python run on a machine, and neither can import the other.
# scripts/check_same_phrases.py compares the words in both files and fails when they drift apart, so the
# duplication is held by a check rather than by nobody noticing.
def said_score(value) -> str:
    """The score as the reader should see it, or the fact that the file does not hold one."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "no score in the file"
    return f"{value}/100"


def said_band(value) -> str:
    """The band as the reader should see it, or the fact that the file does not hold one."""
    if not isinstance(value, str) or not value:
        return "no band in the file"
    return f"band {value}"


class BatchFile(Exception):
    """A batch file handed to a reader that expected one case. It carries the payload for replay_batch."""

    def __init__(self, path: str, payload: dict):
        super().__init__(path)
        self.path = path
        self.payload = payload


def replay_rows(payload: dict) -> list:
    """One dict per decided row: its line, its indicator, whether it reproduced, and both verdicts.

    Public because two callers count from it and neither may own its own version: replay_batch prints the
    lines and scripts/render_figures.py publishes the count, so a figure that disagreed with the line the
    CLI prints would be a second, quieter measurement of the same thing.
    """
    out = []
    for row in payload.get("rows") or []:
        if not (isinstance(row, dict) and isinstance(row.get("evidence"), dict)
                and isinstance(row.get("verdict"), dict)):
            continue
        stored = row["verdict"]
        again = evaluate(Evidence.from_dict(row["evidence"]))
        same_verdict = again["score"] == stored.get("score") and again["band"] == stored.get("band")
        stored_ids = [s["id"] for s in stored.get("signals", [])]
        again_ids = [s["id"] for s in again["signals"]]
        if same_verdict and stored_ids == again_ids:
            word = "match"
        elif same_verdict and sorted(stored_ids) == sorted(again_ids):
            word = "reordered"
        else:
            word = "MISMATCH"
        out.append({"line": row.get("line"), "indicator": row.get("indicator"), "word": word,
                    "stored": stored, "again": again})
    return out


def replay_counts(payload: dict, rows: list = None) -> dict:
    """How many rows of a batch reproduced, counted row by row, with undecided rows counted apart."""
    rows = replay_rows(payload) if rows is None else rows
    total = len(payload.get("rows") or [])
    return {"matched": sum(1 for r in rows if r["word"] == "match"),
            "reordered": sum(1 for r in rows if r["word"] == "reordered"),
            "mismatched": sum(1 for r in rows if r["word"] == "MISMATCH"),
            "decided": len(rows), "undecided": total - len(rows)}


def replay_batch(path: str, payload: dict) -> int:
    """Recompute every decided row of a batch from its own evidence, and report row by row.

    This is the batch's version of the single-case guarantee, and it is deliberately not a batch-level pass:
    a batch that reports "reproduced" while one row did not reproduce is the same substitution the single case
    avoids. Rows that were never decided (a refused indicator, a collector fault) are counted apart and named,
    because a denominator that includes them would let a batch of refusals read as a clean run.

    Exit: 0 every decided row reproduced, 4 every row reproduced but some listed their signals in a different
    order, 3 at least one row did not reproduce, 1 the file holds no decided row to replay.
    """
    rows = replay_rows(payload)
    counts = replay_counts(payload, rows)
    print(f"replay    {path} (batch, {len(payload.get('rows') or [])} row(s))")
    tool = payload.get("tool") if isinstance(payload.get("tool"), dict) else {}
    note = build_note(tool)
    if note:
        print(note)
    if not rows:
        print("ioctrace: no row of this batch carries evidence and a verdict, so nothing was replayed",
              file=sys.stderr)
        return 1

    for row in rows:
        print("  line %-4s %-38s %-9s stored %s, replayed %s"
              % (row["line"], str(row["indicator"])[:38], row["word"],
                 said_score(row["stored"].get("score")), said_score(row["again"]["score"])))
    print("%d of %d row(s) replayed to the identical verdict (%d reordered, %d mismatched); %d row(s) were "
          "never decided and are not counted"
          % (counts["matched"], counts["decided"], counts["reordered"], counts["mismatched"],
             counts["undecided"]))
    if counts["mismatched"]:
        return REPLAY_MISMATCH
    if counts["reordered"]:
        return REPLAY_REORDERED
    return REPLAY_MATCH


def replay(path: str) -> int:
    try:
        ev, stored, tool = load_case(path)
    except BatchFile as batch:
        return replay_batch(batch.path, batch.payload)
    recomputed = evaluate(ev)
    stored_ids = [s["id"] for s in stored.get("signals", [])]
    again_ids = [s["id"] for s in recomputed["signals"]]
    same_verdict = (
        recomputed["score"] == stored.get("score")
        and recomputed["band"] == stored.get("band")
    )
    # Order is part of the verdict: signals are listed by weight, so a reordering is a
    # real difference and comparing sets would hide it. It is not a *wrong* answer
    # either, so it gets its own outcome rather than being reported as a mismatch - a
    # future scorer that reorders would otherwise flag every historical case file.
    same = same_verdict and stored_ids == again_ids
    reordered = same_verdict and not same and sorted(stored_ids) == sorted(again_ids)
    print(f"replay    {path}")
    print(f"indicator {ev.indicator} ({ev.kind}), evidence collected {ev.collected_at}")
    note = build_note(tool)
    if note:
        print(note)
    # A case file can be missing the band or the score - an older file, a hand-edited one - and this
    # line used to read "stored 0/100 band None", which is Python's own variable name reaching the
    # person reading the output. The page said "undefined" in the same place until 1.1.172; this is the
    # other half of that fault, found on 30 Dec by replaying a case with the band removed.
    print(f"stored    {said_score(stored.get('score'))} {said_band(stored.get('band'))}")
    print(f"replayed  {said_score(recomputed['score'])} {said_band(recomputed['band'])}")
    if same:
        # A case file with no fields cannot be reproduced from evidence, because there is
        # none: both runs are no-answer, and calling that "reproducible from the saved
        # fields" is the same clean-versus-no-result confusion the verdict itself avoids.
        if not ev.fields:
            print("MATCH - but there is nothing to reproduce: the case file holds no fields, so "
                  "both runs are no-answer rather than a verdict that follows from evidence")
        else:
            print("MATCH - the verdict is reproducible from the saved fields")
        return REPLAY_MATCH
    if reordered:
        print("SAME VERDICT, SIGNALS IN A DIFFERENT ORDER - the score and band reproduce; "
              "the signal order does not")
        print(f"stored    {', '.join(stored_ids)}")
        print(f"replayed  {', '.join(again_ids)}")
        return REPLAY_REORDERED
    print("MISMATCH - the saved verdict does not follow from the saved fields")
    return REPLAY_MISMATCH


def _input_notes(ind) -> list[str]:
    """What the reader has to know about their own input before the verdict.

    The page names a normalisation the same way: a name queried without a leading "www."
    is reported with the name that was typed, because a report that quietly gives back a
    different name from the one the file carried is the loss this project keeps finding.
    """
    typed = getattr(ind, "as_typed", None)
    if typed and typed != ind.value:
        return [f'the input was {typed}; queried as {ind.value}']
    return []


def _timeout_problem(value: int) -> str | None:
    """Why --timeout cannot be honoured as given, or None when it can.

    A request is given at most REQUEST_TIMEOUT seconds because each collector is abandoned
    after COLLECTOR_DEADLINE: a longer request could not answer before its collector was
    dropped, so accepting a bigger number would promise a wait this tool cannot keep. It is
    refused rather than quietly lowered, because a flag that reads as set and changes
    nothing is the silent substitution this tool keeps removing. Found on 2026-12-28: the
    cap was `min(timeout, REQUEST_TIMEOUT)` and nothing said so, so `--timeout 30` was
    accepted and then ignored.
    """
    if value < 1:
        return (f"--timeout {value} is below the 1 s minimum; a request given no time at "
                "all fails before it is sent, and the case would be a page of source errors")
    if value > REQUEST_TIMEOUT:
        return (f"--timeout {value} is above the {REQUEST_TIMEOUT} s ceiling this tool can "
                f"honour: each collector is abandoned after {COLLECTOR_DEADLINE:.0f} s, so a "
                f"longer request could never answer. Use {REQUEST_TIMEOUT} or less")
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ioctrace",
        description="Enrich an IP, domain, URL or file hash from keyless public sources. "
                    "Every field keeps its source and fetch time, so the verdict replays.",
    )
    parser.add_argument("indicator", nargs="?", help="IP, domain, http(s) URL or 32/40/64 char hash")
    parser.add_argument("--json", action="store_true",
                        help="print the full case as JSON (a fresh run; refused with --replay)")
    parser.add_argument("--save", metavar="PATH",
                        help="write the case file, evidence + verdict (a fresh run; refused with "
                             "--replay)")
    parser.add_argument("--md", metavar="PATH",
                        help="write a Markdown report (a fresh run; refused with --replay)")
    parser.add_argument("--file", metavar="PATH",
                        help="enrich a file of indicators, one per line (# comments and blank lines are "
                             "skipped); each row is its own case, so a row can be replayed alone")
    parser.add_argument("--save-dir", metavar="DIR",
                        help="with --file: write one file per row into DIR, refusals included")
    parser.add_argument("--limit", type=int, default=BATCH_LIMIT, metavar="N",
                        help=f"with --file: the most indicators one run will ask about (default "
                             f"{BATCH_LIMIT}); a longer file is refused before the first network call, "
                             f"because each row asks up to {BATCH_SOURCES} free sources")
    parser.add_argument("--replay", metavar="PATH", help="recompute a saved case offline and compare")
    parser.add_argument("--no-lists", action="store_true", help="skip the public blocklists")
    parser.add_argument("--refresh-lists", action="store_true", help="ignore the blocklist cache")
    parser.add_argument("--timeout", type=int, default=REQUEST_TIMEOUT,
                        help=f"per-request timeout in seconds, 1 to {REQUEST_TIMEOUT} "
                             f"(default {REQUEST_TIMEOUT}); each collector is abandoned after "
                             f"{COLLECTOR_DEADLINE:.0f}s, so a larger value is refused rather "
                             f"than quietly lowered")
    parser.add_argument("--version", action="version", version=f"ioctrace {__version__}")
    return parser


def _replay_output_problem(args) -> str | None:
    """Why an output flag cannot be honoured with --replay, or None when it can.

    A replay compares a saved case and prints the comparison; it collects nothing, so there is no
    fresh case to write. `--replay case.json --md report.md` exited 0 and wrote no file at all -
    the reader was left holding a path to nothing, and a script that asked for `--json` got the
    comparison's prose. Refused rather than ignored, because a flag that reads as set and changes
    nothing is the silent substitution this tool keeps removing. Found on 2026-12-30 reading the
    report surface: the file on disk was a stale report from an earlier run, so the flag looked
    like it had worked.
    """
    if not args.replay:
        return None
    for flag, what in (("md", "a Markdown report"), ("save", "a case file"),
                       ("json", "JSON on stdout")):
        if getattr(args, flag, None):
            return ("--%s asks for %s and --replay only compares a saved case, so it would be "
                    "ignored - drop --%s, or enrich an indicator to get one" % (flag, what, flag))
    return None


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    # Before --replay too: a flag the run will not use is still a flag the reader believes
    # they set.
    problem = _timeout_problem(args.timeout) or _replay_output_problem(args)
    if problem:
        print(f"ioctrace: {problem}", file=sys.stderr)
        return 2
    if args.replay:
        try:
            return replay(args.replay)
        except CaseFileError as exc:
            print(f"ioctrace: {exc}", file=sys.stderr)
            return 2
    if args.file:
        return batch(args.file, args.save_dir, args.limit, args.timeout, not args.no_lists,
                     args.refresh_lists, args.json)
    if not args.indicator:
        print("ioctrace: give an indicator, --file a list, or --replay a saved case file",
              file=sys.stderr)
        return 2
    try:
        ev, verdict = enrich(args.indicator, timeout=args.timeout,
                             lists=not args.no_lists, refresh_lists=args.refresh_lists)
        # The classified input again, for the note about what was typed: enrich keeps only
        # the normalised value in the evidence, which is what the case file records.
        ind = classify(args.indicator)
    except IndicatorError as exc:
        print(f"ioctrace: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({
            "schema": CASE_SCHEMA,
            "tool": {"name": "ioctrace", "version": __version__},
            "evidence": ev.to_dict(),
            "verdict": verdict,
        }, indent=2))
    else:
        print(render.terminal(ev, verdict, notes=_input_notes(ind)))

    if args.save:
        save_case(args.save, ev, verdict)
        if not args.json:
            print(f"\ncase file written to {args.save}")
    if args.md:
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write(render.markdown(ev, verdict) + "\n")
        if not args.json:
            print(f"markdown report written to {args.md}")
    return 0
