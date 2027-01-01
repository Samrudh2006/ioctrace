"""What the host itself serves: TLS certificate facts and HTTP response headers."""

from __future__ import annotations

import re
import socket
import ssl

from ..evidence import Evidence
from ..indicator import Indicator
from .base import FetchRefused, check_target, get

TLS_SOURCE = "Direct TLS handshake (socket)"
HTTP_SOURCE = "Direct HTTP request (socket)"

TECH_HINTS = {
    "x-vercel-id": "Vercel",
    "x-github-request-id": "GitHub Pages",
    "cf-ray": "Cloudflare",
    "x-amz-cf-id": "Amazon CloudFront",
    "x-served-by": "Fastly",
    "x-powered-by": None,
}
COOKIE_HINTS = {
    "PHPSESSID": "PHP",
    "JSESSIONID": "Java",
    "ASP.NET_SessionId": "ASP.NET",
    "_shopify_s": "Shopify",
    "wp-settings": "WordPress",
    "__cf_bm": "Cloudflare",
}
GENERATOR_RE = re.compile(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)', re.I)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _name(sequence) -> str:
    """Flatten an ssl certificate name field: ((('CN', 'x'),), (('O', 'y'),))."""
    parts: list[str] = []
    for rdn in sequence or []:
        for item in rdn:
            if isinstance(item, tuple) and len(item) == 2:
                parts.append(f"{item[0]}={item[1]}")
    return ", ".join(parts)


def _tls(ev: Evidence, host: str, timeout: int) -> None:
    context = ssl.create_default_context()
    try:
        # The indicator is hostile by definition: a name that resolves to 127.0.0.1 or to
        # the metadata address would have this tool connect to something on the analyst's
        # own machine. Refused before the socket is opened, and recorded as a refusal.
        check_target("https://%s/" % host, allow_private=False)
    except FetchRefused as exc:
        ev.fail(TLS_SOURCE, f"socket://{host}:443", exc)
        return
    try:
        with socket.create_connection((host, 443), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                cert = tls.getpeercert()
                ev.add("tls.verified", True, TLS_SOURCE, f"socket://{host}:443")
                ev.add("tls.protocol", tls.version(), TLS_SOURCE, f"socket://{host}:443")
    except ssl.SSLCertVerificationError as exc:
        ev.add("tls.verified", False, TLS_SOURCE, f"socket://{host}:443")
        ev.add("tls.error", exc.verify_message or str(exc), TLS_SOURCE, f"socket://{host}:443")
        return
    except Exception as exc:  # noqa: BLE001
        ev.fail(TLS_SOURCE, f"socket://{host}:443", exc)
        return

    issuer = _name(cert.get("issuer"))
    subject = _name(cert.get("subject"))
    if issuer:
        ev.add("tls.issuer", issuer, TLS_SOURCE, f"socket://{host}:443")
    if subject:
        ev.add("tls.subject", subject, TLS_SOURCE, f"socket://{host}:443")
    if cert.get("notBefore"):
        ev.add("tls.not_before", cert["notBefore"], TLS_SOURCE, f"socket://{host}:443")
    if cert.get("notAfter"):
        ev.add("tls.not_after", cert["notAfter"], TLS_SOURCE, f"socket://{host}:443")
    san = [value for kind, value in cert.get("subjectAltName", []) if kind == "DNS"]
    if san:
        ev.add("tls.san_count", len(san), TLS_SOURCE, f"socket://{host}:443")
        ev.add("tls.san_sample", san[:10], TLS_SOURCE, f"socket://{host}:443")


def _http(ev: Evidence, host: str, timeout: int) -> None:
    url = f"https://{host}/"
    try:
        resp = get(url, timeout=timeout, max_bytes=200_000,
                   headers={"Accept": "text/html,application/xhtml+xml"}, source_key="tls_http")
    except Exception as exc:  # noqa: BLE001
        ev.fail(HTTP_SOURCE, url, exc)
        return
    ev.add("web.http_status", resp.status, HTTP_SOURCE, resp.final_url)
    if resp.final_url != url:
        ev.add("web.final_url", resp.final_url, HTTP_SOURCE, resp.final_url)
    if resp.hops:
        # A chain is named, not hinted at. This collector may not leave the host it was
        # asked about, so a hop here is the same host (an http -> https upgrade, a
        # trailing-slash move) and the case file still says so.
        ev.add("web.redirect_chain",
               ["%s -> %s (%s)" % (h["from"], h["to"], h["status"]) for h in resp.hops],
               HTTP_SOURCE, resp.final_url)
    headers = resp.headers
    for header, key in (("server", "web.server"), ("x-powered-by", "web.powered_by"),
                        ("content-type", "web.content_type"),
                        ("www-authenticate", "web.auth_challenge")):
        if headers.get(header):
            ev.add(key, headers[header], HTTP_SOURCE, resp.final_url)

    tech: list[str] = []
    for header, label in TECH_HINTS.items():
        if header in headers and label:
            tech.append(label)
    if headers.get("x-powered-by"):
        tech.append(headers["x-powered-by"].split(",")[0].strip())
    cookie_header = headers.get("set-cookie", "")
    for marker, label in COOKIE_HINTS.items():
        if marker in cookie_header:
            tech.append(label)
    if headers.get("strict-transport-security"):
        ev.add("web.hsts", headers["strict-transport-security"], HTTP_SOURCE, resp.final_url)

    # The page is read to 200,000 bytes. A cut body is named, because a tech or a
    # title that is missing from the part that was read is not the same finding as
    # one that is not on the page.
    if resp.truncated:
        ev.add("web.body_truncated", True, HTTP_SOURCE, resp.final_url)
    # The body is decoded with the charset the response declares, and anything it
    # could not decode is counted: a title or a generator read through a wrong
    # encoding is not what the page says, and that has to be visible in the file.
    body, encoding, undecodable = resp.decoded()
    if encoding not in ("utf-8", "ascii"):
        ev.add("web.body_charset", encoding, HTTP_SOURCE, resp.final_url)
    if undecodable:
        ev.add("web.body_undecodable", undecodable, HTTP_SOURCE, resp.final_url)
    generator = GENERATOR_RE.search(body)
    if generator:
        tech.append(generator.group(1).strip())
    title = TITLE_RE.search(body)
    if title:
        text = re.sub(r"\s+", " ", title.group(1)).strip()
        ev.add("web.title", text if len(text) <= 200 else text[:199] + "\u2026",
               HTTP_SOURCE, resp.final_url)
    if tech:
        seen: list[str] = []
        for item in tech:
            if item and item not in seen:
                seen.append(item)
        ev.add("web.tech", seen, HTTP_SOURCE, resp.final_url)


def collect(ev: Evidence, ind: Indicator, timeout: int = 20) -> None:
    if not (ind.is_domain or ind.is_url):
        return
    _tls(ev, ind.host, timeout)
    _http(ev, ind.host, timeout)
