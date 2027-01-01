"""IP geolocation and network ownership from ipwho.is (keyless, no signup)."""

from __future__ import annotations

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text

SOURCE = "ipwho.is"
ENDPOINT = "https://ipwho.is"


def _collect_ip(ev: Evidence, ip: str, label: str, timeout: int) -> None:
    url = f"{ENDPOINT}/{ip}"
    try:
        resp = get(url, timeout=timeout, source_key="geo")
        if resp.status != 200:
            raise RuntimeError(refusal_text(resp))
        data = resp.json()
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, url, exc)
        return
    if not isinstance(data, dict):
        ev.fail(SOURCE, url, f"the geolocation body is not a JSON object (it is {type(data).__name__})")
        return
    if not data.get("success", True):
        ev.fail(SOURCE, url, data.get("message", "lookup failed"))
        return
    # A 200 that carries none of the fields this source exists for leaves the row
    # looking as if geolocation simply had nothing to say. It is a failed source.
    if not any(data.get(key) for key in ("country", "city", "connection", "type")):
        ev.fail(SOURCE, url,
                "the response held none of country, city, connection or type, so nothing was recorded from it")
        return
    if data.get("country"):
        ev.add(f"geo.country{label}", data["country"], SOURCE, url)
    if data.get("city"):
        ev.add(f"geo.city{label}", data["city"], SOURCE, url)
    connection = data.get("connection") or {}
    if connection.get("org") or connection.get("isp"):
        ev.add(f"geo.org{label}", connection.get("org") or connection.get("isp"), SOURCE, url)
    if connection.get("asn"):
        ev.add(f"geo.asn{label}", connection.get("asn"), SOURCE, url)
    if data.get("type"):
        ev.add(f"geo.ip_type{label}", data["type"], SOURCE, url)


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if ind.host_is_ip:
        _collect_ip(ev, ind.host, "", timeout)
        return
    if ind.is_domain or ind.is_url:
        addresses = ev.get("dns.a") or []
        if addresses:
            _collect_ip(ev, addresses[0], "_resolved", timeout)
