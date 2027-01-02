#!/usr/bin/env python3
"""Every local asset a page loads carries its own content hash in the URL.

GitHub Pages serves these files with `cache-control: max-age=600` and no way to
purge them, so a page that asks for `extract.js` gets whatever copy the browser
happened to keep for up to ten minutes after a deploy. That is not a small
staleness: on 2026-12-27 the live console executed the pre-fix extractor and
reported two indicators for a paste that had three in it, while the file the
site was serving already contained the fix. The same paste gave a different
answer ten minutes later.

The URL now carries the file's own SHA-256 (first eight hex characters), so a
changed file has a URL no browser has ever cached, and an unchanged file keeps
the URL it already has. Nothing is hand-kept: the token is computed from the
bytes, and `scripts/check_asset_versions.py` recomputes it on every push and
fails when a page and the file it loads disagree.

    python3 scripts/stamp_assets.py --write    # rewrite the pages in place
    python3 scripts/stamp_assets.py --check    # exit non-zero when stale

Pages are stamped in dependency order (assets, then the page that embeds them,
then the page that embeds that page) and the pass repeats until nothing changes,
because console.html's own hash feeds the iframe URL in index.html.

What this cannot fix: the HTML entry point is itself served with max-age=600, so
a returning browser can hold one generation of console.html for up to ten
minutes. That generation references content-addressed assets, so the worst case
is one whole old page, never a new page running old code - which is the failure
that produced the wrong answer.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import atomic_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Pages that ship or that exercise what ships, in dependency order.
PAGES = [
    "console.html",
    "index.html",
    "tests/browser/batch.html",
    "tests/browser/console_drive.html",
]

# Only executable and structural assets: a script, a stylesheet, or the page an
# iframe loads. Images are content, and hashing them would churn the URL of every
# page that shows one without changing what runs.
STAMPABLE = (".js", ".css", ".html")

SKIP = ("http://", "https://", "//", "mailto:", "data:", "#", "javascript:")

REF = re.compile(r'(?P<attr>\b(?:src|href))\s*=\s*"(?P<value>[^"]+)"')


def token(path: str) -> str:
    """The content hash a page puts in an asset's URL.

    Line endings are not content. A Windows checkout with `core.autocrlf=true`
    writes CRLF into files whose committed blobs hold LF, and hashing the
    checkout's own bytes made every page look stale on Windows while the committed
    pages were right - the whole suite red for a line ending. Normalising keeps one
    token per content, on any checkout. The cost, stated: a change to line endings
    alone does not change the token, so it does not bust the browser cache.
    """
    with open(path, "rb") as fh:
        data = fh.read()
    return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()[:8]


def resolve(page: str, ref: str) -> str | None:
    """The file a reference points at, or None when it is not a local stampable asset."""
    if not ref or ref.startswith(SKIP):
        return None
    target = ref.split("#", 1)[0].split("?", 1)[0]
    if not target or not target.lower().endswith(STAMPABLE):
        return None
    base = os.path.dirname(os.path.join(ROOT, page))
    if target.startswith("/"):
        return os.path.normpath(os.path.join(ROOT, target.lstrip("/")))
    return os.path.normpath(os.path.join(base, target))


def stamp_page(page: str) -> str:
    path = os.path.join(ROOT, page)
    with open(path, encoding="utf-8") as fh:
        html = fh.read()
    return stamp_text(page, html)


def stamp_text(page: str, html: str) -> str:
    """The page's bytes with every asset reference carrying its file's current hash.

    A pure transform over text, because the page has more than one writer: stamp_build writes the build
    meta and the build line into the same bytes, and a second writer that reads the file again writes
    over whatever the first one put there. On 2 January that cost two landings - stamp_assets wrote the
    tokens, stamp_build rewrote the page after it, and check_asset_versions found the tokens stale in the
    committed file. One writer applies both transforms to one string and writes once.
    """

    def replace(match: re.Match) -> str:
        value = match.group("value")
        target = resolve(page, value)
        if target is None or not os.path.exists(target):
            return match.group(0)
        # A page can carry its own parameters - the console's ?run=1 entry point is how the
        # landing page's "Use now" lands on a run instead of on a button - and rebuilding
        # the URL from its path alone silently dropped them. Only the version is ours.
        base = value.split("#", 1)[0]
        path, _, query = base.partition("?")
        keep = [part for part in query.split("&") if part and not part.startswith("v=")]
        stamped = path + "?" + "&".join(keep + ["v=" + token(target)])
        return '%s="%s"' % (match.group("attr"), stamped)

    return REF.sub(replace, html)


def run(write: bool) -> int:
    changed: list[str] = []
    # A fixed point is needed because a page's hash depends on the hashes written
    # into it: stamp the assets, then the page that loads them, then the page that
    # frames that page. Five passes is far more than the depth here.
    for _ in range(5):
        round_changed = False
        for page in PAGES:
            path = os.path.join(ROOT, page)
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8") as fh:
                before = fh.read()
            after = stamp_page(page)
            if after == before:
                continue
            round_changed = True
            if page not in changed:
                changed.append(page)
            if write:
                atomic_io.write_text(path, after)
        if not round_changed:
            break

    if not changed:
        print("asset versions: %d pages, every reference carries its file's hash" % len(PAGES))
        return 0

    if write:
        # A writer verifies its own output: the fixed point above is a claim about the files, and a
        # claim that is only printed is not checked. On 31 Dec a chain run reported "re-stamped" and
        # left index.html pointing at console.html's previous hash - check_asset_versions then failed
        # the tree, and a second process run fixed it. Whatever the cause, this must not return 0
        # while a page is still stale.
        still = [page for page in PAGES
                 if os.path.exists(os.path.join(ROOT, page))
                 and stamp_page(page) != open(os.path.join(ROOT, page), encoding="utf-8").read()]
        if still:
            print("asset versions: re-stamped " + ", ".join(changed) + " but "
                  + ", ".join(still) + " is still stale after five passes, so this write did not "
                  "reach a fixed point", file=sys.stderr)
            return 1
        print("asset versions: re-stamped " + ", ".join(changed)
              + ", and every one of the %d page(s) now carries its files' hashes" % len(PAGES))
        return 0

    for page in changed:
        print("asset versions: %s references an asset whose hash has changed" % page, file=sys.stderr)
    print("asset versions: run python3 scripts/stamp_assets.py --write", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="rewrite the pages in place")
    group.add_argument("--check", action="store_true", help="exit non-zero when a page is stale")
    args = parser.parse_args()
    return run(write=args.write)


if __name__ == "__main__":
    sys.exit(main())
