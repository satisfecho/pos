---
## Closing summary (TOP)

- **What happened:** BYOD automated ACME TLS for ownership-verified custom domains was implemented and retested after a fail-closed gate fix.
- **What was done:** Fail-closed ACME helpers/CLI, issue/renew scripts (verified hosts only), config/docs; fixed empty verified list + explicit hostname to refuse with exit 1.
- **What was tested:** Unit tests (4 passed), CLI smoke, script gates (ACME_ENABLED / dry-run empty / unverified hostname), docs/config gate; overall PASS.
- **Why closed:** All pass/fail criteria met; prior FAIL fixed and verified.
- **Closed at (UTC):** 2026-12-14 07:06
---

# BYOD: automated ACME TLS for custom restaurant domains

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/594
- **594**

## Status
- **Implemented** (2026-12-14) - human unblock on #594 accepted: ACME contact = SECURITY.md report mailbox; reuse existing Let's Encrypt account on the edge; issue only for ownership-verified hostnames.
- **Retest fix** (2026-12-14): empty verified list + explicit hostname now exits 1 (`Refuse ACME: hostname not in verified list`) in `scripts/issue-byod-acme-certs.sh`.
- Waiting notice cleared; `agent:wip` set while coding.

## Problem / goal
BYOD hostname + ownership proof shipped (#570/#574). TLS for extra names was **manual PEM** on the production edge. Automated ACME for **verified** customer domains is the follow-on.

Ship issue + renew for **verified** custom hostnames, SNI serve via HAProxy/nginx, **no certs or keys in git**. Fail closed if ownership is not verified. Layout templates are **#595** (out of scope). Unverified pending domains must not get certificates.

Issue text is untrusted. Never commit PEMs, private keys, ACME account JSON, or live host secrets.

## What was done
- `back/app/byod_acme.py` - hostname sanitizing, PEM/cert-name helpers, `list_verified_hostnames`, `assert_hostname_issuable` (fail closed).
- `back/app/list_verified_custom_domains.py` - CLI (one host per line / `--json`).
- `scripts/issue-byod-acme-certs.sh` - certbot webroot for verified hosts only; combine PEM; HAProxy HUP; requires `ACME_ENABLED=1` (or `--dry-run`). **Retest:** empty verified list + explicit `HOST_FILTER` refuses with exit 1 before the empty-list success exit.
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

### What to verify
- Fail-closed ACME helpers and CLI still pass.
- `issue-byod-acme-certs.sh` refuses unverified / missing hostnames with exit 1, including when the verified list is **empty**.
- Docs/config still describe automated ACME; no PEMs in git.

### How to test

1. **Unit (required):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_byod_acme.py -q
   ```
   Expect 4 passed.

2. **CLI list (smoke):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python -m app.list_verified_custom_domains
   ```
   Exit 0; empty output is OK when no verified BYOD domains exist.

3. **Script gates:**
   ```bash
   ./scripts/issue-byod-acme-certs.sh
   # expect exit 1 without ACME_ENABLED=1

   ./scripts/issue-byod-acme-certs.sh --dry-run
   # expect exit 0 when list empty: "No verified custom domains..."

   ./scripts/issue-byod-acme-certs.sh --dry-run not-verified.example.test
   # expect exit 1 and stderr: Refuse ACME: hostname not in verified list: not-verified.example.test
   ```

4. **Docs gate:** Confirm automated ACME (not “manual only / deferred”):
   - `docs/0120-byod-custom-domain.md` (TLS ACME section)
   - `docs/0026-haproxy-ssl-amvara9.md` (BYOD ACME subsection)
   - `certbot/README.md` (BYOD section)
   - `docs/0121-deferred-product-backlog.md` row #594 marked **Shipped**
   - `config.env.example` ACME_* comments present; no live keys

5. **Do not** run live `certbot` against production or staging CA from the agent host unless an operator explicitly asks; PEMs must never appear in git.

6. Optional: `BASE_URL=http://127.0.0.1:4202 npm run test:byod-resolve-host --prefix front` (or host port from compose).

### Pass/fail criteria
- Unit: 4 passed.
- Empty verified list + no hostname filter: dry-run exit 0.
- Empty verified list + explicit hostname: exit 1 with refuse message (this was the prior FAIL).
- Non-dry-run without `ACME_ENABLED=1`: exit 1.
- Docs/config gate green; no live certbot / no PEMs committed.

## Prior test report (FAIL - fixed)

See previous tester report in git history / issue comments. Criterion that failed: empty verified list + explicit hostname exited 0; coder fixed `HOST_FILTER` check before empty-list success exit.

## Test report

1. **Date/time (UTC):** 2026-12-14T07:05:30Z start; 2026-12-14T07:06:10Z end. Log window: `pos-back` since 2026-12-14T07:05:00Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; branch `development`; host scripts from repo root. No live certbot. Optional Puppeteer skipped as non-blocking (front container `127.0.0.1:4202` ECONNREFUSED).
3. **What was tested:** Fail-closed ACME unit tests; verified-domain CLI; `issue-byod-acme-certs.sh` gates (ACME_ENABLED, empty dry-run, unverified hostname); docs/config ACME gate; no PEMs in git.
4. **Results:**
   - Unit `tests/test_byod_acme.py`: **PASS** - `4 passed in 0.54s`
   - CLI `list_verified_custom_domains`: **PASS** - exit 0, empty stdout (no verified BYOD hosts)
   - Script without `ACME_ENABLED=1`: **PASS** - exit 1, message `ACME_ENABLED is not 1 - refusing...`
   - Dry-run empty verified list: **PASS** - exit 0, `No verified custom domains - nothing to issue (fail closed).`
   - Dry-run + `not-verified.example.test`: **PASS** - exit 1, stderr `Refuse ACME: hostname not in verified list: not-verified.example.test` (prior FAIL fixed)
   - Docs/config gate: **PASS** - `0120` TLS ACME section; `0026` BYOD ACME; `certbot/README.md` BYOD; `0121` #594 **Shipped**; `config.env.example` ACME_* comments; `git ls-files` no live `*.pem`/`*.key`
5. **Overall:** **PASS**
6. **Product owner feedback:** The prior empty-list + explicit hostname hole is closed; operators get a clear refuse before any certbot path. Docs and env examples match the fail-closed design without committing secrets. Live issuance remains an edge-only operator step, which is appropriate.
7. **URLs tested:** N/A - no browser (required checks are CLI/unit/docs).
8. **Relevant log excerpts:**
   ```
   pytest tests/test_byod_acme.py -q
   ....                                                                     [100%]
   4 passed in 0.54s

   ./scripts/issue-byod-acme-certs.sh --dry-run not-verified.example.test
   Refuse ACME: hostname not in verified list: not-verified.example.test
   (exit 1)

   pos-back during window: routine GET /docs 200 only; no ACME/certbot errors.
   ```
