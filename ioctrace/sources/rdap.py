"""Registration data over RDAP, via the rdap.org bootstrap (keyless)."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlsplit

from ..evidence import Evidence
from ..indicator import Indicator
from .base import get, refusal_text

SOURCE = "RDAP (rdap.org bootstrap)"
ENDPOINT = "https://rdap.org"

EVENT_KEYS = {
    "registration": "rdap.created",
    "expiration": "rdap.expires",
    "last changed": "rdap.updated",
    "last update of RDAP database": "rdap.database_updated",
}


def _vcard_emails(rows: list) -> list[str]:
    """Every email in a vcardArray, in the shapes registries actually send.

    The common shape is a bare string in the value slot - APNIC, ARIN, Verisign and
    MarkMonitor all send `["email", {}, "text", "abuse@example.net"]`. Reading only a
    list there is why `rdap.abuse_email` never landed on any real indicator: the field
    was collected from a shape no registry sends. A list of strings, and a list of
    property objects with a `value`, are the other two shapes seen in the wild.
    """
    out = []
    for prop in rows or []:
        if not isinstance(prop, list) or len(prop) < 4 or prop[0] != "email":
            continue
        value = prop[3]
        items = value if isinstance(value, list) else [value]
        for item in items:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
            elif isinstance(item, dict) and isinstance(item.get("value"), str) and item["value"].strip():
                out.append(item["value"].strip())
    return out


def _walk_entities(entities: list[dict], roles_wanted: set[str]) -> dict:
    found = {}
    for entity in entities or []:
        roles = set(entity.get("roles") or [])
        vcard = entity.get("vcardArray") or [None, []]
        rows = vcard[1] if len(vcard) > 1 else []
        props = {p[0]: p[3] for p in rows if len(p) >= 4}
        if roles & roles_wanted:
            for role in roles & roles_wanted:
                found.setdefault(role, {})
                if props.get("fn"):
                    found[role]["name"] = props["fn"]
                for item in _vcard_emails(rows):
                    found[role].setdefault("emails", []).append(item)
        if entity.get("entities"):
            nested = _walk_entities(entity["entities"], roles_wanted)
            for key, value in nested.items():
                found.setdefault(key, {}).update(value)
    return found


def _at_bootstrap(url: str) -> bool:
    """Whether this URL is still rdap.org, so a 404 came from the bootstrap rather than a registry."""
    host = (urlsplit(url).hostname or "").lower()
    return host in ("rdap.org", "www.rdap.org")


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if ind.is_hash:
        return
    if ind.host_is_ip:
        url = f"{ENDPOINT}/ip/{ind.host}"
    else:
        url = f"{ENDPOINT}/domain/{ind.host}"
    try:
        # rdap.org exists to forward a query to the registry that answers for the name,
        # so this is the one caller allowed to leave the host it asked. The target still
        # has to be http(s) and a public address.
        resp = get(url, timeout=timeout, headers={"Accept": "application/rdap+json"},
                   allow_cross_host=True, source_key="rdap")
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, url, exc)
        return

    if resp.hops:
        ev.add("rdap.redirect_chain",
               ["%s -> %s (%s)" % (h["from"], h["to"], h["status"]) for h in resp.hops],
               SOURCE, resp.final_url)
    if resp.status == 404:
        # rdap.org is a bootstrap: it forwards a query to the registry that answers for the object.
        # A 404 that never left the bootstrap means it could not name a registry - an answer about
        # our run, not about the indicator - and reading it as "no registration record exists" fired
        # a signal. On 2 January 2001:db8::1 scored 4/100 low with that signal on one run and 0/100
        # no_signal on the next three, decided only by whether the bootstrap answered 404 or failed:
        # one indicator, two verdicts, and nothing in the case said which. "The registry says there
        # is no record" and "we could not ask a registry" are not the same absence.
        if _at_bootstrap(resp.final_url):
            ev.fail(SOURCE, resp.final_url,
                    "the rdap.org bootstrap answered 404 without naming a registry for this object, "
                    "so no registry was asked: that is a non-answer about this run, not a record of "
                    "no registration")
            return
        ev.add("rdap.found", False, SOURCE, resp.final_url)
        return
    if resp.status != 200:
        ev.fail(SOURCE, url, refusal_text(resp))
        return

    try:
        data = resp.json()
    except Exception as exc:  # noqa: BLE001
        ev.fail(SOURCE, resp.final_url, f"unparseable RDAP body: {exc}")
        return

    src_url = resp.final_url
    # Some registries answer 200 with an RDAP error object. Read as data, that says
    # the domain exists and carries no handle, no events and no nameservers - a
    # registered-looking answer built on a "not found". The code decides.
    if not isinstance(data, dict):
        ev.fail(SOURCE, src_url, f"the RDAP body is not a JSON object (it is {type(data).__name__})")
        return
    if data.get("errorCode"):
        code = data["errorCode"]
        title = data.get("title") or ""
        if str(code) == "404":
            # The same distinction as a plain 404 above: an error object that never left the
            # bootstrap is the bootstrap saying it could not name a registry.
            if _at_bootstrap(src_url):
                ev.fail(SOURCE, src_url,
                        "the rdap.org bootstrap answered an RDAP error 404 without naming a registry "
                        "for this object, so no registry was asked: that is a non-answer about this "
                        "run, not a record of no registration")
                return
            ev.add("rdap.found", False, SOURCE, src_url)
            ev.add("rdap.error", f"errorCode {code}" + (f" ({title})" if title else ""), SOURCE, src_url)
            return
        ev.fail(SOURCE, src_url,
                f"RDAP answered 200 with errorCode {code}" + (f" ({title})" if title else ""))
        return
    ev.add("rdap.found", True, SOURCE, src_url)
    ev.add("rdap.handle", data.get("handle"), SOURCE, src_url)

    for event in data.get("events") or []:
        action = (event.get("eventAction") or "").lower()
        key = EVENT_KEYS.get(action)
        if key and event.get("eventDate"):
            ev.add(key, event["eventDate"], SOURCE, src_url)

    statuses = data.get("status") or []
    if statuses:
        ev.add("rdap.status", statuses, SOURCE, src_url)

    if data.get("nameservers"):
        ev.add(
            "rdap.nameservers",
            [ns.get("ldhName", "").lower() for ns in data["nameservers"] if ns.get("ldhName")],
            SOURCE, src_url,
        )

    entities = _walk_entities(data.get("entities") or [], {"registrar", "abuse", "registrant"})
    if entities.get("registrar", {}).get("name"):
        ev.add("rdap.registrar", entities["registrar"]["name"], SOURCE, src_url)
    abuse = entities.get("abuse", {})
    if abuse.get("emails"):
        # Deduplicated, order kept: the same address is often repeated across the
        # registry, the registrar and the technical contact.
        seen, emails = set(), []
        for address in abuse["emails"]:
            if address not in seen:
                seen.add(address)
                emails.append(address)
        ev.add("rdap.abuse_email", emails, SOURCE, src_url)

    created = ev.get("rdap.created")
    if created and not ind.host_is_ip:
        try:
            moment = datetime.fromisoformat(created.replace("Z", "+00:00"))
            age_days = int((datetime.now(timezone.utc) - moment).total_seconds() // 86400)
            # Derived at collection time and stored, so the verdict can be replayed later.
            ev.add("rdap.age_days", age_days, SOURCE, src_url)
        except ValueError:
            pass

    if ind.host_is_ip:
        for key, field in (("name", "rdap.network_name"), ("country", "rdap.country"),
                           ("type", "rdap.network_type")):
            if data.get(key):
                ev.add(field, data[key], SOURCE, src_url)
        if data.get("startAddress") and data.get("endAddress"):
            ev.add("rdap.network_range", f"{data['startAddress']} - {data['endAddress']}",
                   SOURCE, src_url)
