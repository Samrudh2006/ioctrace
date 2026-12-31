"""The browser retry lives in one place, and two silent launches still refuse.

`scripts/chrome_launch.py` exists because sixteen guards each carried their own launch and the retry was
written into one of them. This holds the helper to the behaviour that matters: a guard function that
answers is called once, one that does not is called again on another port, and one that never answers
returns None so the caller refuses rather than passing.

What it would catch that nothing else does: a retry that returns the first (None) result, a retry that
reuses the same port so a half-started browser blocks it, and a retry that loops forever on a browser that
is genuinely absent.

    python3 -m unittest tests.test_chrome_launch_retry
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import chrome_launch  # noqa: E402


class RetryTests(unittest.TestCase):
    def test_a_first_launch_that_answers_is_not_repeated(self):
        ports = []
        result = chrome_launch.retry(lambda port: ports.append(port) or {"data": 1}, 9561)
        self.assertEqual(result, {"data": 1})
        self.assertEqual(ports, [9561])

    def test_a_silent_first_launch_is_tried_again_on_another_port(self):
        ports = []
        result = chrome_launch.retry(
            lambda port: ports.append(port) or (None if len(ports) == 1 else {"data": 2}), 9561)
        self.assertEqual(result, {"data": 2})
        self.assertEqual(ports, [9561, 9561 + chrome_launch.RETRY_PORT_OFFSET])

    def test_two_silent_launches_return_none_rather_than_a_pass(self):
        ports = []
        result = chrome_launch.retry(lambda port: ports.append(port) or None, 9561)
        self.assertIsNone(result)
        self.assertEqual(len(ports), 2)

    def test_the_retry_says_why_it_retried(self):
        said = []
        chrome_launch.retry(lambda port: None, 9561, announce=said.append)
        self.assertEqual(len(said), 1)
        self.assertIn("did not answer", said[0])
        self.assertIn("9661", said[0])

    def test_every_migrated_guard_imports_the_helper(self):
        # The point of the module: a guard that starts a browser and does not go through it is a guard
        # whose retry is a copy again. This is the list of guards migrated so far, and it is checked
        # rather than remembered.
        migrated = ["check_console_chips.py", "check_console_partial.py", "check_console_batch.py",
                    "check_controls_hittable.py", "check_page_search.py", "check_cli_page_parity.py",
                    "check_permalink.py", "check_phone_layout.py", "check_column_balance.py",
                    "check_chart_text.py",
                    "check_section_badges.py",
                    "check_lazy_captures.py",
                    "check_cta_hover.py",
                    "check_theme.py",
                    "check_evidence_phone.py",
                    "check_replay_claim.py"]
        for name in migrated:
            with open(os.path.join(ROOT, "scripts", name), encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("import chrome_launch", text, name)
            self.assertIn("chrome_launch.retry(", text, name)


if __name__ == "__main__":
    unittest.main()
