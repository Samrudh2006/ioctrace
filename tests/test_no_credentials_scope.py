"""The shipped scripts are in scope, because the headline says "anywhere".

`check_no_credentials.py` claims that no credential is read anywhere. Until 30 December it scanned
`ioctrace/` only, so a token read in `app.js` - a file the pages load - was outside its scope. A probe
appended a token-shaped literal to `app.js`, the guard passed, and the gap was visible only because the
probe asked.

These hold the three shapes a shipped script can use, and the clean case, so the scope cannot narrow
again without a test failing.
"""

from __future__ import annotations

import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_no_credentials  # noqa: E402
from temp_root import mkcase  # noqa: E402


class ShippedScriptScopeTest(unittest.TestCase):
    def scan(self, body: str) -> list:
        folder = mkcase(prefix="credentials-")
        path = os.path.join(folder, "app.js")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return check_no_credentials.scan(path)

    def test_a_secret_shaped_literal_is_named(self):
        problems = self.scan("var apiKey = 'abcdef123456';\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("holds a literal in apiKey", problems[0])

    def test_a_secret_shaped_storage_key_is_named(self):
        problems = self.scan("localStorage.setItem('auth_token', 'x');\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("auth_token", problems[0])

    def test_a_credential_header_is_named(self):
        problems = self.scan("fetch(u, {headers: {'Authorization': 'Bearer x'}});\n")
        self.assertTrue(any("credential header" in problem for problem in problems), problems)

    def test_the_shipped_scripts_are_enumerated_not_assumed(self):
        scripts = check_no_credentials.shipped_scripts()
        self.assertTrue(scripts, "no shipped script was found, so the scope is empty")
        for path in scripts:
            self.assertEqual(os.path.dirname(path), ROOT, path)

    def test_a_clean_script_is_clean(self):
        self.assertEqual(self.scan("var label = 'verdict';\nfetch(u, {method: 'GET'});\n"), [])


    def test_a_path_on_another_drive_is_named_not_crashed_on(self):
        # Windows: relpath raises ValueError when the path is on a different drive from the repository,
        # and the first version let that escape. 1.1.255 and 1.1.256 both went red on windows-latest
        # because of it. Simulated here, because on Linux every path has a relative form.
        import unittest.mock
        folder = mkcase(prefix="credentials-")
        path = os.path.join(folder, "app.js")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("var apiKey = 'abcdef123456';\n")
        with unittest.mock.patch.object(check_no_credentials.os.path, "relpath",
                                        side_effect=ValueError("path is on mount 'C:', start on mount 'D:'")):
            problems = check_no_credentials.scan(path)
        self.assertEqual(len(problems), 1)
        self.assertIn(path, problems[0], "the file it could not place was not named")
        self.assertIn("holds a literal in apiKey", problems[0])


if __name__ == "__main__":
    unittest.main()
