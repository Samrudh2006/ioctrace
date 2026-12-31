"""A browser that does not come up is an environment fault, and one retry tells it apart.

On 31 December the cross-platform job for 2e8c8ca went red on `check_cta_hover.py` with "the browser
never answered at 390px" - a launch that did not come up, on a commit whose guards job was green. The
guard was right to refuse, but a single launch failure should not be the verdict: the retry asks the
question again, and if the second launch also fails to answer the guard still exits 3 and still names
it. What this holds: the retry happens, it uses a different port so a half-started process cannot hold
the second launch out, and two failures still return None rather than being papered over.

    python3 -m unittest tests.test_cta_hover_retry
"""

import os
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_cta_hover  # noqa: E402

ANSWER = {"controls": []}


class RetryTests(unittest.TestCase):
    def test_a_first_launch_that_never_answers_is_tried_again_on_another_port(self):
        ports = []

        def flaky(chrome, ws_client, width, height, theme, port):
            ports.append(port)
            return None if len(ports) == 1 else ANSWER

        with unittest.mock.patch.object(check_cta_hover, "_run_page_once", flaky):
            data = check_cta_hover.run_page("chrome", None, 390, 844, "light", 9561)
        self.assertEqual(data, ANSWER)
        self.assertEqual(ports, [9561, 9661])

    def test_two_silent_launches_still_cannot_decide(self):
        calls = []

        def silent(*args):
            calls.append(args)
            return None

        with unittest.mock.patch.object(check_cta_hover, "_run_page_once", silent):
            data = check_cta_hover.run_page("chrome", None, 390, 844, "light", 9561)
        self.assertIsNone(data)
        self.assertEqual(len(calls), 2)

    def test_a_first_launch_that_answers_is_not_repeated(self):
        calls = []

        def fine(*args):
            calls.append(args)
            return ANSWER

        with unittest.mock.patch.object(check_cta_hover, "_run_page_once", fine):
            self.assertEqual(check_cta_hover.run_page("chrome", None, 1440, 900, "dark", 9562), ANSWER)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
