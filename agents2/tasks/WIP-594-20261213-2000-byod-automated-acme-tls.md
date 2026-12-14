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

## Test report

1. **Date/time (UTC):** start 2026-12-14T06:39:53Z, end 2026-12-14T06:40:45Z. Log window: `docker logs --since 15m` around that interval.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on branch `development`. App via HAProxy `http://127.0.0.1:14202` (optional smoke). No live certbot / no production ACME.
3. **What was tested:** Unit `tests/test_byod_acme.py`; CLI `list_verified_custom_domains`; `issue-byod-acme-certs.sh` ACME_ENABLED + dry-run + unverified hostname filter; docs/config ACME gate; optional BYOD resolve-host smoke; no PEMs in git.
4. **Results:**
   - Unit (4 passed): **PASS** - `.... [100%] 4 passed in 0.55s`
   - CLI list exit 0 (empty OK): **PASS** - empty stdout, EXIT:0
   - Script without `ACME_ENABLED` (non-dry-run): **PASS** - exit 1, message `ACME_ENABLED is not 1 - refusing...`
   - Script `--dry-run` (no certbot): **PASS** - exit 0, `No verified custom domains - nothing to issue (fail closed).`
   - Script `--dry-run` with hostname not in verified list exit 1: **FAIL** - with empty verified list, early exit 0 (`No verified custom domains...`) before the filter refuse branch (`Refuse ACME: hostname not in verified list`). Python `assert_hostname_issuable(..., ['menu.ok.test'])` correctly returns `REFUSED not_verified`.
   - Docs gate (0120 ACME, 0026 BYOD ACME, certbot README BYOD, 0121 #594 Shipped, config.env.example ACME_*): **PASS** - automated ACME documented; #594 marked Shipped; ACME_* are commented placeholders; `certbot/haproxy-certs/*.pem` gitignored; no PEM literals in issue/renew scripts.
   - No live certbot run: **PASS** - not invoked.
   - Optional BYOD resolve-host: **PASS** - `BASE_URL=http://127.0.0.1:14202` → `PASS byod resolve-host smoke`
5. **Overall:** **FAIL** - failed criterion: script filter for hostname not in verified list must exit 1 (empty verified list short-circuits to exit 0).
6. **Product owner feedback:** Core fail-closed ACME gates and docs look solid for #594 (unit refuse, ACME_ENABLED lock, dry-run, shipped docs). One script edge case: when the verified list is empty and an operator passes an explicit hostname, exit should be 1 with the refuse message, not 0. Fix by checking `HOST_FILTER` before the empty-list success exit in `scripts/issue-byod-acme-certs.sh`, then return to UNTESTED.
7. **URLs tested:**
   1. http://127.0.0.1:14202/ (200)
   2. http://127.0.0.1:14202/api/health (200)
   3. BYOD resolve-host smoke against `BASE_URL=http://127.0.0.1:14202` (platform 404 + sanitizing + storefront path)
8. **Relevant log excerpts:**
   - pytest: `4 passed in 0.55s`
   - non-dry-run: `ACME_ENABLED is not 1 - refusing to issue certificates...` (exit 1)
   - dry-run + bogus host: `No verified custom domains - nothing to issue (fail closed).` (exit 0 - expected refuse exit 1)
   - pos-back (15m): WatchFiles reload on `byod_acme.py` / `test_byod_acme.py`; no traceback related to ACME issue path
