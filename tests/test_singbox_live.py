# -*- coding: utf-8 -*-
"""Integration test with the real sing-box binary (skipped when not installed).

CI downloads sing-box + wintun into tools/ before running the suite.
We start a local SOCKS5 inbound (sing-box -> direct) and then verify that
singbox.test_outbound() succeeds end-to-end through it, including the
multi-target, speed and header-leak checks added in v1.5.2.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import singbox  # noqa: E402

EXE = os.path.join(ROOT, "tools", "sing-box.exe")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(os.path.isfile(EXE), "tools/sing-box.exe not present")
class TestSingboxLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        cfg = {
            "log": {"level": "error"},
            "dns": {
                "servers": [
                    {"type": "https", "tag": "doh", "server": "1.1.1.1", "detour": "direct"},
                ],
                "final": "doh",
            },
            "inbounds": [{"type": "socks", "tag": "in", "listen": "127.0.0.1",
                           "listen_port": cls.port}],
            "outbounds": [{"type": "direct", "tag": "direct", "domain_resolver": "doh"}],
        }
        fd, cls.cfg_path = tempfile.mkstemp(suffix=".json", prefix="nn-live-")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)
        flags = 0x08000000 if os.name == "nt" else 0
        cls.proc = subprocess.Popen(
            [EXE, "run", "-c", cls.cfg_path, "-D", os.path.dirname(cls.cfg_path)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", cls.port), timeout=0.3):
                    break
            except OSError:
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
        except Exception:
            try:
                cls.proc.kill()
            except Exception:
                pass
        try:
            os.remove(cls.cfg_path)
        except OSError:
            pass

    def test_local_socks_outbound_full_check(self):
        server = {"type": "socks", "host": "127.0.0.1", "port": self.port}
        res = {}
        for _ in range(3):
            res = singbox.test_outbound(
                server, timeout=15, tls_check=True,
                extra_targets=(("www.gstatic.com", "80", "/generate_204"),
                               ("cp.cloudflare.com", "80", "/generate_204")),
                speed_test=True, leak_check=True)
            if res.get("ok"):
                break
            time.sleep(3)
        self.assertTrue(res.get("ok"), res)
        self.assertTrue(res.get("tls_ok"), res)
        self.assertGreaterEqual(res.get("targets_ok", 0), 1, res)
        self.assertIn("speed_kbps", res)
        self.assertIn("leak", res)


if __name__ == "__main__":
    unittest.main()
