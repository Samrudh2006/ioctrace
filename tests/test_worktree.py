"""A file git calls clean, whose content is not what the commit holds.

This is the hazard that made a sibling lane report a change its pushed commit did
not contain: `git add -A` answered "unmodified" from the stat cache, because the
index already held that path with the same size and mtime, so it never hashed the
file and the edit was never staged. The commit message described a change the
commit did not carry, and nothing in the working tree could show it - the file on
disk was correct.

So this test does not trust `git status`. It hashes every tracked file on disk and
compares it with the blob HEAD holds, and it fails on any file that is both
reported clean and different from its committed content. A file with uncommitted
work is expected here and is skipped: the question is only whether git is calling
something clean that is not.

It runs in the working checkout, which is the one place the omission is invisible,
and in CI, where the checkout should be exactly HEAD.
"""

import hashlib
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True)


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


def dirty_paths():
    """Paths git reports as staged or modified, from the porcelain status."""
    out = git("status", "--porcelain", "-z").stdout
    dirty = set()
    for entry in out.split(b"\0"):
        if len(entry) < 4:
            continue
        path = entry[3:].decode()
        dirty.add(path)
        # A rename record carries the original path in the next field.
        if entry[:2] in (b"R ", b" R", b"RM", b"MR"):
            dirty.add(path)
    return dirty


def blob_sha(data):
    """The sha git would give these bytes, so disk and commit are compared like for like."""
    header = ("blob %d\0" % len(data)).encode()
    return hashlib.sha1(header + data).hexdigest()


class WorktreeMatchesHeadTests(unittest.TestCase):
    def test_no_clean_file_differs_from_its_committed_content(self):
        if git("rev-parse", "--git-dir").returncode != 0:
            self.skipTest("not a git checkout, so there is no commit to compare against")
        tree = head_tree()
        if not tree:
            self.skipTest("HEAD holds no files to compare")
        dirty = dirty_paths()
        wrong = []
        for path, committed in tree.items():
            if path in dirty:
                continue
            full = os.path.join(ROOT, path)
            if not os.path.exists(full):
                wrong.append("%s - git calls it clean, and it is missing from the working tree" % path)
                continue
            with open(full, "rb") as fh:
                on_disk = blob_sha(fh.read())
            if on_disk != committed:
                wrong.append("%s - git calls it clean, and its content is not the committed blob" % path)
        self.assertEqual(wrong, [], "files git calls clean whose content is not what the commit holds:\n  "
                         + "\n  ".join(wrong))


if __name__ == "__main__":
    unittest.main()
