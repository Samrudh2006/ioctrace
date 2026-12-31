#!/usr/bin/env python3
"""One place that retries a browser launch, so sixteen guards do not each carry their own copy.

Every browser guard here starts headless Chrome itself, with the same flags and the same forty
half-second waits for the debug port. That was survivable until a launch that did not come up turned a
green commit red - twice in one evening, on `check_console_batch.py` at 77be9f8 and on `check_cta_hover.py`
at 2e8c8ca - and the first fix was written into one guard's copy, which is the shape this module removes.

Each guard's own `run_page(port)` returns its data, or None when the browser never answered. So the retry
belongs at the call site, not inside the launch: `retry` calls the guard's function, and if it got nothing
it calls it once more on another port, because a half-started first browser can hold the port the second
one needs. Two silent launches still return None, and the guard refuses - a browser that never answered is
not a pass.

    from chrome_launch import retry
    data = retry(lambda p: run_page(chrome, ws_client, width, height, theme, p), port,
                 announce=lambda line: print("cta hover: " + line, file=sys.stderr))
    if data is None:
        return None          # the caller says "cannot decide" and names what was missing

Exit codes are the caller's business; this module returns values and never calls sys.exit.
"""

from __future__ import annotations

# The second attempt uses this offset so a half-started first browser cannot hold the port the retry needs.
RETRY_PORT_OFFSET = 100


def retry(run_page, port: int, announce=None):
    """run_page(port), and once more on port + 100 when the first launch never answered.

    `announce` is called with a sentence before the second attempt, so a guard says why it is retrying
    instead of doing it silently. A caller that gets None back should stop, say it could not decide, and
    exit non-zero.
    """
    result = run_page(port)
    if result is not None:
        return result
    if announce is not None:
        announce("the browser did not answer on the first launch (port %d); retrying once on port %d"
                 % (port, port + RETRY_PORT_OFFSET))
    return run_page(port + RETRY_PORT_OFFSET)
