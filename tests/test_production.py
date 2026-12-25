# -*- coding: utf-8 -*-
"""Production-hardening tests: panel security, run history, updater, parsers."""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import appupdate  # noqa: E402
import netparse  # noqa: E402
import proxy_app  # noqa: E402
import subs  # noqa: E402
import webscan  # noqa: E402


class TestPanelSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = proxy_app.AdminServer(("127.0.0.1", 0), proxy_app.AdminHandler, None)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, method, path, headers=None, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, dict(resp.getheaders()), data
        finally:
            conn.close()

    def test_get_ok_and_security_headers(self):
        code, hdrs, data = self._req("GET", "/api/parse/status")
        self.assertEqual(code, 200)
        self.assertEqual(hdrs.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")
        self.assertIn("no-store", hdrs.get("Cache-Control", ""))
        self.assertIsInstance(json.loads(data.decode("utf-8")), dict)

    def test_rejects_foreign_host(self):
        code, _, _ = self._req("GET", "/api/parse/status", {"Host": "evil.example"})
        self.assertEqual(code, 403)

    def test_index_has_csp(self):
        code, hdrs, data = self._req("GET", "/", {"Host": "127.0.0.1:%d" % self.port})
        self.assertEqual(code, 200)
        self.assertIn("default-src 'self'", hdrs.get("Content-Security-Policy", ""))
        self.assertIn(b"NikkiNet", data)

    def test_post_rejects_foreign_origin(self):
        code, _, _ = self._req("POST", "/api/parse/stop", {
            "Origin": "http://evil.example", "Content-Type": "application/json",
        }, body=b"{}")
        self.assertEqual(code, 403)

    def test_post_same_origin_ok(self):
        code, _, data = self._req("POST", "/api/parse/stop", {
            "Origin": "http://127.0.0.1:%d" % self.port,
            "Content-Type": "application/json",
        }, body=b"{}")
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(data.decode("utf-8")).get("ok"))

    def test_post_too_large_body_rejected(self):
        code, _, _ = self._req("POST", "/api/parse/stop", {
            "Origin": "http://127.0.0.1:%d" % self.port,
            "Content-Type": "application/json",
            "Content-Length": str(8 * 1024 * 1024),
        })
        self.assertEqual(code, 413)

    def test_parse_history_endpoint(self):
        code, _, data = self._req("GET", "/api/parse/history")
        self.assertEqual(code, 200)
        self.assertIn("history", json.loads(data.decode("utf-8")))


class TestRunsHistory(unittest.TestCase):
    def test_append_and_read(self):
        old = netparse.RUNS_FILE
        with tempfile.TemporaryDirectory() as td:
            netparse.RUNS_FILE = os.path.join(td, "runs.json")
            try:
                netparse._append_run({"ts": 1, "found": 10, "working": 2})
                netparse._append_run({"ts": 2, "found": 20, "working": 3})
                h = netparse.history()
                self.assertEqual(len(h), 2)
                self.assertEqual(h[-1]["working"], 3)
            finally:
                netparse.RUNS_FILE = old


class TestUpdaterIntegrity(unittest.TestCase):
    def test_is_newer(self):
        self.assertTrue(appupdate.is_newer("1.6.0", "1.5.2"))
        self.assertFalse(appupdate.is_newer("1.5.2", "1.5.2"))
        self.assertFalse(appupdate.is_newer("1.5.9", "1.5.10"))

    def test_fetch_sha256_rejects_garbage(self):
        self.assertEqual(appupdate._fetch_sha256(""), "")
        self.assertEqual(appupdate._fetch_sha256("file:///etc/passwd"), "")


class TestParserFixtures(unittest.TestCase):
    CLASH = """
proxies:
  - name: "fixture-vless"
    type: vless
    server: fixture.example
    port: 443
    uuid: 11111111-2222-3333-4444-555555555555
    tls: true
    servername: fixture.example
    network: ws
    ws-opts:
      path: /ws
  - name: "fixture-trojan"
    type: trojan
    server: trojan.example
    port: 8443
    password: secret
    sni: trojan.example
"""

    def test_clash_fixture(self):
        servers = webscan.extract_servers(self.CLASH, default_type="http", url="https://example.com/clash.yml")
        types = {s["type"] for s in servers}
        self.assertIn("vless", types)
        self.assertIn("trojan", types)
        vless = [s for s in servers if s["type"] == "vless"][0]
        self.assertEqual(vless["host"], "fixture.example")
        self.assertEqual(vless["uuid"], "11111111-2222-3333-4444-555555555555")

    def test_base64_subscription_fixture(self):
        import base64
        raw = ("vless://11111111-2222-3333-4444-555555555555@a.example:443?security=tls#A\n"
               "ss://YWVzLTI1Ni1nY206cGFzcw==@b.example:8388#B\n").encode()
        servers, err = subs.parse_subscription(base64.b64encode(raw).decode())
        self.assertFalse(err)
        self.assertEqual(len(servers), 2)
        self.assertEqual(servers[0]["type"], "vless")

    def test_ready_validation(self):
        self.assertTrue(netparse._ready({"type": "vless", "uuid": "x"}))
        self.assertFalse(netparse._ready({"type": "vless", "uuid": ""}))
        self.assertFalse(netparse._ready({"type": "trojan", "password": ""}))
        self.assertTrue(netparse._ready({"type": "socks"}))


if __name__ == "__main__":
    unittest.main()
