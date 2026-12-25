# -*- coding: utf-8 -*-
"""Встроенный автосбор бесплатных серверов из интернета.

Модуль не зависит от CLI-парсера: использует штатные subs.py/webscan.py/singbox.py.
Собирает публичные списки и share-ссылки, проверяет TCP и (опционально) sing-box,
затем отдаёт готовые серверы приложению через callback.
"""
import hashlib
import ipaddress
import json
import os
import random
import re
import socket
import threading
import time

import singbox
import subs
import webscan

# ---------------------------------------------------------------- настройки

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATS_FILE = os.path.join(BASE_DIR, "autoparse-stats.json")

SHARE_TYPES = {"vless", "vmess", "trojan", "ss", "hysteria2", "tuic"}
HTTP_TYPES = {"http", "https"}
SOCKS_TYPES = {"socks"}


DEFAULT_PER_SOURCE = 500
DEFAULT_MAX_TOTAL = 6000
DEFAULT_TCP_WORKERS = 150
DEFAULT_TCP_TIMEOUT = 3.0
DEFAULT_DEEP_WORKERS = 16
DEFAULT_DEEP_TIMEOUT = 10.0
DEFAULT_DEEP_LIMIT = 1500
DEFAULT_CUTOFF_MS = 1500
DEFAULT_MAX_PAGES = 100
DEFAULT_DEPTH = 3
DEFAULT_DELAY = 0.3
DEFAULT_VERIFY_TWICE = True
DEFAULT_VERIFY_ROUNDS = 3
DEFAULT_VERIFY_DELAY = 1.0
HISTORY_FILE = os.path.join(BASE_DIR, "autoparse-history.json")
SOURCES_CACHE_FILE = os.path.join(BASE_DIR, "autoparse-sources.json")

# Порог задержки и таймаут глубокой проверки — переопределяются из opts запуска.
_RUNTIME = {"cutoff_ms": DEFAULT_CUTOFF_MS, "deep_timeout": DEFAULT_DEEP_TIMEOUT,
            "extra_targets": None, "speed_test": False, "leak_check": False}

# Дополнительные цели глубокой проверки (кроме основной example.com)
EXTRA_TARGETS = (
    ("www.gstatic.com", "80", "/generate_204"),
    ("cp.cloudflare.com", "80", "/generate_204"),
)
DEFAULT_MULTI_TARGET = True
DEFAULT_SPEED_TEST = True
DEFAULT_LEAK_CHECK = True

# Проверенные публичные источники (обновлено 19.12.2026)
SOURCES = [
    ("TheSpeedX HTTP", "http", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"),
    ("TheSpeedX SOCKS5", "socks", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt"),
    ("TheSpeedX SOCKS4", "socks", "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt"),
    ("monosans HTTP", "http", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"),
    ("monosans SOCKS5", "socks", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt"),
    ("monosans SOCKS4", "socks", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt"),
    ("roosterkid HTTPS", "http", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt"),
    ("ShiftyTR HTTP", "http", "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt"),
    ("ShiftyTR SOCKS5", "socks", "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt"),
    ("hookzof SOCKS5", "socks", "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt"),
    ("proxifly HTTP", "http", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt"),
    ("proxifly SOCKS5", "socks", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks5/data.txt"),
    ("mmpx12 HTTP", "http", "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt"),
    ("mmpx12 SOCKS5", "socks", "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt"),
    ("mmpx12 HTTPS", "http", "https://raw.githubusercontent.com/mmpx12/proxy-list/master/https.txt"),
    ("KangProxy HTTP", "http", "https://raw.githubusercontent.com/officialputuid/KangProxy/master/http/http.txt"),
    ("KangProxy SOCKS5", "socks", "https://raw.githubusercontent.com/officialputuid/KangProxy/master/socks5/socks5.txt"),
    ("KangProxy HTTPS", "http", "https://raw.githubusercontent.com/officialputuid/KangProxy/master/https/https.txt"),
    ("barry-far V2ray", "share", "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/All_Configs_Sub.txt"),
    ("roosterkid V2RAY", "share", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt"),
    ("mahdibland V2RayAggregator", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt"),
    ("mahdibland Eternity", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/Eternity.txt"),
    ("snakem982 v2ray", "share", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/v2ray-2.txt"),
    ("snakem982 clash", "share", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/clash-meta-2.yaml"),
    ("Pawdroid Free-servers", "share", "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"),
    ("ripaojiedian freenode", "share", "https://raw.githubusercontent.com/ripaojiedian/freenode/main/sub"),
    ("ALIILAPRO v2rayNG", "share", "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/server.txt"),
    ("ermaozi get_subscribe", "share", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt"),
    ("peasoft NoMoreWalls", "share", "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list.txt"),
    ("mfuu v2ray", "share", "https://raw.githubusercontent.com/mfuu/v2ray/master/sub"),
    ("freefq free", "share", "https://raw.githubusercontent.com/freefq/free/master/v2"),
    ("Leon406 VLESS", "share", "https://raw.githubusercontent.com/Leon406/SubCrawler/main/sub/share/vless"),
    ("MatinGhanbari super-sub", "share", "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/v2ray/super-sub.txt"),
    ("w1770946466 Auto_proxy", "share", "https://raw.githubusercontent.com/w1770946466/Auto_proxy/main/Long_term_subscription_num"),
    ("mheidari98 proxy all", "share", "https://raw.githubusercontent.com/mheidari98/.proxy/main/all"),
    ("zhangkaiitugithub passcro", "share", "https://raw.githubusercontent.com/zhangkaiitugithub/passcro/main/speednodes.yaml"),
    ("ALIILAPRO sub", "share", "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/sub.txt"),
    ("ermaozi01 free_clash_vpn", "share", "https://raw.githubusercontent.com/ermaozi01/free_clash_vpn/main/subscribe/v2ray.txt"),
    ("ts-sf fly", "share", "https://raw.githubusercontent.com/ts-sf/fly/main/v2"),
    ("abshare readme", "share", "https://raw.githubusercontent.com/abshare/abshare.github.io/main/README.md"),
    ("proxifly ALL", "http", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/all/data.txt"),
    ("proxifly SOCKS4", "socks", "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks4/data.txt"),
    ("clarketm raw", "http", "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"),
    ("proxyscrape v4 HTTP", "http", "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&protocol=http&proxy_format=ipport&format=text"),
    ("geonode JSON", "web-http", "https://proxylist.geonode.com/api/proxy-list?limit=500&page=1&sort_by=lastChecked&sort_type=desc&protocols=http%2Chttps%2Csocks4%2Csocks5"),
    ("ermaozi clash", "share", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/clash.yml"),
    ("ermaozi01 clash", "share", "https://raw.githubusercontent.com/ermaozi01/free_clash_vpn/main/subscribe/clash.yml"),
    ("Leon406 SS", "share", "https://raw.githubusercontent.com/Leon406/SubCrawler/main/sub/share/ss"),
    ("ndsphonemy http", "http", "https://raw.githubusercontent.com/ndsphonemy/proxy-sub/main/http-proxy.txt"),
    ("ndsphonemy hs", "share", "https://raw.githubusercontent.com/ndsphonemy/proxy-sub/main/all-hs-proxy.txt"),
    ("ndsphonemy hys-tuic", "share", "https://raw.githubusercontent.com/ndsphonemy/proxy-sub/main/hys-tuic.txt"),
    ("ndsphonemy default", "share", "https://raw.githubusercontent.com/ndsphonemy/proxy-sub/main/default.txt"),
    ("rdavydov HTTP", "http", "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/http.txt"),
    ("rdavydov SOCKS5", "socks", "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/socks5.txt"),
    ("vakhov HTTP", "http", "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/http.txt"),
    ("vakhov SOCKS5", "socks", "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks5.txt"),
    ("Zaeem20 HTTP", "http", "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/http.txt"),
    ("Zaeem20 SOCKS5", "socks", "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks5.txt"),
    ("aslisk HTTPS", "http", "https://raw.githubusercontent.com/aslisk/proxyhttps/main/https.txt"),
    ("themiralay Proxy-List-World", "http", "https://raw.githubusercontent.com/themiralay/Proxy-List-World/master/data.txt"),
    ("proxy4parsing HTTP", "http", "https://raw.githubusercontent.com/proxy4parsing/proxy-list/main/http.txt"),
    ("sunny9577 proxies", "http", "https://raw.githubusercontent.com/sunny9577/proxy-scraper/master/proxies.txt"),
    ("ripaojiedian clash", "share", "https://raw.githubusercontent.com/ripaojiedian/freenode/main/clash"),
    ("barry-far Base64", "share", "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/All_Configs_base64_Sub.txt"),
    ("mahdibland airport merged", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/airport_sub_merge.txt"),
    ("mahdibland airport base64", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/airport_merge_base64.txt"),
    ("mahdibland splitted VMess", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/splitted/vmess.txt"),
    ("mahdibland splitted Trojan", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/splitted/trojan.txt"),
    ("mahdibland splitted SS", "share", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/splitted/ss.txt"),
    ("HosseinKoofi mixed IR", "share", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/mixed_iran.txt"),
    ("HosseinKoofi VLESS IR", "share", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/vless_iran.txt"),
    ("HosseinKoofi VMess IR", "share", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/vmess_iran.txt"),
    ("HosseinKoofi Trojan IR", "share", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/trojan_iran.txt"),
    ("HosseinKoofi SS IR", "share", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/ss_iran.txt"),
    ("free-proxy-list", "web-http", "https://free-proxy-list.net/"),
    ("sslproxies", "web-http", "https://www.sslproxies.org/"),
    ("us-proxy", "web-http", "https://www.us-proxy.org/"),
    ("socks-proxy.net", "web-socks", "https://www.socks-proxy.net/"),
    ("proxyspace HTTP", "web-http", "https://proxyspace.pro/http.txt"),
    ("proxyspace SOCKS5", "web-socks", "https://proxyspace.pro/socks5.txt"),
    ("spys.me HTTP", "web-http", "https://spys.me/proxy.txt"),
    ("spys.me SOCKS", "web-socks", "https://spys.me/socks.txt"),
    ("my-proxy", "web-http", "https://www.my-proxy.com/free-proxy-list.html"),
    ("scdn.io", "web-http", "https://proxy.scdn.io/api/get_proxy.php?protocol=http&count=50"),
    ("openproxylist HTTP", "web-http", "https://api.openproxylist.xyz/http.txt"),
    ("openproxylist SOCKS5", "web-socks", "https://api.openproxylist.xyz/socks5.txt"),
    ("proxydb", "web-http", "https://www.proxydb.net/"),
]

SEEDS = [
    "https://v2cross.com/free-v2ray-nodes/",
    "https://v2cross.com/1884.html",
    "https://v2rayse.com/free-node",
    "https://clashnode.com/free-node/",
    "https://freeclashnode.com/free-node/",
    "https://nodefree.org/",
    "https://v2rayng.com/",
    "https://v2ray.download/",
    "https://www.v2ray.cool/",
    "https://v2rayshare.net/",
    "https://free-proxy-list.net/",
    "https://www.sslproxies.org/",
    "https://www.us-proxy.org/",
    "https://www.socks-proxy.net/",
    "https://www.my-proxy.com/free-proxy-list.html",
    "https://proxyspace.pro/",
    "https://spys.me/",
    "https://www.proxydb.net/",
    # Ru/En/Ir/Cn-сайты бесплатных VPN-подписок и нод
    "https://freev2rays.com/",
    "https://clashgithub.com/",
    "https://v2raya.com/",
    "https://www.v2ray.cool/free/",
    "https://clashsub.com/",
    "https://v2sub.com/",
    "https://v2nodes.com/",
    "https://freev2ray.net/",
    "https://v2rayfan.com/",
    "https://nodesfree.net/",
    "https://freeclash.xyz/",
    "https://v2rayse.com/en/free-node",
    "https://v2cross.com/free-v2ray-nodes/",
    "https://clashnode.com/free-node/",
    "https://freeclashnode.com/free-node/",
    "https://nodefree.org/",
]

QUERIES = [
    "free vless subscription link",
    "free vmess configs",
    "free trojan proxy list",
    "free shadowsocks servers",
    "free hysteria2 nodes",
    "free vless reality config",
    "free v2ray subscription base64",
    "free clash vless nodes",
    "free sing-box subscription link",
    "free v2ray subscription github",
    "clash yaml free proxies subscription",
    "free vpngate vless configs",
    "免费 vless 节点 订阅",
    "免费 clash 节点 订阅链接",
    "免费 v2ray 订阅 每日更新",
    "کانفیگ رایگان vless",
    "دانلود کانفیگ v2ray رایگان",
    "бесплатные vless конфиги",
    "бесплатные v2ray подписки",
    "бесплатные прокси подписка vless",
]


# Динамический поиск свежих репозиториев через GitHub Search API.
# Пул запросов большой (текстовые + по темам GitHub), а за запуск берётся
# случайная выборка из 6 — так не упираемся в лимит анонимного API.
GITHUB_QUERIES = [
    "v2ray configs",
    "vless subscription",
    "free v2ray subscription",
    "clash free subscription",
    "vless reality configs",
    "free proxy list",
    "free vmess configs",
    "hysteria2 configs",
    "topic:v2ray",
    "topic:vless",
    "topic:clash",
    "topic:hysteria2",
    "topic:free-proxy",
    "topic:v2ray-configs",
    "topic:shadowsocks",
    "topic:vmess",
    "topic:proxy-list",
    "topic:free-proxy-list",
]

# Публичные Telegram-каналы с бесплатными конфигами (веб-превью t.me/s/)
TG_CHANNELS = [
    "v2ray_configs_pool",
    "v2rayng_config",
    "freev2rayconfigs",
    "V2Ray_Configs",
    "v2ray_config",
    "v2ray_free_conf",
    "v2ray_configs",
    "v2ray_configs_ir",
    "V2RayConfigs",
    "v2rayconfigs",
    "DailyV2ray",
    "IranV2ray",
    "VlessConfig",
    "v2ray_ng_config",
    "v2raynodes",
    "v2rayng_free",
    "free_vless",
    "proxy_v2ray",
    "v2rayfree",
    "FreeProxyConfig",
    "freev2ray_config",
]

_TG_LINK_RE = re.compile(r"(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]{4,32})")
_TG_BAD = {"joinchat", "share", "proxy", "socks", "addstickers", "addlist",
           "telegram", "durov", "contact", "iv"}
_EXTRA_TG = []

_TG_RE = re.compile(
    r"(?:vless|vmess|trojan|ss|ssr|hysteria2?|hy2|tuic)://[^\s\"'<>]+", re.I)
_URL_RE = re.compile(r"https?://[^\s\)\]\"'<>`]+", re.I)
_SUB_URL_HINT = re.compile(
    r"(raw\.githubusercontent|sub|vless|vmess|trojan|clash|v2ray|sing-?box|"
    r"hysteria|node|config|free|proxy)", re.I)


_HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9\.\-]{0,251}[a-z0-9])?$", re.I)

# ---------------------------------------------------------------- состояние

_LOCK = threading.Lock()
_CANCEL = threading.Event()
_STATE = {
    "running": False,
    "phase": "ожидание",
    "message": "",
    "found": 0,
    "alive": 0,
    "working": 0,
    "added": 0,
    "search_links": 0,
    "pages": 0,
    "dropped": 0,
    "tls_ok": 0,
    "started": 0.0,
    "finished": 0.0,
    "log": [],
}



RUNS_FILE = os.path.join(BASE_DIR, "autoparse-runs.json")
MAX_RUNS = 50


def _load_runs():
    try:
        with open(RUNS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        runs = data.get("runs") if isinstance(data, dict) else data
        return list(runs) if isinstance(runs, list) else []
    except Exception:
        return []


def _append_run(rec):
    runs = _load_runs()
    runs.append(rec)
    runs = runs[-MAX_RUNS:]
    tmp = RUNS_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"schema": 1, "runs": runs}, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, RUNS_FILE)
    except Exception as exc:
        _log("не удалось сохранить историю запусков: %s" % str(exc)[:120])


def history(limit=20):
    """Последние запуски автосбора (для API и панели)."""
    return _load_runs()[-int(limit):]


def status():
    with _LOCK:
        out = dict(_STATE)
        out["log"] = list(_STATE["log"])
        out["elapsed"] = int(time.time() - _STATE["started"]) if _STATE["started"] else 0
        return out


def _set(**kw):
    with _LOCK:
        _STATE.update(kw)


def _log(msg):
    msg = str(msg)
    with _LOCK:
        _STATE["log"].append("%s  %s" % (time.strftime("%H:%M:%S"), msg))
        if len(_STATE["log"]) > 80:
            _STATE["log"] = _STATE["log"][-80:]
    print("[autoparse]", msg, flush=True)


# ---------------------------------------------------------------- утилиты

def _port(value):
    try:
        p = int(value)
    except (TypeError, ValueError):
        return 0
    return p if 1 <= p <= 65535 else 0


def _host_ok(host):
    host = str(host or "").strip().lower().strip("[]").rstrip(".")
    if not host or " " in host or "/" in host or len(host) > 253:
        return ""
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            return ""
        return host
    except ValueError:
        pass
    if "." not in host or host.startswith(".") or host.endswith("."):
        return ""
    if host.endswith((".local", ".lan", ".internal", ".home", ".arpa")):
        return ""
    return host if _HOST_RE.match(host) else ""


def _country(name):
    try:
        name = str(name or "")
        for i in range(len(name) - 1):
            a, b = name[i], name[i + 1]
            if 0x1F1E6 <= ord(a) <= 0x1F1FF and 0x1F1E6 <= ord(b) <= 0x1F1FF and a != b:
                return chr(ord(a) - 0x1F1E6 + 65) + chr(ord(b) - 0x1F1E6 + 65)
    except Exception:
        pass
    return None


def _normalize(raw, source_name):
    if not isinstance(raw, dict):
        return None
    typ = str(raw.get("type") or "http").lower().strip()
    if typ in ("socks5", "socks5h", "socks4", "socks4a"):
        typ = "socks"
    if typ not in (SHARE_TYPES | HTTP_TYPES | SOCKS_TYPES):
        return None
    host = _host_ok(raw.get("host"))
    port = _port(raw.get("port"))
    if not host or not port:
        return None
    s = {k: raw.get(k) for k in (
        "uuid", "username", "password", "method", "flow", "security", "sni", "fp",
        "pbk", "sid", "transport", "path", "host_header", "service_name", "obfs",
        "obfs_password", "up", "down", "alpn", "allow_insecure",
        "congestion_control", "privkey", "peer_pubkey", "local_addrs", "reserved", "mtu",
    )}
    s["type"] = typ
    s["host"] = host
    s["port"] = port
    name = str(raw.get("name") or "").strip() or "%s://%s:%s" % (typ, host, port)
    s["name"] = name[:120]
    s["country"] = raw.get("country") or _country(name)
    s["enabled"] = True
    s["tested"] = False
    s["latency_ok"] = False
    s["latency"] = None
    s["source"] = "autoparse:%s" % source_name
    return s


def _key(s):
    return "%s://%s:%s" % (s.get("type"), s.get("host"), s.get("port"))


def _variant_key(s):
    """Ключ варианта: один адрес может иметь разные uuid/пароли/транспорт."""
    parts = [
        s.get("type"), s.get("host"), s.get("port"),
        s.get("uuid"), s.get("username"), s.get("password"), s.get("method"),
        s.get("security"), s.get("sni"), s.get("transport"), s.get("path"),
        s.get("host_header"), s.get("service_name"), s.get("flow"),
        s.get("pbk"), s.get("sid"),
    ]
    return "|".join(str(p or "") for p in parts)


def _source_name(s):
    src = str(s.get("source") or "")
    if src.startswith("autoparse:"):
        src = src[len("autoparse:"):]
    return src or "unknown"


def _load_stats():
    try:
        with open(STATS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        sources = data.get("sources")
        if isinstance(sources, dict):
            return {str(k): v for k, v in sources.items() if isinstance(v, dict)}
    except Exception:
        pass
    return {}


def _save_stats(stats):
    if not stats:
        return
    tmp = STATS_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"updated": int(time.time()), "sources": stats},
                      fh, ensure_ascii=False, indent=1)
        os.replace(tmp, STATS_FILE)
    except Exception as exc:
        _log("не удалось сохранить статистику источников: %s" % str(exc)[:120])


def _source_score(name, stats):
    """Оценка источника: доля рабочих/живых с сглаживанием."""
    rec = stats.get(name) or {}
    try:
        cands = int(rec.get("candidates") or 0)
        alive = int(rec.get("alive") or 0)
        working = int(rec.get("working") or 0)
    except (TypeError, ValueError):
        return 0.05
    base = cands + 8.0
    return (working + 0.4) / base + 0.12 * (alive + 1) / base


def _update_stats(cands, alive, working):
    """Обновляет урожайность источников с затуханием (EWMA)."""
    from collections import Counter

    stats = _load_stats()
    now = int(time.time())
    cand_counts = Counter(_source_name(s) for s in cands)
    alive_counts = Counter(_source_name(s) for s in alive)
    work_counts = Counter(_source_name(s) for s in working)
    names = set(cand_counts) | set(alive_counts) | set(work_counts)
    for name in names:
        rec = stats.setdefault(name, {})
        for field, count in (
                ("candidates", cand_counts.get(name, 0)),
                ("alive", alive_counts.get(name, 0)),
                ("working", work_counts.get(name, 0))):
            try:
                old = float(rec.get(field) or 0)
            except (TypeError, ValueError):
                old = 0.0
            rec[field] = int(round(old * 0.65 + count))
        rec["last_ts"] = now
        rec["runs"] = int(rec.get("runs") or 0) + 1
    _save_stats(stats)
    ranked = sorted(
        ((name, rec) for name, rec in stats.items() if rec.get("candidates")),
        key=lambda kv: (int(kv[1].get("working") or 0), int(kv[1].get("alive") or 0)),
        reverse=True)[:5]
    if ranked:
        _log("лучшие источники: " + ", ".join(
            "%s (%s/%s)" % (name, rec.get("working") or 0, rec.get("candidates") or 0)
            for name, rec in ranked))



def _ready(s):
    """Проверяет обязательные поля: неполный конфиг всё равно не подключится."""
    typ = s.get("type")
    if typ in ("vless", "vmess"):
        return bool(str(s.get("uuid") or "").strip())
    if typ == "trojan":
        return bool(str(s.get("password") or "").strip())
    if typ == "ss":
        return bool(str(s.get("method") or "").strip() and str(s.get("password") or ""))
    if typ == "hysteria2":
        return bool(str(s.get("password") or "").strip())
    if typ == "tuic":
        return bool(str(s.get("uuid") or "").strip())
    if typ == "wireguard":
        return bool(str(s.get("privkey") or "").strip() and str(s.get("peer_pubkey") or "").strip())
    return True


def _tcp_one(s, timeout):
    try:
        t0 = time.time()
        with socket.create_connection((s["host"], s["port"]), timeout=timeout):
            return int((time.time() - t0) * 1000)
    except Exception:
        return None


def _tcp_filter(cands, workers, timeout):
    alive = []
    if not cands:
        return alive
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(lambda s: _tcp_one(s, timeout), cands))
    for s, ms in zip(cands, results):
        if ms is not None:
            s["_tcp"] = ms
            alive.append(s)
    return alive


def _deep_one(s):
    try:
        res = singbox.test_outbound(
            s, timeout=_RUNTIME["deep_timeout"], tls_check=True,
            extra_targets=_RUNTIME.get("extra_targets"),
            speed_test=bool(_RUNTIME.get("speed_test")),
            leak_check=bool(_RUNTIME.get("leak_check"))
            and s.get("type") in ("http", "https", "socks"))
    except Exception as exc:
        return False, str(exc)[:80]
    ok = (bool(res.get("ok")) and bool(res.get("tls_ok"))
          and (res.get("latency_ms") or 10 ** 9) <= _RUNTIME["cutoff_ms"])
    err = res.get("error") or ""
    tok = res.get("targets_ok")
    ttot = res.get("targets_total")
    if ok and ttot and tok is not None and tok < 2:
        ok = False
        err = "мало доступных целей: %s/%s" % (tok, ttot)
    s["latency"] = int(res["latency_ms"]) if ok else None
    s["latency_ok"] = ok
    s["tested"] = True
    s["tls_ok"] = bool(res.get("tls_ok")) if ok else False
    if tok is not None:
        s["targets_ok"] = tok
        s["targets_total"] = ttot
    if res.get("speed_kbps") is not None:
        s["speed_kbps"] = res.get("speed_kbps")
    if res.get("leak") is not None:
        s["leak"] = bool(res.get("leak"))
    return ok, err


def _quality_score(s, stats):
    """Итоговый рейтинг сервера: скорость, тип, TLS, стабильность, источник."""
    latency = s.get("latency") or 10 ** 9
    score = 1000.0 / (1.0 + latency / 100.0)
    score *= _DEEP_TYPE_WEIGHT.get(s.get("type"), 1.0)
    if s.get("tls_ok"):
        score *= 1.25
    if s.get("stable"):
        score *= 1.15
    rounds = int(s.get("stable_rounds") or 1)
    score *= 1.0 + min(rounds - 1, 4) * 0.05
    # Скорость отдачи (если измерена)
    try:
        speed = float(s.get("speed_kbps") or 0.0)
    except (TypeError, ValueError):
        speed = 0.0
    if speed > 0:
        score *= 1.0 + min(speed / 2000.0, 1.0) * 0.2
    # Дополнительные цели проверки: чем больше доступно, тем надёжнее
    try:
        tok = int(s.get("targets_ok") or 0)
        ttot = int(s.get("targets_total") or 0)
    except (TypeError, ValueError):
        tok = ttot = 0
    if ttot > 1 and tok:
        score *= 0.85 + 0.15 * (tok / float(ttot))
    # Прокси, добавляющие заголовки утечки, штрафуются
    if s.get("leak"):
        score *= 0.7
    runs = int(s.get("seen_runs") or 0)
    score *= 1.0 + min(runs, 10) * 0.15
    score *= 1.0 + 5.0 * _source_score(_source_name(s), stats)
    return round(score, 2)


def _retest_stable(working, rounds=DEFAULT_VERIFY_ROUNDS, delay=DEFAULT_VERIFY_DELAY):
    """Проверка долговечности: узел должен пройти sing-box несколько раз подряд."""
    if not working:
        return []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    survivors = list(working)
    rounds = max(2, int(rounds))
    for round_no in range(2, rounds + 1):
        if _CANCEL.is_set():
            return []
        if delay > 0:
            time.sleep(delay)
        nxt = []
        with ThreadPoolExecutor(max_workers=DEFAULT_DEEP_WORKERS) as ex:
            futs = {ex.submit(_deep_one, s): s for s in survivors}
            for fut in as_completed(futs):
                s = futs[fut]
                try:
                    ok, _err = fut.result()
                except Exception:
                    ok = False
                if ok:
                    s["stable_rounds"] = round_no
                    nxt.append(s)
        _log("повтор %d/%d: прошли %d из %d" % (round_no, rounds, len(nxt), len(survivors)))
        survivors = nxt
        if not survivors:
            break
    for s in survivors:
        s["stable"] = True
    return survivors


def _history_key(s):
    raw = "|".join(str(s.get(k) or "") for k in (
        "type", "host", "port", "uuid", "password", "method", "sni",
        "security", "transport", "path"))
    return hashlib.sha1(raw.encode("utf-8", "ignore")).hexdigest()[:20]


def _load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_history(history):
    try:
        # держим только последние 5000 записей, чтобы файл не пух
        if len(history) > 5000:
            ordered = sorted(history.items(),
                             key=lambda kv: kv[1].get("last_ok_ts", 0), reverse=True)
            history = dict(ordered[:5000])
        tmp = HISTORY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(history, fh, ensure_ascii=False)
        os.replace(tmp, HISTORY_FILE)
    except Exception:
        pass


def _update_history(working):
    """Копит статистику живучести узла между запусками сбора."""
    if not working:
        return {}
    history = _load_history()
    now = time.time()
    for s in working:
        key = _history_key(s)
        rec = history.get(key) or {}
        first_ok = float(rec.get("first_ok_ts") or now)
        runs = int(rec.get("ok_runs") or 0) + 1
        rec.update({
            "first_ok_ts": first_ok,
            "last_ok_ts": now,
            "ok_runs": runs,
            "host": s.get("host"),
            "port": s.get("port"),
            "type": s.get("type"),
        })
        history[key] = rec
        s["seen_runs"] = runs
        s["first_ok_ts"] = first_ok
    _save_history(history)
    return history


# ---------------------------------------------------------------- сбор

def _fetch_source(item, per_source):
    name, kind, url = item
    ok, text = subs.fetch_url(url, timeout=40)
    if not ok:
        return name, [], str(text)[:120]
    raw = []
    try:
        if kind in ("http", "socks"):
            servers, _ = subs.parse_subscription(text, force_type=kind)
            raw = servers or []
        elif kind == "share":
            servers, _ = subs.parse_subscription(text)
            raw = servers or []
            # Добираем Clash YAML/JSON/base64, которые не понял парсер подписок.
            extra = webscan.extract_servers(text, default_type="http", url=url) or []
            if extra:
                seen = {(x.get("type"), x.get("host"), x.get("port"),
                         x.get("uuid"), x.get("password")) for x in raw}
                for x in extra:
                    k = (x.get("type"), x.get("host"), x.get("port"),
                         x.get("uuid"), x.get("password"))
                    if k not in seen:
                        raw.append(x)
                        seen.add(k)
        else:
            default = "socks" if kind == "web-socks" else "http"
            raw = webscan.extract_servers(text, default_type=default, url=url) or []
    except Exception as exc:
        return name, [], str(exc)[:120]
    if len(raw) > per_source:
        raw = random.sample(raw, per_source)
    return name, raw, ""


def _collect_sources(opts):
    from concurrent.futures import ThreadPoolExecutor
    per = int(opts.get("per_source") or DEFAULT_PER_SOURCE)
    stats = _load_stats()
    todo = []
    skipped = []
    for item in SOURCES:
        rec = stats.get(item[0]) or {}
        try:
            fails = int(rec.get("fail_streak") or 0)
        except (TypeError, ValueError):
            fails = 0
        if fails >= 3:
            skipped.append(item[0])
        else:
            todo.append(item)
    if skipped:
        _log("пропускаю источники с 3+ пустыми запусками: %s" % ", ".join(skipped[:8]))
    total = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda it: _fetch_source(it, per), todo))
    for name, raw, err in results:
        rec = stats.setdefault(name, {})
        if err or not raw:
            rec["fail_streak"] = int(rec.get("fail_streak") or 0) + 1
        else:
            rec["fail_streak"] = 0
        if err:
            _log("источник %s: ошибка %s" % (name, err))
            continue
        norm = []
        for item in raw:
            s = _normalize(item, name)
            if s:
                norm.append(s)
        _log("источник %s: %d" % (name, len(norm)))
        total.extend(norm)
    _save_stats(stats)
    return total


def _collect_web(opts):
    pages = int(opts.get("max_pages") or DEFAULT_MAX_PAGES)
    depth = int(opts.get("depth") or DEFAULT_DEPTH)
    seeds = list(SEEDS)
    if opts.get("use_search", True):
        queries = list(QUERIES)
        found, search_error = webscan.search_many(
            queries, limit=8, timeout=9.0, log=_log)
        if search_error:
            _log("поиск: %s" % search_error[:160])
        if found:
            # результаты поиска идут первыми, но база SEEDS не вытесняется
            seeds = found[:24] + seeds + found[24:]
        _set(search_links=len(found))
        _log("поиск: ссылок %d, к обходу %d" % (len(found), len(seeds)))
    seeds = [s for s in seeds if webscan._safe_public_url(s)]
    raw, page_stats = webscan.crawl(
        seeds, max_pages=pages, max_depth=depth,
        delay=DEFAULT_DELAY, timeout=15.0, respect_robots=True, log=_log,
        max_seconds=600.0, cancel=_CANCEL)
    out = []
    for item in raw:
        s = _normalize(item, str(item.get("_source") or "web"))
        if s:
            out.append(s)
    ok_pages = sum(1 for p in page_stats if p.get("servers"))
    _set(pages=len(page_stats))
    _log("обход сайтов: страниц %d, с серверами %d, найдено %d"
         % (len(page_stats), ok_pages, len(out)))
    return out



def _safe_fetch(url, timeout=20.0, max_bytes=3000000):
    """Безопасное скачивание: только публичные URL, проверка редиректов, лимит размера."""
    if not webscan._safe_public_url(url):
        return False, "запрещённый адрес"
    ok, text, _ctype, _final, err = webscan.fetch(
        url, timeout=timeout, max_bytes=max_bytes)
    if not ok:
        return False, err or "ошибка загрузки"
    return True, text


def _load_source_cache():
    """Ссылки на подписки/файлы, которые уже давали конфиги в прошлых запусках."""
    try:
        with open(SOURCES_CACHE_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        urls = data.get("urls") if isinstance(data, dict) else data
        if not isinstance(urls, list):
            return []
        out = []
        for u in urls:
            if isinstance(u, str) and u.startswith(("http://", "https://")):
                out.append(u)
        return out[:300]
    except Exception:
        return []


def _save_source_cache(urls):
    seen = set()
    clean = []
    for u in urls:
        if not isinstance(u, str) or u in seen:
            continue
        if not u.startswith(("http://", "https://")):
            continue
        seen.add(u)
        clean.append(u)
    clean = clean[:300]
    tmp = SOURCES_CACHE_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"updated": int(time.time()), "urls": clean},
                      fh, ensure_ascii=False, indent=1)
        os.replace(tmp, SOURCES_CACHE_FILE)
    except Exception as exc:
        _log("не удалось сохранить кэш источников: %s" % str(exc)[:120])


def _parse_any_text(text, url=""):
    """Достаёт серверы из произвольного текста: подписки, Clash YAML, base64."""
    raw = []
    try:
        servers, _ = subs.parse_subscription(text)
        raw.extend(servers or [])
    except Exception:
        pass
    try:
        extra = webscan.extract_servers(text, default_type="http", url=url) or []
    except Exception:
        extra = []
    if extra:
        seen = {(x.get("type"), x.get("host"), x.get("port"),
                 x.get("uuid"), x.get("password")) for x in raw}
        for x in extra:
            k = (x.get("type"), x.get("host"), x.get("port"),
                 x.get("uuid"), x.get("password"))
            if k not in seen:
                raw.append(x)
                seen.add(k)
    return raw


def _collect_telegram():
    """Собирает конфиги из публичных веб-превью Telegram-каналов."""
    from concurrent.futures import ThreadPoolExecutor
    import urllib.parse

    out = []
    channels = list(TG_CHANNELS)
    known = {c.lower() for c in channels}
    extra = 0
    for c in list(_EXTRA_TG):
        if c.lower() not in known:
            known.add(c.lower())
            channels.append(c)
            extra += 1
            if extra >= 20:
                break
    if extra:
        _log("телеграм: +%d каналов из найденных ссылок" % extra)

    def one(channel):
        if _CANCEL.is_set():
            return channel, [], ""
        url = "https://t.me/s/%s" % urllib.parse.quote(channel)
        ok, text = _safe_fetch(url, timeout=25.0, max_bytes=2000000)
        if not ok:
            return channel, [], str(text)[:100]
        return channel, _parse_any_text(text, url), ""

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(one, channels))
    for channel, raw, err in results:
        name = "tg:%s" % channel
        if err:
            _log("телеграм %s: ошибка %s" % (channel, err))
            continue
        norm = []
        for item in raw:
            s = _normalize(item, name)
            if s:
                norm.append(s)
        if norm:
            _log("телеграм %s: %d" % (channel, len(norm)))
        out.extend(norm)
    return out


def _collect_github():
    """Ищет через GitHub API свежеобновляемые репозитории с конфигами/прокси.

    Из README найденных репозиториев достаёт готовые конфиги и ссылки на
    подписки, скачивает их и парсит. Удачные ссылки кэшируются в
    autoparse-sources.json и проверяются в следующих запусках первыми.
    Общий бюджет времени этапа — 90 секунд, размер ответа ограничен.
    """
    from concurrent.futures import ThreadPoolExecutor
    import urllib.parse

    deadline = time.time() + 90.0
    cached = _load_source_cache()
    repos = []
    seen_repos = set()
    _EXTRA_TG.clear()
    queries = random.sample(list(GITHUB_QUERIES), min(6, len(GITHUB_QUERIES)))
    for q in queries:
        if _CANCEL.is_set() or time.time() > deadline:
            break
        url = ("https://api.github.com/search/repositories?q=%s"
               "&sort=updated&order=desc&per_page=10" % urllib.parse.quote(q))
        ok, text = _safe_fetch(url, timeout=20.0, max_bytes=1500000)
        if not ok:
            raw_err = str(text)
            _log("github поиск '%s': ошибка %s" % (q, raw_err[:90]))
            if "403" in raw_err:
                _log("github: лимит Search API исчерпан, остальные запросы пропускаю")
                break
            continue
        try:
            data = json.loads(text)
        except Exception:
            _log("github поиск '%s': не JSON" % q)
            continue
        items = data.get("items") or []
        fresh = 0
        for it in items:
            full = str(it.get("full_name") or "").strip()
            if not full or "/" not in full or full in seen_repos:
                continue
            if not all(ch.isalnum() or ch in "-_./" for ch in full):
                continue
            seen_repos.add(full)
            repos.append(full)
            fresh += 1
        _log("github поиск '%s': репозиториев +%d" % (q, fresh))

    # README каждого репозитория (raw.githubusercontent не тратит лимит API)
    def readme(full):
        if _CANCEL.is_set() or time.time() > deadline:
            return full, "", ""
        for fname in ("README.md", "readme.md", "README.MD", "README"):
            u = "https://raw.githubusercontent.com/%s/HEAD/%s" % (full, fname)
            ok, text = _safe_fetch(u, timeout=15.0, max_bytes=1500000)
            if ok and text:
                return full, text, u
        return full, "", ""

    out = []
    sub_urls = []
    seen_urls = set()
    if repos:
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(readme, repos))
        for full, text, u in results:
            if not text:
                continue
            name = "gh:%s" % full
            raw = _parse_any_text(text, u)
            norm = []
            for item in raw:
                s = _normalize(item, name)
                if s:
                    norm.append(s)
            if norm:
                _log("github %s: %d" % (full, len(norm)))
                out.extend(norm)
            for link in _URL_RE.findall(text):
                link = link.rstrip(".,;:)")
                if link in seen_urls:
                    continue
                if not _SUB_URL_HINT.search(link):
                    continue
                if not webscan._safe_public_url(link):
                    continue
                seen_urls.add(link)
                sub_urls.append(link)
            for ch in _TG_LINK_RE.findall(text):
                if ch.lower() in _TG_BAD or ch in TG_CHANNELS:
                    continue
                if ch not in _EXTRA_TG:
                    _EXTRA_TG.append(ch)
            if len(sub_urls) >= 30:
                break

    # Кэшированные удачные ссылки проверяем первыми (не больше 20 за запуск)
    todo_urls = []
    for u in cached[:20] + sub_urls:
        if u not in seen_urls:
            seen_urls.add(u)
            todo_urls.append(u)
    todo_urls = todo_urls[:50]

    # Скачиваем найденные в README ссылки на подписки/файлы
    def fetch_sub(u):
        if _CANCEL.is_set() or time.time() > deadline:
            return u, []
        ok, text = _safe_fetch(u, timeout=20.0, max_bytes=3000000)
        if not ok or not text:
            return u, []
        # явно пропускаем HTML-страницы без share-ссылок
        if "<html" in text[:400].lower() and not _TG_RE.search(text) and "://" not in text:
            return u, []
        raw = _parse_any_text(text, u)
        if len(raw) > 4000:
            raw = random.sample(raw, 4000)
        return u, raw

    got = 0
    working_urls = []
    if todo_urls:
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(fetch_sub, todo_urls))
        for u, raw in results:
            norm = []
            for item in raw:
                s = _normalize(item, "gh-link")
                if s:
                    norm.append(s)
            if norm:
                got += len(norm)
                out.extend(norm)
                working_urls.append(u)
        _log("github ссылки: проверено %d, конфигов %d"
             % (len(todo_urls), got))
    _save_source_cache(working_urls + cached + [u for u in sub_urls if u not in working_urls])
    return out


_DEEP_TYPE_WEIGHT = {
    "vless": 1.6, "trojan": 1.5, "hysteria2": 1.35, "vmess": 1.25,
    "tuic": 1.15, "ss": 1.0, "http": 0.7, "https": 0.7, "socks": 0.8,
}


def _weighted_pick(items, count, stats):
    """Выбор без возврата с приоритетом типа и истории источника."""
    pool = list(items)
    out = []
    count = max(0, min(int(count), len(pool)))
    while len(out) < count and pool:
        weights = []
        for s in pool:
            weight = _DEEP_TYPE_WEIGHT.get(s.get("type"), 1.0)
            weight *= 1.0 + 8.0 * _source_score(_source_name(s), stats)
            weights.append(max(0.01, weight))
        total = sum(weights)
        point = random.random() * total
        chosen = len(pool) - 1
        acc = 0.0
        for idx, weight in enumerate(weights):
            acc += weight
            if point <= acc:
                chosen = idx
                break
        out.append(pool.pop(chosen))
    return out


def _pick_deep_sample(alive, limit, stats=None):
    """Стратифицированная выборка: 70% слотов — share-конфигам.

    Внутри группы приоритет у vless/trojan/hysteria2 и источников, которые
    раньше давали рабочих серверов.
    """
    if limit <= 0:
        return list(alive)
    if stats is None:
        stats = _load_stats()
    share = [s for s in alive if s.get("type") in SHARE_TYPES]
    other = [s for s in alive if s.get("type") not in SHARE_TYPES]
    share_quota = min(len(share), max(1, int(round(limit * 0.7))))
    sample = _weighted_pick(share, share_quota, stats)
    rest = limit - len(sample)
    if rest > 0:
        sample.extend(_weighted_pick(other, rest, stats))
    if len(sample) < limit:
        used = set(id(s) for s in sample)
        extra = [s for s in (share + other) if id(s) not in used]
        sample.extend(_weighted_pick(extra, limit - len(sample), stats))
    random.shuffle(sample)
    return sample



def _best_per_endpoint(items):
    """После проверки на один адрес оставляем лучший рабочий вариант."""
    best = {}
    for s in items:
        key = _key(s)
        current = best.get(key)
        if current is None or (s.get("latency") or 10 ** 9) < (current.get("latency") or 10 ** 9):
            best[key] = s
    return sorted(best.values(), key=lambda s: s.get("latency") or 10 ** 9)


def _dedupe(items):
    seen = set()
    out = []
    for s in items:
        k = _variant_key(s)
        if k in seen:
            continue
        seen.add(k)
        out.append(s)
    return out


def _cancel_requested():
    if not _CANCEL.is_set():
        return False
    _set(phase="остановлено", message="сбор остановлен", finished=time.time())
    _log("сбор остановлен пользователем")
    return True


def _worker(opts, on_done):
    try:
        mode = str(opts.get("mode") or "internet")
        deep = bool(opts.get("deep", True))
        max_total = int(opts.get("max_total") or DEFAULT_MAX_TOTAL)
        _RUNTIME["cutoff_ms"] = max(200, min(15000, int(opts.get("cutoff_ms") or DEFAULT_CUTOFF_MS)))
        _RUNTIME["deep_timeout"] = max(2.0, min(30.0, float(opts.get("deep_timeout") or DEFAULT_DEEP_TIMEOUT)))
        verify_twice = bool(opts.get("verify_twice", DEFAULT_VERIFY_TWICE))
        _RUNTIME["extra_targets"] = (list(EXTRA_TARGETS)
                                     if opts.get("multi_target", DEFAULT_MULTI_TARGET) else None)
        _RUNTIME["speed_test"] = bool(opts.get("speed_test", DEFAULT_SPEED_TEST))
        _RUNTIME["leak_check"] = bool(opts.get("leak_check", DEFAULT_LEAK_CHECK))
        try:
            verify_rounds = max(1, min(5, int(opts.get("verify_rounds") or DEFAULT_VERIFY_ROUNDS)))
        except (TypeError, ValueError):
            verify_rounds = DEFAULT_VERIFY_ROUNDS
        stats = _load_stats()

        _set(phase="сбор источников", message="читаю публичные списки")
        _log("старт: режим=%s, глубокая проверка=%s" % (mode, "да" if deep else "нет"))
        cands = _collect_sources(opts)
        if _cancel_requested():
            return

        if mode == "internet":
            _set(phase="обход сайтов", message="ищу серверы на публичных страницах")
            cands.extend(_collect_web(opts))
            if _cancel_requested():
                return
            _set(phase="поиск на GitHub", message="ищу свежие репозитории с конфигами")
            cands.extend(_collect_github())
            if _cancel_requested():
                return
            _set(phase="Telegram-каналы", message="читаю публичные каналы с конфигами")
            cands.extend(_collect_telegram())
            if _cancel_requested():
                return

        cands = _dedupe(cands)
        existing = set(opts.get("existing") or [])
        if existing:
            before = len(cands)
            cands = [s for s in cands if _variant_key(s) not in existing]
            skipped = before - len(cands)
            if skipped:
                _log("уже есть в приложении: %d" % skipped)
        bad = [s for s in cands if not _ready(s)]
        if bad:
            cands = [s for s in cands if _ready(s)]
            _set(dropped=len(bad))
            _log("отброшено неполных конфигов: %d" % len(bad))
        _set(found=len(cands), message="кандидатов: %d" % len(cands))
        _log("уникальных кандидатов: %d" % len(cands))

        # share-узлы ценнее обычных прокси — даём им приоритет
        share = [s for s in cands if s["type"] in SHARE_TYPES]
        other = [s for s in cands if s["type"] not in SHARE_TYPES]
        random.shuffle(share)
        random.shuffle(other)
        cands = (share + other)[:max_total]

        _set(phase="проверка TCP", message="проверяю доступность %d" % len(cands))
        alive = _tcp_filter(cands, DEFAULT_TCP_WORKERS, DEFAULT_TCP_TIMEOUT)
        _set(alive=len(alive), message="TCP-живых: %d" % len(alive))
        _log("TCP-живых: %d из %d" % (len(alive), len(cands)))

        if _cancel_requested():
            return

        working = []
        if deep and alive:
            limit = int(opts.get("deep_limit") or DEFAULT_DEEP_LIMIT)
            sample = _pick_deep_sample(alive, limit, stats)
            _set(phase="проверка sing-box", message="проверяю %d через sing-box" % len(sample))
            _log("глубокая проверка: %d (share %d, остальные %d)"
                 % (len(sample),
                    sum(1 for s in sample if s.get("type") in SHARE_TYPES),
                    sum(1 for s in sample if s.get("type") not in SHARE_TYPES)))
            from concurrent.futures import ThreadPoolExecutor, as_completed
            done = 0
            cancelled = False
            with ThreadPoolExecutor(max_workers=DEFAULT_DEEP_WORKERS) as ex:
                futs = {ex.submit(_deep_one, s): s for s in sample}
                for fut in as_completed(futs):
                    if _CANCEL.is_set():
                        cancelled = True
                        break
                    s = futs[fut]
                    try:
                        ok, _err = fut.result()
                    except Exception:
                        ok = False
                    done += 1
                    if ok:
                        working.append(s)
                    if done % 20 == 0:
                        _set(working=len(working),
                             message="проверено %d/%d, рабочих %d" % (done, len(sample), len(working)))
                        _log("проверено %d/%d, рабочих %d" % (done, len(sample), len(working)))
            if cancelled:
                working = []
                _log("глубокая проверка остановлена, результаты не добавляются")
                _set(phase="остановлено", message="сбор остановлен", finished=time.time())
                return
        else:
            # Без глубокой проверки нельзя добавлять узлы в приложение:
            # TCP-доступность ничего не говорит о рабочем прокси.
            for s in alive:
                s["tested"] = False
                s["latency_ok"] = False
            _set(phase="готово", message="проверка без sing-box: найдено TCP-живых %d, в приложение не добавляю" % len(alive))
            _log("глубокая проверка выключена: TCP-живых %d, в приложение не добавляю" % len(alive))

        if working and verify_twice and deep:
            _set(phase="повторная проверка", message="перепроверяю %d" % len(working))
            _log("проверка долговечности: %d узлов, %d проверок подряд"
                 % (len(working), verify_rounds))
            before_retest = len(working)
            working = _retest_stable(working, verify_rounds, DEFAULT_VERIFY_DELAY)
            _log("прошли все %d проверок: %d из %d"
                 % (verify_rounds, len(working), before_retest))
            if _cancel_requested():
                _set(phase="остановлено", message="сбор остановлен", finished=time.time())
                return

        if working:
            before = len(working)
            working = _best_per_endpoint(working)
            if len(working) != before:
                _log("схлопнуто вариантов одного адреса: %d" % (before - len(working)))
            _update_history(working)
            stats_now = _load_stats()
            for s in working:
                s["score"] = _quality_score(s, stats_now)
            working.sort(key=lambda s: s.get("score") or 0.0, reverse=True)
            if working:
                _log("лучший сервер: %s, задержка %s мс, score %.2f"
                     % (working[0].get("name") or working[0].get("host"),
                        working[0].get("latency"), working[0].get("score") or 0.0))

        tls_count = sum(1 for s in working if s.get("tls_ok"))
        _set(tls_ok=tls_count)
        if deep:
            _log("TLS-подтверждено: %d" % tls_count)
        _update_stats(cands, alive, working if deep else [])

        for s in working:
            s.pop("_tcp", None)
        _set(working=len(working), phase="добавление", message="добавляю %d" % len(working))
        added = 0
        if working:
            try:
                added = int(on_done(working) or 0)
            except Exception as exc:
                _log("ошибка добавления: %s" % exc)
        _set(added=added, phase="готово", finished=time.time(),
             message="рабочих %d, добавлено %d" % (len(working), added))
        _log("готово: рабочих %d, добавлено новых %d" % (len(working), added))
    except Exception as exc:
        _set(phase="ошибка", message=str(exc), finished=time.time())
        _log("ошибка: %s" % exc)
    finally:
        st = status()
        try:
            _append_run({
                "ts": int(st.get("started") or time.time()),
                "finished": int(st.get("finished") or time.time()),
                "duration": int(st.get("elapsed") or 0),
                "phase": st.get("phase") or "",
                "found": int(st.get("found") or 0),
                "alive": int(st.get("alive") or 0),
                "working": int(st.get("working") or 0),
                "added": int(st.get("added") or 0),
                "tls_ok": int(st.get("tls_ok") or 0),
            })
        except Exception:
            pass
        _set(running=False)
        with _LOCK:
            _STATE["finished"] = _STATE["finished"] or time.time()


def stop():
    """Запросить остановку текущего сбора (проверяется между этапами)."""
    _CANCEL.set()
    with _LOCK:
        if _STATE.get("running"):
            _STATE["message"] = "останавливаю..."
    _log("запрошена остановка сбора")


def start(opts, on_done):
    """Запускает сбор в фоне. Возвращает (ok, error)."""
    _CANCEL.clear()
    with _LOCK:
        if _STATE["running"]:
            return False, "сбор уже выполняется"
        _STATE.update(running=True, phase="запуск", message="", found=0,
                      alive=0, working=0, added=0, started=time.time(),
                      search_links=0, pages=0, dropped=0, tls_ok=0,
                      finished=0.0, log=[])
    threading.Thread(target=_worker, args=(dict(opts), on_done), daemon=True).start()
    return True, ""
