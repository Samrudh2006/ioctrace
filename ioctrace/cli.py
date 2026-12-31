"""Command line interface: enrich one indicator, or replay a saved case."""

from __future__ import annotations

import argparse
import json
import sys
import threading

from . import __version__, breaker, render
from .evidence import utc_now
from .evidence import Evidence
from .indicator import IndicatorError, classify
from .score import evaluate
from .sources import asn, blocklists, ct, dns, geo, rdap, webtls

CASE_SCHEMA = "ioctrace.case/1"
BATCH_SCHEMA = "ioctrace.batch/1"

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


def _run_collector(ev: Evidence, name: str, func, ind, timeout: int, deadline: float,
                   source_url: str, **kwargs) -> None:
    """Run one collector under a hard deadline.

    The collector writes into its own buffer, so if it overruns and is abandoned
    its late writes are discarded instead of landing in the case after scoring.
    The overrun itself is recorded as a sourced field, so the evidence still
    says what happened and when.
    """
    buffer = Evidence(indicator=ev.indicator, kind=ev.kind, host=ev.host)

    # A source that has refused three times in a row is skipped for six hours, and the case says so
    # with the rate it has answered at, rather than leaving a field that looks like an observation.
    state = breaker.load() if breaker.enabled() else {"sources": {}}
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
        return

    def runner() -> None:
        """Run the collector so that no failure can leave the evidence silent.

        The collectors catch their own request errors, but anything raised outside
        those blocks - a parse, a bug - would end this thread with only a traceback
        on stderr while the case said nothing had gone wrong. A collector that dies
        is a source that failed, and it is recorded as one.
        """
        try:
            func(buffer, ind, timeout, **kwargs)
        except BaseException as exc:  # noqa: BLE001 - recorded, never swallowed
            buffer.fail(name, source_url, f"collector raised {type(exc).__name__}: {exc}")

    worker = threading.Thread(target=runner, daemon=True)
    worker.start()
    worker.join(deadline)
    if worker.is_alive():
        # The source column said "tls_http collector (ioctrace)" beside eleven named
        # third-party sources, which reads as a twelfth source that is the tool itself:
        # a reader cannot resolve that, and assumes the data is wrong. It is ioctrace
        # recording its own deadline, so it says so.
        ev.add(f"collector.{name}.timed_out", True, "ioctrace itself (collector deadline)",
               source_url, fetched_at=utc_now())
        ev.not_checked.append(
            f"{name}: abandoned after {deadline:.0f}s; the partial result was discarded rather than "
            "scored, because a half-finished lookup is not evidence"
        )
        return
    ev.fields.extend(buffer.fields)
    ev.errors.extend(buffer.errors)
    if breaker.enabled():
        breaker.record(state, name, refused=breaker.is_refusal(buffer.errors), now=breaker.utc_now())
        breaker.save(state)
    # A collector that skipped work records the reason on its own buffer. Merging
    # only fields and errors dropped it: a --no-lists run said nothing about the
    # blocklists it never read.
    ev.not_checked.extend(buffer.not_checked)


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
    _run_collector(ev, "dns", dns.collect, ind, budget, COLLECTOR_DEADLINE,
                   "https://dns.google/resolve")
    _run_collector(ev, "rdap", rdap.collect, ind, budget, COLLECTOR_DEADLINE,
                   f"https://rdap.org/{'ip' if ind.is_ip else 'domain'}/{ind.host}")
    _run_collector(ev, "asn", asn.collect, ind, budget, COLLECTOR_DEADLINE,
                   "https://dns.google/resolve (Team Cymru origin lookup)")
    _run_collector(ev, "geo", geo.collect, ind, budget, COLLECTOR_DEADLINE,
                   "https://ipwho.is")

    addresses = ev.get("dns.a") or ev.get("dns.aaaa") or []
    if ind.is_domain or ind.is_url:
        # Certificate transparency does not need an address: it is an API query about
        # the name, and a name that no longer resolves can still have issuances, which
        # is often the only evidence that it ever existed. The page queries CT for
        # every domain for that reason. TLS and HTTP do need an address to connect to.
        _run_collector(ev, "ct", ct.collect, ind, budget, COLLECTOR_DEADLINE,
                       "https://api.certspotter.com/v1/issuances")
        if addresses:
            _run_collector(ev, "tls_http", webtls.collect, ind, budget, COLLECTOR_DEADLINE,
                           f"https://{ind.host}/")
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
    elif ind.is_ip:
        ev.not_checked.append(
            "certificate transparency covers names, not addresses, so it was not queried "
            "for this indicator"
        )
    else:
        ev.not_checked.append(
            "ASN, geolocation and certificate transparency do not apply to a file hash, so "
            "they were not queried"
        )
    _run_collector(ev, "blocklists", blocklists.collect, ind, max(budget, 15), 25.0,
                   "https://www.spamhaus.org/drop/drop.txt",
                   refresh=refresh_lists, enabled=lists)

    return ev, evaluate(ev)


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
        raise CaseFileError(
            f"{path} is a batch file ({BATCH_SCHEMA}), not a case file; replay it with the "
            f"page's \"Replay a saved batch\" control")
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


def replay(path: str) -> int:
    ev, stored, tool = load_case(path)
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
    if not args.indicator:
        print("ioctrace: give an indicator, or --replay a saved case file", file=sys.stderr)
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
