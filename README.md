<p align="center">
  <img src="docs/assets/banner.svg" alt="NikkiNet — smart proxy manager with auto-collection and sing-box engine" width="100%">
</p>

<p align="center">
  <a href="https://github.com/MyNameIsNikki/NikkiNet/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/MyNameIsNikki/NikkiNet?color=8b5cf6"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/github/license/MyNameIsNikki/NikkiNet?color=22d3ee"></a>
  <a href="https://github.com/MyNameIsNikki/NikkiNet/actions"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/MyNameIsNikki/NikkiNet/tests.yml?label=tests"></a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11-0ea5e9">
  <img alt="Python" src="https://img.shields.io/badge/python-3.8%2B%20stdlib-3776AB">
  <a href="https://github.com/MyNameIsNikki/NikkiNet/discussions"><img alt="Discussions" src="https://img.shields.io/github/discussions/MyNameIsNikki/NikkiNet?color=22c55e"></a>
  <a href="https://github.com/MyNameIsNikki/NikkiNet/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/MyNameIsNikki/NikkiNet?style=social"></a>
</p>

**NikkiNet** is a Windows proxy manager built on top of the [sing-box](https://github.com/SagerNet/sing-box) engine. It exposes a local HTTP + SOCKS proxy on `127.0.0.1:8888` and a web control panel on `127.0.0.1:8000`. Its defining feature is a **smart auto-collector**: it gathers public proxy/VPN configurations from dozens of sources, verifies them through a real sing-box connection, scores them, and keeps the best nodes alive automatically — all in the background.

[Русская версия README](README.ru.md)

> **Disclaimer:** free public nodes are not controlled by you. Their owners can see or modify traffic. Do not use them for banking, email, government services or work. For permanent use, run your own VPS or buy a trusted subscription. See [Security & responsible use](#security--responsible-use).

---

## Why NikkiNet?

Most proxy clients make you hunt for working configs yourself. NikkiNet does it for you:

| | NikkiNet | Typical proxy client |
|---|---|---|
| Finds public configs automatically | ✅ 87 curated sources + crawler + GitHub + Telegram | ❌ manual subscription links |
| Verifies nodes through a real engine | ✅ sing-box HTTP + TLS check | ⚠️ TCP ping only |
| Multi-target verification | ✅ 3 targets per node | ❌ |
| Stability testing | ✅ 3 consecutive rounds | ❌ |
| Longevity history & scoring | ✅ `autoparse-history.json` | ❌ |
| Measured download speed & header leak check | ✅ | ❌ |
| Background pool maintenance & auto-replenish | ✅ | ❌ |
| Automatic failover of the active proxy | ✅ every 15 s | ⚠️ manual |
| Local panel + TUN mode + AI routing | ✅ | depends |
| Android app (rebranded sing-box) | ✅ | ❌ |

---

## Features

- **Protocols:** VLESS, VMess, Trojan, Shadowsocks, WireGuard, Hysteria2, TUIC, HTTP(S), SOCKS — via share links, subscriptions, Clash YAML, JSON and base64.
- **Smart auto-collection** with one button:
  - 87 curated public sources (GitHub lists, subscriptions, Clash YAML, proxy APIs);
  - 34 seed sites + 20 search queries (English, Chinese, Persian, Russian);
  - **GitHub discovery** via Search API (text + `topic:` queries, README configs and up to 30 subscription links per run);
  - **Telegram discovery** — 21 public channels via `t.me/s/` previews, plus channels auto-discovered from repository READMEs;
  - successful subscription URLs are cached in `autoparse-sources.json` and reused.
- **Deep verification:** TCP pre-filter → sing-box tunnel with TLS → latency cut-off (default 1500 ms) → extra HTTP targets (`gstatic`, `cloudflare`) → 64 KB download speed test → `X-Forwarded-For` / `Via` leak check → 3 stability rounds.
- **Ranking:** each node gets a `score` from latency, protocol, TLS, stability rounds, cross-run longevity and source yield.
- **Scheduled auto-collection** (every N hours) and **pool maintenance**: dead nodes are quarantined and new ones are collected automatically when the alive pool drops below 12.
- **Live failover:** a watchdog checks the active proxy every 15 s and switches to a working one on failure.
- **Routing features:** TUN mode, system proxy, AI mode (47 AI domains via proxy + DoH with no DNS leak), own rules, Cloudflare WARP, log viewing, export.
- **No third-party dependencies:** Python standard library only. `sing-box.exe` and `wintun.dll` ship inside the installer/portable zip.
- **Android:** NikkiNet Mobile (cyberpunk-branded sing-box for Android) with config import and APK builds via GitHub Actions.

<p align="center">
  <img src="docs/assets/panel-preview.svg" alt="NikkiNet panel preview" width="92%">
</p>

---

## Quick start

### Option 1 — Installer (recommended)

1. Download **`NikkiNet-Setup-x.y.z.exe`** from [Releases](https://github.com/MyNameIsNikki/NikkiNet/releases/latest).
2. Run it and follow the wizard (Python is not required — sing-box and wintun are bundled).
3. NikkiNet starts with the panel at **http://127.0.0.1:8000**.

### Option 2 — Portable zip

1. Download **`NikkiNet-windows-x64.zip`** from [Releases](https://github.com/MyNameIsNikki/NikkiNet/releases/latest).
2. Extract the **entire folder** (do not run from inside the archive).
3. Run `install.bat` (or `start.bat` to try it immediately).

### First run

1. Open the panel → **Auto-collect** card → click **Collect from internet**.
2. Wait while sources are fetched and nodes are verified (the log shows progress live).
3. Working servers appear in the list with `autoparse` source, ranked by `score`.
4. Enable the proxy (system proxy or TUN mode) and optionally turn on scheduled auto-collection.

---

## How it works

<p align="center">
  <img src="docs/assets/architecture.svg" alt="NikkiNet pipeline: collect → normalize → verify → rank and keep alive" width="100%">
</p>

1. **Collect** — parallel fetching of curated sources, crawling seed pages (respecting `robots.txt`), GitHub Search discovery, Telegram channel previews, plus cached working subscriptions.
2. **Normalize** — parse share links, Clash YAML, base64/JSON subscriptions; drop incomplete configs; deduplicate; prioritize share-type nodes (VLESS/VMess/Trojan/SS/Hysteria2/TUIC).
3. **Verify** — TCP filter → sing-box tunnel (HTTP + TLS to `example.com`) → extra targets `www.gstatic.com/generate_204` and `cp.cloudflare.com/generate_204` (at least 2 of 3) → speed test via `speed.cloudflare.com` → header leak check via `httpbin.org/get` → 3 consecutive sing-box rounds.
4. **Rank & keep alive** — compute `score`, keep the best variant per endpoint, enrich country, save history; background maintenance re-tests the pool, quarantines dead nodes, repairs the active server and triggers auto-collection if the alive pool is low.

Default limits (configurable in the panel and clamped by API): 500 configs per source · 6 000 unique candidates · 1 500 nodes deep-checked with 16 workers · 100 crawled pages · latency cut-off 1500 ms.

### Network transparency

NikkiNet contacts only: the public list/subscription sources configured in `netparse.py`, seed sites, search engines, `api.github.com`, `raw.githubusercontent.com`, `t.me`, `httpbin.org`, `speed.cloudflare.com`, and update checks to GitHub Releases. No telemetry is collected.

---

## Android

**NikkiNet Mobile** is built from the official sing-box for Android client with a cyberpunk theme:

1. GitHub → Actions → **Build Android APK** → Run workflow.
2. Download `NikkiNet-Mobile-1.0.1.apk` from the `mobile-v1.0.1` release (created automatically).

Supports vless / vmess / trojan / shadowsocks / hysteria2 / tuic, config import (including v2rayNG/SFA export), and the NikkiNet look (`mobile/theme.py`, `mobile/brand.py`).

---

## Project structure

| File | Purpose |
|---|---|
| `proxy_app.py` | Core: config/state, local API, proxy lifecycle, failover, pool maintenance, auto-collection |
| `netparse.py` | Built-in auto-collector: sources, crawler seeds, GitHub/Telegram discovery, verification pipeline, score & history |
| `singbox.py` | sing-box config generation, outbound testing, TUN/system proxy control |
| `subs.py` | Subscription parsing: vless/vmess/trojan/ss/hysteria2/tuic/http/socks, Clash YAML, base64 |
| `webscan.py` | Safe web fetcher (SSRF check), robots-respecting crawler, server extraction |
| `ui.py` | Embedded web panel (HTML/CSS/JS) |
| `warp.py`, `appupdate.py`, `version.py` | WARP helper, self-update, version info |
| `install.bat`, `start.bat`, `uninstall.bat` | Windows helpers |
| `installer/` | Inno Setup installer build |
| `parser-app/` | Separate parser app (deprecated duplicate parsers kept for compatibility) |
| `mobile/` | Android rebrand scripts and theme |
| `tests/` | Unit tests (`python -m unittest discover -s tests`) |

---

## Development

Requirements: Python 3.8+ (standard library only), `sing-box.exe` and `wintun.dll` in `tools/` for real proxy runs (bundled in release builds).

```powershell
python -m unittest discover -s tests -v
python proxy_app.py
```

CI runs `compileall` + unit tests on Python 3.11 and 3.13, plus a `windows-latest`
integration job that downloads the pinned sing-box and runs live outbound checks
(`.github/workflows/tests.yml`). Releases and the Android APK are built on tags.

### Hardening & diagnostics (v1.6.0)

- **Local panel protection**: loopback-only `Host` check, same-origin check for
  `POST`, 4 MB body limit, CSP + `X-Frame-Options`/`nosniff`/`Referrer-Policy`.
- **Verifiable updates**: release artifacts ship with `*.sha256` files and the
  updater aborts if the downloaded zip checksum does not match (older releases
  without a checksum asset still work).
- **Diagnostics bundle**: the **Diagnostics** button in the panel header (or
  `GET /api/diagnostics`) downloads a ZIP with versions, statuses, source stats
  and the last auto-collect runs; passwords, UUIDs and keys are redacted.
- **Run history**: every collection is persisted to `autoparse-runs.json`
  (last 50 runs) and the last runs are shown in the auto-collect card.
- **Third-party compliance**: see `THIRD-PARTY-NOTICES.md` and `LICENSES/`.
- **Android signing**: supply `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASS`
  (optionally `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASS`) repository secrets for a
  persistent release keystore; without them CI generates a throwaway one.

### Measured throughput of one "Collect from internet" run (v1.5.x, test machine)

| Stage | Result |
| --- | --- |
| Static sources / seed sites / search queries | 87 / 34 / 20 |
| GitHub discovery (READMEs + subscription links) | ~154k unique configs, ~110 s |
| Telegram channels (21 public previews) | ~1,000 configs, ~2 s |
| Deep sing-box verification budget | up to 1,500 nodes, 16 workers, 3 rounds |

---

## FAQ

**Does it require Python?** No, the installer and portable build include everything needed.

**Why are some nodes slow or dead?** Public free nodes are volatile by nature. NikkiNet mitigates this with multi-round verification, longevity history and background pool maintenance, but no tool can make free nodes permanent.

**Does it work on Linux/macOS?** The core modules are cross-platform Python, but TUN/system proxy integration and release builds currently target Windows.

**Where are settings stored?** `config.json` in the app folder; node history in `autoparse-history.json`; source stats in `autoparse-stats.json`; cached subscription URLs in `autoparse-sources.json` (all gitignored).

---

## Security & responsible use

- Free public nodes can log, modify or inject traffic. Treat them as untrusted networks.
- Never use public free proxies for banking, personal accounts, work resources or anything sensitive.
- The app performs certificate-verified TLS checks and a header-leak check, and penalizes proxies that add forwarding headers — but this does not make a free node trustworthy.
- Auto-collection only fetches publicly available pages, respects `robots.txt`, and blocks private/loopback addresses in discovered URLs.
- Use the tool in compliance with the laws of your country and the terms of service of networks you connect to.

---

## Contributing

Issues and PRs are welcome. Good first tasks: English/other translations, new verified sources, UI polish, Linux CLI support, tests. See `CHANGELOG.md` for release history.

## License

[MIT](LICENSE) © 2026 NikkiNet Contributors
