# -*- coding: utf-8 -*-
"""Базовые автотесты NikkiNet (stdlib unittest, без внешних зависимостей)."""
import base64
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import netparse  # noqa: E402
import subs  # noqa: E402
import webscan  # noqa: E402


class TestSubs(unittest.TestCase):
    def test_vless_uri(self):
        s = subs.uri_to_server(
            "vless://11111111-2222-3333-4444-555555555555@example.com:443"
            "?security=reality&sni=www.microsoft.com&fp=chrome&type=ws#Node")
        self.assertIsNotNone(s)
        self.assertEqual(s["type"], "vless")
        self.assertEqual(s["host"], "example.com")
        self.assertEqual(s["port"], 443)
        self.assertEqual(s["uuid"], "11111111-2222-3333-4444-555555555555")

    def test_trojan_uri(self):
        s = subs.uri_to_server("trojan://secret@1.2.3.4:8443?sni=a.com#T")
        self.assertEqual(s["type"], "trojan")
        self.assertEqual(s["password"], "secret")
        self.assertEqual(s["port"], 8443)

    def test_http_uri(self):
        s = subs.uri_to_server("http://user:pass@5.6.7.8:8080")
        self.assertEqual(s["type"], "http")
        self.assertEqual(s["username"], "user")
        self.assertEqual(s["password"], "pass")

    def test_parse_subscription_base64(self):
        links = "\n".join([
            "vless://11111111-2222-3333-4444-555555555555@a.example:443?security=tls#A",
            "trojan://pw@b.example:443#B",
        ])
        blob = base64.b64encode(links.encode()).decode()
        servers, _ = subs.parse_subscription(blob)
        types = sorted(s["type"] for s in servers)
        self.assertEqual(types, ["trojan", "vless"])

    def test_fetch_url_limits_size(self):
        # Проверяем сам контракт: max_bytes должен быть в сигнатуре
        import inspect
        sig = inspect.signature(subs.fetch_url)
        self.assertIn("max_bytes", sig.parameters)
        self.assertLessEqual(sig.parameters["max_bytes"].default, 10_000_000)


class TestWebscan(unittest.TestCase):
    def test_private_urls_rejected(self):
        for bad in ("http://127.0.0.1/", "http://localhost:8000/",
                    "http://192.168.1.1/", "http://10.0.0.1/",
                    "file:///etc/passwd", "http://[::1]/"):
            self.assertFalse(webscan._safe_public_url(bad), bad)
        self.assertTrue(webscan._safe_public_url("https://example.com/sub.txt"))

    def test_fetch_rejects_private(self):
        ok, _text, _ct, _final, err = webscan.fetch("http://127.0.0.1:9/secret", timeout=2)
        self.assertFalse(ok)
        self.assertIn("запрещ", err)

    def test_clash_yaml(self):
        yaml_text = (
            "proxies:\n"
            "  - name: node1\n"
            "    type: vmess\n"
            "    server: node1.example\n"
            "    port: 443\n"
            "    uuid: 11111111-2222-3333-4444-555555555555\n"
            "    alterId: 0\n"
            "    cipher: auto\n"
            "    tls: true\n"
        )
        servers = webscan.extract_servers(yaml_text, default_type="http",
                                          url="https://example.com/clash.yaml")
        self.assertTrue(any(s.get("type") == "vmess" and s.get("host") == "node1.example"
                            for s in servers))

    def test_ip_port_page(self):
        text = "<html><body>free proxy list http://1.2.3.4:8080 and 5.6.7.8:3128</body></html>"
        servers = webscan.extract_servers(text, default_type="http",
                                          url="https://example.com/proxy-list")
        hosts = {(s.get("host"), s.get("port")) for s in servers}
        self.assertIn(("1.2.3.4", 8080), hosts)
        self.assertIn(("5.6.7.8", 3128), hosts)


class TestNetparse(unittest.TestCase):
    def test_ready(self):
        self.assertFalse(netparse._ready({"type": "vless", "uuid": ""}))
        self.assertTrue(netparse._ready({"type": "vless", "uuid": "x"}))
        self.assertFalse(netparse._ready({"type": "trojan", "password": ""}))
        self.assertTrue(netparse._ready({"type": "trojan", "password": "p"}))
        self.assertFalse(netparse._ready({"type": "ss", "method": "aes-128-gcm", "password": ""}))
        self.assertTrue(netparse._ready({"type": "ss", "method": "aes-128-gcm", "password": "p"}))

    def test_normalize_and_dedupe(self):
        raw = {"type": "http", "host": "1.2.3.4", "port": 8080}
        a = netparse._normalize(dict(raw), "src")
        b = netparse._normalize(dict(raw), "src")
        self.assertIsNotNone(a)
        self.assertEqual(a["host"], "1.2.3.4")
        self.assertEqual(len(netparse._dedupe([a, b])), 1)

    def test_best_per_endpoint(self):
        items = [
            {"type": "http", "host": "1.2.3.4", "port": 8080, "latency": 500},
            {"type": "http", "host": "1.2.3.4", "port": 8080, "latency": 120},
        ]
        best = netparse._best_per_endpoint(items)
        self.assertEqual(len(best), 1)
        self.assertEqual(best[0]["latency"], 120)

    def test_quality_score_prefers_faster_stable(self):
        stats = {}
        fast = {"type": "vless", "latency": 100, "tls_ok": True, "stable": True,
                "stable_rounds": 3, "seen_runs": 5}
        slow = {"type": "vless", "latency": 900, "tls_ok": True, "stable": True,
                "stable_rounds": 3, "seen_runs": 0}
        self.assertGreater(netparse._quality_score(fast, stats),
                           netparse._quality_score(slow, stats))

    def test_retest_stable_mock(self):
        orig_deep = netparse._deep_one
        orig_delay = netparse.DEFAULT_VERIFY_DELAY
        orig_sleep = netparse.time.sleep
        calls = {"n": 0}

        def fake_deep(s):
            calls["n"] += 1
            s["latency"] = 120
            return True, ""

        try:
            netparse._deep_one = fake_deep
            netparse.DEFAULT_VERIFY_DELAY = 0
            netparse.time.sleep = lambda _x: None
            node = {"type": "vless", "host": "a.example", "port": 443,
                    "latency": 120, "tls_ok": True}
            out = netparse._retest_stable([node], rounds=3, delay=0)
            self.assertEqual(len(out), 1)
            self.assertEqual(out[0]["stable_rounds"], 3)
            self.assertTrue(out[0]["stable"])
            self.assertEqual(calls["n"], 2)
        finally:
            netparse._deep_one = orig_deep
            netparse.DEFAULT_VERIFY_DELAY = orig_delay
            netparse.time.sleep = orig_sleep

    def test_source_cache_roundtrip(self):
        orig = netparse.SOURCES_CACHE_FILE
        tmp = os.path.join(tempfile.gettempdir(), "nn-sources-test.json")
        try:
            netparse.SOURCES_CACHE_FILE = tmp
            netparse._save_source_cache(["https://example.com/sub", "ftp://bad", "https://example.com/sub"])
            urls = netparse._load_source_cache()
            self.assertEqual(urls, ["https://example.com/sub"])
        finally:
            netparse.SOURCES_CACHE_FILE = orig
            try:
                os.remove(tmp)
            except OSError:
                pass

    def test_sources_unique_and_valid(self):
        urls = [s[2] for s in netparse.SOURCES]
        self.assertEqual(len(urls), len(set(urls)))
        for name, kind, url in netparse.SOURCES:
            self.assertIn(kind, ("http", "socks", "share", "web-http", "web-socks"), name)
            self.assertTrue(url.startswith(("http://", "https://")), name)


if __name__ == "__main__":
    unittest.main()
