# Contributing to NikkiNet

Thanks for your interest! NikkiNet is a small stdlib-only Python project, so
contributing is easy.

## Quick start (development)

```powershell
python -m compileall -q proxy_app.py singbox.py subs.py webscan.py netparse.py ui.py warp.py appupdate.py version.py
python -m unittest discover -s tests -v
python proxy_app.py
```

`tests/test_singbox_live.py` is skipped unless `tools/sing-box.exe` is present;
download it from https://github.com/SagerNet/sing-box/releases (v1.14.10) to run
the live integration check locally.

## Pull requests

- Keep the runtime stdlib-only (no new pip dependencies for the app itself).
- Add or update a test when changing behaviour (`tests/`).
- Update `CHANGELOG.md` under `[Unreleased]` and bump `version.py` only in
  release PRs.
- Run `python -m unittest discover -s tests -v` before pushing.
- Follow the existing code style: small focused functions, Russian log/UI
  strings for the panel, comments only where the intent is non-obvious.

## Reporting bugs / ideas

Use the issue templates. For security issues see `SECURITY.md` (private
reporting, please do not open a public issue).

## Adding new proxy sources

Prefer adding verified public sources to `SOURCES` / `SEEDS` in `netparse.py`
only after checking they respond and parse. Dynamic discovery (GitHub topics,
Telegram channels) is handled automatically at runtime — prefer extending
`GITHUB_QUERIES` / `TG_CHANNELS` over adding fragile one-off URLs.

By contributing you agree that your contributions are licensed under the MIT
License (see `LICENSE`).
