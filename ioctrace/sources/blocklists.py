"""Public blocklists, matched locally. No keys, no query quota, no per-lookup call.

The lists are downloaded once and cached. A field built from a cached list
carries the time that list was actually fetched, not the time of this run.
"""

from __future__ import annotations

import ipaddress
import json
import os
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text

CACHE_TTL_SECONDS = 6 * 3600

# How much of a body is inspected for an HTML marker before it is refused as a
# blocklist. A block page, a captcha wall or a "this feed moved" notice answers
# HTTP 200, so the status line cannot tell it apart from a list; the first few
# kilobytes can. Named rather than inline so the bound is written down.
HTML_SNIFF_CHARS = 2048


@dataclass(frozen=True)
class ListSpec:
    key: str
    name: str
    url: str
    kind: str          # cidr | ip | host | url
    applies_to: tuple  # indicator kinds this list can answer for
    # How long a copy of this list may be reused. It is per list because the lists do not
    # rotate at the same pace, and one TTL for all of them is a TTL chosen for the slowest:
    # on 2027-01-01 OpenPhish rotated hourly while the cache held a copy for six hours, and
    # 93 of the feed's 252 hosts were missing from a 4.59-hour-old copy. Measured on 25 hosts
    # from the live feed: 4 flagged with that cache, 21 with the copy refreshed.
    ttl_seconds: int = 6 * 3600
    # The shortest interval ever observed between two changes of this list, when one has
    # been observed, so the TTL is a fraction of a real interval rather than a default. For
    # an hourly job this is the hour; for a list that changes irregularly it is a lower
    # bound, and docs/feed-rotation.md says which kind each list is. None means no interval
    # has been observed at all, and a TTL on such a list is a guess with a number in front
    # of it.
    rotation_seconds: int | None = None


LISTS: tuple[ListSpec, ...] = (
    ListSpec("spamhaus_drop", "Spamhaus DROP", "https://www.spamhaus.org/drop/drop.txt",
             "cidr", ("ipv4", "ipv6")),
    # OpenPhish rotates hourly, so a copy is worth revalidating well inside the hour.
    ListSpec("openphish", "OpenPhish community feed", "https://openphish.com/feed.txt",
             "url", ("domain", "url"), ttl_seconds=15 * 60, rotation_seconds=3600),
    # Not a scheduled job: its Last-Modified was 14:03:28Z, then 17:01:52Z - 2h58m24s apart,
    # the only interval ever observed - and it then held for 1h18m. A six-hour TTL against a
    # list that changed twice inside three hours is up to two rotations of staleness, so the
    # TTL is a quarter of the shortest interval observed (40 min), not a measured cadence.
    ListSpec("phishing_army", "Phishing Army blocklist",
             "https://phishing.army/download/phishing_army_blocklist_extended.txt",
             "host", ("domain", "url"), ttl_seconds=40 * 60, rotation_seconds=10704),
    # Measured on 2027-01-01: Last-Modified moved 13:51:49Z -> 16:51:52Z -> 17:51:47Z, a
    # scheduled job on the hour, so the copy is worth revalidating inside the hour like
    # OpenPhish. A six-hour TTL on an hourly list is six rotations of staleness.
    ListSpec("tor_exit", "Tor exit list (torproject.org)",
             "https://check.torproject.org/torbulkexitlist", "ip", ("ipv4", "ipv6"),
             ttl_seconds=15 * 60, rotation_seconds=3600),
    ListSpec("feodo_c2", "Feodo Tracker botnet C2 list",
             "https://feodotracker.abuse.ch/downloads/ipblocklist.txt", "ip", ("ipv4", "ipv6")),
)


def cache_dir() -> str:
    root = os.environ.get("IOCTRACE_CACHE") or os.path.join(
        os.path.expanduser("~"), ".cache", "ioctrace")
    os.makedirs(root, exist_ok=True)
    return root


def _cache_paths(spec: ListSpec) -> tuple[str, str]:
    base = os.path.join(cache_dir(), spec.key)
    return base + ".txt", base + ".json"


def _fetch_list(spec: ListSpec, timeout: int, refresh: bool) -> dict:
    body_path, meta_path = _cache_paths(spec)
    meta = {}
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as fh:
                meta = json.load(fh)
        except Exception:  # noqa: BLE001
            meta = {}
    ttl = spec.ttl_seconds or CACHE_TTL_SECONDS
    fresh = (
        meta.get("fetched_at_epoch") and os.path.exists(body_path)
        and (time.time() - meta["fetched_at_epoch"]) < ttl
    )
    if fresh and not refresh:
        with open(body_path, encoding="utf-8", errors="replace") as fh:
            cached = fh.read()
        # A body cached before this check existed can be an HTML page, and a
        # six-hour cache would keep answering "not listed" from it. A cached body
        # that cannot be a list is refetched rather than trusted.
        if _list_problem(spec, cached) is None:
            return {"text": cached, "meta": meta}

    # These URLs are ours, hard-coded here, not taken from the indicator - so a hop off
    # the host is allowed (OpenPhish's feed lives on raw.githubusercontent.com) while the
    # address check still refuses anything that is not public. The final URL and every hop
    # are kept in the cache metadata, so a list that moved is visible rather than assumed.
    # A stale copy is revalidated rather than refetched: the feed sends Last-Modified, so a 304
    # says the copy is current and the body is kept. Without this, a list whose cadence changes
    # under us is either stale for a TTL or downloaded on every lookup.
    conditional = {}
    if not refresh and os.path.exists(body_path) and meta.get("last_modified"):
        conditional["If-Modified-Since"] = meta["last_modified"]
    resp = get(spec.url, timeout=timeout, max_bytes=32_000_000, allow_cross_host=True,
               headers=conditional or None)
    if resp.status == 304 and os.path.exists(body_path):
        with open(body_path, encoding="utf-8", errors="replace") as fh:
            kept = fh.read()
        if _list_problem(spec, kept) is None:
            meta = dict(meta, fetched_at_epoch=time.time(), revalidated_at=resp.fetched_at)
            with open(meta_path, "w", encoding="utf-8") as fh:
                json.dump(meta, fh)
            return {"text": kept, "meta": meta}
    if resp.status != 200:
        raise RuntimeError(f"{refusal_text(resp)} from {spec.url}")
    if resp.truncated:
        # A list read to a byte bound is not a list: every entry past the cut would
        # be reported as absent. Refusing it is recorded as a failed source, which
        # the row shows, instead of a clean answer nobody can trust.
        raise RuntimeError(
            f"list body larger than {32_000_000} bytes; a partial list is not parsed")
    text = resp.text()
    # Before it is cached, not after: a page written to the cache is reused for
    # six hours, so a block page would keep answering "not listed" long after the
    # one request that produced it.
    problem = _list_problem(spec, text)
    if problem is not None:
        raise RuntimeError(f"{problem} ({resp.final_url or spec.url})")
    with open(body_path, "w", encoding="utf-8") as fh:
        fh.write(text)
    meta = {
        "url": spec.url,
        "final_url": resp.final_url,
        "fetched_at": resp.fetched_at,
        "fetched_at_epoch": time.time(),
        "last_modified": resp.headers.get("last-modified"),
        "bytes": len(resp.body),
        "hops": ["%s -> %s (%s)" % (h["from"], h["to"], h["status"]) for h in resp.hops],
    }
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    return {"text": text, "meta": meta}


def _entries(spec: ListSpec, text: str) -> tuple[set, set]:
    """Return (networks, names). Names are lowercased hosts or IPs."""
    networks: set = set()
    names: set = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        token = line.split()[0].split(";")[0].strip()
        if not token:
            continue
        if spec.kind == "cidr":
            try:
                networks.add(ipaddress.ip_network(token, strict=False))
            except ValueError:
                continue
        elif spec.kind == "ip":
            try:
                ipaddress.ip_address(token)
                names.add(token)
            except ValueError:
                continue
        elif spec.kind == "host":
            names.add(token.lower().lstrip("*.").rstrip("."))
        elif spec.kind == "url":
            try:
                host = urlsplit(token if "://" in token else "http://" + token).hostname
            except ValueError:
                host = None
            if host:
                names.add(host.lower())
    return networks, names


def _list_problem(spec: ListSpec, text: str) -> str | None:
    """Why this body cannot be trusted as a list, or None when it can.

    A blocklist URL answering 200 with an HTML block page, a captcha wall or a
    "this feed has moved" notice parses to zero entries, and a zero-entry list says
    every indicator is absent - a clean-looking answer built on nothing. Both are
    refused as a failed source, which the row shows, instead of being reported as
    "not listed".
    """
    head = text[:HTML_SNIFF_CHARS].lower()
    for marker in ("<!doctype html", "<html", "<head", "<body", "<title"):
        if marker in head:
            return "the body is an HTML page, not a blocklist"
    networks, names = _entries(spec, text)
    if not networks and not names:
        return "the body parsed to 0 entries, so it cannot say an indicator is absent"
    return None


def _match(spec: ListSpec, networks: set, names: set, ind: Indicator) -> str | None:
    if ind.is_ip:
        try:
            addr = ipaddress.ip_address(ind.host)
        except ValueError:
            return None
        if spec.kind == "cidr":
            for network in networks:
                if addr.version == network.version and addr in network:
                    return str(network)
            return None
        return ind.host if ind.host in names else None
    if spec.kind in ("host", "url"):
        host = ind.host.lower()
        if host in names:
            return host
        # The name is canonicalised before it is queried - "www.example.com" becomes
        # "example.com" - so a list that carries only the www form went unmatched. On
        # 2027-01-01 www.1086sss.com was line 26 of the OpenPhish feed and the field said
        # listed: false; the indicator had been stripped to 1086sss.com, and the walk below
        # only ever goes up. Whatever the canonicalisation drops has to be tried back, or
        # the match is one-directional.
        if "www." + host in names:
            return "www." + host
        labels = host.split(".")
        for i in range(1, len(labels) - 1):
            parent = ".".join(labels[i:])
            if parent in names:
                return parent
            if "www." + parent in names:
                return "www." + parent
    return None


def collect(ev: Evidence, ind: Indicator, timeout: int = 30, refresh: bool = False,
            enabled: bool = True) -> None:
    if not enabled:
        ev.not_checked.append("public blocklists were skipped for this run (--no-lists)")
        return
    skipped: list[str] = []
    for spec in LISTS:
        if ind.kind not in spec.applies_to:
            # A list that does not cover this kind of indicator was never read, which is a
            # different fact from reading it and finding the indicator absent. Without this
            # note an IP case showed three list fields and said nothing about the two host
            # lists, so a reader could take their silence for a clean answer - observed on
            # a live run before this was added.
            skipped.append(spec.name)
            continue
        try:
            payload = _fetch_list(spec, timeout, refresh)
            networks, names = _entries(spec, payload["text"])
            matched = _match(spec, networks, names, ind)
            value = {
                "listed": matched is not None,
                "matched": matched,
                "entries": len(networks) + len(names),
                "list_last_modified": payload["meta"].get("last_modified"),
            }
            # A revalidated copy is as current as the moment the list last answered 304, and
            # reporting only the original download made a copy confirmed a second ago read as
            # hours old: measured on 2027-01-02, a tor copy fetched at 18:00:01Z and
            # revalidated at 18:41:52Z still reported 18:00:01Z as its time. Both times are
            # kept - the bytes really are from the fetch - but the answer's age is the
            # revalidation.
            as_of = payload["meta"].get("revalidated_at") or payload["meta"].get("fetched_at")
            if payload["meta"].get("revalidated_at"):
                value["revalidated_at"] = payload["meta"]["revalidated_at"]
            ev.add(f"lists.{spec.key}", value, f"{spec.name} (public download)",
                   payload["meta"].get("final_url") or spec.url, fetched_at=as_of)
        except Exception as exc:  # noqa: BLE001
            ev.fail(f"{spec.name} (public download)", spec.url, exc)
    if skipped:
        ev.not_checked.append(
            "these lists do not cover %s indicators, so they were not read: %s - not reading a list is "
            "not the same as reading it and finding the indicator absent"
            % (ind.kind, ", ".join(skipped)))
