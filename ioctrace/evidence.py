"""The evidence bundle: the only thing a verdict is allowed to depend on.

A field is a single observed value. It cannot be created without a source
name, the URL that was fetched, and the UTC time of the fetch, so a report
built from a bundle can always answer "where did this come from, and when".
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field as dc_field
from datetime import datetime, timezone
from typing import Any

BUNDLE_SCHEMA = "ioctrace.evidence/1"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class ProvenanceError(ValueError):
    """Raised when a field is added without a source, URL or fetch time."""


@dataclass
class Field:
    key: str
    value: Any
    source: str
    source_url: str
    fetched_at: str

    def __post_init__(self) -> None:
        for name in ("key", "source", "source_url", "fetched_at"):
            if not str(getattr(self, name) or "").strip():
                raise ProvenanceError(f"field {self.key!r} is missing {name}")
        if not self.source_url.startswith(("http://", "https://", "dns:", "socket:")):
            raise ProvenanceError(
                f"field {self.key!r} source_url must be a fetchable URL, got {self.source_url!r}"
            )
        if not self.fetched_at.endswith("Z"):
            raise ProvenanceError(f"field {self.key!r} fetched_at must be UTC ISO-8601")

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "value": self.value,
            "source": self.source,
            "source_url": self.source_url,
            "fetched_at": self.fetched_at,
        }


# Characters of a source's own error message kept in the case file. The page caps at the
# same number in collect.js `capError()`; the bound table holds the two together.
ERROR_CAP = 300


@dataclass
class Evidence:
    indicator: str
    kind: str
    host: str
    collected_at: str = dc_field(default_factory=utc_now)
    # What was typed, when normalisation changed it: "www.example.com" for a name whose
    # indicator became "example.com". The page's evidence has carried this since 1.1.44;
    # the command line said it only on the terminal, so a saved case lost it.
    as_typed: str | None = None
    fields: list[Field] = dc_field(default_factory=list)
    errors: list[dict] = dc_field(default_factory=list)
    not_checked: list[str] = dc_field(default_factory=list)

    def add(self, key: str, value: Any, source: str, source_url: str, fetched_at: str | None = None) -> None:
        self.fields.append(
            Field(key=key, value=value, source=source, source_url=source_url,
                  fetched_at=fetched_at or utc_now())
        )

    def fail(self, source: str, source_url: str, error: str) -> None:
        text = str(error)
        if len(text) > ERROR_CAP:
            # Named, not silent: an error body cut at ERROR_CAP characters is still an
            # error, but a reader must be able to tell a short message from a cut one.
            text = text[:ERROR_CAP] + f" ... [cut from {len(text)} characters]"
        self.errors.append({
            "source": source,
            "source_url": source_url,
            "error": text,
            "fetched_at": utc_now(),
        })

    def get(self, key: str, default: Any = None) -> Any:
        for f in self.fields:
            if f.key == key:
                return f.value
        return default

    def sources_used(self) -> list[str]:
        seen: list[str] = []
        for f in self.fields:
            if f.source not in seen:
                seen.append(f.source)
        return seen

    def coverage(self) -> dict:
        total = len(self.fields)
        complete = sum(
            1 for f in self.fields
            if f.source and f.source_url and f.fetched_at and f.key
        )
        return {"fields": total, "with_provenance": complete,
                "ratio": (complete / total) if total else 0.0}

    def to_dict(self) -> dict:
        out = {
            "schema": BUNDLE_SCHEMA,
            "indicator": self.indicator,
            "kind": self.kind,
            "host": self.host,
            "collected_at": self.collected_at,
            "fields": [f.to_dict() for f in self.fields],
            "errors": self.errors,
            "not_checked": self.not_checked,
        }
        # Only when it differs: a case for a plain input stays byte-identical to the files
        # written before this field existed.
        if self.as_typed:
            out["as_typed"] = self.as_typed
        return out

    def save(self, path: str) -> str:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, sort_keys=False)
            fh.write("\n")
        return path

    @classmethod
    def from_dict(cls, data: dict) -> "Evidence":
        if data.get("schema") != BUNDLE_SCHEMA:
            raise ValueError(f"unsupported bundle schema {data.get('schema')!r}")
        ev = cls(
            indicator=data["indicator"],
            kind=data["kind"],
            host=data.get("host", ""),
            collected_at=data.get("collected_at", ""),
            as_typed=data.get("as_typed") or None,
            not_checked=list(data.get("not_checked", [])),
        )
        ev.errors = list(data.get("errors", []))
        for raw in data.get("fields", []):
            ev.fields.append(
                Field(key=raw["key"], value=raw["value"], source=raw["source"],
                      source_url=raw["source_url"], fetched_at=raw["fetched_at"])
            )
        return ev

    @classmethod
    def load(cls, path: str) -> "Evidence":
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))
