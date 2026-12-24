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


if __name__ == "__main__":
    unittest.main()
