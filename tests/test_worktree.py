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


def git(*args, data=None, root=None):
    return subprocess.run(["git", "-C", root or ROOT] + list(args), capture_output=True, input=data)


def normalise(data):
    """CRLF and lone CR become LF, so a checkout's line endings are not a difference."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def blob_sha(data):
    """The sha git would give these bytes, so a file and a commit compare like for like."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def head_tree(root=None):
    """{path: blob sha} for every file in HEAD."""
    out = git("ls-tree", "-r", "-z", "HEAD", root=root).stdout
    tree = {}
    for entry in out.split(b"\0"):
        if not entry:
            continue
        meta, _, path = entry.partition(b"\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == b"blob":
            tree[path.decode()] = parts[2].decode()
    return tree


def head_blobs(tree, root=None):
    """{path: bytes} for every file in HEAD, read in one `git cat-file --batch`."""
    if not tree:
        return {}
    order = list(tree)
    request = b"".join(sha.encode() + b"\n" for sha in tree.values())
    out = git("cat-file", "--batch", data=request, root=root).stdout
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


def dirty_paths(root=None):
    """Paths git reports as staged or modified, from the porcelain status."""
    out = git("status", "--porcelain", "-z", root=root).stdout
    dirty = set()
    for entry in out.split(b"\0"):
        if len(entry) < 4:
            continue
        dirty.add(entry[3:].decode())
    return dirty


def mismatches(root=ROOT):
    """Files git calls clean whose content is not what HEAD holds, as sentences."""
    if git("rev-parse", "--git-dir", root=root).returncode != 0:
        return None
    tree = head_tree(root)
    if not tree:
        return None
    dirty = dirty_paths(root)
    wrong = []
    suspect = {}
    for path, committed in tree.items():
        if path in dirty:
            continue
        full = os.path.join(root, path)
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
    # Only a file whose normalised hash did not match costs a blob read, and the blob
    # is then compared as content rather than trusted as an id: a blob that itself
    # holds CRLF has a CRLF id, so an id comparison alone would call it a difference
    # for ever.
    if suspect:
        for path, committed in head_blobs({p: sha for p, (sha, _) in suspect.items()}, root).items():
            on_disk = suspect[path][1]
            if normalise(on_disk) != normalise(committed):
                wrong.append("%s - git calls it clean, and its content is not the committed blob" % path)
    return wrong


class WorktreeMatchesHeadTests(unittest.TestCase):
    def test_no_clean_file_differs_from_its_committed_content(self):
        wrong = mismatches()
        if wrong is None:
            self.skipTest("not a git checkout with commits, so there is nothing to compare")
        self.assertEqual(wrong, [], "files git calls clean whose content is not what the commit holds:\n  "
                         + "\n  ".join(wrong))

    def test_a_blob_that_itself_holds_crlf_is_compared_as_content(self):
        """The half a line-ending normalisation alone does not cover.

        A repository that committed CRLF has a CRLF blob id, so comparing the
        normalised file's hash with that id calls every such file a difference. The
        blob is read and compared as content instead.
        """
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            git("init", "-q", root=tmp)
            git("config", "user.name", "T", root=tmp)
            git("config", "user.email", "t@example.com", root=tmp)
            path = os.path.join(tmp, "list.csv")
            with open(path, "wb") as fh:
                fh.write(b"a,b\r\nc,d\r\n")
            git("add", "list.csv", root=tmp)
            git("commit", "-q", "-m", "crlf blob", root=tmp)
            # The working file still holds CRLF and git calls it clean, so the guard
            # must accept it: the blob's own id is a CRLF id.
            self.assertEqual(mismatches(tmp), [])
            # One character changed, the same length. Restoring mtime alone does not
            # reproduce the lie - git also reads ctime and the nanosecond field, and it
            # caught that attempt here - so the "git calls it clean" state is made
            # explicit with assume-unchanged, which is the same shape the stat cache
            # produced: git stops hashing the file.
            git("update-index", "--assume-unchanged", "list.csv", root=tmp)
            with open(path, "wb") as fh:
                fh.write(b"a,b\r\nc,e\r\n")
            self.assertEqual(git("status", "--porcelain", "-z", root=tmp).stdout, b"",
                             "the stat cache must still call this clean for the test to mean anything")
            wrong = mismatches(tmp)
            self.assertEqual(len(wrong), 1, wrong)
            self.assertIn("list.csv", wrong[0])


if __name__ == "__main__":
    unittest.main()
