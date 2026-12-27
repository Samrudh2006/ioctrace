#!/usr/bin/env python3
"""A page and the files it loads must agree on the same bytes.

`scripts/stamp_assets.py` writes each local asset's content hash into the URL a
page asks for. This is the check half: it recomputes every hash from the files on
disk and fails when a page still names an older one, which is what a commit that
edited a script without re-stamping looks like. Without it the stamp would be a
hand-kept number again, only generated once.

    python3 scripts/check_asset_versions.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import stamp_assets  # noqa: E402


def main() -> int:
    return stamp_assets.run(write=False)


if __name__ == "__main__":
    sys.exit(main())
