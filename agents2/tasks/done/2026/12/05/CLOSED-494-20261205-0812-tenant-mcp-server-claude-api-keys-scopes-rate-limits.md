---
## Closing summary (TOP)

- **What happened:** Issue #494 asked for an optional tenant-scoped MCP server so Claude (and similar clients) can use integration keys with scopes and rate limits instead of staff passwords.
- **What was done:** Shipped Streamable HTTP Bearer `/mcp`, tenant key CRUD/scopes/audit/rate limits, Settings UI, migration, docs, and pytest coverage on `development`.
- **What was tested:** Migrate + 8 pytest cases, Settings enable/create/revoke, Bearer tools/list and get_daily_totals, scope deny vs write_menu, revoke→401, home/health/docs regression - all PASS.
- **Why closed:** All testing criteria passed; ready to archive. Keep `security` for promote policy.
- **Closed at (UTC):** 2026-12-05 08:20
---

# Tenant MCP server for Claude (API keys, scopes, rate limits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/494
- **494**

## Status
- **Implemented** on `development` (010 feature coder).
- Defaults for open product choices: Streamable HTTP Bearer at `/mcp`; Settings for hosted + self-host; owner always manages keys (admin if `mcp_admin_may_manage_keys`).

## Problem / goal
Add an optional **tenant-scoped MCP (Model Context Protocol) server** so restaurant owners can connect Claude (and other MCP clients) to their Satisfecho tenant with **integration keys** (not staff passwords), **scopes** (`mcp:read` / `mcp:write_menu`), **audit**, and **dedicated rate limits**.

Driver: hosted customer need for Claude read access to sales/orders/payments/reports, plus optional limited write (menu/prices) on a separate key. Staff JWT/cookie auth is a poor fit for AI clients.

Reuse patterns from print-agent tokens and SlowAPI Redis limits: `docs/0070-hardware-printing.md`, `docs/0020-rate-limiting-production.md`, `docs/SECURITY-REVIEW.md`, reports `docs/0016-reports.md`, order audit `docs/0096-order-change-audit.md`.

## What shipped
- Migration `back/migrations/20261205090000_tenant_mcp.sql`: `tenant.mcp_enabled`, `mcp_admin_may_manage_keys`, `tenant_mcp_key`, `tenant_mcp_audit`.
- Backend: `mcp_service.py`, `mcp_tools.py`, `mcp_routes.py` - staff key CRUD + Streamable HTTP JSON-RPC `/mcp` (initialize, tools/list, tools/call, ping).
- Scopes: `mcp:read` (reports/tables/audit tools) and `mcp:write_menu` (`list_products`, `update_product` only).
- Rate limits: Redis buckets + SlowAPI (`RATE_LIMIT_MCP_*`, `MCP_PLATFORM_ENABLED`); documented in Settings snippet.
- Frontend: Settings → MCP / Claude (`#mcp` / `#integrations`) - enable, keys, create/rotate/revoke, activity; i18n.
- Docs: `docs/0108-tenant-mcp.md`, README + SECURITY-REVIEW + 0020 updates.
- Tests: `back/tests/test_tenant_mcp.py` (8 passed).

## Testing instructions
1. **Migrate:** ensure `python -m app.migrate` applied `20261205090000_tenant_mcp` (already on this host).
2. **Pytest:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python3 -m pytest tests/test_tenant_mcp.py -q`  
   Expect 8 passed (hash auth, scope deny, write_menu, tenant isolation, revoke/disable, waiter deny, 429, audit no secret).
3. **UI (owner):** Log in → Settings → **MCP / Claude** (`/settings#mcp`). Enable MCP → create **read** key → copy secret once → confirm list shows prefix only.
4. **MCP smoke (replace URL/key):**  
   `curl -sS -H "Authorization: Bearer <smcp_…>" -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' http://127.0.0.1:14202/api/mcp`  
   Expect tools including `get_daily_totals` / `get_open_tables`. Call `get_daily_totals`; check Settings → MCP → Recent activity.
5. **Scope:** Create `mcp:write_menu` key; confirm read key cannot `update_product`; write key can change product name/price; revoke → 401 on `/mcp`.
6. **Regression:** App home returns 200; production docs stay gated (`docs/SECURITY-REVIEW.md` / existing `test_api_docs_production.py` if desired).

## Test report

1. **Date/time (UTC):** 2026-12-05 08:18:11 start → 08:19:49 end. Log window: `docker logs --since 30m` for `pos-back` / `pos-front`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on host HAProxy `http://127.0.0.1:14202` (amvara3-style). Branch `development` (synced). Credentials: demo owner via `DEMO_LOGIN_*`.
3. **What was tested:** Migrate `20261205090000_tenant_mcp`; pytest `tests/test_tenant_mcp.py`; Settings UI MCP enable + create read key + prefix-only list; Bearer `/api/mcp` tools/list + `get_daily_totals` + activity; read vs write_menu scope; revoke → 401; home/health + `test_api_docs_production.py`.
4. **Results:**
   - Migrate applied (`schema version 20261205090000`): **PASS** - migrate output lists `20261205090000_tenant_mcp.sql` applied.
   - Pytest 8 passed: **PASS** - `........` in 6.28s.
   - UI owner Settings MCP: **PASS** - login → `/settings#mcp` → enable → create read key → `smcp_…` shown once; list shows prefix `smcp_llDzKvJ` only (not full secret).
   - MCP tools/list + get_daily_totals: **PASS** - HTTP 200; tools include `get_daily_totals` and `get_open_tables`; totals JSON returned; activity logged `get_daily_totals True`.
   - Scope deny read → update_product: **PASS** - `isError` text `Tool 'update_product' not allowed for scope mcp:read`; activity error entry.
   - write_menu update_product: **PASS** - product id 6 name updated via write key (restored to Coca Cola after).
   - Revoke → 401: **PASS** - DELETE key 19 → POST `/mcp` with same Bearer returns `401 Invalid MCP credentials`.
   - Regression home/docs: **PASS** - `/` 200, `/api/health` 200; `tests/test_api_docs_production.py` 1 passed.
5. **Overall:** **PASS**
6. **Product owner feedback:** Tenant MCP is usable end-to-end for Claude-style clients: owners can enable the feature in Settings, mint scoped keys, and call Streamable HTTP `/api/mcp` without staff passwords. Scope separation and revoke behave as documented; audit activity records tool calls without leaking full secrets. Ready for closer archive; keep `security` label for promote policy.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings#mcp
   4. http://127.0.0.1:14202/settings?section=mcp#mcp
   5. http://127.0.0.1:14202/api/mcp (Bearer JSON-RPC)
   6. http://127.0.0.1:14202/
   7. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts:**
```
POST /tenant/mcp/keys HTTP/1.1" 200 OK
POST /mcp HTTP/1.1" 200 OK
GET /tenant/mcp/activity?limit=10 HTTP/1.1" 200 OK
DELETE /tenant/mcp/keys/19 HTTP/1.1" 200 OK
POST /mcp HTTP/1.1" 401 Unauthorized
```
