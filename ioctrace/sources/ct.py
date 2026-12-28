"""Certificate Transparency history via Cert Spotter's free API (keyless)."""

from __future__ import annotations

from datetime import datetime, timezone

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get

SOURCE = "Cert Spotter (SSLMate) CT API"
ENDPOINT = "https://api.certspotter.com/v1/issuances"


def http_refusal(resp) -> str:
    """A status line plus whatever the source said about it.

    Cert Spotter answers a name it will not search with 403 and a JSON body naming the
    reason ("not_allowed_by_plan ... not beneath an eTLD available for public
    registration"). Reporting only "HTTP 403" left the reader to guess whether the
    request was malformed or the plan was, and the page reported the same bare status.
    """
    text = f"HTTP {resp.status}"
    try:
        body = resp.json()
    except Exception:  # noqa: BLE001 - a body that is not JSON adds nothing
        return text
    if isinstance(body, dict) and (body.get("code") or body.get("message")):
        return f"{text} (code {body.get('code')}: {body.get('message')})"
    return text


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if not (ind.is_domain or ind.is_url):
        return
    url = (f"{ENDPOINT}?domain={ind.host}&include_subdomains=true"
           "&expand=dns_names&expand=issuer")
    try:
        resp = get(url, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, url, exc)
        return
    if resp.status == 429:
        ev.fail(SOURCE, url, "rate limited by the free API (HTTP 429)")
        return
    if resp.status != 200:
        ev.fail(SOURCE, url, http_refusal(resp))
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

    ev.add("ct.issuance_count", len(issuances), SOURCE, resp.final_url)
    if not issuances:
        return

    not_before = [d for d in (_parse(item.get("not_before", "")) for item in issuances) if d]
    if not_before:
        not_before.sort()
        ev.add("ct.earliest", not_before[0].isoformat().replace("+00:00", "Z"), SOURCE, resp.final_url)
        ev.add("ct.latest", not_before[-1].isoformat().replace("+00:00", "Z"), SOURCE, resp.final_url)
        cutoff = datetime.now(timezone.utc).timestamp() - 30 * 86400
        recent = sum(1 for d in not_before if d.timestamp() >= cutoff)
        # Stored as a field so the verdict stays reproducible after the fact.
        ev.add("ct.issuances_last_30d", recent, SOURCE, resp.final_url)

    issuers = sorted({
        (item.get("issuer") or {}).get("name", "")
        for item in issuances if (item.get("issuer") or {}).get("name")
    })
    if issuers:
        ev.add("ct.issuers", issuers, SOURCE, resp.final_url)

    names: list[str] = []
    for item in issuances:
        for name in item.get("dns_names") or []:
            if name not in names:
                names.append(name)
    if names:
        ev.add("ct.dns_names_sample", names[:25], SOURCE, resp.final_url)
        ev.add("ct.distinct_names", len(names), SOURCE, resp.final_url)
