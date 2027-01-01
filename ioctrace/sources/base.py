"""Small HTTP helper shared by the collectors (standard library only)."""

from __future__ import annotations

import functools
import ipaddress
import json
import os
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


_SUFFIX_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "public_suffixes.txt")


@functools.lru_cache(maxsize=1)
def _multi_label_suffixes() -> frozenset:
    """The multi-label public suffixes, from the snapshot committed beside this module.

    Read from a file rather than fetched: a redirect decision must not depend on a
    network call that can fail, and a boundary that changes when a URL changes is not a
    boundary. Single-label TLDs are handled in code, so 'com' is not in the file.
    """
    try:
        with open(_SUFFIX_FILE, encoding="utf-8") as handle:
            return frozenset(line.strip().lower() for line in handle
                             if line.strip() and not line.startswith("#"))
    except OSError:
        # A missing snapshot must not open the boundary, and must not close every hop
        # either: with no file, only the single-label rule applies, which is the
        # narrower reading and is what a fresh checkout gets before the file is read.
        return frozenset()


def registrable(host: str) -> str:
    """The registrable name of a host, or "" when the host is itself a public suffix.

    The last label plus the longest suffix the snapshot knows: 'a.b.example.co.uk' ->
    'example.co.uk', 'co.uk' -> '', 'example.com' -> 'example.com'. This is what keeps
    'evil-example.com' and 'example.com.evil.net' out of a rule written for 'example.com'
    and 'www.example.com', which a suffix match gets wrong in both directions.
    """
    name = (host or "").strip(".").lower()
    if not name:
        return ""
    labels = name.split(".")
    if len(labels) < 2:
        return ""
    suffixes = _multi_label_suffixes()
    if not suffixes:
        # No snapshot, no answer: an unknown registrable name is not a reason to allow a
        # hop, so the caller refuses the parent direction and keeps the subdomain one.
        return ""
    for start in range(len(labels) - 1):
        candidate = ".".join(labels[start:])
        if candidate in suffixes:
            # The candidate is a public suffix; the registrable name is one label above
            # it, and there is none when the host is the suffix itself.
            return ".".join(labels[start - 1:]) if start >= 1 else ""
    return ".".join(labels[-2:])


def may_follow_redirect(start_url: str, target_url: str) -> bool:
    """Whether a redirect from one URL to another may be followed.

    The question is not "is this the same string" but "is this the same site": a host
    that redirects to a subdomain of itself, or to its own registrable name, has not left
    the site the reader asked about. Everything else has, and stays refused - the
    boundary exists so the tool is not a redirect follower to anywhere.
    """
    start_host, start_port = origin(start_url)
    target_host, target_port = origin(target_url)
    if (start_host, start_port) == (target_host, target_port):
        return True
    if start_port != target_port:
        return False
    if not start_host or not target_host:
        return False
    # A subdomain of the host asked about: cloudflare.com -> www.cloudflare.com.
    if target_host.endswith("." + start_host):
        return True
    # The other direction, one step: www.example.com -> example.com, but never up to a
    # public suffix (example.co.uk -> co.uk) and never across registrable names.
    start_name = registrable(start_host)
    return bool(start_name) and start_name == registrable(target_host)


class _PolicyRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only where this tool has decided it may go, and record it."""

    def __init__(self, start_url: str, allow_cross_host: bool, allow_private: bool):
        super().__init__()
        self.start_url = start_url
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
        if not self.allow_cross_host and not may_follow_redirect(self.start_url, target):
            raise FetchRefused(
                "refused: %s redirected to %s, which is not the host it was asked about "
                "and not a name under the same registrable name" % (req.full_url, target), self.hops)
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


def _retry_is_worth_the_pause(source_key: str | None) -> tuple[bool, str]:
    """Whether a refused source is worth asking again 1.5 s later.

    A source that refuses steadily is refusing for a reason a pause cannot fix: Cert Spotter rate
    limits per hour, and a second ask 1.5 s after a 429 was answered 0 times in 9 attempts measured
    on 2027-01-02. The pause was 74% of a median run. The record used here is the breaker's own
    per-source history - asks, answers, refusals in a row - which is written whether or not the
    breaker is enabled; the breaker's cooldown stays off, because skipping the ask cost four
    detections in fifty when it was measured. This changes only the second ask, so the source is
    still asked on every run and its refusal is still recorded by the collector.

    What it cannot decide: whether a source that has been refusing would have answered this time.
    That is why the first ask is never skipped, and why the skip is stated on the response.
    """
    if not source_key:
        return True, ""
    try:
        from .. import breaker  # local: breaker imports the blocklist cache, which imports this

        entry = (breaker.load().get("sources") or {}).get(source_key) or {}
    except Exception:  # noqa: BLE001 - no record is not a reason to change behaviour
        return True, ""
    asked = int(entry.get("asked") or 0)
    answered = int(entry.get("answered") or 0)
    streak = int(entry.get("refusals") or 0)
    if asked < breaker.MIN_ASKS_BEFORE_JUDGING:
        return True, ""
    rate = answered / asked if asked else 0.0
    # Either signal is enough. A source that answers one ask in ten never builds a streak of
    # refusals, because every rare success resets it - measured here: a rule requiring the streak
    # left Cert Spotter retrying on nine runs out of ten, because the tenth answered. The rate is
    # what describes that source, and a quarter is the breaker's own measured threshold.
    if streak < breaker.REFUSALS_BEFORE_COOLDOWN and rate >= breaker.LOW_ANSWER_RATE:
        return True, ""
    return False, (
        "%s has answered %d of %d asks and refused %d in a row, so a %.1f s pause and a second "
        "attempt would not fit the pattern; the refusal is reported now rather than asked again"
        % (source_key, answered, asked, streak, RETRY_PAUSE))


def get(url: str, timeout: int = DEFAULT_TIMEOUT, headers: dict | None = None,
        method: str = "GET", max_bytes: int = 4_000_000,
        allow_cross_host: bool = False, allow_private: bool = False,
        source_key: str | None = None) -> Response:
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
    worth_it, why_not = _retry_is_worth_the_pause(source_key)
    if not worth_it:
        first.not_retried = why_not
        return first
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
