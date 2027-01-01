"""Certificate Transparency history via Cert Spotter's free API (keyless)."""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text
from .blocklists import cache_dir

SOURCE = "Cert Spotter (SSLMate) CT API"
ENDPOINT = "https://api.certspotter.com/v1/issuances"

# The free API rate limits: measured on 31 December, ten runs of cloudflare.com in a row lost
# the CT answer eight times to HTTP 429, which cost seven fields each time. A cached answer
# with its own fetch time is honest where a silent gap is not, so a rate-limited request falls
# back to one, keeps the time it was actually fetched, and says on the evidence that it did.
CACHE_TTL_SECONDS = 6 * 3600


def _cache_path(host: str) -> str:
    digest = hashlib.sha256(host.encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache_dir(), "ct-%s.json" % digest)


def _read_cache(host: str) -> dict | None:
    try:
        with open(_cache_path(host), encoding="utf-8") as handle:
            body = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(body, dict) or not isinstance(body.get("issuances"), list):
        return None
    return body


def _write_cache(host: str, fetched_at: str, url: str, issuances: list) -> None:
    """Best effort: a cache that cannot be written is a slower run, not a failed one."""
    # Seconds, the same shape every evidence field carries, so the cached fetch time is the
    # string a reader compares with, not a microsecond-precision sibling of it.
    moment = _parse(fetched_at)
    if moment is not None:
        fetched_at = moment.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    path = _cache_path(host)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump({"fetched_at": fetched_at, "url": url, "issuances": issuances}, handle)
        os.replace(temporary, path)
    except OSError:
        pass


def _age_seconds(fetched_at: str) -> float | None:
    moment = _parse(fetched_at)
    if moment is None:
        return None
    return (datetime.now(timezone.utc) - moment).total_seconds()


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    # Certificate transparency lists names a certificate was issued for. An address has no
    # issuances, so a url whose host is an address is not asked about here.
    if not (ind.is_domain or ind.is_url) or ind.host_is_ip:
        return
    url = (f"{ENDPOINT}?domain={ind.host}&include_subdomains=true"
           "&expand=dns_names&expand=issuer")
    try:
        resp = get(url, timeout=timeout, source_key="ct")
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, url, exc)
        return
    if resp.status == 429:
        # Not silent: the failure is recorded, and the fields that follow come from the cached
        # answer with the time they were really fetched, so the verdict says which source was
        # incomplete and the reader can see the age of what stood in for it.
        ev.fail(SOURCE, url, "rate limited by the free API (HTTP 429)")
        cached = _read_cache(ind.host)
        age = _age_seconds(cached["fetched_at"]) if cached else None
        if cached and age is not None and age <= CACHE_TTL_SECONDS:
            ev.add("ct.from_cache", {"cached_at": cached["fetched_at"], "age_seconds": int(age)},
                   SOURCE, cached.get("url") or url, cached["fetched_at"])
            _emit(ev, cached["issuances"], cached.get("url") or url, cached["fetched_at"])
        return
    if resp.status != 200:
        ev.fail(SOURCE, url, refusal_text(resp))
        return
    try:
        issuances = resp.json()
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, resp.final_url, f"unparseable CT body: {exc}")
        return

    # A body that is not a list is not an issuance history. Counting its keys and then
    # walking it as rows reported a count of 2 for an error object and then raised
    # inside the collector, which is a crash wearing an answer's clothes.
    if not isinstance(issuances, list):
        detail = ""
        if isinstance(issuances, dict):
            code = issuances.get("code")
            message = issuances.get("message")
            if code or message:
                detail = f" (code {code}: {message})"
        ev.fail(SOURCE, resp.final_url,
                f"the CT body is not a list of issuances{detail}")
        return

    _write_cache(ind.host, resp.fetched_at, resp.final_url, issuances)
    _emit(ev, issuances, resp.final_url, None)


def _emit(ev: Evidence, issuances: list, source_url: str, fetched_at: str | None) -> None:
    """Every CT field, from a fresh answer or from the cache with its original fetch time."""
    ev.add("ct.issuance_count", len(issuances), SOURCE, source_url, fetched_at)
    if not issuances:
        return

    not_before = [d for d in (_parse(item.get("not_before", "")) for item in issuances) if d]
    if not_before:
        not_before.sort()
        ev.add("ct.earliest", not_before[0].isoformat().replace("+00:00", "Z"), SOURCE, source_url, fetched_at)
        ev.add("ct.latest", not_before[-1].isoformat().replace("+00:00", "Z"), SOURCE, source_url, fetched_at)
        cutoff = datetime.now(timezone.utc).timestamp() - 30 * 86400
        recent = sum(1 for d in not_before if d.timestamp() >= cutoff)
        # Stored as a field so the verdict stays reproducible after the fact.
        ev.add("ct.issuances_last_30d", recent, SOURCE, source_url, fetched_at)

    issuers = sorted({
        (item.get("issuer") or {}).get("name", "")
        for item in issuances if (item.get("issuer") or {}).get("name")
    })
    if issuers:
        ev.add("ct.issuers", issuers, SOURCE, source_url, fetched_at)

    names: list[str] = []
    for item in issuances:
        for name in item.get("dns_names") or []:
            if name not in names:
                names.append(name)
    if names:
        ev.add("ct.dns_names_sample", names[:25], SOURCE, source_url, fetched_at)
        ev.add("ct.distinct_names", len(names), SOURCE, source_url, fetched_at)
