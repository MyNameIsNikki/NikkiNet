# Security Policy

## Supported versions

Only the latest release on `main` receives security fixes.

## Reporting a vulnerability

Please do not open a public issue for security problems. Use GitHub's private
vulnerability reporting: **Security → Advisories → Report a vulnerability** in
this repository (or e-mail the maintainer listed on the GitHub profile).

Include: affected version, steps to reproduce, impact and (if possible) a proof
of concept. We aim to acknowledge reports within 72 hours and to ship a fix for
confirmed issues as soon as practical.

## Scope and design notes

NikkiNet runs **locally** and exposes an admin panel bound to `127.0.0.1` only.
Relevant protections in the codebase:

- the admin server rejects requests whose `Host` header is not a loopback name
  and cross-origin `POST`s (`Origin` check), sets `X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy` and a restrictive CSP on the panel,
  and rejects request bodies larger than 4 MB;
- auto-collection fetches only public `http(s)` URLs; private/loopback hosts and
  non-public redirect targets are rejected (`webscan._safe_public_url` and
  `webscan.fetch`), responses are size-limited, and the GitHub stage has a time
  budget;
- application updates are downloaded only from this repository's GitHub
  Releases over HTTPS and verified against the published `*.zip.sha256`
  checksum asset when present (mismatch aborts the update);
- the updater's zip extraction rejects absolute paths, drive letters and `..`
  (zip-slip), and the updater never overwrites `config.json`, `geo.json` or
  logs;
- imported/collected proxy credentials are never logged in diagnostics: the
  `/api/diagnostics` archive redacts passwords, UUIDs, keys and tokens.

Out of scope: vulnerabilities that require the attacker to already have local
code execution on the user's machine, and the trustworthiness of public proxy
nodes collected from the internet (these are by definition untrusted — never
use them for sensitive accounts; see the README disclaimer).

## Secrets

Never commit real keystores, tokens or passwords. The Android release workflow
reads its signing keystore from repository secrets (`ANDROID_KEYSTORE_B64`,
`ANDROID_KEYSTORE_PASS`, optionally `ANDROID_KEY_ALIAS` / `ANDROID_KEY_PASS`).
