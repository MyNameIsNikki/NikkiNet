# Changelog

## 1.6.0 — 2026-12-25

Production hardening release.

### Security
- **Local panel**: `Host` must be loopback (DNS-rebinding protection), `POST`
  requires a same-origin `Origin` when present (CSRF), request bodies are capped
  at 4 MB (`413`), responses set `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
  `Cross-Origin-Resource-Policy: same-origin`; the panel HTML also sends a
  restrictive `Content-Security-Policy`.
- **Update integrity**: the updater now discovers the release's
  `*.zip.sha256` asset, streams the download through SHA-256 and aborts with an
  error if the checksum does not match. Release workflow publishes
  `NikkiNet-windows-x64.zip.sha256` and `NikkiNet-Setup-*.exe.sha256`.
- **Android signing**: removed the hardcoded keystore password from
  `android.yml`; CI now uses `ANDROID_KEYSTORE_B64` / `ANDROID_KEYSTORE_PASS`
  (and optional alias/password) secrets, falling back to an ephemeral random
  keystore with a warning.
- **GPL/third-party compliance**: added `THIRD-PARTY-NOTICES.md`,
  `LICENSES/sing-box-LICENSE.txt`; releases bundle `LICENSE`,
  `THIRD-PARTY-NOTICES.md`, `CHANGELOG.md` and `LICENSES/`.

### Reliability & observability
- **Diagnostics bundle**: `GET /api/diagnostics` and the new **Diagnostics**
  button in the panel header download a ZIP with versions, state, tool status,
  auto-collect status, source stats and run history; secrets (passwords, UUIDs,
  keys, tokens) are redacted.
- **Auto-collect run history**: every run is stored in `autoparse-runs.json`
  (last 50 runs), exposed at `GET /api/parse/history` and rendered in the
  auto-collect card.
- **CI**: new `integration-windows` job downloads the pinned sing-box and
  runs `tests/test_singbox_live.py` (real SOCKS5 outbound through a local
  sing-box → direct, with multi-target, speed and header-leak checks).
- **Tests**: added parser fixtures, panel security, run history and updater
  integrity tests (30 tests total, live test auto-skips without the binary).
- `installer/build_dist.ps1` now downloads sing-box v1.14.10 and copies
  license/notice files into the installer payload.

### Community & docs
- `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, PR template,
  Dependabot config (GitHub Actions weekly), `scripts/sync_parser_libs.py`
  to check/sync shared modules with `parser-app/`.
- README: hardening notes, diagnostics, compliance, measured throughput table.

## 1.5.2 — 2026-12-20

- **Многоцелевая проверка узлов**: кроме основной цели (example.com HTTP+TLS)
  через тот же процесс sing-box проверяются `www.gstatic.com/generate_204` и
  `cp.cloudflare.com/generate_204`; узел отбрасывается, если доступна меньше
  чем 2 цели из 3 (`targets_ok`/`targets_total`).
- **Замер скорости отдачи** (`speed_kbps`): через HTTPS-туннель качается 64 КБ
  с `speed.cloudflare.com/__down`; в score даёт бонус до +20%.
- **Проверка утечек заголовков** для HTTP/HTTPS/SOCKS (`leak`): через
  `httpbin.org/get` проверяется наличие `X-Forwarded-For`/`Via`/`Forwarded`;
  узлы с утечкой штрафуются (×0.7 в score).
- HTTPS через CONNECT для HTTP-прокси по-прежнему обязателен (TLS-проверка).
- Новые поля сохраняются в состоянии (`speed_kbps`, `leak`, `targets_ok`,
  `targets_total`, `stable_rounds`, `seen_runs`, `last_test_ts`).
- Опции запуска: `multi_target`, `speed_test`, `leak_check` (по умолчанию все
  включены).

## 1.5.1 — 2026-12-20

- **Фоновое поддержание пула автосбора** (`_pool_maintenance` в `proxy_app.py`):
  раз в 10 минут проверяет до 40 самых давно непроверенных серверов из
  автосбора, мёртвые отправляет в карантин, чинит активный сервер. При включённом
  автосборе и числе живых меньше 12 запускает внеплановый автодобор.
- После автосбора для добавленных серверов сразу определяется страна
  (`enrich_countries`), чтобы работал фильтр по странам.
- В таблице серверов: фильтр по протоколу, сортировка «по пингу» / «по score»,
  показ рейтинга ★ рядом с задержкой.

## 1.5.0 — 2026-12-20

### Автосбор прокси и VPN-конфигов
- 87 проверенных статических источников (GitHub-списки HTTP/SOCKS и share-конфигов,
  Clash YAML, base64-подписки), 34 seed-сайта, 20 поисковых запросов.
- **GitHub-разведка через Search API**: пул из 18 запросов (текстовые и по темам
  GitHub), случайная выборка из 6 за запуск, обход лимита 10 запросов/мин;
  чтение README свежих репозиториев, до 30 ссылок на подписки, кэш удачных ссылок
  в `autoparse-sources.json`, общий бюджет времени этапа 90 секунд.
- **Telegram-каналы**: 21 публичный канал через веб-превью `t.me/s/…` + до 20
  новых каналов, найденных в README репозиториев.
- Проверка долговечности: узел должен пройти sing-box N раз подряд (2–5, по
  умолчанию 3); история живучести между запусками в `autoparse-history.json`.
- Score-ранжирование: скорость, тип, TLS, стабильность, история живучести,
  урожайность источника.
- Автосбор по расписанию (каждые N часов, хранится в `config.json`).
- Лимиты по умолчанию: 500 конфигов с источника, 6000 кандидатов, 1500 узлов
  на глубокую проверку (16 потоков), 150 TCP-потоков, 100 страниц обхода.

### Безопасность и надёжность
- `subs.fetch_url` ограничивает размер ответа (по умолчанию 5 МБ).
- Все новые коллекторы (GitHub, Telegram) используют `webscan.fetch`:
  только публичные URL, проверка конечного URL после редиректов, лимит размера.
- Кэш источников и история живучести добавлены в `.gitignore`.

### Тесты и CI
- Набор автотестов `tests/test_core.py` (unittest, без зависимостей): парсинг
  VLESS/Trojan/HTTP/base64/Clash, SSRF-проверки, дедупликация, score,
  повторная проверка, кэш источников.
- Workflow `.github/workflows/tests.yml`: compileall + тесты на Python 3.11/3.13.
- Android-сборка: sing-box обновлён до v1.14.10.

### Брендинг и документация
- `.bat`-файлы и README приведены к бренду NikkiNet.
- README: описание пайплайна автосбора, Android-сборки, новые лимиты.

## 1.4.0
- Reliability fixes: empty state support, full state import, cancellable AI scan,
  verified failover, parser source skip, SSRF final-URL guard.
