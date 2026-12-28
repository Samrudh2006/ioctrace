"""Classify a pasted indicator into one of the kinds the collectors understand."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

HASH_LENGTHS = {32: "md5", 40: "sha1", 64: "sha256"}
_HASH_RE = re.compile(r"^[A-Fa-f0-9]+$")
_LABEL_RE = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$")


class IndicatorError(ValueError):
    """Raised when the input is not an IP, domain, URL or file hash."""


@dataclass(frozen=True)
class Indicator:
    raw: str
    kind: str          # ipv4 | ipv6 | domain | url | md5 | sha1 | sha256
    value: str         # normalized indicator (host for urls, lowercase for domains)
    host: str          # host to resolve / enrich (same as value except for urls)

    @property
    def is_ip(self) -> bool:
        return self.kind in ("ipv4", "ipv6")

    @property
    def is_domain(self) -> bool:
        return self.kind == "domain"

    @property
    def is_hash(self) -> bool:
        return self.kind in ("md5", "sha1", "sha256")

    @property
    def is_url(self) -> bool:
        return self.kind == "url"


def _valid_domain(name: str) -> bool:
    if len(name) > 253 or "." not in name:
        return False
    labels = name.rstrip(".").split(".")
    if len(labels) < 2:
        return False
    if not all(_LABEL_RE.match(label) for label in labels):
        return False
    tld = labels[-1]
    return len(tld) >= 2 and not tld.isdigit()


def classify(raw: str) -> Indicator:
    text = (raw or "").strip().strip("<>\"'")
    if not text:
        raise IndicatorError("empty indicator")
    if len(text) > 2048:
        raise IndicatorError("indicator is too long")

    # URL first: it can carry an IP or a domain inside it.
    if "://" in text:
        parts = urlsplit(text)
        if parts.scheme not in ("http", "https"):
            raise IndicatorError("only http and https URLs are supported")
        if not parts.hostname:
            # A URL with no host is not a scheme problem, and saying it was sent the reader
            # to look at the wrong end of their input.
            raise IndicatorError("the URL has no host to look up")
        host = parts.hostname.strip("[]").lower()
        try:
            ipaddress.ip_address(host)
            kind = "url"
        except ValueError:
            if not _valid_domain(host):
                raise IndicatorError("URL host is not a valid domain or IP")
            kind = "url"
        return Indicator(raw=raw, kind=kind, value=text, host=host)

    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        addr = None
    if addr is not None:
        kind = "ipv4" if addr.version == 4 else "ipv6"
        return Indicator(raw=raw, kind=kind, value=str(addr), host=str(addr))

    if _HASH_RE.match(text) and len(text) in HASH_LENGTHS:
        return Indicator(raw=raw, kind=HASH_LENGTHS[len(text)], value=text.lower(), host="")

    candidate = text.rstrip(".").lower()
    if candidate.startswith("[") and candidate.endswith("]"):
        candidate = candidate[1:-1]
    try:
        addr = ipaddress.ip_address(candidate)
        kind = "ipv4" if addr.version == 4 else "ipv6"
        return Indicator(raw=raw, kind=kind, value=str(addr), host=str(addr))
    except ValueError:
        pass
    if _valid_domain(candidate):
        return Indicator(raw=raw, kind="domain", value=candidate, host=candidate)

    raise IndicatorError(
        "not an IP address, domain, http(s) URL or 32/40/64 character file hash"
    )
