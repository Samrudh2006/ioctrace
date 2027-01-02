#!/usr/bin/env python3
"""The served page names its own build, and build.json proves which files that is.

GitHub Pages serves this repository from a branch, so there is no deploy job to write a
commit into the page at publish time. What a checker can still do without the repo is
confirm that the files a page is made of are the files this release committed: build.json
records the version and the sha256 of every served file, and the page carries a meta tag
naming the version.

    python3 scripts/stamp_build.py --write    # after any change to a served file
    python3 scripts/stamp_build.py --check    # fail when build.json is behind
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
import atomic_io
import stamp_assets
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:  # a copy of this script in a temp directory has no sibling module; the clone config is the backstop
    import quiet_git

    quiet_git.install()
except ImportError:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build.json")

# Everything a visitor's browser can fetch from the published site.
def served_files() -> list:
    """Every local file the two pages actually load, derived from the pages themselves.

    The list used to be typed here, so a new asset was one edit away from being served without a
    hash in build.json: 1.1.222 added value_text.js and the record still named fourteen files, which
    meant a reader could not verify the one file the console's value rule lives in. The pages are the
    source of truth for what they load, so the list is read from them.
    """
    seen = {"index.html", "console.html"}
    pattern = re.compile(r'(?:src|href)="([^"]+)"')
    srcset = re.compile(r'srcset="([^"]+)"')
    for page in ("index.html", "console.html"):
        with open(os.path.join(ROOT, page), encoding="utf-8") as fh:
            text = fh.read()
        found = list(pattern.findall(text))
        for group in srcset.findall(text):
            for part in group.split(","):
                url = part.strip().split(" ")[0]
                if url:
                    found.append(url)
        for url in found:
            url = url.split("?")[0].split("#")[0]
            if url.startswith(("http://", "https://", "mailto:", "#", "data:", "//")):
                continue
            url = url.lstrip("./")
            if url and os.path.exists(os.path.join(ROOT, url)):
                seen.add(url)
    return sorted(seen)

PAGES = ("index.html", "console.html")
META = re.compile(r'<meta name="ioctrace-build" content="[^"]*">')


def version() -> str:
    with open(os.path.join(ROOT, "app.js"), encoding="utf-8") as fh:
        found = re.search(r'var VERSION = "([0-9.]+)"', fh.read())
    if not found:
        raise SystemExit("app.js has no VERSION line")
    return found.group(1)


def digest(path: str) -> str:
    with open(os.path.join(ROOT, path), "rb") as fh:
        data = fh.read()
    # Line endings are not content - in a TEXT file. A Windows checkout writes CRLF into files whose
    # committed blobs hold LF, and hashing the checkout made every page look stale there, so text is
    # normalised. A PNG is not text: docs/img/console-hash-card-390.png holds 4 CRLF pairs and 214
    # lone CRs as pixels, so normalising it hashed 218 bytes the server never sends. build.json said
    # aa63dbeb for a file whose served bytes hash 6362902f, and check_build passed because it
    # normalises the same way - a check that agreed with itself while a reader hashing the download
    # got a mismatch no deploy could repair. A file with a NUL in its first 8 KB is hashed as it is.
    if b"\x00" in data[:8192]:
        return hashlib.sha256(data).hexdigest()
    return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()



def blob_digest(name: str, commit: str) -> str:
    """The digest of a served file as the named commit holds it, normalised the way digest() normalises."""
    out = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (commit, name)], capture_output=True)
    if out.returncode != 0:
        return ""
    data = out.stdout
    if b"\x00" in data[:8192]:
        return hashlib.sha256(data).hexdigest()
    return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()

def page_bytes() -> bytes:
    """The bytes of index.html as they sit in this checkout. One reader, so a test can hand the
    check a tree whose line endings differ from the repository's without faking the rest of it."""
    with open(os.path.join(ROOT, "index.html"), "rb") as fh:
        return fh.read()


COMMIT_META = re.compile(r'<meta name="ioctrace-commit" content="[^"]*">')
# The landing page names its own build in its own words: "build <short> generated <when>, <n> files hashed".
# It is written here, by the stamp that writes the record, so the two cannot disagree - the failure the reader
# check exists for (a page rendering "undefined" beside a record that passes its own check) is impossible for a
# line computed from the record in the same run. The console renders the same sentence from build.json at load,
# because it is the page a visitor runs; this one is read by visitors who run no scripts at all.
BUILD_LINE = re.compile(r'<span id="build-line"[^>]*>[^<]*</span>')
# The stamp's own files. A meta tag cannot name the commit that contains it, and build.json cannot
# either, so the commit this site names is the newest one that changed a file the site PUBLISHES -
# with the stamp's own files left out, or the stamp could only ever name itself.
STAMP_FILES = ("index.html", "console.html", "build.json")


def published_commit() -> str:
    """The newest commit that changed a published file, leaving out the stamp's own files."""
    names = [name for name in served_files() if name not in STAMP_FILES]
    if not names:
        raise SystemExit("stamp_build: no published file to name a commit from")
    out = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%H", "--"] + names,
                         capture_output=True, text=True)
    sha = out.stdout.strip()
    if out.returncode != 0 or not sha:
        raise SystemExit("stamp_build: cannot name the commit this site publishes from - git said %r. "
                         "A build stamp that cannot name its commit is not written, because a wrong "
                         "sha is worse than none." % ((out.stderr or out.stdout).strip()[-200:] or "nothing"))
    return sha


def stamp_meta(version_text: str) -> str:
    return '<meta name="ioctrace-build" content="ioctrace %s">' % version_text


def stamp_commit_meta(sha: str) -> str:
    return '<meta name="ioctrace-commit" content="%s">' % sha


def first_commit_date() -> str:
    """The date of this repository's first commit, in UTC, as YYYY-MM-DD.

    UTC is the point. `--format=%ad --date=short` renders the AUTHOR date in the author's own
    timezone, which here is +0530, while `build_stamp` dates a build from the COMMIT time converted
    to UTC. Comparing the two compared 2027-01-01 (IST) against 2026-12-31 (UTC) for the same commit,
    so every commit landed between 00:00 and 05:30 IST made the epoch guard look like it had refused
    a date it should have kept - red at 00:43 on 1 January in five CI jobs, green again at 05:30
    without anything changing. One timezone on both sides: read `%aI` and convert it.
    """
    # A shallow clone's oldest commit is not this repository's first: on 2 January a CI leg checked out
    # one commit deep, first_commit_date() answered with HEAD's own date, and the epoch guard below
    # refused a perfectly sane SOURCE_DATE_EPOCH as "earlier than the first commit" - so the same tree
    # was stamped with the commit time there and with the epoch here. A shallow clone cannot decide
    # this, and saying so is what stops it deciding wrongly.
    shallow = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                             capture_output=True, text=True)
    if shallow.returncode == 0 and shallow.stdout.strip() == "true":
        print("stamp_build: this clone is shallow, so the oldest commit it holds is not the "
              "repository's first - the first commit date cannot be decided here, and no epoch is "
              "refused against it", file=sys.stderr)
        return ""
    out = subprocess.run(["git", "-C", ROOT, "log", "--reverse", "--format=%aI"],
                         capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        return ""
    first = out.stdout.strip().splitlines()[0]
    try:
        return datetime.fromisoformat(first).astimezone(timezone.utc).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def build_stamp(sha: str) -> tuple:
    """(stamp, where it came from) for a BUILD artefact - this record and the pages it describes.

    A build has no measurement of its own, so its date comes from the build: `SOURCE_DATE_EPOCH` when
    it is set and sane, otherwise the commit time of the commit whose files this build publishes,
    otherwise the clock. An epoch earlier than this repository's first commit is an environment leak
    rather than a build date - this sandbox exports 1641013200, which is 2022-01-01 - so it is printed,
    named against the first commit, refused, and the next source is used. Whichever source answered is
    printed beside the value, so a reader can tell a measurement date from a build date.
    """
    raw = os.environ.get("SOURCE_DATE_EPOCH")
    first = first_commit_date()
    if raw not in (None, ""):
        if not raw.strip().isdigit():
            print("stamp_build: SOURCE_DATE_EPOCH is %r, which is not a whole number of seconds since "
                  "the epoch; refusing it and falling through" % raw, file=sys.stderr)
        else:
            when = datetime.fromtimestamp(int(raw), timezone.utc)
            if first and when.strftime("%Y-%m-%d") < first:
                print("stamp_build: SOURCE_DATE_EPOCH is %s (%s), earlier than this repository's first "
                      "commit (%s) - an environment leak, not a build date; refusing it and falling "
                      "through" % (raw, when.strftime("%Y-%m-%dT%H:%M:%SZ"), first), file=sys.stderr)
            else:
                return when.strftime("%Y-%m-%dT%H:%M:%SZ"), "SOURCE_DATE_EPOCH"
    made = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%cI", sha],
                          capture_output=True, text=True)
    if made.returncode == 0 and made.stdout.strip():
        try:
            when = datetime.fromisoformat(made.stdout.strip()).astimezone(timezone.utc)
            return when.strftime("%Y-%m-%dT%H:%M:%SZ"), "the commit time of %s" % sha[:12]
        except ValueError:
            pass
    return (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "the clock, because git could not date %s" % sha[:12])


def write() -> int:
    version_text = version()
    sha = published_commit()
    stamp, stamp_source = build_stamp(sha)
    tag = stamp_meta(version_text)
    commit_tag = stamp_commit_meta(sha)
    # The count for the line, and the digests AFTER the pages are written: index.html carries the line, so a
    # digest taken before the write records bytes the server never sends - the mutation harness caught that as
    # "the copy's build record says 387a01194635 for it while the file on disk hashes to 59d37e467b90".
    names = served_files()
    line = ('<span id="build-line">build %s generated %s, %d files hashed</span>'
            % (sha[:12], stamp, len(names)))
    def with_meta(page: str, text: str) -> str:
        if META.search(text):
            text = META.sub(tag, text, count=1)
        else:
            if "</head>" not in text:
                raise SystemExit("%s has no </head>" % page)
            text = text.replace("</head>", "  " + tag + "\n</head>", 1)
        if COMMIT_META.search(text):
            text = COMMIT_META.sub(commit_tag, text, count=1)
        else:
            if "</head>" not in text:
                raise SystemExit("%s has no </head>" % page)
            text = text.replace("</head>", "  " + commit_tag + "\n</head>", 1)
        if page == "index.html":
            if BUILD_LINE.search(text):
                text = BUILD_LINE.sub(line, text, count=1)
            elif "</footer>" in text:
                text = text.replace("</footer>", '<span class="build-line">' + line + "</span></footer>", 1)
            else:
                raise SystemExit("index.html has no </footer>, so the build line has nowhere to go")
        return text

    # ONE writer for every page. The build meta, the build line and the asset tokens all live in these
    # same bytes, and two writers meant the second erased the first: on 2 January stamp_assets wrote the
    # tokens, stamp_build rewrote the page after it, and the committed file failed check_asset_versions
    # twice in one evening - once on 1.1.492 and once on 1.1.493. Order is a convention; one writer
    # cannot get the order wrong. The loop is a fixed point because a page's token is a hash of another
    # page, which moves when that page is stamped.
    for _ in range(6):
        changed = False
        for page in stamp_assets.PAGES:
            path = os.path.join(ROOT, page)
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8") as fh:
                before = fh.read()
            text = with_meta(page, before) if page in PAGES else before
            text = stamp_assets.stamp_text(page, text)
            if text != before:
                atomic_io.write_text(path, text, newline="\n")
                changed = True
        if not changed:
            break
    # The hash is of the page AFTER its own stamp is written, so a reader who hashes what they
    # downloaded and compares it with build.json is comparing like with like.
    with open(os.path.join(ROOT, "index.html"), "rb") as fh:
        html_sha256 = hashlib.sha256(fh.read()).hexdigest()
    record = {
        "_comment": ("Written by scripts/stamp_build.py. GitHub Pages serves this repository "
                     "from a branch, so there is no deploy step to stamp the commit into the "
                     "page. This records the version the page names and the sha256 of every "
                     "served file, so a checker can confirm the served files are this "
                     "release's files; scripts/check_build.py fails when they drift."),
        "version": version_text,
        "commit": sha,
        "short": sha[:12],
        "html_sha256": html_sha256,
        # "generated", not "generated_at": the publishable-page standard names one spelling for the date and
        # one for the files, so a reader that reads every lane uniformly reads this key. See soc-suite's
        # docs/land-gate-handoff.md at 54ba4f7.
        "generated": stamp,
        "generated_from": stamp_source,
        # The field above looks wrong to anyone who hashes the page against the commit it names, and it
        # is not: a page cannot name the commit that contains its own meta tag. The note travels with the
        # record because the next reader will not read this file to find out why.
        "generated_from_note": (
            "generated_from names the newest commit that changed a file this site publishes, leaving out "
            "the build stamp's own three (index.html, console.html, build.json) - a page cannot name the "
            "commit that contains its own meta tag, and build.json cannot name the commit that contains "
            "build.json. The 22 hashes above are what this record claims about the served bytes."),
        "files": {name: digest(name) for name in names},
    }
    atomic_io.write_text(BUILD, json.dumps(record, indent=2, sort_keys=True) + "\n", newline="\n")
    print("build.json: version %s, %d served file(s) hashed, dated %s from %s"
          % (version_text, len(record["files"]), stamp, stamp_source))
    return 0


def check() -> int:
    with open(BUILD, encoding="utf-8") as fh:
        record = json.load(fh)
    problems = []
    version_text = version()
    if record.get("version") != version_text:
        problems.append("build.json names %s, the page is %s" % (record.get("version"), version_text))
    checked = 0
    for name in served_files():
        want = record.get("files", {}).get(name)
        if want is None:
            problems.append("%s is served but not in build.json" % name)
            continue
        got = digest(name)
        checked += 1
        if got != want:
            problems.append("%s differs from build.json" % name)
            continue
        # The record has to be checkable by a stranger with sha256sum and no knowledge of this
        # repository's line-ending policy: the bytes the server sends are the file's bytes. A text
        # file is recorded as its normalised bytes, which is what the committed blob holds on any
        # checkout - and a file with a NUL in its first 8 KB has no line endings at all, so a
        # normalised hash for one is a hash of bytes nobody can download. That was true of
        # docs/img/console-hash-card-390.png until 1.1.295, and this is the assertion that would have
        # caught it without the writer agreeing with itself.
        with open(os.path.join(ROOT, name), "rb") as fh:
            raw = fh.read()
        if b"\x00" in raw[:8192] and want != hashlib.sha256(raw).hexdigest():
            problems.append("%s is a binary file and build.json records a hash that is not its "
                            "bytes, so a reader hashing the download gets a mismatch" % name)
    # The commit the record names has to be the tree these files are. Every hash check above compares the
    # record with the working tree, so a label that lags one commit behind passes all of them and tells a
    # reader the wrong build - which is what happened on 1 January: build.json named c2c96b2 while the
    # app.js it hashed was 1a86bdc's, 50 bytes different. Comparing the record against the named commit's
    # own tree is the only comparison that sees it.
    named_commit = record.get("commit") or ""
    if named_commit:
        for name, want in sorted((record.get("files") or {}).items()):
            if name in STAMP_FILES:
                # The stamp's own files cannot match the commit they name: the commit meta tag and the
                # build line are written after it exists. Everything else must.
                continue
            got = blob_digest(name, named_commit)
            if got and got != want:
                problems.append("%s is recorded as %s's file, but that commit holds different bytes - the "
                                "record names a build the served files are not" % (name, named_commit[:12]))
    for page in PAGES:
        with open(os.path.join(ROOT, page), encoding="utf-8") as fh:
            text = fh.read()
        found = META.search(text)
        if not found:
            problems.append("%s carries no ioctrace-build meta tag" % page)
        elif version_text not in found.group(0):
            problems.append("%s names a different build: %s" % (page, found.group(0)))
        # The commit is the other half of the claim, and it is checked against build.json rather than
        # trusted on its own: a page naming a commit the record does not is the same fault as a page
        # naming a version the record does not.
        said = COMMIT_META.search(text)
        want = record.get("commit")
        if not want:
            problems.append("build.json names no commit, so a reader cannot say which one is served")
        if not said:
            problems.append("%s carries no ioctrace-commit meta tag" % page)
        elif want and said.group(0) != '<meta name="ioctrace-commit" content="%s">' % want:
            problems.append("%s names a different commit: %s" % (page, said.group(0)))
        if page == "index.html":
            # The line a visitor reads, against the record it claims to describe. A page that names a
            # commit, a date or a file count the record does not is the same fault as a meta tag that
            # names another version - and this one is the sentence a person actually meets.
            line = BUILD_LINE.search(text)
            if not line:
                problems.append("index.html carries no build line, so a visitor meets a page that "
                                "cannot say which build it is")
            else:
                fields = (record.get("commit") or "")[:12]
                for want_text in (fields, str(record.get("generated") or ""),
                                  "%d files hashed" % len(record.get("files") or {})):
                    if want_text and want_text not in line.group(0):
                        problems.append("index.html's build line does not carry %r: %s"
                                        % (want_text, line.group(0)))
    # The commit the record names has to EXIST. Comparing the record with the pages catches a page and
    # a record that disagree, but not a record and pages that agree on a commit nobody has - which is
    # the defect soc-suite found in another lane: its checker compared five file hashes and never
    # looked at the commit label, and the label named a commit an identity rewrite had erased, so the
    # page advertised a build that does not exist while every guard was green.
    named = record.get("commit") or ""
    inside = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-inside-work-tree"],
                            capture_output=True, text=True)
    if named and (inside.returncode != 0 or inside.stdout.strip() != "true"):
        # A copied tree is not a repository, so "the commit is absent" would be false: nothing here
        # can answer. The mutation harness copies this tree before breaking one file, and the first
        # version of this check made check_build fail on the UNMODIFIED copy - a case that fails for
        # its own reason proves nothing. The fourth answer: this tree cannot decide.
        print("build: this tree is not inside a git repository, so whether the record's commit %s "
              "exists cannot be decided here; the served files, their hashes and both pages' meta "
              "tags are checked" % named[:12])
    elif named:
        found = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", named + "^{commit}"],
                               capture_output=True)
        if found.returncode != 0:
            shallow = subprocess.run(["git", "-C", ROOT, "rev-parse", "--is-shallow-repository"],
                                     capture_output=True, text=True).stdout.strip()
            if shallow == "true":
                # Three answers, never two: present; absent because this clone is shallow, which is
                # unverifiable and not a failure; absent in a complete clone, which is the failure.
                print("build: commit %s is not in this clone, and this clone is shallow, so its "
                      "absence is unverifiable here rather than wrong" % named[:12])
            else:
                problems.append("build.json names commit %s, which is not in this repository, so the "
                                "page advertises a build that does not exist" % named[:12])
    # The hash a reader can take without a clone: the bytes of the page they downloaded. It is the
    # raw bytes, not the normalised ones, because a reader with `sha256sum index.html` has the raw.
    # A tree with no index.html is a tree this check cannot answer for - a fixture, or a broken
    # checkout. Crashing there is not a verdict: on 31 Dec a test fixture holding only a binary and a
    # record made this line raise FileNotFoundError, which reads as a broken guard rather than as the
    # tree it was given.
    page_path = os.path.join(ROOT, "index.html")
    if not os.path.exists(page_path):
        problems.append("index.html is not in this tree, so the page a reader downloads cannot be "
                        "hashed and this record cannot be checked")
        served_html = ""
    else:
        served_html = hashlib.sha256(page_bytes()).hexdigest()
    if not served_html:
        pass  # already a problem: there is no page to compare the hash with
    elif not record.get("html_sha256"):
        problems.append("build.json carries no html_sha256, so the page cannot be checked by hash")
    elif record["html_sha256"] != served_html:
        # A Windows checkout writes CRLF into a file whose committed blob holds LF, so the bytes on
        # disk are not the bytes this repository stores and GitHub Pages serves. On 31 Dec the Windows
        # job went red with "index.html hashes 74978983bd61 and build.json says 7d2a1c31ce2e" - and
        # 74978983bd61 is exactly the raw hash of the CRLF copy, so the guard blamed the page for the
        # checkout's line endings. That is a wrong probe reading as a broken product. Ask the other
        # question before calling the page wrong: do the same bytes with LF endings match?
        lf_html = hashlib.sha256(page_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()
        if lf_html == record["html_sha256"]:
            print("build: index.html is checked out with CRLF line endings, so the bytes on disk are "
                  "not the bytes this repository stores and serves; with LF endings they hash %s, which "
                  "is what build.json says. A reader hashing a Windows checkout will see the same "
                  "difference - the site serves the repository's bytes." % lf_html[:12])
        else:
            problems.append("index.html hashes %s and build.json says %s, so the page a reader downloads "
                            "is not the page this record describes" % (served_html[:12],
                                                                       record["html_sha256"][:12]))
    if problems:
        for problem in problems:
            print("BUILD: %s" % problem, file=sys.stderr)
        print("BUILD: %d problem(s) across %d served file(s)" % (len(problems), checked), file=sys.stderr)
        return 1
    print("build: %s at commit %s, %d served file(s) match build.json, both pages name the build and "
          "the commit, and index.html hashes %s"
          % (version_text, (record.get("short") or "?")[:12], checked,
             (record.get("html_sha256") or "?")[:12]))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        return write()
    if args.check:
        return check()
    parser.error("one of --write or --check")


if __name__ == "__main__":
    raise SystemExit(main())
