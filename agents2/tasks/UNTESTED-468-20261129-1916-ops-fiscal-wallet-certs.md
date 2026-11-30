# OPS: VeriFactu/TSE live + Wallet certs (#468)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/468
- **468**

## Status
- **UNTESTED** - app slice shipped (Settings readiness + runbook); amvara9 secret install remains human ops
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
