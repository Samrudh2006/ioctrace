"""Small HTTP helper shared by the collectors (standard library only)."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import ssl
import urllib.error
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field as dc_field

from .. import __version__
from ..evidence import utc_now

USER_AGENT = f"ioctrace/{__version__} (+https://github.com/Samrudh2006/ioctrace)"
DEFAULT_TIMEOUT = 20
# A free source answering 429 is not down, it is saying "not so fast". The page retries
# once after a 1.5 s pause (collect.js jsonFetch); the command line did not, so the same
# indicator in the same minute could carry a field in the browser and a source error
# here. A refusal is a fast response, so the retry is sized to fit inside the caller's
# own timeout rather than a longer collector deadline, so it happens only when the
# refusal arrived within the first half of that timeout, and the second attempt gets what
# is left after the pause. The worst case request time is therefore unchanged, and an
# 8 s collector deadline still holds.
RETRY_STATUSES = (429, 503)
RETRY_PAUSE = 1.5
MIN_RETRY_SECONDS = 1.0
# How many redirects one request may follow. Low on purpose: a chain longer than this
# is a chain, and the case file says so instead of walking it.
MAX_REDIRECTS = 5
REDIRECT_STATUSES = (301, 302, 303, 307, 308)


class FetchRefused(Exception):
    """A request this tool will not make.

    Wrong scheme, an address that is not public, or a hop off the host the request was
    made about. Refusing is recorded as a source error carrying the reason and the hop
    chain, never as an empty answer: "we did not ask" and "the answer was empty" are
    different facts about a host.
    """

    def __init__(self, message: str, hops: list | None = None):
        super().__init__(message)
        self.hops = hops or []


def refusal_text(resp) -> str:
    """A status line plus whatever the source said about it.

    A bare "HTTP 403" says a source refused and nothing about why. Cert Spotter answers
    a name it will not search with a JSON body naming the reason ("not_allowed_by_plan
    ... not beneath an eTLD available for public registration"), and that body is the
    difference between a reader checking their input and a reader checking the plan. The
    page keeps the same text, from its own fetch layer, so a case file made in the
    browser and one made on the command line describe a refusal in the same words.

    Only a JSON body's own code and message are used: an HTML error page adds noise, not
    information, and the evidence bundle cuts anything long and says that it did.
    """
    text = f"HTTP {resp.status}"
    try:
        body = resp.json()
    except Exception:  # noqa: BLE001 - a body that is not JSON adds nothing
        return text
    if isinstance(body, dict) and (body.get("code") or body.get("message")):
        return f"{text} (code {body.get('code')}: {body.get('message')})"
    return text


def addresses(host: str, port: int) -> list:
    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    return [info[4][0] for info in infos]


def origin(url: str) -> tuple:
    """(host, port) - the service, not just the name. A redirect to another port on the
    same name reaches a different service and is a different decision."""
    parts = urllib.parse.urlsplit(url)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return ((parts.hostname or "").lower(), port)


def check_target(url: str, allow_private: bool = False) -> None:
    """Refuse anything that is not an http(s) URL to a public address.

    The host is not the thing being connected to: a public name can resolve to
    169.254.169.254 or to 127.0.0.1, and a check on the name passes that. So every
    address the name resolves to is checked, and one private answer is enough to refuse.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise FetchRefused("refused: %s is not an http(s) URL" % url)
    host = parts.hostname
    if not host:
        raise FetchRefused("refused: %s has no host" % url)
    if allow_private:
        return
    port = parts.port or (443 if parts.scheme == "https" else 80)
    for address in addresses(host, port):
        try:
            ip = ipaddress.ip_address(address.split("%")[0])
        except ValueError:
            raise FetchRefused("refused: %s resolved to %r, which is not an address" % (host, address))
        if not ip.is_global:
            raise FetchRefused(
                "refused: %s resolves to %s, which is not a public address "
                "(private, loopback, link-local, carrier-grade NAT or the metadata range)"
                % (host, address))


class _PolicyRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only where this tool has decided it may go, and record it."""

    def __init__(self, start_url: str, allow_cross_host: bool, allow_private: bool):
        super().__init__()
        self.origin = origin(start_url)
        self.allow_cross_host = allow_cross_host
        self.allow_private = allow_private
        self.hops: list = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urljoin(req.full_url, newurl)
        self.hops.append({"from": req.full_url, "status": code, "to": target})
        if len(self.hops) > MAX_REDIRECTS:
            raise FetchRefused(
                "refused: more than %d redirects; the last was to %s, which reads as a loop"
                % (MAX_REDIRECTS, target), self.hops)
        check_target(target, self.allow_private)
        if not self.allow_cross_host and origin(target) != self.origin:
            raise FetchRefused(
                "refused: %s redirected to %s, which is not the host it was asked about"
                % (req.full_url, target), self.hops)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@dataclass
class Response:
    url: str
    final_url: str
    status: int
    headers: dict
    body: bytes
    fetched_at: str
    # A body larger than max_bytes is cut. The cut is reported rather than left to
    # look like the whole answer: a blocklist parsed from a partial body turns a
    # listed indicator into "not listed", which is the worst answer this tool can
    # give. Callers that parse a list must refuse a truncated body.
    truncated: bool = False
    # Every redirect this request followed, in order: from, the status, and to. A
    # chain is something the case file names, not something final_url hints at.
    hops: list = dc_field(default_factory=list)
    # The status of the first attempt when this response is the retry of a 429 or 503.
    # 0 means no retry happened.
    retried_after: int = 0
    # Why a 429 or 503 was not retried. Empty when it was not a retryable status.
    not_retried: str = ""

    def decoded(self) -> tuple[str, str, int]:
        """(text, encoding used, characters that could not be decoded).

        The body is decoded with the charset the response declares, because a page
        served as ISO-8859-1 read as UTF-8 turns every accented character into a
        replacement and a title recorded from it is not the title the page shows.
        Undecodable bytes are counted rather than swallowed, so a caller can say the
        text it read is not quite what was sent.
        """
        charset = ""
        content_type = self.headers.get("content-type", "") or ""
        match = re.search(r"charset\s*=\s*\"?([\w.:-]+)", content_type, re.I)
        if match:
            charset = match.group(1).strip().lower()
        encoding = charset or "utf-8"
        try:
            text = self.body.decode(encoding, "replace")
        except LookupError:
            encoding = "utf-8"
            text = self.body.decode("utf-8", "replace")
        return text, encoding, text.count("\ufffd")

    def text(self) -> str:
        return self.decoded()[0]

    def json(self):
        return json.loads(self.text())


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def _once(url: str, timeout: float, headers: dict | None, method: str, max_bytes: int,
          allow_cross_host: bool, allow_private: bool) -> Response:
    """One attempt. HTTP error statuses are returned, not raised."""
    check_target(url, allow_private)
    policy = _PolicyRedirect(url, allow_cross_host, allow_private)
    opener = urllib.request.build_opener(
        policy, urllib.request.HTTPSHandler(context=_ssl_context()))
    req = urllib.request.Request(url, method=method)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "*/*")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(max_bytes + 1) if method != "HEAD" else b""
            truncated = len(body) > max_bytes
            if truncated:
                body = body[:max_bytes]
            return Response(url=url, final_url=resp.geturl(), status=resp.status,
                            headers={k.lower(): v for k, v in resp.headers.items()},
                            body=body, fetched_at=utc_now(), truncated=truncated,
                            hops=policy.hops)
    except urllib.error.HTTPError as exc:
        # urllib raises its own "infinite loop" error when a chain revisits a URL. That is
        # a loop, and it must read as one rather than as a host that answered 302.
        if exc.code in REDIRECT_STATUSES and len(policy.hops) >= MAX_REDIRECTS:
            raise FetchRefused(
                "refused: more than %d redirects; the chain reads as a loop (last: %s)"
                % (MAX_REDIRECTS, policy.hops[-1]["to"]), policy.hops)
        body = b""
        truncated = False
        try:
            body = exc.read(max_bytes + 1)
            truncated = len(body) > max_bytes
            if truncated:
                body = body[:max_bytes]
        except Exception:  # noqa: BLE001 - the status is the useful part
            pass
        return Response(url=url, final_url=getattr(exc, "url", url), status=exc.code,
                        headers={k.lower(): v for k, v in (exc.headers or {}).items()},
                        body=body, fetched_at=utc_now(), truncated=truncated, hops=policy.hops)


def get(url: str, timeout: int = DEFAULT_TIMEOUT, headers: dict | None = None,
        method: str = "GET", max_bytes: int = 4_000_000,
        allow_cross_host: bool = False, allow_private: bool = False) -> Response:
    """Fetch a URL, retrying a throttled source once. HTTP error statuses are returned.

    Redirects are followed only where this tool has decided they may go: http(s) only,
    a public address only, and - unless the caller says otherwise - the same host the
    request was made about. Every hop is recorded on the Response. A refusal raises
    FetchRefused, which the collectors record as a source error with its reason and the
    chain, because "we would not ask" must not look like "the answer was empty".

    A 429 or 503 is retried once after a pause, inside the caller's own timeout: see the
    constants above. A refusal that arrives too late to leave room for the pause and a
    second attempt is reported as the answer, with the reason kept on the response, so a
    reader can tell a source that refused from one that refused and was asked again.

    `allow_cross_host` exists for rdap.org, whose whole purpose is to forward a query to
    the registry that answers for the name. `allow_private` exists for the tests, which
    run against a loopback server; no collector passes it.
    """
    started = time.monotonic()
    first = _once(url, timeout, headers, method, max_bytes, allow_cross_host, allow_private)
    if first.status not in RETRY_STATUSES:
        return first
    elapsed = time.monotonic() - started
    left = float(timeout) - elapsed - RETRY_PAUSE
    if elapsed > float(timeout) / 2 or left < MIN_RETRY_SECONDS:
        first.not_retried = (
            "the refusal came back after %.1f s of a %d s request, so a %.1f s pause and a "
            "second attempt would not fit; it is reported as the source's answer rather than "
            "asking again" % (elapsed, timeout, RETRY_PAUSE))
        return first
    time.sleep(RETRY_PAUSE)
    second = _once(url, left, headers, method, max_bytes, allow_cross_host, allow_private)
    second.retried_after = first.status
    return second
