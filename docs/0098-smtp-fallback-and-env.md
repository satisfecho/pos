# SMTP primary + fallback and single env file

Date: 2026-11-30

## Goal

Use the domain mailbox (km0digital) as the primary global sender. Keep Google SMTP as an optional second host in `config.env` for failover. Stop maintaining a separate conflicting `.env`.

## Config keys

Primary (unchanged):

- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USER`, `SMTP_PASSWORD`
- `EMAIL_FROM`, `EMAIL_FROM_NAME`

Fallback (optional; used only when global primary send/connect fails):

- `SMTP_FALLBACK_HOST`
- `SMTP_FALLBACK_PORT` (prefer `587` STARTTLS)
- `SMTP_FALLBACK_USE_TLS`
- `SMTP_FALLBACK_USER`
- `SMTP_FALLBACK_PASSWORD`
- `EMAIL_FALLBACK_FROM` (defaults to fallback user)

Tenant Settings SMTP is unchanged: no automatic retry on the global fallback host.

Platform-owned mail (`platform_mail_settings`, including feature digest, signup congratulations, and activation notices) tries the platform host first. If that send fails, it retries global primary `SMTP_*` when the host differs, then `SMTP_FALLBACK_*` when configured and different.

## km0digital panel (reference)

| Service | Encryption | Host | Port |
| --- | --- | --- | --- |
| SMTP | STARTTLS | mail.km0digital.com | 587 |
| SMTPS | SSL | mail.km0digital.com | 465 |

Prefer **587**. Outbound **465** may be blocked on some networks.

Status on 2026-11-30:

- Primary: `mail.km0digital.com:587` (`hello@satisfecho.de`, app password).
- Fallback: `smtp.gmail.com:587` (Gmail App Password).
- Local laptop, **amvara3**, and **amvara9** (production): both hosts auth + send OK after the swap.
- amvara9 backup before change: `/development/pos/tmp/backup-smtp-20261130T183038Z` (`config.env`, `.env`, SMTP Python files, `pos-pre-smtp.dump`). Only `pos-back` was recreated (`--no-deps`); DB volumes untouched.
- amvara9 also needs `PUBLIC_APP_BASE_URL=https://satisfecho.de` for password-reset and email links (set 2026-11-30; backup outside repo under `/var/backups/pos-config-*`).
- Password rotation 2026-11-30 evening: synced SMTP + demo/platform passwords from laptop `config.env` to amvara3 and amvara9. Backups only under `/var/backups/pos-config-*` (not inside the git tree). Did **not** overwrite `SECRET_KEY` / DB / Revolut (laptop `SECRET_KEY` is still a `CHANGE_THIS_` placeholder). Primary km0 auth+send OK on both hosts; Gmail fallback returned `Unexpected EOF` with the new fallback password (re-check App Password).
- Local retest 2026-11-30 ~21:45 CET (`docker compose exec back python /app/scripts/debug_smtp.py ralf.roeber@amvara.de` + forced fallback probe):
  - **Primary** `mail.km0digital.com:587` (`hello@satisfecho.de`): connection test **OK**; send to `ralf.roeber@amvara.de` **OK**.
  - **Fallback** `smtp.gmail.com:587` (`satisfechopos@gmail.com`): connection + send **FAIL** (`Unexpected EOF received`). App Password still needs a fresh Google App Password in `SMTP_FALLBACK_PASSWORD` (current value length 17, not a clean 16-char app password).

## Single env file

1. Put all values in `config.env` (gitignored).
2. Replace a duplicate `.env` with: `ln -sf config.env .env`
3. Docker Compose mounts `config.env` into the back container. Scripts that load `.env` then see the same file.

## Compose note (port / empty overrides)

`docker-compose.yml` also passes `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` into the back container from Compose interpolation. Shell env vars win over `--env-file`. If the shell still has an old `SMTP_PORT=465`, recreate with a clean env:

```bash
unset SMTP_HOST SMTP_PORT SMTP_USER SMTP_PASSWORD SMTP_USE_TLS
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file config.env up -d --force-recreate back
```

Prefer **587** for km0digital SMTP (STARTTLS). Port **465** often hangs on blocked networks.

## Test

```bash
# From repo root (host or docker exec back)
PYTHONPATH=back python back/scripts/debug_smtp.py ralf.roeber@amvara.de
```

Unit tests: `back/tests/test_smtp_fallback.py`.

## Hosts

- Local / laptop: validate primary (Gmail) first.
- Shared dev (**amvara3**): same `SMTP_*` (km0 primary) / `SMTP_FALLBACK_*` (Gmail) keys in `config.env`, symlink `.env` if needed, restart `pos-back`.
- Production (**amvara9**): applied 2026-11-30 (config + surgical SMTP code on bind-mounted `back/`; full `master` deploy still brings the same code via normal promote).
