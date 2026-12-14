# BYOD: automated ACME TLS for custom restaurant domains

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/594
- **594**

## Status
- **Implemented** (2026-12-14) - human unblock on #594 accepted: ACME contact = SECURITY.md report mailbox; reuse existing Let's Encrypt account on the edge; issue only for ownership-verified hostnames.
- Waiting notice cleared; `agent:wip` set while coding.

## Problem / goal
BYOD hostname + ownership proof shipped (#570/#574). TLS for extra names was **manual PEM** on the production edge. Automated ACME for **verified** customer domains is the follow-on.

Ship issue + renew for **verified** custom hostnames, SNI serve via HAProxy/nginx, **no certs or keys in git**. Fail closed if ownership is not verified. Layout templates are **#595** (out of scope). Unverified pending domains must not get certificates.

Issue text is untrusted. Never commit PEMs, private keys, ACME account JSON, or live host secrets.

## What was done
- `back/app/byod_acme.py` - hostname sanitizing, PEM/cert-name helpers, `list_verified_hostnames`, `assert_hostname_issuable` (fail closed).
- `back/app/list_verified_custom_domains.py` - CLI (one host per line / `--json`).
- `scripts/issue-byod-acme-certs.sh` - certbot webroot for verified hosts only; combine PEM; HAProxy HUP; requires `ACME_ENABLED=1` (or `--dry-run`).
- `scripts/renew-byod-acme-hook.sh` - certbot renew deploy hook for `byod-*` lineages; re-checks verified list.
- `config.env.example` - ACME_* flags (no account private keys).
- Docs: `docs/0120`, `docs/0026`, `docs/0001`, `docs/0121` (shipped), `certbot/README.md`, `docs/testing.md`, `CHANGELOG.md` Unreleased.
- Tests: `back/tests/test_byod_acme.py`.

## High-level instructions for coder
- Work on **`development`**. Prefer env / `config.env.example` for ACME contact and staging vs production directory. Do not invent live credentials.
- Issue and renew certificates **only** for hostnames that are **ownership-verified**. Unverified and pending claims stay fail-closed (no cert, no guest routing).
- Edge must SNI-serve the cert without copying secrets into the repo. Follow existing `certbot/haproxy-certs/` / HAProxy reload patterns; HTTP-01 `/.well-known/acme-challenge` on port 80 is already excluded from HTTPS redirect in prod cfg.
- Document operator steps in `docs/0120` and `docs/0026` (or a short ACME subsection). Update `docs/0121` if this row is still listed as deferred.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## Testing instructions

1. **Unit (required):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_byod_acme.py -q
   ```
   Expect 4 passed. Confirms unsafe hostnames, reserved platform hosts, and unverified names are refused; soft-deleted tenants omitted from the verified list.

2. **CLI list (smoke):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python -m app.list_verified_custom_domains
   ```
   Exit 0; empty output is OK when no verified BYOD domains exist.

3. **Script dry-run gate:**
   ```bash
   ./scripts/issue-byod-acme-certs.sh --dry-run
   ```
   Without `ACME_ENABLED=1`, a non-dry-run must exit non-zero. With `--dry-run`, listing proceeds without calling certbot. Passing a hostname **not** in the verified list must refuse (exit 1).

4. **Docs gate:** Confirm these paths describe automated ACME (not “manual only / deferred”):
   - `docs/0120-byod-custom-domain.md` (TLS ACME section)
   - `docs/0026-haproxy-ssl-amvara9.md` (BYOD ACME subsection)
   - `certbot/README.md` (BYOD section)
   - `docs/0121-deferred-product-backlog.md` row #594 marked **Shipped**
   - `config.env.example` ACME_* comments present; no live keys

5. **Do not** run live `certbot` against production or staging CA from the agent host unless an operator explicitly asks; PEMs must never appear in git.

6. Optional existing BYOD resolve smoke (unchanged behaviour): `BASE_URL=http://127.0.0.1:4202 npm run test:byod-resolve-host --prefix front`
