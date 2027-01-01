"""DNS over HTTPS via Google Public DNS (keyless, JSON, no rate limit for our use)."""

from __future__ import annotations

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text

SOURCE = "Google Public DNS (DoH)"
ENDPOINT = "https://dns.google/resolve"

TYPE_NAMES = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX", 16: "TXT", 28: "AAAA"}


STATUS_NAMES = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}


def _query(name: str, rtype: str, timeout: int) -> tuple[dict, str]:
    url = f"{ENDPOINT}?name={name}&type={rtype}"
    resp = get(url, timeout=timeout, headers={"Accept": "application/dns-json"}, source_key="dns")
    if resp.status != 200:
        raise RuntimeError(refusal_text(resp))
    payload = resp.json()
    if not isinstance(payload, dict):
        raise RuntimeError(f"the DNS body is not a JSON object (it is {type(payload).__name__})")
    # 0 is NOERROR and 3 is NXDOMAIN, which is a real answer: this name does not
    # exist. Anything else is the resolver failing, and a failed resolver has no
    # Answer list - read as one, it says the name has no records at all.
    status = payload.get("Status")
    if status not in (0, 3):
        raise RuntimeError(
            f"DNS Status {status} ({STATUS_NAMES.get(status, 'unrecognised')}) for {rtype}, which is not an answer")
    return payload, url


def _records(payload: dict) -> list[str]:
    return [ans.get("data", "").strip('"') for ans in payload.get("Answer", []) or []]


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if ind.host_is_ip:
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
    answered: list[str] = []
    for rtype in ("A", "AAAA", "NS", "MX", "TXT", "CNAME"):
        try:
            payload, url = _query(name, rtype, timeout)
            records = _records(payload)
            answers[rtype] = records
            answered.append(rtype)
            status = payload.get("Status")
            if rtype == "A":
                ev.add("dns.status", STATUS_NAMES.get(status, f"RCODE{status}"), SOURCE, url)
            if records:
                ev.add(f"dns.{rtype.lower()}", records, SOURCE, url)
        except Exception as exc:  # noqa: BLE001
            ev.fail(SOURCE, f"{ENDPOINT}?name={name}&type={rtype}", exc)

    # A negative answer is evidence too, so it is recorded explicitly - but only from
    # a query that actually answered. When the resolver failed for both A and AAAA,
    # "no addresses" is a claim nobody made, and the failures above are the record.
    if answered and not answers.get("A") and not answers.get("AAAA"):
        ev.add("dns.addresses", [], SOURCE, f"{ENDPOINT}?name={name}&type=A")
