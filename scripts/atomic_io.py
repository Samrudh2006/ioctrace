"""Write a file so that a run killed mid-write leaves the old file, not half of the new one.

A page written with a plain `open(path, "w")` is truncated first and filled afterwards. A run killed
between those two leaves a prefix of the new text: a page that still draws its header and has lost its
footer and its console script, which is plausible-but-wrong rather than obviously broken, and it ships.
Measured on 30 December by beaconhunter across five rounds: five of five in-place writes left a prefix,
five of five temp-then-replace writes were intact.

So every writer of a tracked page or a JSON a page reads goes through here: the text is written to a
temporary file beside the target, flushed to disk, and moved onto the target with `os.replace`, which is
atomic within a filesystem. The target is either the old file or the new one, never a mixture.

    from atomic_io import write_text
    write_text("index.html", page)
"""

from __future__ import annotations

import os
import tempfile


def write_bytes(path: str, data: bytes) -> None:
    """Replace `path` with `data`, atomically."""
    folder = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(folder, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", dir=folder)
    try:
        with os.fdopen(handle, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.remove(temporary)
        except OSError:
            pass
        raise
    # The rename is durable once the directory is. Cheap, and the difference matters on a machine that
    # loses power rather than a process that is killed.
    try:
        folder_fd = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(folder_fd)
    finally:
        os.close(folder_fd)


def write_text(path: str, text: str, *, newline: str | None = None) -> None:
    """Replace `path` with `text`, atomically. `newline` is passed to the encoder, not to open().

    `newline=""` is refused: it is not "leave the newlines alone", it is "delete every newline",
    because each one is replaced with nothing. bench/measure.py asked for it in that belief and
    committed a CSV that was one line, so a caller that wants the text untouched omits the argument.
    """
    if newline == "":
        raise ValueError('newline="" would delete every newline in the text; omit the argument to keep it as written')
    if newline is not None:
        text = text.replace("\r\n", "\n").replace("\n", newline)
    write_bytes(path, text.encode("utf-8"))
