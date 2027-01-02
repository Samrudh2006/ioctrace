"""Terminal and Markdown renderings of a case."""

from __future__ import annotations

import json

from .evidence import ERROR_CAP, Evidence
from .score import statement


FIELD_WIDTH = 72
ERROR_WIDTH = 60
MARKDOWN_WIDTH = 120


def _as_text(value) -> str:
    """A field value as every surface shows it.

    A list went through repr(), so the terminal and the Markdown report printed
    `['140.82.114.4']` while the landing page and the console printed `140.82.114.4` - one field,
    two spellings, and the surface a reader pastes into a ticket was the one carrying the Python
    brackets and quotes. Found on 30 December by reading the terminal for github.com. The page's
    rule is the one kept: a list is its items joined with commas, and the JSON export keeps the
    array, which is the machine-readable copy.
    """
    if isinstance(value, str):
        text = value
    elif isinstance(value, (list, tuple)):
        # An empty list used to render as nothing at all: the terminal printed
        # "dns.addresses" with a blank value column, which a reader cannot tell from a value that
        # failed to render, and the field's own information - there are no addresses - was lost.
        text = ", ".join(_as_text(item) for item in value) if value else "(none)"
    elif isinstance(value, dict):
        # An object printed as Python source: {'listed': True, 'matched': ...}. A reader copying
        # that into a ticket pastes Python, and a program reading the report has to parse Python to
        # reach a value the case file holds as an ordinary JSON object.
        text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    elif value is None:
        # JSON null reached the terminal as the Python word "None", which is neither the value nor
        # a word the page uses.
        text = "(none)"
    else:
        text = str(value)
    return text.replace("\n", " ")


def _short(value, limit: int = FIELD_WIDTH) -> str:
    text = _as_text(value)
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def _cell(text) -> str:
    """A Markdown table cell: a pipe inside a value would end the cell and shift the row.

    Only the value column was escaped, so a signal's detail, a source name or a source URL holding a
    pipe split its row into extra cells - the report is the artefact a reader keeps, and a row that
    silently gains a column is worse there than on a terminal that can be re-run.
    """
    return _as_text(text).replace("|", "\\|")


def _was_shortened(value, limit: int) -> bool:
    return len(_as_text(value)) > limit


def terminal(ev: Evidence, verdict: dict, width: int = 100, notes: list[str] | None = None) -> str:
    lines: list[str] = []
    lines.append(f"indicator  {ev.indicator}  ({ev.kind})")
    # A line for anything the reader has to know about the input itself, such as a name
    # that was queried without a leading "www.". The page says the same thing in the same
    # place: right under the indicator, before the verdict.
    for note in (notes or []):
        lines.append(f"           {note}")
    lines.append(f"collected  {ev.collected_at}")
    lines.append("")
    # The page renders the band as a label - "no signal", upper-cased in its card - and the terminal
    # rendered the enum instead: NO_SIGNAL. Two spellings of one human-facing label is a reader
    # wondering which is the value. The machine value stays what it is wherever it is echoed as data
    # (the replay line prints "band no_signal"), because a data echo should look like data.
    # A verdict of "no result" is not a score of zero. The page has said so since it grew the
    # no-answer note - it prints an em dash and "no answer" - and the terminal and the Markdown report
    # went on printing "0/100 band: NO SIGNAL", which is a clean-looking headline over a sentence that
    # says the opposite. Found on 30 December by enriching a hash: nothing was asked, and the report
    # opened with a score.
    if verdict.get("no_answer"):
        lines.append("VERDICT  no result  (no source answered, so there is no score to state)")
    else:
        qualifier = ""
        if verdict.get("lower_bound"):
            # The band is what it is; the qualifier says which way it could move and why. A band
            # called "cannot decide" would fire on most runs - certificate transparency refuses
            # often - and a tool that cannot decide most of the time is one nobody reads.
            qualifier = ("  (a lower bound: %s did not answer, and the signal that source owns could "
                         "only have raised it)" % ", ".join(verdict.get("lower_bound_because") or []))
        lines.append(f"VERDICT  {verdict['score']}/100  band: "
                     f"{verdict['band'].replace('_', ' ').upper()}{qualifier}")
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
        # The page distinguishes these two and the command line did not: "none of the
        # checks matched" reads as "we looked and found nothing", which is exactly the
        # clean-versus-no-result confusion this tool exists to avoid. With no field at
        # all, no check ever ran against real data.
        lines.append("  no source answered, so no check ran against real data - this is no result, "
                     "not a clean one" if not ev.fields else
                     "  none of the checks matched in the sources that answered")
    lines.append("")

    lines.append(f"FIELDS ({len(ev.fields)} - each with its source and fetch time)")
    key_width = max([len(f.key) for f in ev.fields] + [10])
    # The value column was padded to 50 while _short allows 72, so every value between the two
    # pushed the source column right and the table stopped lining up: measured on example.com,
    # the source column began at x=77 on 27 rows and at 78, 81, 82, 84, 86 and 99 on the rest.
    # The padding is the truncation width, and the source column is padded to the longest source
    # so the fetch times line up as well.
    source_width = max([len(f.source) for f in ev.fields] + [10])
    shortened = 0
    for field in ev.fields:
        if _was_shortened(field.value, FIELD_WIDTH):
            shortened += 1
        lines.append(f"  {field.key:<{key_width}}  {_short(field.value):<{FIELD_WIDTH}}  "
                     f"{field.source:<{source_width}}  {field.fetched_at}")
    # The terminal is a view of the case file, and a cut value has to say where the whole
    # one is: a reader who did not pass --save has nowhere else to look.
    if shortened:
        lines.append("")
        lines.append(f"  {shortened} of {len(ev.fields)} value(s) are shortened to {FIELD_WIDTH} "
                     f"characters with an ellipsis above; the case file keeps the whole value, so "
                     f"save one with --save PATH to read it in full.")
    lines.append("")

    if ev.not_checked:
        lines.append("NOT CHECKED")
        for item in ev.not_checked:
            lines.append(f"  - {item}")
        lines.append("")
    if ev.errors:
        lines.append("SOURCE ERRORS")
        for err in ev.errors:
            # The URL and the time were in the case file and the markdown report but not
            # here, so the terminal said a source failed without saying where or when.
            lines.append(f"  - {err['source']} ({err['source_url']}) at {err['fetched_at']}: "
                         f"{_short(err['error'], ERROR_WIDTH)}")
        cut_errors = [e for e in ev.errors if _was_shortened(e["error"], ERROR_WIDTH)]
        if cut_errors:
            lines.append("")
            lines.append(f"  {len(cut_errors)} of {len(ev.errors)} error message(s) are shortened to "
                         f"{ERROR_WIDTH} characters here; the case file keeps up to "
                         f"{ERROR_CAP} and names any cut beyond that.")
        lines.append("")
    return "\n".join(lines)


def markdown(ev: Evidence, verdict: dict) -> str:
    out: list[str] = []
    out.append(f"# IOCTrace report: `{ev.indicator}`")
    out.append("")
    out.append(f"- **Kind:** {ev.kind}")
    out.append(f"- **Collected:** {ev.collected_at}")
    if verdict.get("no_answer"):
        out.append("- **Verdict:** no result - no source answered, so there is no score to state")
    else:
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
            out.append(f"| {_cell(hit['weight'])} | {_cell(hit['label'])} | {_cell(hit['detail'])} | "
                       f"`{_cell(hit['evidence'])}` |")
    else:
        # The same distinction the terminal makes: with no field at all, no check ran.
        out.append("No source answered, so no check ran against real data. This is no result, "
                   "not a clean one." if not ev.fields else
                   "No check matched in the sources that answered.")
    out.append("")
    out.append("## Evidence")
    out.append("")
    out.append("| field | value | source | source URL | fetched (UTC) |")
    out.append("| --- | --- | --- | --- | --- |")
    shortened = 0
    for field in ev.fields:
        if _was_shortened(field.value, MARKDOWN_WIDTH):
            shortened += 1
        value = _cell(_short(field.value, MARKDOWN_WIDTH))
        out.append(f"| `{_cell(field.key)}` | {value} | {_cell(field.source)} | "
                   f"{_cell(field.source_url)} | {_cell(field.fetched_at)} |")
    out.append("")
    if not ev.fields:
        # An empty table with no sentence reads as "there was nothing to find", which is
        # the wrong conclusion when the reason is that nothing answered.
        out.append("No source answered, so there are no fields to list. This is not an "
                   "indicator with nothing on it; see Not checked for what was not asked.")
        out.append("")
    # Same rule as the terminal table: an ellipsis has to say how many values it stands for
    # and where the whole one is, or the reader has no way to know what they are missing.
    if shortened:
        out.append(f"{shortened} of {len(ev.fields)} value(s) above are shortened to "
                   f"{MARKDOWN_WIDTH} characters with an ellipsis; the case file keeps the whole "
                   f"value, so save one with `--save PATH` to read it in full.")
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
            out.append(f"- {err['source']} ({err['source_url']}) at {err['fetched_at']}: {err['error']}")
        out.append("")
    return "\n".join(out)
