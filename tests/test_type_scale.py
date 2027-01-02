"""Every size is a declared step, and both pages declare the same steps.

The landing page carried seven rendered sizes typed into forty rules with no declaration anywhere. These
hold the guard's three claims: a literal fails, a page whose token block drifts from the stylesheet's
fails, and the real tree passes.
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_type_scale as guard  # noqa: E402
from temp_root import mkcase  # noqa: E402


def tree(files: dict) -> str:
    root = mkcase(prefix="type-scale-")
    for name, text in files.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


SHEET = ":root{\n  --fs-13: 13px;\n}\np{font-size:var(--fs-13)}\n"
PAGE = "<style>:root{\n  --fs-13: 13px;\n}\np{font-size:var(--fs-13)}</style>\n"


class TypeScaleTest(unittest.TestCase):
    def test_the_real_tree_passes(self):
        problems, examined = guard.examine(ROOT)
        self.assertEqual(problems, [])
        self.assertGreater(examined, 100)

    def test_a_literal_size_fails_and_names_the_line(self):
        root = tree({"style.css": SHEET + "h1{font-size:52px}\n", "index.html": PAGE,
                     "console.html": PAGE})
        problems, _examined = guard.examine(root)
        self.assertTrue(any("style.css:" in p and "52px" in p for p in problems), problems)

    def test_a_relative_size_is_a_step_of_its_parent(self):
        root = tree({"style.css": SHEET + "em{font-size:0.92em}\n", "index.html": PAGE,
                     "console.html": PAGE})
        self.assertEqual(guard.examine(root)[0], [])

    def test_a_page_whose_tokens_drift_from_the_stylesheet_fails(self):
        drifted = "<style>:root{\n  --fs-13: 14px;\n}</style>\n"
        root = tree({"style.css": SHEET, "index.html": drifted, "console.html": PAGE})
        problems, _examined = guard.examine(root)
        self.assertTrue(any("different size scale" in p for p in problems), problems)

    def test_a_stylesheet_with_no_step_is_not_a_scale(self):
        root = tree({"style.css": "p{font-size:var(--fs-13)}\n", "index.html": PAGE,
                     "console.html": PAGE})
        problems, _examined = guard.examine(root)
        self.assertTrue(any("declares no size step" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
