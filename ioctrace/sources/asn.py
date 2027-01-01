"""ASN and prefix via Team Cymru's DNS service, queried over DoH (keyless)."""

from __future__ import annotations

import ipaddress

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text

SOURCE = "Team Cymru IP-to-ASN (DNS)"
ENDPOINT = "https://dns.google/resolve"


def _txt(name: str, timeout: int) -> tuple[list[str], str]:
    url = f"{ENDPOINT}?name={name}&type=TXT"
    resp = get(url, timeout=timeout, headers={"Accept": "application/dns-json"}, source_key="asn")
    if resp.status != 200:
        raise RuntimeError(refusal_text(resp))
    payload = resp.json()
    if not isinstance(payload, dict):
        raise RuntimeError(f"the DNS body is not a JSON object (it is {type(payload).__name__})")
    # Status 0 is NOERROR and 3 is NXDOMAIN, which is a real answer: no such name.
    # Anything else - 2 SERVFAIL, 5 REFUSED - is the resolver failing, and read as an
    # empty Answer list it would look like "this address has no ASN".
    status = payload.get("Status")
    if status not in (0, 3):
        raise RuntimeError(f"DNS Status {status} from {ENDPOINT}, which is not an answer")
    return [ans.get("data", "").strip('"') for ans in payload.get("Answer", []) or []], url


def _lookup(ev: Evidence, ip: str, timeout: int) -> None:
    addr = ipaddress.ip_address(ip)
    if addr.version == 6:
        reversed_name = addr.reverse_pointer.replace(".ip6.arpa", "")
        query = f"{reversed_name}.origin6.asn.cymru.com"
    else:
        query = f"{addr.reverse_pointer.replace('.in-addr.arpa','')}.origin.asn.cymru.com"
    try:
        answers, url = _txt(query, timeout)
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, f"{ENDPOINT}?name={query}&type=TXT", exc)
        return
    if not answers:
        ev.add("asn.number", None, SOURCE, url)
        return
    parts = [p.strip() for p in answers[0].split("|")]
    if len(parts) >= 5:
        ev.add("asn.number", int(parts[0].split()[0]) if parts[0].split() else None, SOURCE, url)
        ev.add("asn.prefix", parts[1], SOURCE, url)
        ev.add("asn.country", parts[2], SOURCE, url)
        ev.add("asn.registry", parts[3], SOURCE, url)
        ev.add("asn.allocated", parts[4], SOURCE, url)
    asn = ev.get("asn.number")
    if asn:
        try:
            name_answers, name_url = _txt(f"AS{asn}.asn.cymru.com", timeout)
            if name_answers:
                name_parts = [p.strip() for p in name_answers[0].split("|")]
                if len(name_parts) >= 5:
                    ev.add("asn.name", name_parts[4], SOURCE, name_url)
        except Exception as exc:  # noqa: BLE001
            ev.fail(SOURCE, f"{ENDPOINT}?name=AS{asn}.asn.cymru.com&type=TXT", exc)


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if ind.host_is_ip:
        _lookup(ev, ind.host, timeout)
        return
    if ind.is_domain or ind.is_url:
        addresses = ev.get("dns.a") or []
        if addresses:
            _lookup(ev, addresses[0], timeout)
