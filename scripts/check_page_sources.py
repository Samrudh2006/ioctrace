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

    for problem in problems:
        print("  " + problem, file=sys.stderr)
    if problems:
        print("%d source(s) undecided or misdescribed" % len(problems), file=sys.stderr)
        return 1
    print("sources: %d on the command line, %d read by the page, %d named as not readable, "
          "every one decided" % (len(cli), len(page), len(unread)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
