import base64
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocols.registry import parse_link, outbound_key  # noqa: E402


def b64(text):
    return base64.b64encode(text.encode()).decode()


UUID = "11111111-1111-1111-1111-111111111111"


class VlessTests(unittest.TestCase):
    def test_reality_keeps_flow(self):
        link = (f"vless://{UUID}@example.com:443?type=tcp&security=reality&sni=www.microsoft.com"
                "&fp=chrome&pbk=PUBKEY&sid=ab12&flow=xtls-rprx-vision#name")
        parsed, scheme = parse_link(link)
        self.assertEqual(scheme, "vless")
        ob = parsed["outbound"]
        self.assertEqual((parsed["host"], parsed["port"]), ("example.com", 443))
        user = ob["settings"]["vnext"][0]["users"][0]
        self.assertEqual(user["flow"], "xtls-rprx-vision")
        rs = ob["streamSettings"]["realitySettings"]
        self.assertEqual((rs["publicKey"], rs["shortId"], rs["serverName"]), ("PUBKEY", "ab12", "www.microsoft.com"))

    def test_ws_tls_drops_flow(self):
        link = (f"vless://{UUID}@cdn.example.com:443?type=ws&path=%2Fws&host=cdn.example.com"
                "&security=tls&sni=cdn.example.com&flow=xtls-rprx-vision")
        ob = parse_link(link)[0]["outbound"]
        self.assertEqual(ob["settings"]["vnext"][0]["users"][0]["flow"], "")
        ws = ob["streamSettings"]["wsSettings"]
        self.assertEqual(ws["path"], "/ws")
        self.assertEqual(ws["headers"]["Host"], "cdn.example.com")

    def test_missing_uuid_or_bad_port_rejected(self):
        self.assertIsNone(parse_link("vless://example.com:443?type=tcp")[0])
        self.assertIsNone(parse_link(f"vless://{UUID}@example.com:99999?type=tcp")[0])


class VmessTests(unittest.TestCase):
    def test_basic(self):
        data = {"v": "2", "ps": "n", "add": "vm.example.com", "port": "443", "id": UUID,
                "aid": "0", "net": "ws", "type": "none", "host": "vm.example.com",
                "path": "/vm", "tls": "tls", "sni": "vm.example.com"}
        parsed, scheme = parse_link("vmess://" + b64(json.dumps(data)))
        self.assertEqual(scheme, "vmess")
        self.assertEqual((parsed["host"], parsed["port"]), ("vm.example.com", 443))
        ss = parsed["outbound"]["streamSettings"]
        self.assertEqual(ss["network"], "ws")
        self.assertEqual(ss["security"], "tls")

    def test_garbage_rejected(self):
        self.assertIsNone(parse_link("vmess://not-base64-json")[0])


class TrojanTests(unittest.TestCase):
    def test_password_is_unquoted(self):
        parsed, _ = parse_link("trojan://pa%24%24@example.com:443?security=tls&sni=example.com#x")
        server = parsed["outbound"]["settings"]["servers"][0]
        self.assertEqual(server["password"], "pa$$")
        self.assertEqual(parsed["outbound"]["streamSettings"]["security"], "tls")


class ShadowsocksTests(unittest.TestCase):
    def server(self, link):
        parsed, _ = parse_link(link)
        self.assertIsNotNone(parsed, link)
        return parsed["outbound"]["settings"]["servers"][0]

    def test_sip002_base64_userinfo(self):
        s = self.server(f"ss://{b64('aes-256-gcm:secret')}@1.2.3.4:8388#n")
        self.assertEqual((s["method"], s["password"], s["address"], s["port"]),
                         ("aes-256-gcm", "secret", "1.2.3.4", 8388))

    def test_plain_userinfo(self):
        s = self.server("ss://chacha20-ietf-poly1305:pass@1.2.3.4:8388#n")
        self.assertEqual((s["method"], s["password"]), ("chacha20-ietf-poly1305", "pass"))

    def test_legacy_fully_encoded(self):
        s = self.server("ss://" + b64("aes-256-gcm:secret@1.2.3.4:8388") + "#n")
        self.assertEqual((s["address"], s["port"]), ("1.2.3.4", 8388))

    def test_trailing_slash_and_query_do_not_corrupt_port(self):
        s = self.server(f"ss://{b64('aes-256-gcm:secret')}@1.2.3.4:8388/?foo=bar#n")
        self.assertEqual(s["port"], 8388)

    def test_ipv6_host(self):
        s = self.server(f"ss://{b64('aes-256-gcm:secret')}@[2001:db8::1]:8388#n")
        self.assertEqual((s["address"], s["port"]), ("2001:db8::1", 8388))

    def test_plugin_links_are_skipped(self):
        link = f"ss://{b64('aes-256-gcm:secret')}@1.2.3.4:8388/?plugin=obfs-local%3Bobfs%3Dhttp#n"
        self.assertIsNone(parse_link(link)[0])


class SocksTests(unittest.TestCase):
    def test_with_auth(self):
        parsed, _ = parse_link("socks://user:pass@1.2.3.4:1080")
        server = parsed["outbound"]["settings"]["servers"][0]
        self.assertEqual(server["users"], [{"user": "user", "pass": "pass"}])


class HysteriaTests(unittest.TestCase):
    def test_hy2_with_salamander(self):
        link = "hy2://secret@example.com:443?sni=example.com&insecure=1&obfs=salamander&obfs-password=pw#n"
        parsed, scheme = parse_link(link)
        self.assertEqual(scheme, "hy2")
        ob = parsed["outbound"]
        self.assertEqual(ob["protocol"], "hysteria")
        ss = ob["streamSettings"]
        self.assertEqual(ss["network"], "hysteria")
        self.assertTrue(ss["tlsSettings"]["allowInsecure"])
        self.assertEqual(ss["hysteriaSettings"]["auth"], "secret")
        self.assertEqual(ss["finalmask"]["udp"][0]["settings"]["password"], "pw")


class RegistryTests(unittest.TestCase):
    def test_unknown_scheme(self):
        self.assertEqual(parse_link("http://example.com"), (None, "http"))

    def test_outbound_key_is_protocol_host_port(self):
        ob = parse_link(f"vless://{UUID}@example.com:443?type=tcp")[0]["outbound"]
        self.assertEqual(outbound_key(ob), ("vless", "example.com", 443))


if __name__ == "__main__":
    unittest.main()
