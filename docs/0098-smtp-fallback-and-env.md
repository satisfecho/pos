# SMTP primary + fallback and single env file

Date: 2026-11-30

## Goal

Keep Google SMTP as the primary global sender. Add an optional second host in `config.env` for failover. Stop maintaining a separate conflicting `.env`.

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

## km0digital panel (reference)

| Service | Encryption | Host | Port |
| --- | --- | --- | --- |
| SMTP | STARTTLS | mail.km0digital.com | 587 |
| SMTPS | SSL | mail.km0digital.com | 465 |

Prefer **587**. Outbound **465** may be blocked on some networks.

Status on 2026-11-30:

- Local laptop: primary Gmail send OK. Fallback host reachable on 587 but authentication returns **535** until the km0 mailbox password is corrected in the panel.
- **amvara3**: same layout applied (`config.env` + `.env` symlink); primary Gmail send OK.

## Single env file

1. Put all values in `config.env` (gitignored).
2. Replace a duplicate `.env` with: `ln -sf config.env .env`
3. Docker Compose mounts `config.env` into the back container. Scripts that load `.env` then see the same file.

## Test

```bash
# From repo root (host or docker exec back)
PYTHONPATH=back python back/scripts/debug_smtp.py ralf.roeber@amvara.de
```

Unit tests: `back/tests/test_smtp_fallback.py`.

## Hosts

- Local / laptop: validate primary (Gmail) first.
- Shared dev (**amvara3**): copy the same `SMTP_*` / `SMTP_FALLBACK_*` keys into that host's `config.env`, symlink `.env` if needed, restart `pos-back`.
- Production (**amvara9**): apply later when ready; not required for this change.
