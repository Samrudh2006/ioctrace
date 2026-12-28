#!/usr/bin/env python3
"""Nothing on the site talks to anyone except the sources the page names.

The pages claim "no account, no key" and the console says a saved list is "never
sent anywhere". Those are claims about what the shipped JavaScript does with what a
visitor gives it, and nothing read the JavaScript to check. One analytics snippet
added to a page would make every one of those sentences false while every existing
check stayed green: the asset hashes would still match, the figures would still
agree, the sources would still be twelve.

What is checked, and why each rule is here:

* no external `<script src>`, `<link href>` or `<iframe src>` in a page: a page that
  loads someone else's code cannot make a promise about what runs;
* no telemetry API or vendor name anywhere in the shipped JavaScript or HTML -
  `sendBeacon`, `XMLHttpRequest`, `WebSocket`, and the usual vendor globals;
* every absolute URL in the shipped JavaScript names a host the sources module
  actually talks to, read from `ioctrace/sources/` rather than listed here, so a
  source added or removed moves the allow-list with it.

The console's own `fetch` calls are covered by the third rule: they target those
four hosts, or a relative path in this site.

    python3 scripts/check_no_telemetry.py
    python3 scripts/check_no_telemetry.py --page some-copy.html
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "ioctrace", "sources")
HOST = re.compile(r"https?://([A-Za-z0-9.-]+)")
# Pages a visitor runs. privacy.html and terms.html are included because a tracker
# on the privacy page is the funniest way to fail this check.
PAGES = ("index.html", "console.html", "privacy.html", "terms.html")
SCRIPTS = ("app.js", "batch.js", "collect.js", "extract.js", "mech.js", "score.js")
TELEMETRY = re.compile(
    r"sendBeacon|XMLHttpRequest|new\s+WebSocket|gtag|googletagmanager|google-analytics|"
    r"plausible\.io|posthog|mixpanel|segment\.(?:io|com)|fbq\(|hotjar|fullstory|clarity\.ms")
REMOTE_ASSET = re.compile(
    r"<(script|link|iframe)\b[^>]*\b(?:src|href)\s*=\s*\"(https?://[^\"]+)\"", re.IGNORECASE)
# An absolute URL that is a link a reader may follow, not a request the page makes.
LINK_HOSTS = {"github.com", "docs.github.com", "www.w3.org"}


def strip_comments(text: str) -> str:
    """Remove comments before reading code.

    A comment cannot make a request, and extract.js documents its own URL handling with
    an example, "(https://h/p?a=b)", which is not a host this tool ever contacts. The
    line-comment rule leaves "://" alone, so a real URL inside a string survives.
    """
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", text)


def source_hosts() -> set:
    hosts = set()
    for path in glob.glob(os.path.join(SOURCES, "*.py")):
        with open(path, encoding="utf-8") as fh:
            hosts.update(HOST.findall(fh.read()))
    return hosts


def check(page_override: str = "") -> tuple:
    problems = []
    checked = 0
    allowed = source_hosts()
    if not allowed:
        return (["no source host could be read from ioctrace/sources/ - the allow-list would "
                 "be empty and every request would pass"], 0)

    for name in SCRIPTS:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            text = strip_comments(fh.read())
        for token in set(TELEMETRY.findall(text)):
            problems.append("%s uses %s, and the pages promise no account and nothing sent "
                            "anywhere" % (name, token))
        for host in sorted(set(HOST.findall(text))):
            checked += 1
            if host not in allowed:
                problems.append("%s names %s, which is not one of the hosts ioctrace/sources/ "
                                "talks to" % (name, host))

    pages = [page_override] if page_override else [os.path.join(ROOT, p) for p in PAGES]
    for path in pages:
        if not path or not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            text = strip_comments(fh.read())
        for tag, url in REMOTE_ASSET.findall(text):
            checked += 1
            host = HOST.match(url).group(1)
            if host not in allowed and host not in LINK_HOSTS:
                problems.append("%s loads <%s> from %s" % (os.path.basename(path), tag, host))
        for token in set(TELEMETRY.findall(text)):
            problems.append("%s contains %s" % (os.path.basename(path), token))
    return problems, checked


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="no third-party requests from the shipped pages")
    parser.add_argument("--page", default="", help="check this page instead of the committed ones")
    args = parser.parse_args(argv)
    problems, checked = check(args.page)
    if problems:
        for problem in problems:
            print("no telemetry: " + problem, file=sys.stderr)
        return 1
    print("no telemetry: %d script host(s) and page asset(s) checked, every one a source the page "
          "names or a link a reader may follow" % checked)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
