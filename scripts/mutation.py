"""Break a file for a test, and prove it was broken.

A harness that mutates an artefact and then runs a guard is only testing the guard if the mutation
is actually in the bytes the guard reads. When it is not - the write went to another copy, a stamping
step put the original back, the transform matched nothing - the guard passes, the harness reports a
clean result, and the case proves nothing. That failure is invisible from the outside: the run looks
exactly like a guard that noticed the fault.

So the write, the assertion that the bytes changed, and the assertion that they were put back live in
one place, and a harness uses this context manager rather than writing to a file itself. The checks
cannot be forgotten because there is no other way to get a mutated file out of this module.

    with mutated(path, lambda text: text.replace("308", "999")) as target:
        run_the_guard(target)
    # here the file is byte-for-byte what it was, or this raised
"""

from __future__ import annotations

import os


class MutationNotApplied(RuntimeError):
    """The transform left the file as it found it, so the guard would run on unmodified bytes."""


def _read(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


class _Mutated:
    def __init__(self, path, transform, missing_ok):
        self.path = path
        self.transform = transform
        self.missing_ok = missing_ok
        self.original = None

    def __enter__(self):
        self.original = _read(self.path)
        if self.original is None and not self.missing_ok:
            raise MutationNotApplied("%s does not exist, so there is nothing to mutate" % self.path)
        before = (self.original or b"").decode("utf-8")
        broken = self.transform(before)
        if not isinstance(broken, str):
            raise MutationNotApplied("%s: the transform returned %s, not text"
                                     % (self.path, type(broken).__name__))
        if broken == before:
            raise MutationNotApplied(
                "%s: the transform left every byte as it found it, so the guard would have run on the "
                "unmodified file and this case would prove nothing" % self.path)
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.path, "w", encoding="utf-8", newline="") as fh:
            fh.write(broken)
        # Read the bytes back rather than trusting the write: a text-mode write can normalise line
        # endings, and a mutation that only changed "\n" to "\r\n" is not the fault the case means.
        landed = _read(self.path)
        if landed != broken.encode("utf-8"):
            # Put the original back before refusing: a harness that raises here must not leave the
            # file mutated for everything that runs after it.
            self._restore()
            raise MutationNotApplied(
                "%s: the file on disk is not the text the transform produced (%d bytes written, %d on "
                "disk), so the guard would not be reading the mutation"
                % (self.path, len(broken.encode("utf-8")), len(landed or b"")))
        return self.path

    def _restore(self):
        if self.original is None:
            if os.path.exists(self.path):
                os.remove(self.path)
            return
        with open(self.path, "wb") as fh:
            fh.write(self.original)

    def __exit__(self, exc_type, exc, tb):
        if self.original is None:
            if os.path.exists(self.path):
                os.remove(self.path)
            if os.path.exists(self.path):
                raise SystemExit("%s was created by a mutation and left behind; stop and look"
                                 % self.path)
        else:
            with open(self.path, "wb") as fh:
                fh.write(self.original)
            restored = _read(self.path)
            if restored != self.original:
                raise SystemExit("%s was not restored byte-for-byte after a mutation; stop and look"
                                 % self.path)
        return False


def mutated(path, transform, *, missing_ok=False):
    """Context manager: `path` holds the transform's bytes inside the block, the original outside."""
    return _Mutated(path, transform, missing_ok)
