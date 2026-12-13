import base64
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.links import parse_links  # noqa: E402


class ParseLinksTests(unittest.TestCase):
    def test_plain_lines_comments_and_duplicates(self):
        text = "# my list\nvless://a@h:1\n\n  trojan://b@h:2  \nvless://a@h:1\n"
        self.assertEqual(parse_links(text), ["vless://a@h:1", "trojan://b@h:2"])

    def test_base64_subscription(self):
        body = "vless://a@h:1\nss://x@h:2\n"
        blob = base64.b64encode(body.encode()).decode()
        self.assertEqual(parse_links(blob), ["vless://a@h:1", "ss://x@h:2"])

    def test_urlsafe_base64_without_padding(self):
        body = "vless://a@h:1?x=~~~~\n"
        blob = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
        self.assertEqual(parse_links(blob), ["vless://a@h:1?x=~~~~"])

    def test_empty_and_junk(self):
        self.assertEqual(parse_links(""), [])
        self.assertEqual(parse_links("this is not a subscription"), ["this is not a subscription"])


if __name__ == "__main__":
    unittest.main()
