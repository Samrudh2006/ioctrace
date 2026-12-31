#!/usr/bin/env python3
"""What the landing page actually costs a visitor, and a budget it may not cross.

Every number on this page is generated from a file that owns it. The page's own weight was the one number
nobody had: the tool's latency is measured, benchmarked and published, and the page that publishes it had
never been weighed at all.

The budget covers the page's own code - the markup, its inline CSS, the scripts and stylesheets it links - and
not the pictures or the font files. Pictures are content: they are chosen, they are lazily loaded, and a
budget on them would be a budget on the artwork. The fonts are the same: `fonts/fonts.css` declares 70 faces
and a browser picks the two or three it needs, so summing them offline would measure the catalogue rather
than the download.

What the budget does cover is the part that grows a line at a time in commits about something else, and that
is what it is for: the page's markup is 87 KB today, most of it inline CSS, and nothing was watching it.

Bytes here are bytes on disk: the size of each file in the repository, which is what the deploy serves. It is
not a transfer size - GitHub Pages compresses text on the wire - so the budget is deliberately loose.

    python3 scripts/check_page_weight.py
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import atomic_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDGET_FILE = os.path.join(ROOT, "scripts", "page_weight.json")
MEASURED = os.path.join(ROOT, "results", "page_weight.json")
PAGE = "index.html"

REF = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)


def local(path: str) -> str | None:
    """The repository path a reference names, or None when it is not a local asset."""
    if not path or path.startswith(("#", "http://", "https://", "//", "mailto:", "data:")):
        return None
    path = path.split("?")[0].split("#")[0]
    if not path or path.endswith(".html") or path.endswith(".xml") or path.endswith(".md"):
        # A link to another page is a navigation, not part of this page's weight.
        return None
    if path.startswith("./"):
        path = path[2:]
    return path


CODE = (".html", ".js", ".css", ".svg")


def weight(page_name: str) -> tuple:
    """(files, missing, code_bytes) for everything one page loads.

    Pictures are collected too, so the pass line can say what they weigh, but they are not counted
    against the budget: see the module docstring for why.
    """
    files, missing = {}, []
    with open(os.path.join(ROOT, page_name), encoding="utf-8") as fh:
        page = fh.read()
    files[page_name] = os.path.getsize(os.path.join(ROOT, page_name))
    pending = [name for name in (local(ref) for ref in REF.findall(page)) if name]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        full = os.path.join(ROOT, name)
        if not os.path.exists(full):
            missing.append(name)
            continue
        files[name] = os.path.getsize(full)
        if name.endswith(".css"):
            with open(full, encoding="utf-8") as fh:
                for ref in CSS_URL.findall(fh.read()):
                    target = local(ref)
                    if not target or not target.endswith(CODE):
                        # The font files a stylesheet declares are the catalogue, not the download.
                        continue
                    pending.append(os.path.normpath(os.path.join(os.path.dirname(name), target)))
    code = sum(size for name, size in files.items() if name.endswith(CODE))
    return files, missing, code


def measure_pages(pages: list) -> tuple:
    """({page: {code_bytes, code_files, picture_bytes, picture_files}}, problems)."""
    measured, problems = {}, []
    for entry in pages:
        page_name = entry["page"]
        if not os.path.exists(os.path.join(ROOT, page_name)):
            problems.append("%s is budgeted and does not exist" % page_name)
            continue
        files, missing, total = weight(page_name)
        if missing:
            for name in missing:
                problems.append("%s loads %s, which is not in the repository" % (page_name, name))
            continue
        pictures = {name: size for name, size in files.items() if not name.endswith(CODE)}
        measured[page_name] = {
            "code_bytes": total,
            "code_files": len([n for n in files if n.endswith(CODE)]),
            "picture_bytes": sum(pictures.values()),
            "picture_files": len(pictures),
            "largest": max(files.items(), key=lambda item: item[1])[0],
        }
    return measured, problems


WEIGHT_SENTENCE = re.compile(r"\d+\.\d KB of code and \d+\.\d KB of pictures")


def write() -> int:
    """Record the measurement and put it into the page's own sentence.

    The page states its weight beside a measured number, and the failure message used to tell the reader
    to run `render_page.py --write` afterwards - a command that never touched this sentence, because the
    sentence is not one of the regions render_page fills. A remedy that does nothing costs more than a
    vague one: it returns success, changes nothing, and teaches the reader that the message is not worth
    trusting. This writes the sentence itself, so the remedy the message names is the remedy that works.
    """
    with open(BUDGET_FILE, encoding="utf-8") as fh:
        pages = json.load(fh).get("pages") or []
    measured, problems = measure_pages(pages)
    if problems:
        for problem in problems:
            print("PAGE WEIGHT: %s" % problem, file=sys.stderr)
        return 1
    atomic_io.write_text(MEASURED, json.dumps(
        {"_comment": "Written by scripts/check_page_weight.py --write. What each page's own code and "
                     "pictures weigh in the committed files; the landing page states these numbers and "
                     "this guard compares its sentence with them.",
         "pages": measured}, indent=1) + "\n")
    landing = measured.get(PAGE)
    if landing:
        sentence = "%.1f KB of code and %.1f KB of pictures" % (
            landing["code_bytes"] / 1024.0, landing["picture_bytes"] / 1024.0)
        path = os.path.join(ROOT, PAGE)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if not WEIGHT_SENTENCE.search(text):
            print("PAGE WEIGHT: %s no longer states its own weight in the shape this writes, so the "
                  "sentence was left alone" % PAGE, file=sys.stderr)
            return 1
        atomic_io.write_text(path, WEIGHT_SENTENCE.sub(sentence, text, count=1))
        print("page weight: recorded %d page(s) in results/page_weight.json and wrote %r into %s"
              % (len(measured), sentence, PAGE))
        return 0
    print("page weight: recorded %d page(s) in results/page_weight.json" % len(measured))
    return 0


def ledger_problems(budget: dict) -> list:
    """The cap has a history, and the history has to end where the cap is.

    The console cap was raised five times in two days with the reason in a prose note and the number
    changed quietly each time, which made it a log of how much the page had grown rather than a limit.
    The ledger is the record: one line per raise, chained from the value it replaced. A cap edited
    without a line under it now fails here, and so does a chain with a hole in it.
    """
    ledger = budget.get("ledger")
    if not isinstance(ledger, list) or not ledger:
        return ["page_weight.json has no ledger: a cap with no history is a current value, not a budget"]
    problems = []
    for entry in budget.get("pages") or []:
        page = entry["page"]
        cap = int(entry["budget_bytes"])
        mine = [line for line in ledger if line.get("page") == page]
        if not mine:
            continue
        for earlier, later in zip(mine, mine[1:]):
            if int(earlier["to"]) != int(later["from"]):
                problems.append("%s: the ledger jumps from %s to %s, so a raise went unrecorded"
                                % (page, earlier["to"], later["from"]))
        if int(mine[-1]["to"]) != cap:
            problems.append("%s: the cap is %d and the last ledger line ends at %s - a raise without a "
                            "line is a number that changed quietly" % (page, cap, mine[-1]["to"]))
        for line in mine:
            if not str(line.get("reason") or "").strip():
                problems.append("%s: a ledger line for %s carries no reason" % (page, line.get("date")))
    return problems


def decide(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true",
                        help="record the measurement in results/page_weight.json")
    args = parser.parse_args(argv)
    if args.write:
        return write()
    with open(BUDGET_FILE, encoding="utf-8") as fh:
        budget = json.load(fh)
    pages = budget.get("pages") or []
    if not pages:
        print("PAGE WEIGHT: page_weight.json budgets no page, so nothing was weighed", file=sys.stderr)
        return 1
    problems, lines = [], []
    problems.extend(ledger_problems(budget))
    measured_now, measure_problems = measure_pages(pages)
    problems.extend(measure_problems)
    for entry in pages:
        page_name = entry["page"]
        limit = int(entry["budget_bytes"])
        if page_name not in measured_now:
            continue
        files, missing, total = weight(page_name)
        pictures = {name: size for name, size in files.items() if not name.endswith(CODE)}
        largest = max(files.items(), key=lambda item: item[1])
        lines.append("%s: %.1f KB of code in %d file(s) (budget %.1f KB), plus %.1f KB of pictures "
                     "in %d file(s); largest file %s at %.1f KB"
                     % (page_name, total / 1024.0, len([n for n in files if n.endswith(CODE)]),
                        limit / 1024.0, sum(pictures.values()) / 1024.0, len(pictures),
                        largest[0], largest[1] / 1024.0))
        if total > limit:
            problems.append("%s is %.1f KB, over its %.1f KB budget by %.1f KB - either take "
                            "something out or raise the budget in scripts/page_weight.json and say "
                            "why in the commit"
                            % (page_name, total / 1024.0, limit / 1024.0,
                               (total - limit) / 1024.0))
    if problems:
        for problem in problems:
            print("PAGE WEIGHT: %s" % problem, file=sys.stderr)
        print("PAGE WEIGHT: %d problem(s) across %d budgeted page(s)" % (len(problems), len(pages)),
              file=sys.stderr)
        return 1
    # The page states its own weight; the sentence and this measurement must agree, and the
    # recorded file the renderer reads must be this measurement, not an older one.
    landing = measured_now.get(PAGE)
    if landing:
        expected = "%.1f KB of code and %.1f KB of pictures" % (
            landing["code_bytes"] / 1024.0, landing["picture_bytes"] / 1024.0)
        with open(os.path.join(ROOT, PAGE), encoding="utf-8") as fh:
            page_text = fh.read()
        if expected not in page_text:
            problems.append("%s states its own weight as something other than %r - run "
                            "scripts/check_page_weight.py --write" % (PAGE, expected))
        try:
            with open(MEASURED, encoding="utf-8") as fh:
                recorded = json.load(fh)["pages"].get(PAGE)
        except (OSError, ValueError, KeyError):
            recorded = None
        if recorded is None:
            problems.append("results/page_weight.json does not record %s - run "
                            "scripts/check_page_weight.py --write" % PAGE)
        elif (recorded.get("code_bytes"), recorded.get("picture_bytes")) != (
                landing["code_bytes"], landing["picture_bytes"]):
            problems.append("results/page_weight.json records %r and %r bytes for %s; the files "
                            "weigh %r and %r now - run scripts/check_page_weight.py --write"
                            % (recorded.get("code_bytes"), recorded.get("picture_bytes"), PAGE,
                               landing["code_bytes"], landing["picture_bytes"]))
    if problems:
        for problem in problems:
            print("PAGE WEIGHT: %s" % problem, file=sys.stderr)
        print("PAGE WEIGHT: %d problem(s) across %d budgeted page(s)" % (len(problems), len(pages)),
              file=sys.stderr)
        return 1
    for line in lines:
        print("page weight: " + line)
    print("page weight: the landing page states %s and the files weigh the same"
          % ("%.1f KB of code and %.1f KB of pictures"
             % (landing["code_bytes"] / 1024.0, landing["picture_bytes"] / 1024.0))
          if landing else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(decide())
