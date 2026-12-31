"""A redirect may leave the host it was asked about only within the same site.

Measured before this rule existed: of 20 popular domains asked for their own page, 13
redirect to a subdomain of themselves (cloudflare.com -> www.cloudflare.com, google.com ->
www.google.com, and so on) and the collector refused every one of them, so 65% of the
domains a person is most likely to paste got no HTTP-level facts at all. The refusal was
right for a cross-site hop and wrong for the www hop.

The rule this tests is deliberately narrow: the same origin, a subdomain of the host that
was asked about, or the host's own registrable name. It is a suffix match's opposite in the
two places a suffix match goes wrong - 'evil-example.com' is not 'example.com', and
'example.com.evil.net' is not either - so those two cases are tested by name.
"""

import os
import unittest
import unittest.mock

from ioctrace.sources import base


class RegistrableNameTests(unittest.TestCase):
    def test_the_suffix_snapshot_is_used_not_a_label_count(self):
        # co.uk is a public suffix, so example.co.uk is the registrable name, not co.uk.
        self.assertEqual(base.registrable("example.co.uk"), "example.co.uk")
        self.assertEqual(base.registrable("a.b.example.co.uk"), "example.co.uk")
        self.assertEqual(base.registrable("example.com"), "example.com")
        self.assertEqual(base.registrable("www.example.com"), "example.com")

    def test_a_public_suffix_has_no_registrable_name(self):
        self.assertEqual(base.registrable("co.uk"), "")
        self.assertEqual(base.registrable("com"), "")
        self.assertEqual(base.registrable(""), "")

    def test_a_lookalike_is_its_own_name(self):
        self.assertEqual(base.registrable("evil-example.com"), "evil-example.com")
        self.assertEqual(base.registrable("example.com.evil.net"), "evil.net")

    def test_a_missing_snapshot_refuses_the_parent_direction(self):
        # A missing snapshot must not open the boundary. With no suffixes the registrable
        # name is unknown, so the only hop left is the subdomain one.
        base._multi_label_suffixes.cache_clear()
        with unittest.mock.patch.object(base, "_SUFFIX_FILE", "/nonexistent/public_suffixes.txt"):
            self.assertEqual(base.registrable("example.co.uk"), "")
            self.assertFalse(base.may_follow_redirect("https://example.co.uk/", "https://co.uk/"))
            self.assertTrue(base.may_follow_redirect("https://example.com/", "https://www.example.com/"))
        base._multi_label_suffixes.cache_clear()


class RedirectPolicyTests(unittest.TestCase):
    def test_the_www_hop_is_allowed(self):
        self.assertTrue(base.may_follow_redirect("https://cloudflare.com/", "https://www.cloudflare.com/"))
        self.assertTrue(base.may_follow_redirect("https://www.example.com/", "https://example.com/"))

    def test_a_lookalike_is_refused(self):
        self.assertFalse(base.may_follow_redirect("https://example.com/", "https://evil-example.com/"))
        self.assertFalse(base.may_follow_redirect("https://example.com/", "https://example.com.evil.net/"))

    def test_a_public_suffix_is_refused(self):
        self.assertFalse(base.may_follow_redirect("https://example.co.uk/", "https://co.uk/"))

    def test_another_port_or_scheme_is_refused(self):
        self.assertFalse(base.may_follow_redirect("https://example.com/", "https://example.com:8443/"))
        self.assertFalse(base.may_follow_redirect("https://example.com/", "http://example.com/"))

    def test_the_snapshot_is_real_and_dated(self):
        with open(base._SUFFIX_FILE, encoding="utf-8") as handle:
            text = handle.read()
        entries = [line for line in text.splitlines() if line and not line.startswith("#")]
        self.assertGreater(len(entries), 5000, "the snapshot has fewer suffixes than the list did")
        self.assertIn("co.uk", entries)
        self.assertNotIn("com", entries, "a single-label TLD is handled in code, not in the file")
        self.assertIn("Fetched:", text, "the snapshot does not say when it was taken")


if __name__ == "__main__":
    unittest.main()
