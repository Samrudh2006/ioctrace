"""A file git calls clean, whose content is not what the commit holds.

This is the hazard that made a sibling lane report a change its pushed commit did
not contain: `git add -A` answered "unmodified" from the stat cache, because the
index already held that path with the same size and mtime, so it never hashed the
file and the edit was never staged. The commit message described a change the
commit did not carry, and nothing in the working tree could show it - the file on
disk was correct.

So this test does not trust `git status`. It reads every tracked file on disk and
compares it with the blob HEAD holds, and it fails on any file that is both
reported clean and different from its committed content. A file with uncommitted
work is expected here and is skipped: the question is only whether git is calling
something clean that is not.

Line endings are normalised before the comparison, on both sides. A Windows
checkout with `core.autocrlf=true` writes CRLF into a working file whose blob holds
LF, and git is right to call that clean - a byte comparison without normalisation
calls two CSVs edits and turns the Windows jobs red for nothing. The cost is
stated rather than hidden: **a change to line endings alone is not caught by this
test; a change to content is.** That is the trade it makes, and the alternative
(a guard that fails on every Windows checkout) is the guard people switch off.

It runs in the working checkout, which is the one place the omission is invisible,
and in CI, where the checkout should be exactly HEAD.
"""

import hashlib
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git(*args, data=None):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, input=data)


def normalise(data):
    """CRLF and lone CR become LF, so a checkout's line endings are not a difference."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def blob_sha(data):
    """The sha git would give these bytes, so a file and a commit compare like for like."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def head_tree():
    """{path: blob sha} for every file in HEAD."""
    out = git("ls-tree", "-r", "-z", "HEAD").stdout
    tree = {}
    for entry in out.split(b"\0"):
        if not entry:
            continue
        meta, _, path = entry.partition(b"\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == b"blob":
            tree[path.decode()] = parts[2].decode()
    return tree


def head_blobs(tree):
    """{path: bytes} for every file in HEAD, read in one `git cat-file --batch`."""
    if not tree:
        return {}
    order = list(tree)
    request = b"".join(sha.encode() + b"\n" for sha in tree.values())
    out = git("cat-file", "--batch", data=request).stdout
    blobs = {}
    at = 0
    for path in order:
        end = out.index(b"\n", at)
        header = out[at:end].split()
        if len(header) < 3:
            break
        size = int(header[2])
        start = end + 1
        blobs[path] = out[start:start + size]
        at = start + size + 1
    return blobs


def dirty_paths():
    """Paths git reports as staged or modified, from the porcelain status."""
    out = git("status", "--porcelain", "-z").stdout
    dirty = set()
    for entry in out.split(b"\0"):
        if len(entry) < 4:
            continue
        dirty.add(entry[3:].decode())
    return dirty


class WorktreeMatchesHeadTests(unittest.TestCase):
    def test_no_clean_file_differs_from_its_committed_content(self):
        if git("rev-parse", "--git-dir").returncode != 0:
            self.skipTest("not a git checkout, so there is no commit to compare against")
        tree = head_tree()
        if not tree:
            self.skipTest("HEAD holds no files to compare")
        dirty = dirty_paths()
        wrong = []
        suspect = {}
        for path, committed in tree.items():
            if path in dirty:
                continue
            full = os.path.join(ROOT, path)
            if not os.path.exists(full):
                wrong.append("%s - git calls it clean, and it is missing from the working tree" % path)
                continue
            with open(full, "rb") as fh:
                on_disk = fh.read()
            # The fast path: the normalised bytes hash to the committed blob, which is
            # the answer for every file in an LF checkout and for a CRLF one too.
            if blob_sha(normalise(on_disk)) == committed:
                continue
            suspect[path] = (committed, on_disk)
        # Only a file whose normalised hash did not match costs a blob read - a blob
        # that itself holds CRLF, which normalising the file alone cannot rule out.
        for path, committed in (head_blobs({p: s for p, (s, _) in suspect.items()}) if suspect else {}).items():
            on_disk = suspect[path][1]
            if normalise(on_disk) != normalise(committed):
                wrong.append("%s - git calls it clean, and its content is not the committed blob" % path)
        self.assertEqual(wrong, [], "files git calls clean whose content is not what the commit holds:\n  "
                         + "\n  ".join(wrong))


if __name__ == "__main__":
    unittest.main()
