"""Terminal and Markdown renderings of a case."""

from __future__ import annotations

from .evidence import Evidence
from .score import statement


def _short(value, limit: int = 72) -> str:
    text = value if isinstance(value, str) else repr(value)
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def terminal(ev: Evidence, verdict: dict, width: int = 100) -> str:
    lines: list[str] = []
    lines.append(f"indicator  {ev.indicator}  ({ev.kind})")
    lines.append(f"collected  {ev.collected_at}")
    lines.append("")
    lines.append(f"VERDICT  {verdict['score']}/100  band: {verdict['band'].upper()}")
    lines.append(f"         {verdict['band_meaning']}")
    lines.append(f"         {statement(verdict)}")
    lines.append("")

    lines.append("SIGNALS")
    if verdict["signals"]:
        for hit in verdict["signals"]:
            detail = f" ({hit['detail']})" if hit["detail"] else ""
            lines.append(f"  {hit['weight']:>3}  {hit['label']}{detail}")
            lines.append(f"       evidence field: {hit['evidence']}")
    else:
        lines.append("  none of the checks matched")
    lines.append("")

    lines.append(f"FIELDS ({len(ev.fields)} - each with its source and fetch time)")
    key_width = max([len(f.key) for f in ev.fields] + [10])
    for field in ev.fields:
        lines.append(f"  {field.key:<{key_width}}  {_short(field.value):<50}  "
                     f"{field.source}  {field.fetched_at}")
    lines.append("")

    if ev.not_checked:
        lines.append("NOT CHECKED")
        for item in ev.not_checked:
            lines.append(f"  - {item}")
        lines.append("")
    if ev.errors:
        lines.append("SOURCE ERRORS")
        for err in ev.errors:
            lines.append(f"  - {err['source']}: {_short(err['error'], 60)}")
        lines.append("")
    return "\n".join(lines)


def markdown(ev: Evidence, verdict: dict) -> str:
    out: list[str] = []
    out.append(f"# IOCTrace report: `{ev.indicator}`")
    out.append("")
    out.append(f"- **Kind:** {ev.kind}")
    out.append(f"- **Collected:** {ev.collected_at}")
    out.append(f"- **Verdict:** {verdict['score']}/100, band **{verdict['band']}**")
    out.append(f"- **Reading:** {verdict['band_meaning']}")
    out.append(f"- **Basis:** {statement(verdict)}")
    out.append("")
    out.append("## Signals")
    out.append("")
    if verdict["signals"]:
        out.append("| weight | signal | detail | evidence field |")
        out.append("| ---: | --- | --- | --- |")
        for hit in verdict["signals"]:
            out.append(f"| {hit['weight']} | {hit['label']} | {hit['detail']} | `{hit['evidence']}` |")
    else:
        out.append("No check matched in the sources that answered.")
    out.append("")
    out.append("## Evidence")
    out.append("")
    out.append("| field | value | source | source URL | fetched (UTC) |")
    out.append("| --- | --- | --- | --- | --- |")
    for field in ev.fields:
        value = _short(field.value, 120).replace("|", "\\|")
        out.append(f"| `{field.key}` | {value} | {field.source} | {field.source_url} | {field.fetched_at} |")
    out.append("")
    if ev.not_checked:
        out.append("## Not checked")
        out.append("")
        for item in ev.not_checked:
            out.append(f"- {item}")
        out.append("")
    if ev.errors:
        out.append("## Source errors")
        out.append("")
        for err in ev.errors:
            out.append(f"- {err['source']} ({err['source_url']}): {err['error']}")
        out.append("")
    return "\n".join(out)
