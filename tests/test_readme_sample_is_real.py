"""The README's sample of the tool's output is a real run, and it names the build it came from.

What it would catch that nothing else does: the README carried a sample block that printed a line
the tool does not print - "1 corroborating signal from 7 keyless collectors (12 sources)" - under a
date from a capture nobody could reproduce. `check_source_count.py` read the two numbers in it and
was satisfied, because they were right; nothing asked whether the sentence around them was output.
Prose that names a value no run produces is the same defect in two repositories in one afternoon.

A block is a captured sample when its fence says so: ```text captured with ioctrace <version> on
<date>. This test requires that marking, requires the version to be the build in this tree, and
requires the block's lines to be the head of `docs/sample-output.txt`, which is the output of one
real run. Change the renderer and the sample stops matching; bump the version and the sample has to
be re-captured rather than left to drift.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
TRANSCRIPT = os.path.join(ROOT, "docs", "sample-output.txt")

FENCE = re.compile(r"^```(.*)$")
CAPTURED = re.compile(r"captured with ioctrace (\d+\.\d+\.\d+) on \d{4}-\d{2}-\d{2}")
TRANSCRIPT_NAMED = re.compile(r"of (docs/[\w.-]+\.txt)")


def blocks(text):
    """Every fenced block in `text`, as (info string, body lines)."""
    out, info, body = [], None, []
    for line in text.splitlines():
        if info is None:
            match = FENCE.match(line)
            if match:
                info, body = match.group(1).strip(), []
            continue
        if line.strip() == "```":
            out.append((info, body))
            info = None
            continue
        body.append(line)
    return out


def version():
    with open(os.path.join(ROOT, "ioctrace", "__init__.py"), encoding="utf-8") as handle:
        return re.search(r'__version__ = "([^"]+)"', handle.read()).group(1)


class ReadmeSampleTests(unittest.TestCase):
    def test_every_sample_block_is_a_captured_run_of_this_build(self):
        with open(README, encoding="utf-8") as handle:
            found = [b for b in blocks(handle.read()) if b[1] and b[1][0].startswith("$ ioctrace")]
        self.assertTrue(found, "the README shows no sample of the tool's output at all")
        problems = []
        for info, body in found:
            named = CAPTURED.search(info)
            if not named:
                problems.append("%s: the block is not marked 'captured with ioctrace <version> on <date>'"
                                % body[0])
                continue
            if named.group(1) != version():
                problems.append("%s: the sample names build %s and this tree is %s"
                                % (body[0], named.group(1), version()))
            named_file = TRANSCRIPT_NAMED.search(info)
            if not named_file:
                problems.append("%s: the block does not name the transcript it came from" % body[0])
                continue
            with open(os.path.join(ROOT, named_file.group(1)), encoding="utf-8") as handle:
                real = handle.read().splitlines()
            printed = body[1:]
            if printed != real[:len(printed)]:
                first = next((n for n, (a, b) in enumerate(zip(printed, real)) if a != b), None)
                problems.append("%s: line %s of the sample is not the line the run printed (%r against %r)"
                                % (body[0], (first or 0) + 1,
                                   printed[first] if first is not None else printed[-1],
                                   real[first] if first is not None else "(end of transcript)"))
        self.assertEqual(problems, [], "\n".join(problems))

    def test_every_named_transcript_covers_the_sample(self):
        # A transcript trimmed shorter than the sample would make the prefix check compare a
        # sample against nothing; a transcript equal to the sample is the replay block, which
        # prints the whole run.
        with open(README, encoding="utf-8") as handle:
            found = [b for b in blocks(handle.read()) if b[1] and b[1][0].startswith("$ ioctrace")]
        for info, body in found:
            named = TRANSCRIPT_NAMED.search(info)
            self.assertIsNotNone(named, body[0])
            with open(os.path.join(ROOT, named.group(1)), encoding="utf-8") as handle:
                real = handle.read().splitlines()
            self.assertGreaterEqual(len(real), len(body) - 1,
                                    "%s is shorter than the sample that quotes it" % named.group(1))


if __name__ == "__main__":
    unittest.main()
