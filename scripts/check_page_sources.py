"""Every source the command line reads is either read by the page or named as not read.

The page is a second implementation of the collectors, and it cannot reach some of the
sources the command line can (a browser cannot read another site's headers, and the
blocklists are not served with CORS headers). Saying so is the page's whole honesty
claim, so the list of what it cannot read has to be true in both directions:

  - a source the command line has and the page does not read must be named in the page's
    not-checked list, or the page is silently thinner than the tool it says it matches;
  - a source the page does read must not still be named as unread, or the page is
    apologising for something it does.

The command line's sources are read out of `ioctrace/sources/`, not written down here, so
a source added tomorrow fails this check until someone decides which side of the line it
is on. `PAGE_KEYS` is that decision: the words the page uses for each source.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "ioctrace", "sources")
COLLECT = os.path.join(ROOT, "collect.js")

# What the page calls each source. A source with no entry here cannot be checked, so a
# missing entry is a failure rather than a default: the page's own words are the thing
# being compared, and guessing them would compare nothing.
PAGE_KEYS = {
    "Google Public DNS (DoH)": "Google Public DNS",
    "RDAP (rdap.org bootstrap)": "RDAP",
    "Team Cymru IP-to-ASN (DNS)": "Team Cymru",
    "ipwho.is": "ipwho.is",
    "Cert Spotter (SSLMate) CT API": "Cert Spotter",
    "Direct TLS handshake (socket)": "TLS certificate",
    "Direct HTTP request (socket)": "HTTP response headers",
    "Spamhaus DROP": "Spamhaus DROP",
    "OpenPhish community feed": "OpenPhish",
    "Phishing Army blocklist": "Phishing Army",
    "Tor exit list (torproject.org)": "Tor exit",
    "Feodo Tracker botnet C2 list": "Feodo",
}

# Why each source the page does not read is unread, in the words the pages use for it.
# A source the page does not read and that has no entry here is a failure rather than a
# default: the reason is a decision, and every page that claims parity with the command
# line has to state it. Each word is a pattern that must match, so a reason can need two
# words ("TLS" and "header") without pinning the sentence's phrasing.
REASONS = {
    "Spamhaus DROP": ("blocklists", (r"blocklist",)),
    "OpenPhish community feed": ("blocklists", (r"blocklist",)),
    "Phishing Army blocklist": ("blocklists", (r"blocklist",)),
    "Tor exit list (torproject.org)": ("blocklists", (r"blocklist",)),
    "Feodo Tracker botnet C2 list": ("blocklists", (r"blocklist",)),
    "Direct TLS handshake (socket)": ("headers", (r"TLS", r"header")),
    "Direct HTTP request (socket)": ("headers", (r"TLS", r"header")),
}

# The claims that the page runs the command line's collectors. Such a claim is only true
# while the same paragraph says what the page cannot run: the README's quickstart line
# said "without the blocklists" and named one of the two omissions, so a reader of that
# line alone was told the page does everything but the blocklists. The paragraph is the
# unit rather than the sentence because the "Live page" line puts the omission in the
# sentence after the claim, and that reads as one statement.
PARITY = re.compile(r"the same collectors", re.I)
PARITY_FILES = ("README.md", "console.html", "index.html")


def command_line_sources():
    """Every source the command line reads, named as its own code names it."""
    found = []
    for name in sorted(os.listdir(SOURCES)):
        if not name.endswith(".py") or name in ("__init__.py", "base.py"):
            continue
        text = open(os.path.join(SOURCES, name), encoding="utf-8").read()
        for match in re.finditer(r'^[A-Z_]*SOURCE = "([^"]+)"', text, re.M):
            found.append(match.group(1))
        # The id can carry digits (`feodo_c2`), and a pattern without them dropped that
        # feed from this count the first time it ran - the same silent undercount this
        # check exists to catch, one level up.
        for match in re.finditer(r'ListSpec\(\s*"[a-z0-9_]+",\s*"([^"]+)"', text):
            found.append(match.group(1))
    return found


def declared_coverage():
    """The counts collect.js declares: sources the page reads, sources the command line has.

    The CSV export carries them as a token on every row, so a row opened away from the page
    says how much of the tool ran. A token is a number typed in the code, which is exactly
    what this check exists to verify rather than trust.
    """
    text = open(COLLECT, encoding="utf-8").read()
    match = re.search(r"var WEB_COVERAGE = \{ read: (\d+), total: (\d+) \};", text)
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)))


def page_sources():
    """The sources the page names, taken from the error entries its collectors write."""
    text = open(COLLECT, encoding="utf-8").read()
    return sorted(set(re.findall(r'source: "([^"]+)"', text)))


def not_checked_text():
    """The page's own not-checked list, as one string."""
    text = open(COLLECT, encoding="utf-8").read()
    block = re.search(r"var WEB_NOT_CHECKED = \[(.*?)\n  \];", text, re.S)
    if not block:
        return None
    return " ".join(re.findall(r'"([^"]*)"', block.group(1)))


def paragraphs(path: str) -> list:
    """The blocks a reader sees as one statement: a markdown line, or an HTML paragraph."""
    text = open(path, encoding="utf-8").read()
    if path.endswith(".md"):
        return text.splitlines()
    blocks = re.findall(r"<p[^>]*>(.*?)</p>", text, re.S)
    return [re.sub(r"\s+", " ", block) for block in blocks]


def parity_claims() -> list:
    """(file, block) for every paragraph that claims the page runs the same collectors."""
    found = []
    for name in PARITY_FILES:
        full = os.path.join(ROOT, name)
        if not os.path.exists(full):
            continue
        for block in paragraphs(full):
            if PARITY.search(block):
                found.append((name, block))
    return found


def main():
    cli = command_line_sources()
    page = page_sources()
    not_checked = not_checked_text()
    if not_checked is None:
        print("FAIL collect.js has no WEB_NOT_CHECKED list to compare against", file=sys.stderr)
        return 1
    problems = []

    unread = [s for s in cli if s not in page]
    for source in page:
        if source not in cli:
            problems.append("collect.js names a source the command line does not have: %s" % source)
    for source in cli:
        if source not in PAGE_KEYS:
            problems.append("no page words recorded for %s: add it to PAGE_KEYS with what the "
                            "page calls it" % source)
            continue
        key = PAGE_KEYS[source]
        if source in page and key in not_checked:
            problems.append("%s is read by the page but the page still says it cannot read it "
                            "(its not-checked list mentions %r)" % (source, key))
        if source in unread and key not in not_checked:
            problems.append("%s is not read by the page and its not-checked list does not name "
                            "it (%r)" % (source, key))

    # Every unread source has to have a reason, and every claim of parity has to state
    # each reason that exists: the page is thinner than the command line in these ways,
    # and a claim that says only some of them is the kind of half-true sentence a reader
    # has no way to check.
    reasons = {}
    for source in unread:
        if source not in REASONS:
            problems.append("no reason recorded for %s, which the page does not read: add it to "
                            "REASONS with the words the pages use for it" % source)
            continue
        key, words = REASONS[source]
        reasons.setdefault(key, set()).update(words)

    # The CSV's coverage token has to be the same two counts this check just computed, or a
    # downloaded row states a coverage the code does not have.
    declared = declared_coverage()
    if declared is None:
        problems.append("collect.js declares no WEB_COVERAGE, so a downloaded row cannot say how "
                        "much of the tool ran (expected `var WEB_COVERAGE = { read: N, total: M };`)")
    elif declared != (len(page), len(cli)):
        problems.append("collect.js declares WEB_COVERAGE read %d, total %d; the page reads %d of "
                        "the command line's %d sources, so every downloaded row would state the "
                        "wrong coverage" % (declared[0], declared[1], len(page), len(cli)))

    # The token is only worth checking if a reader sees it: the CSV carries it on every
    # row, and the note under the batch table says it in words. A note that stopped
    # reading the token would leave the table silent again while the download still said it.
    app_js = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    if "BATCH.coverageNote(result.coverage)" not in app_js:
        problems.append("app.js no longer puts the coverage token in the note under the batch "
                        "table, so a reader of the table is not told which sources the run could "
                        "not read (expected BATCH.coverageNote(result.coverage))")

    claims = parity_claims()
    if not claims:
        problems.append("no page claims the same collectors any more, so the sentences that say "
                        "what the page cannot run are not being checked")
    for name, block in claims:
        plain = re.sub(r"<[^>]+>", " ", block)
        for key in sorted(reasons):
            missing = [w for w in sorted(reasons[key]) if not re.search(w, plain, re.I)]
            if missing:
                problems.append("%s claims the page runs the same collectors and does not name "
                                "%s (%s) in the same paragraph, which is one of the things it "
                                "cannot run from a browser"
                                % (name, " and ".join(repr(w) for w in missing), key))

    for problem in problems:
        print("  " + problem, file=sys.stderr)
    if problems:
        print("%d source(s) undecided or misdescribed" % len(problems), file=sys.stderr)
        return 1
    print("sources: %d on the command line, %d read by the page, %d named as not readable, "
          "every one decided; %d claim(s) of parity and each names what the page cannot run; "
          "the CSV's coverage token says sources-%d-of-%d"
          % (len(cli), len(page), len(unread), len(claims), len(page), len(cli)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
