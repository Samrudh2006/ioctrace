"""DNS over HTTPS via Google Public DNS (keyless, JSON, no rate limit for our use)."""

from __future__ import annotations

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get

SOURCE = "Google Public DNS (DoH)"
ENDPOINT = "https://dns.google/resolve"

TYPE_NAMES = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX", 16: "TXT", 28: "AAAA"}


def _query(name: str, rtype: str, timeout: int) -> tuple[dict, str]:
    url = f"{ENDPOINT}?name={name}&type={rtype}"
    resp = get(url, timeout=timeout, headers={"Accept": "application/dns-json"})
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}")
    return resp.json(), url


def _records(payload: dict) -> list[str]:
    return [ans.get("data", "").strip('"') for ans in payload.get("Answer", []) or []]


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if ind.is_ip:
        try:
            ptr_name = ind.host if ":" not in ind.host else ind.host
            import ipaddress

            ptr_name = ipaddress.ip_address(ind.host).reverse_pointer
            payload, url = _query(ptr_name, "PTR", timeout)
            ev.add("dns.ptr", _records(payload), SOURCE, url)
        except Exception as exc:  # noqa: BLE001
            ev.fail(SOURCE, f"{ENDPOINT}?name=ptr", exc)
        return

    if not (ind.is_domain or ind.is_url):
        return

    name = ind.host
    answers: dict[str, list[str]] = {}
    for rtype in ("A", "AAAA", "NS", "MX", "TXT", "CNAME"):
        try:
            payload, url = _query(name, rtype, timeout)
            records = _records(payload)
            answers[rtype] = records
            status = payload.get("Status")
            if rtype == "A":
                ev.add("dns.status", "NOERROR" if status == 0 else f"RCODE{status}", SOURCE, url)
            if records:
                ev.add(f"dns.{rtype.lower()}", records, SOURCE, url)
        except Exception as exc:  # noqa: BLE001
            ev.fail(SOURCE, f"{ENDPOINT}?name={name}&type={rtype}", exc)

    if not answers.get("A") and not answers.get("AAAA"):
        # A negative answer is evidence too, so record it explicitly with its source.
        ev.add("dns.addresses", [], SOURCE, f"{ENDPOINT}?name={name}&type=A")
