#!/usr/bin/env python3
"""On a phone, every evidence row shows its source URL and fetch time without sideways scrolling.

The console's central claim is that every field carries the source URL and the UTC fetch time, so a
reader can check the verdict. The evidence table has five columns. At 390px the table was wider than
its panel, so the last two - the URL and the fetch time, the two values the claim is about - sat off
the right edge behind a horizontal scroll, and the source name wrapped into four lines, making one
row 140px tall.

Below 700px each row is now a labelled block. This guard replays a committed case in a browser (no
network: replay recomputes from the file) and requires, at 390px:

  * the table has rows and the header row is not shown;
  * every cell sits inside the viewport, and every cell carries the label it is drawn with;
  * every row contains a source URL and a UTC time;
  * the page itself does not scroll sideways - a long unbreakable token in a note list made the
    whole console 546px wide at a 390px viewport.

At 1440px it requires the opposite: the header row shown and five columns per row, so the phone
layout has not leaked onto the desktop table.

    python3 scripts/check_evidence_phone.py
    python3 scripts/check_evidence_phone.py --page /tmp/console.html --case /tmp/case.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

import chrome_launch
from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, "bench", "results", "cases", "benign-6pm.com.json")
BATCH = os.path.join(ROOT, "cases", "batch-example.json")
# a case whose verdict carries four signals, so the signals table has rows to measure
SIGNALS = os.path.join(ROOT, "bench", "results", "cases", "malicious-rbxawards.info.json")
WIDTHS = ((390, 844, "phone"), (1440, 900, "desktop"))


# A value can be split by a character the page cannot show: a zero-width space, a soft hyphen, a
# zero-width joiner or a byte-order mark inside a hash, a domain or a token. No rendered-page check
# for "this value is on one line" can see it - on a wide layout nowrap suppresses the break whether
# or not the character is there - so the check reads the characters themselves. The damage is not
# visual: a copied hash that carries one fails an equality check, and the value splits on the phone
# layout where wrapping is forced.
INVISIBLE = {0x200B: "ZERO WIDTH SPACE", 0x00AD: "SOFT HYPHEN", 0x200C: "ZERO WIDTH NON-JOINER",
             0x200D: "ZERO WIDTH JOINER", 0xFEFF: "ZERO WIDTH NO-BREAK SPACE"}


def invisible_breaks(cells, where, problems):
    """Count cells read and report any whose text carries an invisible break character."""
    read = 0
    for cell in cells:
        text = cell.get("text") or ""
        read += 1
        for char in text:
            if ord(char) in INVISIBLE:
                problems.append("%s: the %r cell's text carries U+%04X (%s), so the value it shows is "
                                "not the value a reader copies (%r)"
                                % (where, cell.get("label"), ord(char), INVISIBLE[ord(char)],
                                   text.replace(char, "<U+%04X>" % ord(char))[:60]))
                break
    return read


def replay(chrome, ws_client, page_path, case_path, width, height, port,
           file_input="#replay", table_selector="table.evidence", body_selector="#fields"):
    profile = mkcase(prefix="cdp-evidence-")
    proc = subprocess.Popen(
        [chrome, "--headless=new", "--remote-debugging-port=%d" % port, "--no-sandbox",
         "--disable-gpu", "--window-size=%d,%d" % (width, height), "--user-data-dir=" + profile,
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        targets = None
        for _ in range(40):
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/json" % port, timeout=10) as fh:
                    targets = json.load(fh)
                break
            except Exception:
                time.sleep(0.5)
        if not targets:
            return None
        page = [t for t in targets if t["type"] == "page"][0]
        ws = ws_client.create_connection(page["webSocketDebuggerUrl"], timeout=120)
        counter = [0]

        def call(method, **params):
            counter[0] += 1
            ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
            while True:
                message = json.loads(ws.recv())
                if message.get("id") == counter[0]:
                    return message.get("result", {})

        def ev(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True).get(
                "result", {}).get("value")

        call("Page.enable")
        call("Runtime.enable")
        call("DOM.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
             mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(page_path))
        for _ in range(60):
            time.sleep(0.3)
            if ev("document.readyState") == "complete":
                break
        time.sleep(0.6)
        document = call("DOM.getDocument", depth=-1)
        node = call("DOM.querySelector", nodeId=document["root"]["nodeId"], selector=file_input)
        if not node.get("nodeId"):
            return {"error": "the console has no %s input, so a saved file cannot be replayed"
                             % file_input}
        call("DOM.setFileInputFiles", files=[os.path.abspath(case_path)], nodeId=node["nodeId"])
        for _ in range(60):
            time.sleep(0.4)
            if ev('document.querySelectorAll("%s tr").length' % body_selector):
                break
        js = """(function () {
            var rows = Array.prototype.slice.call(document.querySelectorAll('__BODY__ tr'));
            var head = document.querySelector('__TABLE__ thead');
            return JSON.stringify({
                rows: rows.length,
                headShown: head ? getComputedStyle(head).display !== 'none' : null,
                rowsText: rows.map(function (tr) {
                    return Array.prototype.map.call(tr.querySelectorAll('td'), function (td) {
                        return (td.textContent || '').trim();
                    });
                }),
                cells: Array.prototype.map.call(document.querySelectorAll('__BODY__ td'), function (td) {
                    var r = td.getBoundingClientRect();
                    var cs = getComputedStyle(td);
                    var a = td.querySelector('a');
                    var acs = a ? getComputedStyle(a) : null;
                    var rg = document.createRange(); rg.selectNodeContents(td);
                    var tops = Array.prototype.slice.call(rg.getClientRects())
                        .filter(function (x) { return x.height > 0; })
                        .map(function (x) { return Math.round(x.top); });
                    var lines = tops.filter(function (v, i) { return tops.indexOf(v) === i; }).length;
                    return {label: td.getAttribute('data-l'), left: Math.round(r.left),
                            right: Math.round(r.right), row: rows.indexOf(td.parentNode),
                            sw: td.scrollWidth, cw: td.clientWidth,
                            cls: td.className || '', lines: lines,
                            whiteSpace: acs ? acs.whiteSpace : cs.whiteSpace,
                            textOverflow: acs ? acs.textOverflow : cs.textOverflow,
                            title: a ? a.getAttribute('title') : null,
                            text: (td.textContent || '').trim()};
                }),
                errorNotes: Array.prototype.map.call(document.querySelectorAll('#errors li'), function (li) {
                    var a = li.querySelector('.err-url a');
                    var acs = a ? getComputedStyle(a) : null;
                    var clone = li.cloneNode(true);
                    var strip = clone.querySelector('.err-url');
                    if (strip) { clone.removeChild(strip); }
                    return {text: (li.textContent || '').trim().slice(0, 120),
                            sentence: (clone.textContent || '').trim().slice(0, 160),
                            hasUrl: !!(a && /:\/\//.test(li.textContent || '')),
                            whiteSpace: acs ? acs.whiteSpace : null,
                            textOverflow: acs ? acs.textOverflow : null,
                            title: a ? a.getAttribute('title') : null,
                            url: a ? (a.textContent || '').trim() : null};
                }),
                actions: Array.prototype.map.call(document.querySelectorAll('.actions > *'), function (b) {
                    var r = b.getBoundingClientRect();
                    return {label: (b.textContent || '').trim().slice(0, 24), width: Math.round(r.width),
                            top: Math.round(r.top), right: Math.round(r.right)};
                }),
                copies: Array.prototype.map.call(document.querySelectorAll('__BODY__ .copy'), function (b) {
                    var r = b.getBoundingClientRect();
                    return {row: rows.indexOf(b.closest('tr')), right: Math.round(r.right),
                            width: Math.round(r.width)};
                }),
                viewport: window.innerWidth,
                pageScroll: document.documentElement.scrollWidth,
                hostScrollLeft: (function () {
                    var t = document.querySelector('__TABLE__');
                    var host = t && t.closest ? t.closest('.table-scroll') : null;
                    return host ? host.scrollWidth - host.clientWidth : 0;
                })(),
                perRow: rows.length ? rows[0].querySelectorAll('td').length : 0
            });
        })()""".replace("__BODY__", body_selector).replace("__TABLE__", table_selector)
        data = json.loads(ev(js))
        ws.close()
        return data
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def decide(page_path: str, case_path: str) -> int:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    try:
        import websocket as ws_client
    except Exception:
        ws_client = None
    if not chrome or ws_client is None:
        missing = ("headless Chrome (no google-chrome, chromium or chromium-browser on PATH)"
                   if not chrome else "websocket-client (python -m pip install websocket-client)")
        print("evidence phone: cannot decide - %s is not available here, so nothing was measured "
              "and this is not a pass"
              % missing)
        return 3
    if not os.path.exists(case_path):
        print("EVIDENCE: no case file at %s to replay" % case_path, file=sys.stderr)
        return 1

    problems, examined, batch_rows, signal_rows, note_cells = [], 0, 0, 0, 0
    label_cells, value_lines, value_shaped, cells_read = 0, 0, 0, 0
    for index, (width, height, label) in enumerate(WIDTHS):
        # One launch that does not come up is an environment fault, not a fault in the table, and
        # the retry lives in one module so sixteen guards do not each carry a copy of it.
        data = chrome_launch.retry(
            lambda p: replay(chrome, ws_client, page_path, case_path, width, height, p), 9418 + index,
            announce=lambda line: print("evidence phone: " + line, file=sys.stderr))
        if data is None:
            print("evidence phone: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if data.get("error"):
            problems.append("%dpx: %s" % (width, data["error"]))
            continue
        if not data["rows"]:
            problems.append("%dpx: the replay produced no evidence rows, so nothing was examined"
                            % width)
            continue
        examined += data["rows"]
        cells_read += invisible_breaks(data["cells"], "%dpx evidence" % width, problems)
        if label == "phone":
            # the page itself must not scroll sideways: a long unbreakable token in one of the
            # notes lists made the whole console 546px wide at a 390px viewport, which no
            # per-cell check would have noticed
            if data["pageScroll"] > data["viewport"]:
                problems.append("390px: the page scrolls sideways (document scrollWidth %d against "
                                "a %dpx viewport)" % (data["pageScroll"], data["viewport"]))
            if data["headShown"]:
                problems.append("390px: the five-column header is still shown")
            if data.get("hostScrollLeft", 0) > 1:
                problems.append("390px: the evidence table keeps %dpx of sideways scroll even though "
                                "its rows are blocks, so a reader drags a scrollbar over content the "
                                "blocks already show" % data["hostScrollLeft"])
            for cell in data["cells"]:
                if cell["sw"] > cell["cw"] + 1:
                    problems.append("390px: a %r cell holds %dpx of content in a %dpx box, so %dpx of "
                                    "the value is cut off at the cell edge"
                                    % (cell["label"], cell["sw"], cell["cw"],
                                       cell["sw"] - cell["cw"]))
                if not cell["label"]:
                    problems.append("390px: a cell carries no label (%r), so its column is unnamed"
                                    % cell["text"][:30])
                if cell["right"] > data["viewport"] + 1 or cell["left"] < -1:
                    problems.append("390px: a %r cell runs to x=%d..%d outside the %dpx viewport"
                                    % (cell["label"], cell["left"], cell["right"], data["viewport"]))
            for number, cells in enumerate(data["rowsText"], 1):
                text = " ".join(cells)
                # a TLS check's provenance is a socket:// address, not an https:// one, so the
                # test is for a scheme at all rather than for the scheme this table mostly holds
                if "://" not in text:
                    problems.append("390px: row %d shows no source URL (%r)" % (number, text[:60]))
                if not any(":" in c and "T" in c for c in cells):
                    problems.append("390px: row %d shows no UTC fetch time (%r)" % (number, text[:60]))
            # The verdict card's two buttons stack at 390 and kept their own widths, so a
            # deliberate stack read as a wrap that happened. Stacked siblings share one width.
            actions = [a for a in data.get("actions", []) if a["top"] > 0]
            if len(actions) > 1 and len({a["top"] for a in actions}) == len(actions):
                widths = {a["width"] for a in actions}
                if len(widths) > 1:
                    problems.append("390px: the verdict card's stacked buttons are %s wide, not one "
                                    "width: %s" % (sorted(widths), [a["label"] for a in actions]))
                for a in actions:
                    if a.get("right", 0) > data["viewport"] + 1:
                        problems.append("390px: the stacked control %r ends %dpx past the %dpx "
                                        "viewport" % (a["label"], a["right"] - data["viewport"],
                                                      data["viewport"]))
                stacked_checked = len(actions)
            else:
                stacked_checked = 0
        else:
            if not data["headShown"]:
                problems.append("1440px: the header row is hidden on a desktop table")
            if data["perRow"] != 5:
                problems.append("1440px: rows carry %d cells, not 5" % data["perRow"])
            # The source URL is a value, not prose: `word-break: break-all` split
            # "...in-addr.arpa&type=PTR" into "ar" and "pa" on the next line, and no width
            # measurement could see it because the text wrapped instead of overflowing. A URL
            # cell keeps one line with an ellipsis and carries the whole value in its title.
            # The URL cell's own rule can widen the table: `white-space: nowrap` on the cell made
            # the evidence table 1145px wide and pushed the last column off the panel, which no
            # rule about the cell's text could see. At 1440 every cell stays inside the viewport
            # and the table keeps no sideways scroll.
            for cell in data["cells"]:
                # A cell that holds a value does not break inside the value, at any width. The
                # timestamp split as "2026-12-" / "27T06:16:49Z" and passed the two-line label
                # rule: a label may wrap because wrapping does not change its meaning, a value may
                # not, because a split value is a different value.
                if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", (cell["text"] or "").strip()):
                    value_shaped += 1
                    if (cell.get("lines") or 0) != 1:
                        problems.append("1440px: the timestamp %r is split across %d lines"
                                        % (cell["text"], cell["lines"]))
                # A value that does not fit must break inside its own cell: with fixed column
                # widths a 400-character TXT value ran over the Source column, which is a picture
                # a width check cannot see unless it asks each cell about itself.
                if cell["sw"] > cell["cw"] + 1:
                    problems.append("1440px: a %r cell's content is %dpx wide inside a %dpx box, so "
                                    "it runs over the next column (%r)"
                                    % (cell.get("label"), cell["sw"], cell["cw"], cell["text"][:50]))
                if cell["right"] > data["viewport"] + 1:
                    problems.append("1440px: a %r cell ends %dpx past the %dpx viewport, so the table "
                                    "grew wider than the page (%r)"
                                    % (cell.get("label"), cell["right"] - data["viewport"],
                                       data["viewport"], cell["text"][:50]))
            if data["hostScrollLeft"] > 0:
                problems.append("1440px: the evidence table keeps %dpx of sideways scroll"
                                % data["hostScrollLeft"])
            # A source error's URL is a value, not prose: inside the sentence it broke mid-token.
            for note in data.get("errorNotes", []):
                note_cells += 1
                # The sentence must carry no URL at all. Checked on every note, not only on the
                # ones that already have the new shape: a rule that only looks at notes carrying
                # an .err-url block passes the moment the block is removed, which is the fault it
                # exists to catch.
                if "://" in note["sentence"]:
                    problems.append("1440px: a source-error sentence still carries a URL inside its "
                                    "text (%r)" % note["sentence"][:80])
                if not note["hasUrl"]:
                    continue
                if note["whiteSpace"] != "nowrap" or note["textOverflow"] != "ellipsis":
                    problems.append("1440px: a source-error URL is not one line with an ellipsis "
                                    "(%r, %r)" % (note["whiteSpace"], note["textOverflow"]))
                if not note["title"] or note["title"] != note["url"]:
                    problems.append("1440px: a source-error URL does not carry the whole value in its "
                                    "title (%r)" % (note["url"] or "")[:60])
            # A label is not data. At 1440 the Source column was 75px wide, so
            # "OpenPhish community feed (public download)" stood five lines tall and every row
            # was that tall too. Fixed widths make it two. The Value column is exempt and says
            # why: it holds a variable-length data value (a DNS TXT record ran to thirteen lines)
            # and truncating data would hide the thing the row exists to show.
            url_lines = 0
            for cell in data["cells"]:
                label = (cell.get("label") or "")
                if label == "value":
                    value_lines = max(value_lines, cell.get("lines") or 0)
                    continue
                # The source URL is exempt for the same reason as the value, and one stronger: it
                # is a data value whose whole job is to be checkable, so it wraps to as many lines
                # as the URL needs rather than being cut or squeezed to keep a row short.
                if "url" in (cell.get("cls") or ""):
                    url_lines = max(url_lines, cell.get("lines") or 0)
                    continue
                label_cells += 1
                if (cell.get("lines") or 0) > 2:
                    problems.append("1440px: the %r cell wraps to %d lines (%r), so a label is "
                                    "setting the row's height"
                                    % (label, cell["lines"], cell["text"][:50]))
            urls = [c for c in data["cells"] if "url" in (c.get("cls") or "")]
            url_cells = 0
            if not urls:
                problems.append("1440px: no source URL cell was found, so the URL rule was not examined")
            for cell in urls:
                url_cells += 1
                # The URL is shown whole now: it wraps at any character rather than being cut with an
                # ellipsis, because a provenance column that truncates cannot do the one thing it is
                # for. The old rule required nowrap plus an ellipsis; this requires the opposite.
                if cell["textOverflow"] == "ellipsis":
                    problems.append("1440px: a source URL cell is cut with an ellipsis (%r), so the "
                                    "reader cannot see the URL the page promises to show"
                                    % cell["text"][:60])
                if cell["whiteSpace"] == "nowrap":
                    problems.append("1440px: a source URL cell is held on one line with white-space "
                                    "nowrap, so a long URL is cut rather than wrapped (%r)"
                                    % cell["text"][:60])
                if not cell["title"] or cell["title"] != cell["text"]:
                    problems.append("1440px: a source URL cell's link does not carry the full URL in "
                                    "its title, so a cut URL cannot be recovered (%r)"
                                    % cell["text"][:60])

    # The batch table is a second nine-column table in the same console, and at 390 it showed
    # only Indicator and Kind: the score, the band and the failure count sat 500px off the right
    # edge with nothing saying the table scrolled. Same fault, same check.
    for index, (width, height, label) in enumerate(WIDTHS):
        data = chrome_launch.retry(
            lambda p: replay(chrome, ws_client, page_path, BATCH, width, height, p,
                             file_input="#batch-replay", table_selector="table.batch",
                             body_selector="#batch-rows"), 9438 + index,
            announce=lambda line: print("batch phone: " + line, file=sys.stderr))
        if data is None:
            print("batch phone: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if data.get("error"):
            problems.append("%dpx batch: %s" % (width, data["error"]))
            continue
        if not data["rows"]:
            problems.append("%dpx batch: the replay produced no rows, so nothing was examined"
                            % width)
            continue
        batch_rows += data["rows"]
        cells_read += invisible_breaks(data["cells"], "%dpx batch" % width, problems)
        if label == "phone":
            if data["pageScroll"] > data["viewport"]:
                problems.append("390px batch: the page scrolls sideways (document scrollWidth %d "
                                "against a %dpx viewport)" % (data["pageScroll"], data["viewport"]))
            if data["headShown"]:
                problems.append("390px batch: the nine-column header is still shown")
            if data.get("hostScrollLeft", 0) > 1:
                problems.append("390px batch: the batch table keeps %dpx of sideways scroll even "
                                "though its rows are blocks" % data["hostScrollLeft"])
            for cell in data["cells"]:
                if cell["sw"] > cell["cw"] + 1:
                    problems.append("390px batch: a %r cell holds %dpx of content in a %dpx box, so "
                                    "%dpx is cut off at the cell edge"
                                    % (cell["label"], cell["sw"], cell["cw"],
                                       cell["sw"] - cell["cw"]))
                if cell["right"] > data["viewport"] + 1 or cell["left"] < -1:
                    problems.append("390px batch: a %r cell runs to x=%d..%d outside the %dpx "
                                    "viewport" % (cell["label"], cell["left"], cell["right"],
                                                  data["viewport"]))
                if not cell["label"] and cell["text"] not in ("", "copy"):
                    problems.append("390px batch: a cell carries no column name (%r), so a reader "
                                    "cannot tell what the number is" % cell["text"][:30])
            by_row = {}
            for cell in data["cells"]:
                by_row.setdefault(cell["row"], {})[cell["label"] or ""] = cell["text"]
            for number, cells in sorted(by_row.items()):
                # a skipped or unqueried row has no score to show; a queried one must show both
                # its score and its band, because that pair is the whole answer of a batch run
                if cells.get("score", "").strip() == "":
                    problems.append("390px batch: row %d shows no score" % (number + 1))
                if cells.get("band", "").strip() == "" and cells.get("status", "").strip() == "":
                    problems.append("390px batch: row %d shows neither a band nor a reason"
                                    % (number + 1))
            for copy in data["copies"]:
                if copy["right"] > data["viewport"] + 1 or copy["width"] < 20:
                    problems.append("390px batch: the copy button on row %d is %dpx wide ending at "
                                    "x=%d, outside the %dpx viewport"
                                    % (copy["row"] + 1, copy["width"], copy["right"],
                                       data["viewport"]))
        else:
            if not data["headShown"]:
                problems.append("1440px batch: the header row is hidden on a desktop table")
            if data["perRow"] != 9:
                problems.append("1440px batch: rows carry %d cells, not 9" % data["perRow"])

    # The signals table is the third table on the console and the only one not inside a scroll
    # box: with four signals it made the whole page scroll sideways at 390.
    for index, (width, height, label) in enumerate(WIDTHS):
        data = chrome_launch.retry(
            lambda p: replay(chrome, ws_client, page_path, SIGNALS, width, height, p,
                             file_input="#replay", table_selector="table.signals",
                             body_selector="#signals"), 9458 + index,
            announce=lambda line: print("signals phone: " + line, file=sys.stderr))
        if data is None:
            print("signals phone: cannot decide - the browser never answered at %dpx, so nothing was measured "
                  "and this is not a pass" % width)
            return 3
        if data.get("error"):
            problems.append("%dpx signals: %s" % (width, data["error"]))
            continue
        if not data["rows"]:
            problems.append("%dpx signals: the replay produced no signal rows, so nothing was "
                            "examined" % width)
            continue
        signal_rows += data["rows"]
        cells_read += invisible_breaks(data["cells"], "%dpx signals" % width, problems)
        if label == "phone":
            if data["pageScroll"] > data["viewport"]:
                problems.append("390px signals: the page scrolls sideways (document scrollWidth %d "
                                "against a %dpx viewport)" % (data["pageScroll"], data["viewport"]))
            if data["headShown"]:
                problems.append("390px signals: the four-column header is still shown")
            for cell in data["cells"]:
                if cell["sw"] > cell["cw"] + 1:
                    problems.append("390px signals: a %r cell holds %dpx of content in a %dpx box"
                                    % (cell["label"], cell["sw"], cell["cw"]))
                if cell["right"] > data["viewport"] + 1 or cell["left"] < -1:
                    problems.append("390px signals: a %r cell runs to x=%d..%d outside the %dpx "
                                    "viewport" % (cell["label"], cell["left"], cell["right"],
                                                  data["viewport"]))
                if not cell["label"]:
                    problems.append("390px signals: a cell carries no column name (%r)"
                                    % cell["text"][:30])
        else:
            if not data["headShown"]:
                problems.append("1440px signals: the header row is hidden on a desktop table")
            if data["perRow"] != 4:
                problems.append("1440px signals: rows carry %d cells, not 4" % data["perRow"])

    if not cells_read:
        problems.append("no cell's text was read at all, so this guard examined nothing and cannot "
                        "say whether a value carries an invisible break character")

    if problems:
        for problem in problems[:12]:
            print("EVIDENCE: %s" % problem, file=sys.stderr)
        print("EVIDENCE: %d problem(s) across %d evidence row(s), %d batch row(s) and %d signal "
              "row(s) at %d width(s)"
              % (len(problems), examined, batch_rows, signal_rows, len(WIDTHS)), file=sys.stderr)
        return 1
    print("evidence phone: %d evidence row(s) replayed from %s, %d batch row(s) from %s and %d "
          "signal row(s) from %s, at 390 "
          "every row shows its source URL and UTC fetch time, every batch row shows its score and "
          "band and its copy button, all inside the viewport with named cells, no cell holding "
          "content wider than itself and no table keeping a sideways scroll, at 1440 all three "
          "tables keep their columns and %d source URL cell(s) show the whole URL, wrapping rather "
          "than ending in an ellipsis, %d label cell(s) wrap to at most 2 lines (the value and URL "
          "columns are exempt and hold up to %d and %d), %d value-shaped cell(s) (a UTC timestamp) stay on one "
          "line, %d cell(s) read and none carries an invisible break character (U+200B, U+00AD, "
          "U+200C-200D, U+FEFF), %d stacked control(s) share one width"
          % (examined, os.path.basename(case_path), batch_rows, os.path.basename(BATCH), signal_rows,
             os.path.basename(SIGNALS), url_cells, label_cells, value_lines, url_lines, value_shaped,
             cells_read, stacked_checked))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", default=os.path.join(ROOT, "console.html"))
    parser.add_argument("--case", default=CASE)
    args = parser.parse_args()
    return decide(args.page, args.case)


if __name__ == "__main__":
    raise SystemExit(main())
