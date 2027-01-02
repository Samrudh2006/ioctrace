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


BASE_REFUSAL = "not an IP address, domain, http(s) URL or 32/40/64 character file hash"
BRACKET_URL_REFUSAL = ("the URL has one square bracket missing around its address; "
                       "paste it with both, like http://[2001:db8::1]/")
_HEX_RE = re.compile(r"^[A-Fa-f0-9]+$")


def _bracket_gap(text: str) -> bool:
    """True when a URL's authority has one square bracket and not the other.

    Only the authority counts: a bracket in a path is just a character, and calling that
    a missing bracket would be the same guess in the other direction.
    """
    rest = text.split("://", 1)[1]
    cut = len(rest)
    for index, char in enumerate(rest):
        if char in "/?#":
            cut = index
            break
    authority = rest[:cut]
    return ("[" in authority) != ("]" in authority)


def refusal_hint(text: str) -> str:
    """What to do about it, when the input is a near miss this tool can name.

    "not an IP address, domain, http(s) URL or 32/40/64 character file hash" is true
    of `example.com/login` and of `bücher.example`, and neither reader learns what to
    paste instead. A hint is only ever added when the shape is recognised, so the
    sentence never guesses.
    """
    # A bracketed address with one bracket missing is how it arrives when a copy of a URL
    # stopped short. It used to fall through to the host-and-port hint, which named a port
    # that is not in the input.
    if text.startswith("[") != text.endswith("]"):
        inner = text[1:] if text.startswith("[") else text[:-1]
        try:
            ipaddress.ip_address(inner)
            return (" - that is an address with one square bracket missing; paste it with "
                    "both brackets or neither")
        except ValueError:
            pass
    if re.search(r"[^\x00-\x7F]", text) and "." in text:
        return (" - that is an internationalised name; this tool queries ASCII names, so "
                "paste the punycode form (it starts with xn--)")
    if _HEX_RE.match(text) and len(text) in (31, 33, 39, 41, 63, 65):
        return (" - that is %d hexadecimal characters; a file hash is 32 (MD5), 40 (SHA-1) "
                "or 64 (SHA-256)" % len(text))
    # The DNS limits are why a name like this is not a name, and the refusal used to say
    # only that it was not one of the four kinds: true, and nothing to act on.
    if "." in text:
        name = text.rstrip(".")
        if any(len(label) > 63 for label in name.split(".")):
            return (" - that name has a label longer than 63 characters; DNS does not allow "
                    "one, so it is not a name this tool can query")
        if len(name) > 253:
            return " - that name is longer than the 253 characters DNS allows"
    if re.match(r"^[^\s/]+\.[^\s/]+/\S*$", text):
        return " - that looks like a host and a path with no scheme; add http:// or https:// in front"
    if re.search(r"%[^\s]+$", text):
        return (" - that is an address with a zone or interface suffix; drop the % and what "
                "follows it, and paste the address on its own")
    if re.match(r"^\S+:\d{1,5}$", text):
        return " - that is a host and a port; paste the host on its own"
    return ""


@dataclass(frozen=True)
class Indicator:
    raw: str
    kind: str          # ipv4 | ipv6 | domain | url | md5 | sha1 | sha256
    value: str         # normalized indicator (host for urls, lowercase for domains)
    host: str          # host to resolve / enrich (same as value except for urls)
    # What was typed, when normalisation changed it: "www.example.com" for a name whose
    # host became "example.com". The page keeps the same field for the same reason - a
    # report must not give back a different name from the one the file carried silently.
    as_typed: str | None = None
    # What the host is, when the indicator is a url: "ipv4", "ipv6" or "domain". A url keeps
    # kind="url" because that is what the reader pasted, but every collector that asks a registry,
    # a resolver or an ASN service needs to know whether the host is an address or a name. The page
    # has branched on the host since it was written (collect.js: isIp(ind.host) ? "/ip/" :
    # "/domain/"); the command line branched on the indicator's kind, so http://1.1.1.1/ asked
    # rdap.org for a DOMAIN called 1.1.1.1, got a 404, and scored LOW with "no registration record
    # exists for the name" on a resolver that is up.
    host_kind: str = ""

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

    @property
    def host_is_ip(self) -> bool:
        """Whether the thing to look up is an address, whichever way the reader wrote it."""
        return self.kind in ("ipv4", "ipv6") or self.host_kind in ("ipv4", "ipv6")


# A token that ends in one of these is a file name in the log, not a domain somebody registered.
# Without the list the command line called `app.log` and `bundle.js` domains and queried them, while
# the page set them aside - and the README says such names are not treated as indicators, which was
# true of one of the two front doors. Kept identical to FILE_EXTENSIONS in extract.js;
# scripts/check_token_parity.py compares the two lists as well as the answers they produce.
FILE_EXTENSIONS = (
    "log txt json jsonl ndjson js mjs cjs ts jsx tsx html htm xhtml css scss png jpg jpeg gif svg webp "
    "ico bmp tif tiff pdf doc docx xls xlsx ppt pptx csv tsv md rst py pyc pyo rb go rs java class jar "
    "war sh bash zsh fish ps1 bat cmd exe dll so dylib sys tmp temp bak old orig swp yml yaml xml ini "
    "conf cfg toml env properties zip gz tgz tar bz2 xz zst 7z rar mp3 mp4 mov avi mkv wav ogg flac "
    "woff woff2 ttf otf eot map lock pkg deb rpm iso img bin dat db sqlite sql pem crt key cer p12 pfx "
    "asc sig gpg part crdownload download"
).split()


def _valid_domain(name: str) -> bool:
    if len(name) > 253 or "." not in name:
        return False
    labels = name.rstrip(".").split(".")
    if len(labels) < 2:
        return False
    if not all(_LABEL_RE.match(label) for label in labels):
        return False
    tld = labels[-1]
    if tld.lower() in FILE_EXTENSIONS:
        return False
    return len(tld) >= 2 and not tld.isdigit()


def classify(raw: str) -> Indicator:
    text = (raw or "").strip().strip("<>\"'")
    if not text:
        raise IndicatorError("empty indicator")
    if len(text) > 2048:
        raise IndicatorError("indicator is too long")

    # URL first: it can carry an IP or a domain inside it.
    if "://" in text:
        # urlsplit raises ValueError on a bracketed netloc that is not an address, and a
        # defanged indicator pasted from a ticket - hxxp://evil[.]example - is exactly that.
        # It reached the reader as a Python traceback while the page refused it in words.
        try:
            parts = urlsplit(text)
        except ValueError:
            # One bracket around the address is its own wrong problem: the host is right
            # there, so "no host to look up" sends the reader looking for something that
            # is not missing.
            raise IndicatorError(BRACKET_URL_REFUSAL if _bracket_gap(text)
                                 else "the URL has no host to look up") from None
        if parts.scheme not in ("http", "https"):
            raise IndicatorError("only http and https URLs are supported")
        if not parts.hostname:
            # A URL with no host is not a scheme problem, and saying it was sent the reader
            # to look at the wrong end of their input.
            raise IndicatorError("the URL has no host to look up")
        host = parts.hostname.strip("[]").lower()
        host_kind = "domain"
        try:
            address = ipaddress.ip_address(host)
            host_kind = "ipv4" if address.version == 4 else "ipv6"
            host = str(address)
        except ValueError:
            if not _valid_domain(host):
                raise IndicatorError("URL host is not a valid domain or IP")
        return Indicator(raw=raw, kind="url", value=text, host=host, host_kind=host_kind)

    # An address with a zone suffix is an address on one machine, not something a
    # registry or resolver can answer for. Python parses `fe80::1%eth0` happily, so
    # without this the command line queried RDAP for a name no registry has, while the
    # page refused it: two answers for one input.
    if "%" in text:
        head = text.split("%", 1)[0]
        # IndicatorError is a ValueError, so the refusal is decided outside the try:
        # raised inside it, it was caught by the except and the address was accepted.
        zone_address = False
        try:
            zone_address = ipaddress.ip_address(head).version == 6
        except ValueError:
            zone_address = False
        if zone_address:
            raise IndicatorError(BASE_REFUSAL + refusal_hint(text))

    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        addr = None
    if addr is not None:
        # An IPv4 address written in IPv6 form is the IPv4 address: the page reads it as that and
        # queries 8.8.8.8, and the command line used to keep ::ffff:808:808 and ask RDAP for it -
        # two answers for one input, and the README states the page's.
        if getattr(addr, "ipv4_mapped", None) is not None:
            return Indicator(raw=raw, kind="ipv4", value=str(addr.ipv4_mapped), host=str(addr.ipv4_mapped))
        kind = "ipv4" if addr.version == 4 else "ipv6"
        return Indicator(raw=raw, kind=kind, value=str(addr), host=str(addr))

    if _HASH_RE.match(text) and len(text) in HASH_LENGTHS:
        return Indicator(raw=raw, kind=HASH_LENGTHS[len(text)], value=text.lower(), host="")

    candidate = text.rstrip(".").lower()
    if candidate.startswith("[") and candidate.endswith("]"):
        candidate = candidate[1:-1]
    try:
        addr = ipaddress.ip_address(candidate)
        if getattr(addr, "ipv4_mapped", None) is not None:
            return Indicator(raw=raw, kind="ipv4", value=str(addr.ipv4_mapped), host=str(addr.ipv4_mapped))
        kind = "ipv4" if addr.version == 4 else "ipv6"
        return Indicator(raw=raw, kind=kind, value=str(addr), host=str(addr))
    except ValueError:
        pass
    if _valid_domain(candidate):
        # The page drops a leading "www." before it queries a name, on the ground that a
        # name's reputation belongs to the registrable name. The command line kept it, so
        # the same input was two different indicators on the two surfaces.
        as_typed = None
        if candidate.startswith("www."):
            as_typed, candidate = candidate, candidate[4:]
        if _valid_domain(candidate):
            return Indicator(raw=raw, kind="domain", value=candidate, host=candidate, as_typed=as_typed)
        return Indicator(raw=raw, kind="domain", value=candidate, host=candidate, as_typed=as_typed)

    raise IndicatorError(BASE_REFUSAL + refusal_hint(text))
