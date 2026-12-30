"""The one sentence about a capture's source health, so every surface says the same thing.

The capture records two counts of nearly the same thing: the error events per row (a refusal is asked
once more before its field is reported missing, and an abandoned collector counts once at its deadline)
and the per-source table's asked/answered/failed. They differ - 115 against 100 in the 29 December
capture - and a reader who meets one without the other, or meets both unexplained, is right to dismiss
both. So the sentence names the events, the indicators they fell across, and the requests they were made
out of, and it is built here rather than typed on each surface.
"""

from __future__ import annotations


def sentence(summary: dict) -> str:
    """The source-health sentence for a capture, with its denominator."""
    avail = summary.get("source_availability") or {}
    sources = (summary.get("source_reliability") or {}).get("sources") or []
    asked = sum(int(s.get("asked") or 0) for s in sources)
    failed = sum(int(s.get("failed") or 0) for s in sources)
    events = avail.get("source_errors")
    indicators = avail.get("indicators_total")
    hit = avail.get("indicators_with_an_error")
    text = "**%s collector error events across %s indicators**; %s hit at least one" % (
        events, indicators, hit)
    if asked:
        text += "; %d of %d source requests failed (%.1f%%)" % (failed, asked, 100.0 * failed / asked)
    return text


def difference_note(summary: dict) -> str:
    """Why the event count and the failed-request count are not the same number."""
    avail = summary.get("source_availability") or {}
    sources = (summary.get("source_reliability") or {}).get("sources") or []
    events = int(avail.get("source_errors") or 0)
    failed = sum(int(s.get("failed") or 0) for s in sources)
    if not sources or events == failed:
        return ""
    return (" The two counts are not the same number and that is expected: %d events against %d failed "
            "requests, because the per-row column counts a retry attempt as its own event and the "
            "per-source table counts one failure per source per indicator." % (events, failed))
