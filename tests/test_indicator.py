import unittest

from ioctrace.indicator import IndicatorError, classify


class ClassifyTests(unittest.TestCase):
    def test_ipv4(self):
        ind = classify("8.8.8.8")
        self.assertEqual(ind.kind, "ipv4")
        self.assertEqual(ind.host, "8.8.8.8")

    def test_ipv6(self):
        ind = classify("2606:4700:4700::1111")
        self.assertEqual(ind.kind, "ipv6")

    def test_domain_is_lowercased(self):
        ind = classify("Example.COM.")
        self.assertEqual(ind.kind, "domain")
        self.assertEqual(ind.value, "example.com")

    def test_url_keeps_value_and_extracts_host(self):
        ind = classify("https://Evil.Example.com/a?b=1")
        self.assertEqual(ind.kind, "url")
        self.assertEqual(ind.host, "evil.example.com")
        self.assertTrue(ind.value.startswith("https://"))

    def test_url_with_ip_host(self):
        ind = classify("http://1.2.3.4:8080/x")
        self.assertEqual(ind.kind, "url")
        self.assertEqual(ind.host, "1.2.3.4")

    def test_hashes(self):
        self.assertEqual(classify("d41d8cd98f00b204e9800998ecf8427e").kind, "md5")
        self.assertEqual(classify("da39a3ee5e6b4b0d3255bfef95601890afd80709").kind, "sha1")
        self.assertEqual(classify("a" * 64).kind, "sha256")

    def test_rejects_nonsense(self):
        for bad in ("", "   ", "not an indicator", "ftp://x/y", "http://", "a" * 31, "1.2.3"):
            with self.assertRaises(IndicatorError, msg=bad):
                classify(bad)


class RefusalHintTests(unittest.TestCase):
    """A refusal names the problem it can see, and not a different one.

    Found on 2026-12-28 by asking what the page says about the shapes a copy of a URL
    leaves behind: `[2001:db8::1`, with the closing bracket gone, was refused with "that
    is a host and a port; paste the host on its own" - advice about a port that is not in
    the input - and `http://[2001:db8::1` was refused with "the URL has no host to look
    up", sending the reader to look for a host that is right there.
    """

    def refused(self, raw):
        with self.assertRaises(IndicatorError) as caught:
            classify(raw)
        return str(caught.exception)

    def test_one_bracket_missing_either_end_names_the_bracket(self):
        for raw in ("[2001:db8::1", "2001:db8::1]", "[1.2.3.4"):
            message = self.refused(raw)
            self.assertIn("one square bracket missing", message, raw)
            self.assertNotIn("host and a port", message, raw)

    def test_a_bracketed_address_with_both_brackets_is_still_an_address(self):
        self.assertEqual(classify("[2001:db8::1]").kind, "ipv6")
        self.assertEqual(classify("[1.2.3.4]").kind, "ipv4")

    def test_a_url_with_one_bracket_names_the_bracket_not_the_host(self):
        for raw in ("http://[2001:db8::1", "http://[2001:db8::1/path"):
            message = self.refused(raw)
            self.assertIn("one square bracket missing around its address", message, raw)
            self.assertNotIn("no host to look up", message, raw)

    def test_a_bracket_in_a_path_is_not_a_missing_bracket(self):
        # The other direction of the same guess: a path may hold a bracket as a character,
        # and calling that a missing bracket would refuse a URL that is fine.
        self.assertEqual(classify("http://example.com/a[b").host, "example.com")

    def test_a_label_longer_than_dns_allows_is_named(self):
        # A 64-character label is not a name, and the generic refusal did not say why.
        message = self.refused("x" * 64 + ".example")
        self.assertIn("label longer than 63 characters", message)

    def test_a_name_longer_than_dns_allows_is_named(self):
        message = self.refused(("a" * 63 + ".") * 4 + "example")
        self.assertIn("longer than the 253 characters DNS allows", message)

    def test_a_name_inside_the_limits_is_still_a_name(self):
        self.assertEqual(classify("x" * 63 + ".example").kind, "domain")

    def test_a_bracketed_address_with_a_port_still_gets_the_port_hint(self):
        # There really is a port here, so the port sentence is the right one.
        self.assertIn("host and a port", self.refused("[2001:db8::1]:443"))


if __name__ == "__main__":
    unittest.main()
