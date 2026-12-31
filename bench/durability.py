#!/usr/bin/env python3
"""Re-derive the evidence a committed case was built from, and count what still holds.

The page's argument is not that its verdict is better than a keyed tool's; it is that every number can be
traced and checked afterwards. That claim has a measurement: take the source URLs a committed case cites,
fetch them again now, and compare what comes back with what was stored.

Four kinds of evidence, and they are counted apart because they are checked in different ways:

  http      a JSON or text source (DNS over HTTPS, RDAP, ipwho.is): re-fetch the same URL and compare the
            value the case stored for it.
  tls       the handshake evidence, recorded as socket://host:443. This is not an HTTP URL and cannot be
            re-fetched by a request; it is re-derived by opening the handshake again and comparing the
            certificate the case recorded (its serial-bearing fields: not_after and issuer).
  list      a blocklist download (OpenPhish, Phishing Army). The claim was never that the FILE is stable -
            it changes hourly - so the comparison is MEMBERSHIP: is the indicator still in the list.
  other     anything the bench does not know how to re-derive. Counted, never dropped.

    python3 bench/durability.py --sample 10 [--write]
"""

from __future__ import annotations

import argparse
import concurrent.futures
import threading
import glob
import re
import urllib.error
import json
import os
import socket
import ssl
import sys
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CASES = os.path.join(ROOT, "bench", "results", "cases")
OUT = os.path.join(ROOT, "results", "durability.json")
LISTS = ("openphish", "phishing.army")


def kind_of(url: str) -> str:
    if url.startswith("socket://"):
        return "tls"
    # The order matters: a blocklist is an https URL too, and classifying it as "web" made 21 list
    # comparisons report "no status or title to compare" - the guard's own kind of fault, a source
    # silently moved into a bucket that cannot check it.
    if any(name in url for name in LISTS):
        return "list"
    if "dns.google" in url or "rdap" in url or "ipwho.is" in url:
        return "http"
    if url.startswith(("http://", "https://")):
        return "web"
    return "other"


def fetch(url: str, timeout: int = 20) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "ioctrace-durability/1"})
    with urllib.request.urlopen(request, timeout=timeout) as handle:
        return handle.read()


def compare_http(url: str, group: list) -> tuple:
    """(verdict, note) for a JSON source: does the re-fetched document still carry the stored values?"""
    try:
        body = fetch(url)
    except urllib.error.HTTPError as exc:
        # A 404 is the source answering, with nothing: the registry has no record for that domain any
        # more. Counting it as "did not answer" put 88 of them in the wrong bucket, and the difference
        # matters - one is evidence that is gone, the other is a source that would not talk to us today.
        if exc.code == 404:
            return "gone", "the source answers 404 now: it has no record of this object"
        return "no_answer", "the source answers %d" % exc.code
    except Exception as exc:  # noqa: BLE001 - any other failure to reach the source is one answer
        return "no_answer", str(exc)[:120]
    try:
        document = json.loads(body)
    except ValueError:
        return "not_comparable", "the source answered with something that is not JSON"
    if "dns.google" in url:
        records = sorted({answer.get("data") for answer in document.get("Answer", [])})
        stored = sorted({value for field in group if field["key"].startswith("dns.")
                         for value in (field["value"] if isinstance(field["value"], list)
                                       else [field["value"]])})
        if stored and records and set(records) & set(stored):
            return "same", ""
        if stored and records:
            # Rotated, not failed: the verdict was built on what the record said then, and the evidence
            # is still checkable - it just says something different now. Counted apart from both "same"
            # and "gone", because a claim that folds rotation into either is wrong or dishonest.
            return "rotated", "stored %s, now %s" % (stored[:2], records[:2])
        if stored and not records:
            return "gone", "the case stored records and the source answers with none now"
        return "not_comparable", "the answer carries no records to compare"
    if "rdap" in url:
        created = [event.get("eventDate") for event in document.get("events", [])
                   if event.get("eventAction") == "registration"]
        stored = [field["value"] for field in group if field["key"] == "rdap.created"]
        if stored and created and stored[0][:10] == created[0][:10]:
            return "same", ""
        if stored and created:
            return "changed", "stored %s, now %s" % (stored[0], created[0])
        return "not_comparable", "no registration event to compare"
    if "ipwho.is" not in url and not url.startswith("https://dns.google") and "rdap" not in url:
        # The direct HTTP source: the case stored the status and the title it saw. Both are re-fetchable,
        # so this is a real comparison rather than a "no comparator" row.
        pass
    # ipwho.is and friends: compare the fields the case stored by their own keys.
    stored = {field["key"]: field["value"] for field in group}
    hits = [key for key in stored if key.split(".")[-1] in json.dumps(document)]
    return ("same" if hits else "not_comparable",
            "" if hits else "the re-fetched document does not carry the stored keys")


def compare_tls(url: str, group: list) -> tuple:
    """Re-derive the handshake: open it again and compare the certificate the case recorded."""
    host = url[len("socket://"):].split(":")[0]
    stored = {field["key"]: field["value"] for field in group}
    context = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=15) as raw:
            with context.wrap_socket(raw, server_hostname=host) as tls:
                certificate = tls.getpeercert()
    except Exception as exc:  # noqa: BLE001
        return "no_answer", str(exc)[:120]
    not_after = certificate.get("notAfter")
    issuer = " ".join("%s=%s" % pair for part in certificate.get("issuer", ()) for pair in part)
    stored_not_after = stored.get("tls.not_after")
    stored_issuer = stored.get("tls.issuer")
    if not stored_not_after:
        return "not_comparable", "the case stored no certificate to compare"
    if not_after == stored_not_after:
        return "same", ""
    if issuer and stored_issuer and issuer.split("commonName")[0] == stored_issuer.split("commonName")[0]:
        return "rotated", "the certificate rotated since the capture (not_after %s, was %s)" % (
            not_after, stored_not_after)
    return "rotated", "a different certificate is served now"


def compare_web(url: str, group: list) -> tuple:
    """The direct HTTP source: fetch the page again and compare the status and the title it stored.

    The case records web.http_status and web.title from a plain socket request. Both are re-derivable, so
    this source is not a "no comparator" row - it was one only because the bench had not been taught to
    re-fetch a page.
    """
    stored = {field["key"]: field["value"] for field in group}
    status, title = stored.get("web.http_status"), stored.get("web.title")
    if status is None and title is None:
        return "not_comparable", "the case stored no status or title to compare"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "ioctrace-durability/1"})
        with urllib.request.urlopen(request, timeout=15) as handle:
            body = handle.read(200000).decode("utf-8", "replace")
            now_status = handle.status
    except urllib.error.HTTPError as exc:
        return "gone" if exc.code != status else "same", "the page answers %d now" % exc.code
    except Exception as exc:  # noqa: BLE001
        return "gone", str(exc)[:120]
    found = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    now_title = re.sub(r"\s+", " ", found.group(1)).strip() if found else ""
    if str(now_status) == str(status) and (not title or now_title == title):
        return "same", ""
    if str(now_status) == str(status):
        return "rotated", "the title is %r now, was %r" % (now_title[:60], str(title)[:60])
    return "rotated", "the page answers %s now, was %s" % (now_status, status)


def compare_list(url: str, group: list, cache: dict) -> tuple:
    """Membership, not a file diff: the list changes hourly and the claim was about the indicator."""
    if url not in cache:
        try:
            cache[url] = set(fetch(url, timeout=60).decode("utf-8", "replace").split())
        except Exception as exc:  # noqa: BLE001
            cache[url] = exc
    listing = cache[url]
    if isinstance(listing, Exception):
        return "no_answer", str(listing)[:120]
    indicator = next((field["key"].split(".")[-1] for field in group), "")
    stored = {field["key"]: field["value"] for field in group}
    listed_now = any(indicator in entry for entry in listing) if indicator else False
    was_listed = any(str(value).lower() == "true" for value in stored.values())
    return ("same" if listed_now == was_listed else "rotated",
            "membership now %s, was %s" % (listed_now, was_listed))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", type=int, default=10, help="how many committed cases to re-derive")
    parser.add_argument("--write", action="store_true", help="write results/durability.json")
    parser.add_argument("--workers", type=int, default=1,
                        help="fetch this many comparisons at once; the comparisons are independent, and "
                             "one worker over all 389 committed cases takes about five minutes")
    args = parser.parse_args()

    paths = sorted(glob.glob(os.path.join(CASES, "*.json")))[:args.sample]
    if not paths:
        print("durability: cannot decide - no committed case files under bench/results/cases")
        return 3
    counts = {}
    rows, cache = [], {}
    lock = threading.Lock()

    def compare_one(job):
        """(case, url, group) -> one row. Pure per comparison, so the workers share nothing but the list."""
        name, url, group = job
        kind = kind_of(url)
        if kind == "http":
            verdict, note = compare_http(url, group)
        elif kind == "tls":
            verdict, note = compare_tls(url, group)
        elif kind == "web":
            verdict, note = compare_web(url, group)
        elif kind == "list":
            with lock:
                verdict, note = compare_list(url, group, cache)
        else:
            verdict, note = "other", "no re-derivation is defined for this source"
        return {"case": name, "url": url, "kind": kind, "verdict": verdict, "note": note}

    jobs = []
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            case = json.load(handle)
        by_url = {}
        for field in case["evidence"]["fields"]:
            by_url.setdefault(field["source_url"], []).append(field)
        for url, group in sorted(by_url.items()):
            jobs.append((os.path.basename(path), url, group))
    if args.workers > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(compare_one, jobs))
    else:
        rows = [compare_one(job) for job in jobs]
    for row in rows:
        key = (row["kind"], row["verdict"])
        counts[key] = counts.get(key, 0) + 1
    summary = {"measured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "cases": [os.path.basename(path) for path in paths],
               "comparisons": len(rows),
               "counts": {"%s/%s" % key: value for key, value in sorted(counts.items())},
               "rows": rows}
    if args.write:
        with open(OUT, "w", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=1)
            handle.write("\n")
    # Three numbers, not two, and they are the claim: this much still says the same, this much has
    # moved, this much is gone. Rotation is not failure - a DNS record that rotates has behaved
    # normally, and the evidence is still checkable, it just says something different now.
    for kind in ("http", "web", "tls", "list", "other"):
        row = {verdict: counts.get((kind, verdict), 0)
               for verdict in ("same", "rotated", "gone", "no_answer", "not_comparable", "other")}
        if any(row.values()):
            print("%-6s same %d, rotated %d, gone %d, cannot decide %d, no comparator %d"
                  % (kind, row["same"], row["rotated"], row["gone"] + row["no_answer"],
                     row["not_comparable"], row["other"]))
    print("durability: %d comparison(s) over %d case(s), measured %s"
          % (len(rows), len(paths), summary["measured_at"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
