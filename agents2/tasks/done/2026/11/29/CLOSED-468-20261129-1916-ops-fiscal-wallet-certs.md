---
## Closing summary (TOP)

- **What happened:** Issue #468 app slice (Settings readiness flags + platform unlock runbook) was verified PASS; amvara9 secret install stays human ops.
- **What was done:** Tenant settings expose non-secret fiscal/TSE/Wallet readiness flags; Settings Payments/Loyalty show locked/not-configured/ready hints; docs/0074 runbook and related cross-links cover VeriFactu → Wallet → TSE with tenant 1 first.
- **What was tested:** API flags, fiscal pytest pair (2 passed), VeriFactu/TSE locked hints + live save 400, Loyalty wallet i18n hint, docs skim, smoke 200 / no front TS errors - overall PASS.
- **Why closed:** All agent acceptance criteria passed; remaining Fiskaly/Wallet cert install on amvara9 is human ops (Redmine #8539), not a product defect.
- **Closed at (UTC):** 2026-12-01 02:13
---

# OPS: VeriFactu/TSE live + Wallet certs (#468)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/468
- **468**

## Status
- **CLOSED** - app slice verified (Settings readiness + runbook); amvara9 secret install remains human ops
- **Tester started:** 2026-12-01T02:05:59Z
- **Tester finished:** 2026-12-01T02:12:27Z
- **Waiting notice posted:** 2026-11-29T19:16:00Z
- **Human decisions posted:** 2026-11-29 - priority VeriFactu ES → Wallet → TSE DE; tenant 1 first; platform holds vendor accounts; per-tenant enablement stays configurable
- **Coder done:** 2026-11-30T20:45:00Z
- **Note:** Prior agent ship was autoshelved off development; restored onto development in this 010 pass.

## Problem / goal
Unlock live fiscal and Wallet for owners. Code is largely wired; credentials install is ops. App work: clearer Settings "not configured" / health messaging and runbook docs without secrets.

## High-level instructions for coder
- Read the **Decision (human)** on #468.
- Do **not** invent or commit credentials.
- Prefer configurable per-tenant enablement (test/live, unlock flags) - never auto-enable all tenants.
- In scope for agents: docs/runbook clarity + Settings status messaging when certs/unlock missing.
- Secret install on amvara9 is human ops after docs are clear.
- Work on **`development`**.

## What was implemented (agent 010)

- Backend: `GET/PUT /tenant/settings` adds non-secret flags `fiscal_live_unlock`, `fiscal_middleware_credentials_ready`, `fiscal_live_platform_ready`, and TSE equivalents (`tse_live_*` / `tse_provider_credentials_ready`). Shared helper `_attach_platform_readiness_to_tenant_dict` (also keeps LiveKit flags).
- Front Settings → Payments: VeriFactu / TSE sections show locked / credentials-missing / ready hints from those flags.
- Front Settings → Loyalty: Wallet status uses i18n keys from platform availability flags (not English-only API `detail`).
- Docs: platform unlock runbook in `docs/0074`; cross-links in `0065`, `0066`, `0072`. Priority VeriFactu → Wallet → TSE; tenant 1 first; platform holds vendor accounts.
- Pytest: `test_settings_exposes_fiscal_live_platform_readiness`.
- **Out of scope (human ops):** installing real Fiskaly / Apple / Google secrets on amvara9.

## Testing instructions

1. **API readiness flags (default locked):** With stack up, as tenant owner/admin: `GET /tenant/settings` JSON includes `fiscal_live_unlock`, `fiscal_middleware_credentials_ready`, `fiscal_live_platform_ready`, `tse_live_unlock`, `tse_provider_credentials_ready`, `tse_live_platform_ready` as booleans. On a typical dev host with unlock false, `*_platform_ready` is false.
2. **Pytest:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_fiscal_invoice_api.py::TestFiscalInvoiceApi::test_settings_exposes_fiscal_live_platform_readiness tests/test_fiscal_invoice_api.py::TestFiscalInvoiceApi::test_live_mode_blocked_without_unlock -q`
3. **Settings UX (ES):** Login as demo tenant (id 1), open Settings → Payments with Country ISO `ES` (or fiscal_mode already test/live). Expect `data-testid="fiscal-live-locked-hint"` (or creds/ready hint if env differs). Selecting Live without unlock still fails save with 400.
4. **Settings UX (DE):** Country ISO `DE` → TSE section shows `tse-live-locked-hint` (or creds/ready).
5. **Loyalty Wallet:** Settings → Loyalty → `data-testid="loyalty-wallet-status-hint"` shows a translated not-configured / ready / partial message (not raw English-only when i18n applies).
6. **Docs:** Skim `docs/0074-fiscal-certified-middleware.md` section *Platform unlock runbook (#468)* for priority order and tenant 1 guidance. Confirm no secrets committed.
7. **Smoke:** App responds 200 on HAProxy port (e.g. `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4202/` → 200). Front build has no TS errors in `docker logs --since 5m pos-front`.
8. **Not required for this UNTESTED:** Installing production Fiskaly/Wallet certs on amvara9 (human ops after Redmine #8539).

## Test report

1. **Date/time (UTC):** 2026-12-01T02:05:59Z start → 2026-12-01T02:12:27Z end. Log window: `docker logs --since 30m` (back) / `--since 5m` (front).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style host publish `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development`. Browser via `pos-node-chrome:local` (host snap Chromium `/tmp` broken).
3. **What was tested:** API readiness flags; fiscal pytest pair; Settings Payments VeriFactu locked hint + live save 400; Settings TSE locked hint (DE / `tse_mode=test`); Loyalty wallet status hint; docs runbook #468; smoke + front logs. Amvara9 cert install not required.
4. **Results:**
   - API readiness flags: **PASS** - cookie-auth `GET /api/tenant/settings` returned all six flags as booleans; on this host all false (`fiscal_live_platform_ready=false`, `tse_live_platform_ready=false`).
   - Pytest: **PASS** - `test_settings_exposes_fiscal_live_platform_readiness` + `test_live_mode_blocked_without_unlock` → `2 passed` in 2.24s.
   - Settings UX (ES / VeriFactu): **PASS** - `data-testid="fiscal-live-locked-hint"` visible with fiscal_mode test; PUT live → **400** (`fiscal_mode live is blocked until FISCAL_LIVE_UNLOCK=true...`).
   - Settings UX (DE / TSE): **PASS** - after `country_code=DE` + `tse_mode=test`, `data-testid="tse-live-locked-hint"` present (visibility uses `country_code` / active `tse_mode`, not `country_iso`).
   - Loyalty Wallet: **PASS** - `loyalty-wallet-status-hint` showed translated not-configured copy (no unresolved `SETTINGS.*` key / raw `wallet.detail`).
   - Docs: **PASS** - `docs/0074` *Platform unlock runbook (#468)* has priority VeriFactu → Wallet → TSE, tenant 1 first, no auto-enable; no private-key / live secret material in file.
   - Smoke / front logs: **PASS** - `http://127.0.0.1:14202/` → 200; `docker logs --since 5m pos-front` had no TS/NG build errors.
5. **Overall:** **PASS**
6. **Product owner feedback:** Owners see clear locked/not-configured messaging for VeriFactu, TSE, and Wallet without exposing secrets. Live still correctly blocked until ops unlock. Remaining work is human install of Fiskaly/Wallet certs on amvara9 after Redmine #8539 - not a product defect.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings#payments
   4. http://127.0.0.1:14202/settings?section=payments#payments
   5. http://127.0.0.1:14202/settings#loyalty
   6. http://127.0.0.1:14202/settings?section=loyalty#loyalty
8. **Relevant log excerpts (last section):**
   - pytest: `2 passed, 1 warning in 2.24s`
   - pos-back: `PUT /tenant/settings HTTP/1.1" 400 Bad Request` (live without unlock); subsequent GETs 200
   - pos-front: no compiler/error lines in last 5m
   - Tenant 1 restored after UI probes: `country_code=ES`, `fiscal_mode=test`, `tse_mode=off`
