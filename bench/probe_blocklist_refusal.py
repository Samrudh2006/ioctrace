"""Watch the blocklist refusal fire on real bodies, from real sites, over the network.

The refusal path - a body that answers HTTP 200 but cannot be a list - was only ever
exercised against mocked responses, because all five list URLs answer correctly and the
path had nothing to fire on. That left the strongest claim in the tool ("a list that
cannot be a list is refused, not parsed") resting on a stub.

This probe does not mock anything. It fetches two real URLs that are not blocklists - one
HTML page, one markdown file - through the same `_fetch_list` the five lists go through,
and prints what the tool said. It is a probe, not a test: it needs the network, so it is
not part of check_all. Run it by hand when the claim matters.

    python3 bench/probe_blocklist_refusal.py
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ioctrace.sources import blocklists  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from temp_root import mkcase  # noqa: E402

PROBES = (
    ("https://example.com/", "a real HTML page over HTTPS", "the body is an HTML page"),
    ("https://raw.githubusercontent.com/Samrudh2006/ioctrace/main/README.md",
     "a real markdown page over HTTPS", "parsed to 0 entries"),
)


def main() -> int:
    cache = mkcase()
    os.environ["IOCTRACE_CACHE"] = cache
    failures = 0
    for url, what, expected in PROBES:
        spec = blocklists.ListSpec("probe_%d" % (abs(hash(url)) % 100000), "probe: " + what,
                                   url, "ip", ("ipv4", "ipv6"))
        try:
            out = blocklists._fetch_list(spec, 20, True)
        except RuntimeError as exc:
            message = str(exc)
            ok = expected in message
            print("%s %s -> refused: %s" % ("ok  " if ok else "FAIL", what, message))
            if not ok:
                failures += 1
            continue
        print("FAIL %s -> accepted a %d-byte body that is not a list" % (what, len(out["text"])))
        failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
