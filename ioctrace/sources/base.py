"""Small HTTP helper shared by the collectors (standard library only)."""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from ..evidence import utc_now

USER_AGENT = "ioctrace/1.0 (+https://github.com/Samrudh2006/ioctrace)"
DEFAULT_TIMEOUT = 20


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

    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.text())


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def get(url: str, timeout: int = DEFAULT_TIMEOUT, headers: dict | None = None,
        method: str = "GET", max_bytes: int = 4_000_000) -> Response:
    """Fetch a URL. HTTP error statuses are returned, not raised."""
    req = urllib.request.Request(url, method=method)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "*/*")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            body = resp.read(max_bytes + 1) if method != "HEAD" else b""
            truncated = len(body) > max_bytes
            if truncated:
                body = body[:max_bytes]
            return Response(url=url, final_url=resp.geturl(), status=resp.status,
                            headers={k.lower(): v for k, v in resp.headers.items()},
                            body=body, fetched_at=utc_now(), truncated=truncated)
    except urllib.error.HTTPError as exc:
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
                        body=body, fetched_at=utc_now(), truncated=truncated)
