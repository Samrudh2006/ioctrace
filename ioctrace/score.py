"""The verdict: a pure, ordered function of the evidence fields.

Nothing here reads the network, the clock or any state outside the bundle, so
the same bundle always produces the same verdict. Time-relative facts (domain
age, certificates issued in the last 30 days) are computed by the collectors
and stored as fields, which is what keeps replay honest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .evidence import Evidence

BANDS = (
    (80, "critical"),
    (60, "high"),
    (30, "suspicious"),
    (1, "low"),
    (0, "no_signal"),
)

# The indicator kinds that no keyless source covers at all: for one of these, a run asks
# nothing, so nothing can fail. Kept identical to HASH_KINDS in score.js.
HASH_KINDS = ("md5", "sha1", "sha256")

# Which collector owns each field prefix, as the evidence names it. A signal can only fire from its
# own source's field, so a source that failed can only have removed the signals whose field it owns -
# and that is what decides whether a score is a lower bound or simply what it is.
FIELD_SOURCE = (
    ("rdap.", "RDAP"),
    ("dns.", "DNS"),
    ("ct.", "Cert Spotter"),
    ("tls.", "TLS"),
    ("web.", "HTTP"),
    ("lists.", "blocklist"),
    ("asn.", "Team Cymru"),
    ("geo.", "ipwho.is"),
)

BAND_MEANING = {
    "critical": "several independent sources corroborate that this indicator is hostile",
    "high": "a public hostile-infrastructure list or a broken security control matches",
    "suspicious": "weak signals only; corroborate before acting on it",
    "low": "one weak signal; treat as unconfirmed",
    "no_signal": "nothing matched in the sources that were consulted - this is not a clean bill of health",
}


@dataclass(frozen=True)
class Signal:
    id: str
    weight: int
    label: str
    field: str
    when: Callable[[Any], bool]
    detail: Callable[[Any], str] = lambda value: ""
    # A condition on the rest of the evidence that must also hold. Used where one field alone
    # measures something ordinary on a legitimate host: certificate churn is operations on a
    # thirty-year-old domain and infrastructure on a three-week-old one.
    also: Callable[["Evidence"], bool] | None = None


def _lower_bound(evidence: "Evidence") -> list:
    """The failed sources that could have raised a signal this run did not score.

    A failed source is not a neutral absence: if it owns a signal's field, the signal could have
    fired had the source answered, so the score can only be higher than the one printed. That is a
    lower bound, and the case has to say so in those words - a band that silently drops by four
    because RDAP did not answer is the same dishonesty as a band that silently adds four.

    A source that owns no signal (geolocation) or whose signals cannot apply to this kind (DNS on an
    address, certificate transparency on an address) changes nothing, and gets no label: a qualifier
    on every run is noise, and noise is how a qualifier stops being read.
    """
    failed = [str(error.get("source") or "") for error in evidence.errors]
    if not failed:
        return []
    culprits = []
    for signal in SIGNALS:
        field = str(getattr(signal, "field", "") or "")
        for prefix, owner in FIELD_SOURCE:
            if not field.startswith(prefix):
                continue
            for name in failed:
                if owner.lower() in name.lower() and name not in culprits:
                    culprits.append(name)
    return culprits


def _young(evidence: "Evidence", days: int = 365) -> bool:
    """True when the registration is younger than `days`, and unknown counts as not young.

    Unknown has to mean "do not fire": a signal that fires when the age is missing is a signal that
    fires on every failed RDAP lookup, which is the opposite of what it is for.
    """
    age = evidence.get("rdap.age_days")
    return isinstance(age, int) and 0 <= age < days


def _listed(value: Any) -> bool:
    return bool(isinstance(value, dict) and value.get("listed"))


def _detail_listed(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    if value.get("listed"):
        return f"matched {value.get('matched')}"
    return f"not in {value.get('entries', 0)} entries"


SIGNALS: tuple[Signal, ...] = (
    Signal("spamhaus_drop", 40, "IP sits inside a Spamhaus DROP netblock",
           "lists.spamhaus_drop", _listed, _detail_listed),
    Signal("feodo_c2", 40, "IP is a known Feodo Tracker botnet command-and-control",
           "lists.feodo_c2", _listed, _detail_listed),
    Signal("openphish", 35, "Host appears in the OpenPhish community feed",
           "lists.openphish", _listed, _detail_listed),
    Signal("phishing_army", 35, "Host appears in the Phishing Army blocklist",
           "lists.phishing_army", _listed, _detail_listed),
    Signal("tor_exit", 12, "IP is a Tor exit node (privacy tool, not proof of malice)",
           "lists.tor_exit", _listed, _detail_listed),
    Signal("domain_age_90d", 15, "Domain was registered less than 90 days ago",
           "rdap.age_days", lambda v: isinstance(v, int) and v < 90,
           lambda v: f"registered {v} days before collection"),
    Signal("domain_age_365d", 6, "Domain was registered less than a year ago",
           "rdap.age_days", lambda v: isinstance(v, int) and 90 <= v < 365,
           lambda v: f"registered {v} days before collection"),
    Signal("dns_nxdomain", 6, "Domain does not resolve in DNS (dead, or taken down)",
           "dns.status",
           # Two spellings, one meaning: NXDOMAIN is the name a run records now, and
           # RCODE3 is what a case file captured before f0d32b2 holds. Both fire, so a
           # saved file replays to the verdict it was scored with. SERVFAIL is a failed
           # source now, not a name without records, and must not fire this.
           lambda v: isinstance(v, str) and (v == "NXDOMAIN" or v.startswith("RCODE")),
           lambda v: f"DNS status {v}"),
    Signal("rdap_missing", 4, "No registration record exists for the name",
           "rdap.found", lambda v: v is False, lambda v: "RDAP returned 404"),
    Signal("tls_unverified", 12, "TLS certificate did not verify",
           "tls.verified", lambda v: v is False,
           lambda v: "handshake failed certificate validation"),
    # A burst of certificates is how a phishing domain gets its infrastructure up; it is also how
    # any large site renews. On 2027-01-01 this fired at 6 on iana.org (21 in 30 days) and python.org
    # (31) - domains registered in 1994 and 1993 - and on four of ten ordinary hosts while nothing
    # else about them was unusual. Age is what separates the two: the same burst on a name a few
    # weeks old is the signal, and on a name that has been renewing for thirty years it is Tuesday.
    Signal("ct_burst", 6, "More than 20 certificates in 30 days on a domain under a year old",
           "ct.issuances_last_30d", lambda v: isinstance(v, int) and v > 20,
           lambda v: f"{v} certificates in 30 days",
           also=lambda ev: _young(ev)),
    Signal("http_server_error", 5, "Host answers with a 5xx status",
           "web.http_status", lambda v: isinstance(v, int) and v >= 500,
           lambda v: f"HTTP {v}"),
)

WEIGHT_TOTAL = sum(signal.weight for signal in SIGNALS)


def _band(score: int) -> str:
    for threshold, name in BANDS:
        if score >= threshold:
            return name
    return "no_signal"


def evaluate(evidence: Evidence) -> dict:
    """Compute the verdict from the evidence alone."""
    hits: list[dict] = []
    for signal in SIGNALS:
        value = evidence.get(signal.field)
        if value is None:
            continue
        try:
            matched = bool(signal.when(value))
            if matched and signal.also is not None:
                matched = bool(signal.also(evidence))
        except Exception:  # noqa: BLE001 - a malformed field is not a signal
            matched = False
        if not matched:
            continue
        hits.append({
            "id": signal.id,
            "weight": signal.weight,
            "label": signal.label,
            "detail": signal.detail(value),
            "evidence": signal.field,
        })
    hits.sort(key=lambda item: (-item["weight"], item["id"]))
    score = min(100, sum(item["weight"] for item in hits))
    band = _band(score)
    coverage = evidence.coverage()
    # The tool's own records - a collector deadline, the source breaker - are not keyless sources.
    # Counting them made a skipped source read as a source that answered, and inflated the
    # denominator of every sentence by one whenever the breaker spoke.
    answered = [name for name in evidence.sources_used() if not str(name).startswith("ioctrace itself")]
    # No field at all means no source answered: no result, not a low score. Presented
    # as a band with "nothing matched" underneath, a failed run reads as a clean one.
    no_answer = coverage["fields"] == 0
    # A hash is not a failed run: no keyless source covers file hashes, so nothing is asked and
    # nothing can fail. Kept in step with score.js, which the parity test compares string for
    # string.
    hash_kind = str(getattr(evidence, "kind", "") or "").lower() in HASH_KINDS
    # A field built from a cached answer describes the host as it was when that answer was fetched,
    # not now. The collector marks it (`ct.from_cache` carrying `cached_at`); the sentence a reader
    # pastes has to carry the mark too, or a certificate field looks like something observed for
    # this indicator when it came from one answer fetched 70 minutes earlier.
    cached_answers = []
    skipped_answers = []
    for field in evidence.fields:
        value = field.value if isinstance(field.value, dict) else {}
        if str(field.key).endswith(".skipped") and value.get("skipped_until"):
            skipped_answers.append({
                "source": str(value.get("source") or field.source),
                "until": str(value["skipped_until"]),
                "answered": int(value.get("answered") or 0),
                "asked": int(value.get("asked") or 0),
                "refusals": int(value.get("refusals_in_a_row") or 0),
            })
            continue
        if not (str(field.key).endswith(".from_cache") and value.get("cached_at")):
            continue
        siblings = sum(1 for other in evidence.fields
                       if other is not field and other.source == field.source
                       and other.fetched_at == value["cached_at"])
        cached_answers.append({
            "source": field.source,
            "cached_at": str(value["cached_at"]),
            "age_seconds": int(value.get("age_seconds") or 0),
            "fields": siblings,
        })
    lower_bound = _lower_bound(evidence)
    verdict = {
        "score": score,
        # A score is a lower bound when a source that owns a signal failed: the signal could have
        # fired, so the true score can only be higher than the one printed. Named, because "a source
        # failed" and "a source that could have moved this number failed" are not the same sentence.
        "lower_bound": bool(lower_bound),
        "lower_bound_because": lower_bound,
        "band": band,
        "no_answer": no_answer,
        "band_meaning": (
            ("no keyless source covers file hashes, so nothing was asked and this is no result "
             "rather than a low score") if hash_kind else
            ("no source answered for this indicator, so this is no result rather than a low score")
        ) if no_answer else BAND_MEANING[band],
        "signals": hits,
        "not_checked": list(evidence.not_checked),
        "basis": {
            "fields": coverage["fields"],
            "fields_with_provenance": coverage["with_provenance"],
            "provenance_ratio": round(coverage["ratio"], 4),
            "sources_answered": len(answered),
            # The denominator, because "from 5 sources" and "from 5 of 6 sources asked" are the
            # same run and not the same statement. A source that answered nothing and did not
            # error is a source that answered with nothing, so it counts as asked.
            "sources_asked": len(set(answered) | {str(e.get("source") or "a source")
                                                  for e in evidence.errors}),
            "sources_failed": len(evidence.errors),
            # Named, not only counted. A run where a source that can raise a signal came
            # back short produces the same band as a run where every source answered, and
            # the sentence an analyst pastes into a report has to be able to say so.
            "failed_sources": sorted({str(e.get("source") or "a source") for e in evidence.errors}),
            "cached_answers": cached_answers,
            "skipped_sources": skipped_answers,
            "signals_fired": len(hits),
            "weight_total": WEIGHT_TOTAL,
            "kind": str(getattr(evidence, "kind", "") or ""),
        },
    }
    return verdict


def _age_text(seconds: int) -> str:
    """How old a cached answer was, in the unit a reader would use."""
    # int(x + 0.5) rather than round(): Python's round() is banker's rounding, so 70.5 became
    # "70 minutes" here and "71 minutes" in score.js. Two scorers, one sentence.
    if seconds < 90:
        return f"{seconds} seconds"
    if seconds < 90 * 60:
        return f"{int(seconds / 60 + 0.5)} minutes"
    return f"{int(seconds / 3600 + 0.5)} hours"


def _condition_phrase(kind: str, value, named: set) -> str:
    """One condition on a verdict, in the words an analyst would use, naming each source once."""
    if kind == "failed":
        names = list(value)
        named.update(names)
        plural = len(names) != 1
        return (f"{len(names)} source{'s' if plural else ''} did not answer ({', '.join(names)}) "
                f"and {'were' if plural else 'was'} left out of the score")
    if kind == "skipped":
        named.add(value["source"])
        return (f"{value['source']} was not asked: cooled after {value['refusals']} refusals in a "
                f"row, and it has answered {value['answered']} of {value['asked']} asks")
    count = value["fields"]
    already = value["source"] in named
    named.add(value["source"])
    return (f"{count} field{'s' if count != 1 else ''} {'are' if count != 1 else 'is'} from a "
            f"cached answer {_age_text(value.get('age_seconds') or 0)} old"
            f"{'' if already else ' (%s)' % value['source']}")


def _and_list(names: list) -> str:
    """A list as prose: "a", "a and b", "a, b and c"."""
    names = [str(name) for name in names if name]
    if not names:
        return "a source"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def statement(verdict: dict) -> str:
    """One sentence an analyst can paste into a report next to the score."""
    basis = verdict["basis"]
    if not basis["fields"]:
        if str(basis.get("kind") or "").lower() in HASH_KINDS:
            return ("No source was asked for this indicator: no keyless source covers file "
                    "hashes, so there is no evidence to score and nothing to replay. This is no "
                    "result, not a clean one; what was skipped is listed below.")
        return ("No source answered for this indicator, so there is no evidence to score and "
                "nothing to replay. This is no result, not a clean one; the failures are listed "
                "beside it.")
    fired = basis["signals_fired"]
    # A verdict saved before `sources_asked` existed still has to produce a true sentence, so the
    # denominator falls back to the arithmetic it would have been: answered plus the named failures.
    asked = basis.get("sources_asked") or (basis["sources_answered"]
                                          + len(basis.get("failed_sources") or []))
    plural = "signal" if fired == 1 else "signals"
    sentence = (
        f"{fired} corroborating {plural} from {basis['sources_answered']} of "
        f"{asked} keyless sources asked; "
        f"{basis['fields_with_provenance']} of {basis['fields']} fields carry their source URL "
        f"and fetch time, so the verdict replays from the saved evidence."
    )
    # Every condition on this verdict is an entry in a list, rendered in a fixed order, rather than
    # another clause glued onto the sentence by hand. Three clauses arrived that way and the sentence
    # grew 2.9 KB of scorer; a fourth condition should cost an entry here, not a rewrite. A source is
    # named once because the renderer tracks what it has already named, not because a test checks it.
    named = set()
    conditions = []
    failed = basis.get("failed_sources") or []
    if failed:
        conditions.append(("failed", failed))
    for cached in basis.get("cached_answers") or []:
        if cached.get("fields"):
            conditions.append(("cached", cached))
    for skipped in basis.get("skipped_sources") or []:
        conditions.append(("skipped", skipped))
    if conditions:
        sentence += " " + "; ".join(_condition_phrase(kind, value, named) for kind, value in conditions) + "."
        if failed:
            sentence += " This verdict is drawn from a partial answer."
    if verdict.get("lower_bound"):
        sentence += _lower_bound_clause(verdict.get("lower_bound_because") or [], named)
    return sentence


def _lower_bound_clause(culprits: list, named: set) -> str:
    """The clause that turns a band into a lower bound, in the words both surfaces use.

    One string per arity, and the arity is the point. "The signal that source owns" was the clause for
    one failed source, and it read as one signal at stake when three sources failed: a failed source
    owns every signal whose field it supplies - RDAP alone owns three - so the claim is about all of
    them and the plural has to say so.

    A culprit the failed clause has already named is not named again: "RDAP did not answer ... RDAP
    did not answer" is how a reader stops reading. A verdict that reaches here with culprits the
    sentence has not named is not one evaluate() produces, but it is one a hand-edited case file can
    hold, so it gets the names rather than a sentence with no antecedent.

    score.js carries the same four strings, and scripts/check_statement_parity.py compares them: on 2
    January the two files held different words for the same verdict and 378 of 440 committed cases
    rendered two different sentences.
    """
    culprits = [str(name) for name in culprits if name]
    unnamed = [name for name in culprits if name not in named]
    if unnamed:
        claim = "every signal from %s could only have raised it" % _and_list(unnamed)
    elif len(culprits) > 1:
        claim = "every signal those sources own could only have raised it"
    elif culprits:
        claim = "every signal that source owns could only have raised it"
    else:
        claim = "every signal a source that did not answer owns could only have raised it"
    return " The score is therefore a lower bound: " + claim + "."
