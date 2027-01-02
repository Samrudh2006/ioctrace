#!/usr/bin/env python3
"""Prove that every generator check can fail.

Each generated artefact in this repository has a check that is supposed to notice
when it drifts from the thing that generates it. A check that has never been seen to
reject anything is a script that prints OK, so this one breaks a number in each
artefact, runs the owning check, and requires a non-zero exit. The file is restored
byte-for-byte either way, and the restoration is verified rather than assumed.

It also runs each check on the pristine artefact first: a check that was already
failing would otherwise "reject" the broken copy for the wrong reason and hide the
fact that it never looked at the artefact at all.

    python3 scripts/check_generators_fail.py            # the meta-guard
    python3 scripts/check_generators_fail.py --list     # the cases, without running

What it cannot see: a check that reads the artefact, rebuilds it in memory and
compares the two by a rule looser than equality. The mutations below are single
numbers and single hashes; a check that ignores those passes this and would still
publish a stale number.
"""

from __future__ import annotations

import argparse
import hashlib
import mutation
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from temp_root import mkcase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def progress_path(start: int, stop: int) -> str:
    """Where the run records the case it is on, so a killed run still names it."""
    return os.path.join(tempfile.gettempdir(), "ioctrace-generators-current-%d-%d.txt" % (start, stop))


def announce(number: int, total: int, path: str, start: int, stop: int) -> None:
    """Say which case is starting, and write it down before the work begins.

    On 30 December a slice of eleven cases was killed at the 118-second limit twice, and a slice of
    one case - a mutation to app.js whose rejecting guard drives a browser - was killed on its own.
    Each kill left a bare exit and nothing else: the per-case line below printed on completion, so
    the run could not say which case it died in. That is the shape this lane has already been bitten
    by twice - a verdict that a truncation turns into a green - and it is worth a line of output and
    a file, because a killed process's last flush is the output most likely to be missing.
    """
    line = "%d/%d %s" % (number, total, path)
    print("     %s  running" % line, file=sys.stderr, flush=True)
    try:
        with open(progress_path(start, stop), "w", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except OSError as exc:
        print("     could not record the current case in %s (%s); a killed run will not name it"
              % (progress_path(start, stop), exc), file=sys.stderr, flush=True)


def _first_int(text: str) -> str:
    match = re.search(r"\d+", text)
    if not match:
        raise ValueError("no number to break")
    return text[:match.start()] + str(int(match.group(0)) + 1) + text[match.end():]


def _int_between_markers(text: str) -> str:
    start = text.find("<!-- MEASURED:START -->")
    end = text.find("<!-- MEASURED:END -->")
    if start < 0 or end < start:
        raise ValueError("the measured-section markers are gone")
    block = text[start:end]
    match = re.search(r"\d+", block)
    if not match:
        raise ValueError("no number inside the measured section")
    at = start + match.start()
    return text[:at] + str(int(match.group(0)) + 1) + text[at + len(match.group(0)):]


def _test_count(text: str) -> str:
    pattern = re.compile(r"(?<=# )\d+(?= tests, no network)")
    if not pattern.search(text):
        raise ValueError("the test-count sentence is gone")
    return pattern.sub(lambda m: str(int(m.group(0)) + 1), text, count=1)


def _hero_hover(text: str) -> str:
    """The hero buttons' hover rule, deleted."""
    pattern = re.compile(r"\.btn:hover\{[^}]*\}\n")
    if not pattern.search(text):
        raise ValueError("the hero buttons have no hover rule to delete")
    return pattern.sub("", text, count=1)


def _page_test_tag(text: str) -> str:
    """The test count the landing page states beside its rebuild commands, changed."""
    pattern = re.compile(r"(?<=offline tests: )(\d+)")
    if not pattern.search(text):
        raise ValueError("the landing page states no test count")
    return pattern.sub(lambda m: str(int(m.group(1)) + 1), text, count=1)


def _coverage_token(text: str) -> str:
    """The page's declared source coverage, which the CSV carries on every row."""
    match = re.search(r"var WEB_COVERAGE = \{ read: (\d+), total: (\d+) \};", text)
    if not match:
        raise ValueError("no declared coverage to break")
    return text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]


def _coverage_wiring(text: str) -> str:
    """The batch note's coverage sentence, removed from the page's script."""
    old = ("    var coverage = BATCH.coverageNote(result.coverage);\n"
           "    if (coverage) extra.push(coverage);\n")
    if old not in text:
        raise ValueError("the batch note no longer reads the coverage token")
    return text.replace(old, "", 1)


def _facts_source_count(text: str) -> str:
    """The source count on the facts page, changed."""
    match = re.search(r"(\d+)(?= sources, none of them keyed)", text)
    if not match:
        raise ValueError("the facts page states no source count")
    return text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]


def _matrix_python(text: str) -> str:
    """A Python version in the CI matrix, changed: the facts page has to follow it."""
    match = re.search(r'python: "(\d+\.\d+)"', text)
    if not match:
        raise ValueError("no matrix python version to change")
    return text[:match.start(1)] + "3.11" + text[match.end(1):]


def _capture_field_count(text: str) -> str:
    """The field count the README quotes from a browser capture, changed."""
    match = re.search(r"\*\*(\d+) fields, all \1 carrying", text)
    if not match:
        raise ValueError("no quoted field count from a capture")
    return text[:match.start(1)] + str(int(match.group(1)) + 9) + text[match.end(1):]


def _svg_claim(text: str) -> str:
    """A figure named in the SVG claims file, changed to one figures.json does not carry.

    The shared check reads the drawing from the committed tree, so a working-tree edit to the
    SVG is invisible to it; the claims file it reads from disk is the part a mutation can move.
    """
    match = re.search(r'"figure": "([^"]+)"', text)
    if not match:
        raise ValueError("no claimed figure in the SVG claims file")
    return text[:match.start(1)] + "A figure that does not exist" + text[match.end(1):]


def _drawn_p95(text: str) -> str:
    """The p95 drawn into the header SVG, changed."""
    match = re.search(r">(\d+\.\d+) s<", text)
    if not match:
        raise ValueError("no drawn latency figure")
    return text[:match.start(1)] + "9.999" + text[match.end(1):]


def _case_field_card(text: str) -> str:
    """The field count the landing page states for the case it loads, changed."""
    match = re.search(r">(\d+) here<", text)
    if not match:
        raise ValueError("no loaded-case field count on the page")
    return text[:match.start(1)] + str(int(match.group(1)) - 1) + text[match.end(1):]


def _sidecar_figure(text: str) -> str:
    """A figure recorded in the screenshots sidecar, changed."""
    match = re.search(r'"p95 latency": "(\d+(?:\.\d+)?)"', text)
    if not match:
        raise ValueError("no recorded p95 in the sidecar")
    return text[:match.start(1)] + "9.999" + text[match.end(1):]


def _source_count(text: str) -> str:
    pattern = re.compile(r"\b\d+(?= keyless sources\b)")
    if not pattern.search(text):
        raise ValueError("the sources sentence is gone")
    return pattern.sub(lambda m: str(int(m.group(0)) + 1), text, count=1)


def _asset_hash(text: str) -> str:
    pattern = re.compile(r"\?v=(?P<hash>[0-9a-f]{8})")
    match = pattern.search(text)
    if not match:
        raise ValueError("no content-addressed asset URL")
    old = match.group("hash")
    new = ("0" if old[0] != "0" else "1") + old[1:]
    return text[:match.start("hash")] + new + text[match.end("hash"):]


def _summary_source_errors(text: str) -> str:
    """A number in the derived source-health block of the bench summary."""
    anchor = text.find('"source_availability"')
    if anchor == -1:
        raise ValueError("the derived source-health block is gone")
    match = re.compile(r'"source_errors": (\d+)').search(text, anchor)
    if not match:
        raise ValueError("no source-error count to break")
    old = match.group(1)
    new = str(int(old) + 1)
    return text[:match.start(1)] + new + text[match.end(1):]


def _telemetry_fetch(text: str) -> str:
    """A request to somebody who is not a source, in the shipped JavaScript."""
    if "fetch(" not in text:
        raise ValueError("no fetch call to attach the test to")
    return text + '\nfetch("https://analytics.example.com/collect", {method: "POST"});\n'


def _press_budget(text: str) -> str:
    """The page's stated press budget, changed."""
    match = re.search(r"stops after (\d+) seconds", text)
    if not match:
        raise ValueError("no stated press budget")
    return text[:match.start(1)] + str(int(match.group(1)) + 30) + text[match.end(1):]


def _case_collection_time(text: str) -> str:
    """A capture with its collection time removed, which is what a fixture looks like."""
    match = re.search(r'"collected_at": "[^"]+",?\n?', text)
    if not match:
        raise ValueError("no collection time to remove")
    return text[:match.start()] + text[match.end():]


def _credential_read(text: str) -> str:
    """A key read from the environment, in a source module."""
    return text + '\nimport os\n_KEY = os.environ["VT_API_KEY"]\n'


def _figure_value(text: str) -> str:
    """One published figure, changed."""
    match = re.search(r'"value": "(\d+)"', text)
    if not match:
        raise ValueError("no numeric published figure to break")
    return text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]


def _header_figure(text: str) -> str:
    """The p95 drawn inside the header SVG, moved off the capture's figure."""
    match = re.search(r'(<text x="644" y="152"[^>]*>)([\d.]+) s(<\/text>)', text)
    if not match:
        raise ValueError("no p95 drawn in the header to break")
    return text[:match.start(2)] + "9.999" + text[match.end(2):]


def _page_figure(text: str) -> str:
    """A generated figure inside the page's marked blocks."""
    # Size-agnostic: the card's own type size moved with the page's type scale, and the
    # mutation is about the figure, not the size it is set in.
    match = re.search(r'<b style="font:600 [\d.]+px/1 var\(--mono\)">(\d+) / (\d+)</b>', text)
    if not match:
        raise ValueError("no generated card figure to break")
    return text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]


def _page_number(text: str) -> str:
    """A figure the page's own guard reads, changed - and the change proved by that guard's reader.

    This case took the FIRST "N of M" on the page and incremented it. On 1 January that stopped being a
    figure `check_page.py` reads: the re-rendered hero carried "75 of 75 saved cases replay", a sentence
    that guard does not police, so the mutation changed bytes and proved nothing, and the guard's correct
    acceptance of the broken page was reported as the guard's fault.

    So the case asks the guard what it reads. `check_page.figures()` names the claims the committed run
    makes, the mutation removes one of them from the page, and the guard's own FIGURE reader must then see
    a different set - a case that only asserts "the text changed" passes on any markup move, which is
    exactly what happened here.
    """
    import check_page  # the guard's reader, so the case cannot drift away from what the guard parses

    claims = check_page.figures(check_page.RESULTS)
    if not claims:
        raise ValueError("the committed run states no figure for the page to show")
    label, numerator, denominator = claims[0]
    needle = "%d of %d" % (numerator, denominator)
    if needle not in text:
        raise ValueError("the page does not show %r, which is the claim %r's guard reads"
                         % (needle, label))
    broken = text.replace(needle, "%d of %d" % (numerator + 1, denominator))
    before = [tuple(int(v) for v in pair) for pair in check_page.FIGURE.findall(text)]
    after = [tuple(int(v) for v in pair) for pair in check_page.FIGURE.findall(broken)]
    if before == after:
        raise ValueError("the mutation changed no 'N of M' that the guard reads")
    if (numerator, denominator) in after:
        raise ValueError("the claim %r still appears after the mutation, so this case proves nothing"
                         % needle)
    return broken


def _read_bound_mb(text: str) -> str:
    """The read bound the README states in MB, changed."""
    match = re.search(r"read only to its first (\d+(?:\.\d+)?) MB", text)
    if not match:
        raise ValueError("no stated read bound in MB")
    changed = str(float(match.group(1)) + 0.1)
    return text[:match.start(1)] + changed + text[match.end(1):]


def _parity_omission(text: str) -> str:
    """A page's claim that it runs the same collectors, with one omission taken out."""
    match = re.search(r"without the blocklists and without cross-origin TLS and HTTP headers", text)
    if not match:
        raise ValueError("no parity sentence naming both omissions")
    return text[:match.start()] + "without the blocklists" + text[match.end():]


# artefact, the check that owns it, and the one number (or hash) this guard breaks.
def _limits_test(text: str) -> str:
    """Name a test that does not exist beside a limit that claims to be held by one."""
    marker = "| `test_field_requires_source`"
    if marker not in text:
        raise ValueError("the limits table no longer names test_field_requires_source")
    return text.replace(marker, "| `test_a_test_that_does_not_exist`", 1)


def _remember_refusal(text: str) -> str:
    """Take the numbers out of the sentence that refuses a list over the remembering cap.

    Not the branch - the branch still refuses. Only the sentence stops naming the two numbers, which is
    the part a reader needs: "too long" without them is the silent refusal this page exists to avoid.
    """
    marker = ("\"the list is \" + value.length + \" characters, over the \" +\n"
              "        REMEMBER_LIMIT + \"-character limit for remembering it, so nothing was stored "
              "and nothing was cut\"")
    if marker not in text:
        raise ValueError("the refusal sentence in batch.js has changed shape")
    return text.replace(marker, '"the list is too long to remember, so nothing was stored"', 1)


def _permalink_cap(text: str) -> str:
    """Put a length cap in the permalink encoder, so a long list comes back shorter than it went.

    The page would still copy a link, the fragment would still hold a list, and a three-indicator case
    would still pass. Only a list longer than the cap shows the loss, which is why the permalink guard
    now carries 300 indicators.
    """
    marker = 'return "#i=" + encodeURIComponent(value) + "&n=" + lines;'
    if marker not in text:
        raise ValueError("the permalink encoder in extract.js has changed shape")
    return text.replace(marker, 'return "#i=" + encodeURIComponent(value.slice(0, 400)) + "&n=" + lines;', 1)


def _list_child(text: str) -> str:
    """Put a non-<li> child back inside the mechanisms list, the defect Lighthouse scored at 96."""
    marker = '<li class="chart-item"><figure class="chart">'
    if marker not in text:
        raise ValueError("the chart figure is no longer wrapped in an <li>")
    return text.replace(marker, '<figure class="chart">', 1).replace(
        "</figcaption></figure></li>", "</figcaption></figure>", 1)


def _score_undated(text: str) -> str:
    """Take the date and the build out of a score row, leaving the numbers looking authoritative."""
    marker = "| 2026-12-30, build 1.1.167 |"
    if marker not in text:
        raise ValueError("the 1.1.167 score row is gone or its date has changed")
    return text.replace(marker, "| current |", 1)


def _stage_word(text: str) -> str:
    """Put back the stage label the caption used to claim, which no file in the tool contains."""
    marker = "not_checked</span>"
    if text.count(marker) != 1:
        raise ValueError("the caption no longer names not_checked exactly once")
    return text.replace(marker, "attribute</span>", 1)


def _tmp_literal(text: str) -> str:
    """Put a literal /tmp path back into a test, where tempfile.gettempdir() is now used."""
    marker = 'os.path.join(tempfile.gettempdir(), "does-not-matter.json")'
    if marker not in text:
        raise ValueError("the portable temporary path in test_cli_timeout.py has changed shape")
    return text.replace(marker, '"/tmp/does-not-matter.json"', 1)


def _write_flag_without_writing(text: str) -> str:
    """Offer a --write flag in a script that writes nothing, which is the fault the guard exists for.

    The flag is assembled from pieces at run time rather than written whole here: written whole, this
    function's own source would look like a script offering --write to the guard it is proving, and the guard
    would count this file as one of the scripts that offers it. Two halves that only become the flag when the
    mutation is built keeps the harness invisible to the check it drives.
    """
    marker = 'if __name__ == "__main__":'
    if marker not in text:
        raise ValueError("check_stage_names.py no longer has a __main__ block")
    flag = '_parser.add_argument("--' + 'write", action="store_true")\n'
    injection = ('import argparse as _argparse\n'
                 '_parser = _argparse.ArgumentParser()\n'
                 + flag +
                 '_args = _parser.parse_args()\n')
    return text.replace(marker, injection + marker, 1)


def _band_named(text: str) -> str:
    """Take the fallback out of the band's name, so a missing band reads "undefined" again.

    The first version of this mutation replaced the first call site instead of the helper, and the guard
    still passed: the bandless case is a mismatch, so it never reaches the branch that call site is in. The
    helper is the thing every branch shares.
    """
    marker = 'return (typeof v === "string" && v) ? v : "no band in the file";'
    if marker not in text:
        raise ValueError("the band fallback in app.js has changed shape")
    return text.replace(marker, "return v;", 1)


def _batch_no_basis(text: str) -> str:
    """Drop the words that explain a row with no stored verdict, keeping the branch that refuses it.

    The row is still not counted as reproduced - only the sentence loses "(no score or no basis)", which is
    the part that tells a reader why nothing was compared.
    """
    marker = "(no score or no basis)"
    if marker not in text:
        raise ValueError("the batch note no longer explains a missing verdict")
    return text.replace(marker, "", 1)


def _cli_phrase(text: str) -> str:
    """Make the command line say something else for a missing band than the page says."""
    marker = 'return "no band in the file"'
    if marker not in text:
        raise ValueError("ioctrace/cli.py no longer states the missing-band phrase")
    return text.replace(marker, 'return "band missing"', 1)


def _hero_stamp(text: str) -> str:
    """Change the capture time on the console card's bar by a year.

    The bar states the collection time of the run the hero picture shows; the committed run is what
    makes that checkable, so moving the bar off it must fail scripts/check_hero_stamp.py.
    """
    marker = re.search(r"captured (20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ)", text)
    if not marker:
        raise ValueError("index.html no longer states a capture time on the console card's bar")
    return text.replace(marker.group(0), "captured 2020-01-01T00:00:00Z", 1)


def _invisible_break(text: str) -> str:
    """Put a zero-width space inside the indicator a batch row renders.

    This is the fault a rendered-page check for "the value is on one line" cannot see: on a wide
    layout nowrap holds the line whether or not the character is there, and the character paints
    nothing. The value a reader copies is no longer the hash the run collected, so
    scripts/check_evidence_phone.py has to read the characters themselves and name it.
    """
    marker = "esc(row.indicator) + \"'><td class='mono' data-l='indicator'>\" + esc(row.indicator)"
    if marker not in text:
        raise ValueError("app.js no longer renders a batch row's indicator twice in one row")
    broken = marker.replace("esc(row.indicator)", 'esc(row.indicator).replace(/^(.{4})/, "$1\\u200B")')
    return text.replace(marker, broken, 1)


def _silent_skip(text: str) -> str:
    """Make a guard say it could not decide and then exit 0.

    This is the fault that made five browser guards decorative in CI: the sentence was honest and the
    status was a lie, so every green run counted them as passing. scripts/check_no_silent_skips.py has
    to catch it twice - in the source, and by running the guard with the dependency absent.
    """
    marker = """        print("cta hover: cannot decide - %s is not available here, so nothing was measured """
    if marker not in text:
        raise ValueError("check_cta_hover.py no longer says it cannot decide in the shape this case breaks")
    start = text.index(marker)
    # The status is matched as a shape, not as a literal. This case hunted "return 2" until 1.1.399
    # moved every cannot-decide path to 3, and then it failed with "substring not found" in five CI
    # jobs - a fixture pinned to an exit code, in the same night that seventeen guards corrected one.
    # What the case needs is the NEXT return after the marker and its value to be non-zero; which
    # non-zero number it is does not matter, and pinning it is what went stale.
    found = re.search(r"return (\d+)", text[start:])
    if not found:
        raise ValueError("check_cta_hover.py says it cannot decide and never returns a status after it, "
                         "so this case cannot make it exit 0")
    if int(found.group(1)) == 0:
        raise ValueError("check_cta_hover.py already exits 0 after saying it cannot decide, so this "
                         "case would prove nothing about a guard that does not")
    begin = start + found.start()
    return text[:begin] + "return 0" + text[begin + len(found.group(0)):]


def _slice_gap(text: str) -> str:
    """Type a fixed range over the planned slices, so a job runs cases the plan did not give it.

    The slices are derived from this guard's own case list now, so a slice cannot go one case short:
    there is no second list to keep in step. The fault that replaces it is a workflow that plans and
    then ignores the plan - a run line with its own --from and --count covers the first slice on
    every job and leaves the rest of the cases green without anybody running them, which is the same
    fault wearing the fix's clothes. This replaces the matrix reference with a typed first slice.
    """
    broken, count = re.subn(r"--from\s+\$\{\{\s*matrix\.slice\.from\s*\}\}\s+--count\s+"
                            r"\$\{\{\s*matrix\.slice\.count\s*\}\}",
                            "--from 1 --count 8", text, count=1)
    if not count:
        raise ValueError("the workflow's generator run line no longer takes its range from "
                         "matrix.slice, so there is no typed-over plan for this case to make")
    return broken


def _tolerated_bytecode(text: str) -> str:
    """Add a build artefact git ignores, which no guard may read as a fixture.

    This is the inverse case: the expectation is that the run stays clean. check_no_fixtures.py used
    to decide by filename over the working tree, so a __pycache__/*.pyc left by a local pytest run
    turned the lane red for a file that could never be committed. A guard that fires on a gitignored
    artefact teaches the lane to ignore the guard, and the only way to hold that is a case whose
    requirement is that nothing fires.
    """
    if text:
        raise ValueError("the tolerated artefact is already in the tree, so adding it proves nothing")
    return "a build artefact, not data\n"


def _page_weight(text: str) -> str:
    """Make the landing page state a picture weight that is not the one its files have.

    The sentence sat beside a measured number with no generator behind it, and the guard's failure
    message told the reader to run a command that never touched it. Both halves are now checkable:
    the guard has to notice this, and its own remedy has to fix it.
    """
    match = re.search(r"(\d+\.\d) KB of pictures", text)
    if not match:
        raise ValueError("index.html no longer states a picture weight in the shape this case breaks")
    return text[:match.start(1)] + "%.1f" % (float(match.group(1)) + 3) + text[match.end(1):]


def _layout_change(text: str) -> str:
    """Add a style rule that could alter the verdict card, with the pictures left as they are.

    The hero pictures are the page's claim about what the console looks like; a layout change that is
    not re-captured leaves the page showing something the console no longer does. This is the shape
    that went unnoticed on 30 Dec, when the picture kept showing an overlap the console had fixed.
    """
    if ".replay-result" not in text:
        raise ValueError("style.css no longer carries the verdict card's rules")
    return text + "\n/* a layout change the pictures do not show */\n.replay-result { letter-spacing: 0.01em; }\n"


CASES = [
    ("FACTS.md", ["bench/render_facts.py", "--check"], _first_int,
     "the measured date and every figure in it"),
    ("README.md", ["bench/render_readme.py", "--check"], _int_between_markers,
     "the measured section between the markers"),
    ("BOUNDS.md", ["scripts/render_bounds.py", "--check"], _first_int,
     "every bound and its value"),
    ("README.md", ["scripts/check_test_count.py"], _test_count,
     "the test count the README states"),
    ("index.html", ["scripts/check_test_count.py"], _page_test_tag,
     "the test count the landing page states beside its rebuild commands"),
    ("README.md", ["scripts/check_source_count.py"], _source_count,
     "the collector and source counts"),
    ("FACTS.md", ["scripts/check_source_count.py"], _facts_source_count,
     "the source count on the facts page"),
    ("index.html", ["scripts/check_cta_hover.py"], _hero_hover,
     "the hover state the hero buttons carry, measured on a real pointer"),
    (".github/workflows/cross-platform.yml", ["bench/render_facts.py", "--check"], _matrix_python,
     "the platforms and Python versions the facts page says CI runs"),
    ("README.md", ["scripts/check_browser_capture.py"], _capture_field_count,
     "the numbers the README quotes from a committed browser capture"),
    ("docs/svg-claims.json", ["scripts/check_svg_claims.py", "--repo", "."], _svg_claim,
     "every figure drawn into the header image, against the claim that owns it"),
    ("index.html", ["scripts/check_page_citations.py"], _case_field_card,
     "the numbers the landing page cites from a committed file"),
    ("docs/img/screenshots.json", ["scripts/check_screenshots.py"], _sidecar_figure,
     "the commit the screenshots record, and the figures that commit held"),
    ("README.md", ["scripts/check_page_sources.py"], _parity_omission,
     "the page's claim to run the same collectors, against what it cannot run"),
    ("collect.js", ["scripts/check_page_sources.py"], _coverage_token,
     "the coverage token every downloaded row carries"),
    ("app.js", ["scripts/check_page_sources.py"], _coverage_wiring,
     "the sentence under the batch table that tells a reader what the run could not read"),
    ("console.html", ["scripts/check_asset_versions.py"], _asset_hash,
     "the content hash in every asset URL", "fails", {"restamp": False}),
    ("index.html", ["scripts/render_page.py", "--check"], _page_figure,
     "the generated figures inside the page's marked blocks"),
    ("docs/img/ioctrace-header.svg", ["scripts/render_header_svg.py", "--check"], _header_figure,
     "the three figures the header picture draws, against the capture"),
    ("index.html", ["scripts/check_page.py"], _page_number,
     "the figures the page reports from the bench"),
    ("console.html", ["scripts/check_page_limits.py"], _press_budget,
     "the press limits the page states against the limits the code enforces"),
    ("README.md", ["scripts/check_input_bounds.py"], _read_bound_mb,
     "the input bounds the README and the console state against the bounds the code sets"),
    ("cases/example-com.json", ["scripts/check_no_fixtures.py"], _case_collection_time,
     "every case file is a capture with a collection time, not a fixture"),
    ("ioctrace/sources/dns.py", ["scripts/check_no_credentials.py"], _credential_read,
     "no key, token or account is read anywhere in the package"),
    ("app.js", ["scripts/check_no_telemetry.py"], _telemetry_fetch,
     "no request to anything but a named source, from the shipped pages"),
    ("results/figures.json", ["scripts/render_figures.py", "--check"], _figure_value,
     "every published figure against the file that owns it"),
    ("bench/results/summary.json", ["scripts/check_bench_split.py"], _summary_source_errors,
     "the latency split, source health and capture interval derived from rows.csv"),
    ("README.md", ["scripts/check_limits_backed.py"], _limits_test,
     "the test named beside a limit in the honest-limits table"),
    ("batch.js", ["scripts/check_console_batch.py"], _remember_refusal,
     "the numbers in the sentence that refuses a list over the remembering cap"),
    ("extract.js", ["scripts/check_permalink.py"], _permalink_cap,
     "the list a permalink carries, when the list is longer than a hand-typed one"),
    ("index.html", ["scripts/check_list_markup.py"], _list_child,
     "the list-item rule a list on the landing page has to keep"),
    ("docs/SCORES.md", ["scripts/check_scores_dated.py"], _score_undated,
     "the date and build beside a published score"),
    ("index.html", ["scripts/check_stage_names.py"], _stage_word,
     "the code's own word for a stage, in the caption that claims to use them"),
    ("tests/test_cli_timeout.py", ["scripts/check_no_tmp_paths.py"], _tmp_literal,
     "a temporary path written as a literal instead of from tempfile"),
    ("scripts/check_stage_names.py", ["scripts/check_no_write_flag_without_writing.py"],
     _write_flag_without_writing,
     "a --write flag offered by a script that writes nothing"),
    ("app.js", ["scripts/check_replay_claim.py"], _band_named,
     "the words a replay uses when the file carries no band"),
    ("batch.js", ["scripts/check_replay_claim.py"], _batch_no_basis,
     "the reason a batch row with no stored verdict was not compared"),
    ("ioctrace/cli.py", ["scripts/check_same_phrases.py"], _cli_phrase,
     "the words the command line uses for a missing band, against the page's"),
    ("index.html", ["scripts/check_hero_stamp.py"], _hero_stamp,
     "the capture time the console card's bar states, against the committed run"),
    ("app.js", ["scripts/check_evidence_phone.py"], _invisible_break,
     "a value's characters, where a break the page cannot paint splits a hash"),
    ("scripts/check_cta_hover.py", ["scripts/check_no_silent_skips.py"], _silent_skip,
     "a guard that says it could not decide and then exits 0"),
    (".github/workflows/cross-platform.yml", ["scripts/check_ci_parity.py"], _slice_gap,
     "a run line typed over the workflow's planned generator slices"),
    ("scripts/__pycache__/tolerated_fixture.cpython-312.pyc", ["scripts/check_no_fixtures.py"],
     _tolerated_bytecode, "a gitignored build artefact, which no guard may read as a fixture", "passes"),
    ("index.html", ["scripts/check_page_weight.py"], _page_weight,
     "the page's own weight, beside a number the files hold"),
    ("style.css", ["scripts/check_hero_current.py"], _layout_change,
     "a layout change the hero pictures do not show"),
]


DEFAULT_SHARD = 8


def plan_slices(shard: int = DEFAULT_SHARD, total: int | None = None) -> dict:
    """The slices a run has to be cut into to cover every case exactly once.

    The workflow used to carry this list typed by hand, five from/count/to entries under its matrix,
    and it went one case short the moment a case was added: 44 of 45 covered, CI green over a case
    nobody ran. check_ci_parity.py read the typed matrix and caught it, which is the right guard, but
    the guard was watching a second list that only a person keeps in step with this one. The plan now
    comes from CASES, the workflow takes its matrix from this function, and check_ci_parity compares
    the plan with the cases instead of reading a hand-written range.
    """
    total = len(CASES) if total is None else total
    if shard < 1:
        raise ValueError("a slice of %d cases is not a slice" % shard)
    slices, start = [], 1
    while start <= total:
        count = min(shard, total - start + 1)
        slices.append({"from": start, "count": count, "to": start + count - 1})
        start += count
    return {"total": total, "shard": shard, "slices": slices}


def stated_ratio() -> tuple:
    """The counts the README states for this guard's own cases: (broken, broken total, tolerated, tolerated total).

    The README tells a reader how many artefacts this guard breaks and how many it requires a run to
    tolerate, and both numbers were typed by hand beside numbers the guard counts - the same defect
    the cases below exist to catch, in the sentence that reports the catching. A missing sentence is
    (-1, -1, -1, -1) so the run says so instead of comparing nothing.
    """
    try:
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return (-1, -1, -1, -1)
    broken = re.search(r"requires it to fail: \*\*(\d+) of (\d+)\*\*", text)
    tolerated = re.search(r"requires the run to stay clean: \*\*(\d+) of (\d+)\*\*", text)
    if not broken or not tolerated:
        return (-1, -1, -1, -1)
    return (int(broken.group(1)), int(broken.group(2)), int(tolerated.group(1)), int(tolerated.group(2)))


def tracked() -> list:
    """Every file the tree carries, staged or not, so the copy holds what a commit would hold.

    The index alone is not enough: a new guard is untracked until it is staged, and a case that runs
    it would otherwise report "already fails" because the file is missing from the copy.
    """
    names = []
    for extra in ([], ["-o", "--exclude-standard"]):
        listing = subprocess.run(["git", "ls-files", "-z"] + extra, cwd=ROOT, capture_output=True,
                                 check=True)
        names.extend(name.decode("utf-8") for name in listing.stdout.split(b"\0") if name)
    return sorted(set(names))


def mirror(dest: str) -> None:
    """A throwaway copy of the tree under /tmp, so no check ever writes to a tracked path.

    This guard breaks a file on purpose. It used to do that in the repository and restore it in a
    finally - which a SIGKILL skips, leaving a tracked file stating a number the code contradicts.
    Every read and every write now happens in this copy; the repository is only read. The copy is a
    plain file copy rather than a tar stream because tar over these 547 files measured 9.1s against
    0.2s for the copy loop, and the guard has to run the whole suite inside one call's budget.
    """
    for name in tracked():
        source = os.path.join(ROOT, name)
        target = os.path.join(dest, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(source, target)
    # .git is not copied. It holds thousands of loose objects on a filesystem where copying the tree
    # took over a minute, and the guards in the copy only ever read it - to answer "is this commit in
    # this repository". So the copy gets a small .git of its own: the refs and HEAD, plus an alternates
    # file pointing at the real object store. Nothing is written into the original, and the copy still
    # answers git questions about the real history.
    source_git = os.path.join(ROOT, ".git")
    target_git = os.path.join(dest, ".git")
    os.makedirs(os.path.join(target_git, "objects", "info"), exist_ok=True)
    # No trailing newline: opened in text mode on Windows, "\n" becomes CRLF, and git then reads
    # the object directory as "...objects\r" and reports that it does not exist. That took the
    # Windows unit suite red on 30 December through a test that runs this mirror.
    with open(os.path.join(target_git, "objects", "info", "alternates"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(os.path.join(source_git, "objects"))
    for name in ("HEAD", "config", "packed-refs", "index", "shallow"):
        source = os.path.join(source_git, name)
        if os.path.exists(source):
            shutil.copy2(source, os.path.join(target_git, name))
    for folder, _dirs, files in os.walk(os.path.join(source_git, "refs")):
        relative = os.path.relpath(folder, source_git)
        target_folder = os.path.join(target_git, relative)
        os.makedirs(target_folder, exist_ok=True)
        for name in files:
            shutil.copy2(os.path.join(folder, name), os.path.join(target_folder, name))
    probe = subprocess.run(["git", "cat-file", "-e", "HEAD^{tree}"], cwd=dest, capture_output=True, text=True)
    if probe.returncode != 0:
        raise SystemExit("the copy cannot read the repository's history: %s" % probe.stderr.strip())


def status_of(root: str) -> str:
    """The tracked state of a tree, so a run can prove it left the repository as it found it."""
    result = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root,
                            capture_output=True, text=True)
    return result.stdout


class NotUnderTest(Exception):
    """The mutation changed a file the page does not load, so the case would prove nothing."""


def served_stamp(work: str, path: str):
    """The hash build.json records for this file, or None when it is not a served asset.

    The page loads its scripts and stylesheets by the hash build.json records for them, so a
    mutation to one of those files is only under test once the record names the mutated bytes. A
    case that mutates app.js without re-stamping runs the guard against the unmutated page: the
    guard passes, the mutation sits in the source, and nothing says the test was vacuous.
    """
    try:
        with open(os.path.join(work, "build.json"), encoding="utf-8") as fh:
            files = json.load(fh).get("files") or {}
    except (OSError, ValueError):
        return None
    return files.get(path.replace(os.sep, "/"))


def restamp(work: str) -> None:
    """Point the copy's pages and build record at the bytes now on disk."""
    for script in ("stamp_assets.py", "stamp_build.py"):
        subprocess.run([PY, os.path.join("scripts", script), "--write"], cwd=work,
                       capture_output=True, text=True)


def run(case, mutate: bool, work: str) -> tuple:
    path, command, change = case[:3]
    full = os.path.join(work, path)
    # A case may add an artefact that is not in the tree at all - a build file a guard must
    # tolerate - so a missing path is an empty original rather than an error, and the restore
    # removes it again.
    exists = os.path.exists(full)
    original = b""
    if exists:
        with open(full, "rb") as fh:
            original = fh.read()
    text = original.decode("utf-8")
    guarded = [os.path.join(work, command[0])] + list(command[1:])
    if not mutate:
        result = subprocess.run([PY] + guarded, cwd=work, capture_output=True, text=True)
        return result.returncode, (result.stdout + result.stderr).strip()
    served = served_stamp(work, path)
    try:
        # The write, the proof that it changed the file, and the restore all live in mutation.py,
        # so a case cannot run a guard against bytes it never broke.
        with mutation.mutated(full, change, missing_ok=True):
            options = case[5] if len(case) > 5 else {}
            if served and options.get("restamp", True):
                # Re-stamp the copy, then require the record to name the bytes now on disk. The
                # comparison is against the file as it stands after stamping, not against the text
                # this case wrote: stamping rewrites a page's own asset references, so a case that
                # mutates console.html has its bytes legitimately changed again before the guard
                # runs. What must hold is that the page serves the mutated file (the record matches
                # the disk) and that the file is still mutated (it differs from what the case
                # started with).
                restamp(work)
                with open(full, "rb") as fh:
                    on_disk = fh.read()
                now = served_stamp(work, path)
                actual = hashlib.sha256(on_disk).hexdigest()
                if now != actual:
                    raise NotUnderTest(
                        "%s is a served asset and the copy's build record says %r for it while the "
                        "file on disk hashes to %r, so the page would not have served the bytes this "
                        "case broke" % (path, (now or "")[:12], actual[:12]))
                if on_disk == original:
                    raise NotUnderTest(
                        "%s is a served asset and stamping the copy put the original bytes back, so "
                        "the mutation this case wrote is not in the file the page loads" % path)
            elif served:
                # A case about the record itself - the asset hash in the page's own URLs - cannot be
                # re-stamped, because stamping is what puts the hash back. It runs as written, and
                # the disagreement between the page and its file is the fault it creates; if the
                # record still agrees with the bytes on disk, the case proved nothing.
                with open(full, "rb") as fh:
                    on_disk = fh.read()
                if served_stamp(work, path) == hashlib.sha256(on_disk).hexdigest():
                    raise NotUnderTest(
                        "%s is a served asset and the copy's build record still agrees with the "
                        "mutated bytes, so this case never put the page out of step with its own "
                        "file" % path)
            result = subprocess.run([PY] + guarded, cwd=work, capture_output=True, text=True)
    finally:
        if served:
            # Put the copy's record back in step with the restored file, or the next case in this
            # run would be measured against a page that no longer matches its own build record. The
            # restore itself is mutation.mutated's job, and it has already happened by now.
            restamp(work)
    return result.returncode, (result.stdout + result.stderr).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--from", dest="start", type=int, default=1,
                        help="first case to run (1-based); with --count, run a slice of the cases")
    parser.add_argument("--count", type=int, default=None,
                        help="how many cases to run from --from; the slice prints its own range")
    parser.add_argument("--plan", action="store_true",
                        help="print the slices that cover every case, as JSON, for the workflow's matrix")
    parser.add_argument("--shard-size", dest="shard_size", type=int, default=DEFAULT_SHARD,
                        help="cases per slice when planning")
    parser.add_argument("--github-output", dest="github_output", default=None,
                        help="append the plan as slices= and total= to this file, for a workflow step")
    args = parser.parse_args()

    # The workflow's matrix comes from here. A plan over no cases would cover nothing and read as
    # green, so it is a refusal with the absent thing named, not an empty list.
    if args.plan:
        if not CASES:
            print("cannot decide the generator slices: this tree lists no generator cases, so a plan "
                  "would cover nothing and every CI job would be green over no case at all")
            return 3
        plan = plan_slices(shard=args.shard_size)
        if args.github_output:
            with open(args.github_output, "a", encoding="utf-8") as handle:
                handle.write("slices=%s\ntotal=%d\n"
                             % (json.dumps(plan["slices"], separators=(",", ":")), plan["total"]))
        print(json.dumps(plan, indent=2))
        return 0

    if args.list:
        for case in CASES:
            path, command, _, what = case[:4]
            expect = case[4] if len(case) > 4 else "fails"
            verb = "breaks" if expect == "fails" else "adds"
            print(f"{path}: {' '.join(command)}   ({verb} {what})")
        return 0

    # A single command here is capped at about two minutes and this guard runs 44 cases twice
    # each, so it is run in slices. A slice is honest only if the slices together are the whole
    # set: the slices are planned from CASES by --plan and the workflow's matrix is that plan, every
    # slice prints its range, and the coverage sentence in the README is checked by the slice that
    # reaches the last case.
    total = len(CASES)
    start = max(1, args.start)
    stop = total if args.count is None else min(total, start - 1 + max(0, args.count))
    if start > total or stop < start:
        print("check_generators_fail: cases %d-%d of %d is not a slice of the %d cases this guard has"
              % (start, stop, total, total), file=sys.stderr)
        return 1
    complete = start == 1 and stop == total
    print("cases %d-%d of %d; a run killed part way through leaves the case it died in at %s%s"
          % (start, stop, total, progress_path(start, stop),
             "" if complete else "; the coverage sentence is checked by the run "
                                  "that reaches the last case"))

    before = status_of(ROOT)
    work = mkcase(prefix="gen-fail-")
    mirror(work)
    problems, rejected, tolerated = [], 0, 0
    for number, case in list(enumerate(CASES, 1))[start - 1:stop]:
        started = time.time()
        path, command, _, what = case[:4]
        announce(number, len(CASES), path, start, stop)
        # Two kinds of case. "fails" breaks an artefact and requires the guard to notice; "passes"
        # adds something a guard must tolerate and requires the run to stay clean. A guard whose
        # purpose is not to fire - it must not read a gitignored build file as a fixture, must not
        # read a wrapped label as a missing field - cannot be held by the first kind at all, and
        # the second kind is only worth anything if it is printed as its own result rather than
        # inferred from a run that never happened.
        expect = case[4] if len(case) > 4 else "fails"
        try:
            clean_code, clean_output = run(case, mutate=False, work=work)
        except ValueError as exc:
            problems.append(f"{path}: the guard could not run - {exc}")
            continue
        if clean_code != 0:
            # The guard's own line, not just the fact that it failed: a case reported as "already
            # fails" with no reason is a red build nobody can act on. On 30 December the cta-hover
            # case failed this way in CI and passed locally, and the log held no reason at all.
            said = [line for line in clean_output.splitlines() if line.strip()]
            problems.append(f"{path}: {' '.join(command)} already fails on the artefact as committed, "
                            f"so it cannot show it would notice a change - it said "
                            f"{said[-1][:200] if said else '(nothing)'}")
            continue
        try:
            code, output = run(case, mutate=True, work=work)
        except NotUnderTest as exc:
            problems.append(f"{path}: the mutation never reached the page - {exc}")
            continue
        except (ValueError, mutation.MutationNotApplied) as exc:
            problems.append(f"{path}: the guard could not break it - {exc} (the artefact changed shape)")
            continue
        first = output.splitlines()[0] if output else "(no output)"
        print("     %d/%d %s  %.1fs" % (number, len(CASES), path, time.time() - started),
              file=sys.stderr, flush=True)
        if expect == "passes":
            if code == 0:
                tolerated += 1
                print(f"ok   {path}  tolerated by {' '.join(command)}: {first[:120]}")
            else:
                problems.append(f"{path}: {' '.join(command)} REJECTED an artefact it must tolerate - it "
                                f"adds {what} and the check exited {code}, which is a finding where there "
                                f"is no fault")
        elif code == 0:
            problems.append(f"{path}: {' '.join(command)} ACCEPTED a broken artefact - it breaks {what} "
                            f"and the check still exited 0")
        else:
            rejected += 1
            print(f"ok   {path}  rejected by {' '.join(command)}: {first[:120]}")

    shutil.rmtree(work, ignore_errors=True)
    after = status_of(ROOT)
    if after != before:
        problems.append("the repository's tracked state changed during this run, so a check wrote to "
                        "a tracked path instead of the copy: before %r, after %r"
                        % (before.strip(), after.strip()))
    # The sentence states the coverage of the whole set, so every slice can check it: while this
    # guard only ran on one machine the complete run was the only run there was, but CI now runs
    # slices, and a slice that skipped the sentence would leave it unread on every push.
    stated = stated_ratio()
    breaks = sum(1 for case in CASES if (case[4] if len(case) > 4 else "fails") == "fails")
    keeps = len(CASES) - breaks
    if stated == (-1, -1, -1, -1):
        problems.append("README.md no longer states how many artefacts this guard breaks and how many "
                        "runs it requires to stay clean, so a reader cannot check the coverage the way "
                        "the sentence claims")
    else:
        if stated[0] != breaks or stated[1] != breaks:
            problems.append("README.md says %d of %d generator cases are broken; this guard has %d case(s) "
                            "whose expectation is a failure, so the sentence a reader checks the coverage "
                            "with is out of date" % (stated[0], stated[1], breaks))
        if stated[2] != keeps or stated[3] != keeps:
            problems.append("README.md says %d of %d artefacts must be tolerated; this guard has %d case(s) "
                            "whose expectation is that the run stays clean, so that sentence is out of date"
                            % (stated[2], stated[3], keeps))

    if problems:
        for problem in problems:
            print("FAIL " + problem)
        print(f"{len(problems)} generator check(s) do not prove they can fail (cases {start}-{stop} of {total})")
        return 1
    if complete:
        print(f"every generator check rejects a broken artefact or tolerates a good one: "
              f"{breaks} case(s) must fail, {keeps} must stay clean, {len(CASES)} of {len(CASES)} checked")
    else:
        print("cases %d-%d of %d: %d rejected a broken artefact, %d tolerated a good one"
              % (start, stop, total, rejected, tolerated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
