---
## Closing summary (TOP)

- **What happened:** MCP hardening follow-ups after #494: hide numeric tenant id on Bearer MCP, scope UX, docs screenshots, and transport clarity.
- **What was done:** Removed `tenant_id` from Bearer MCP probe/payloads (use `tenant_name`); made `mcp:write_menu` include read tools; documented Streamable HTTP as the active transport (SSE deferred, no half-wired switch); added redacted Settings MCP screenshots and capture script.
- **What was tested:** pytest `test_tenant_mcp.py` (9 passed); live Bearer GET/POST `/api/mcp` (no `tenant_id`, write-includes-read); Settings `/settings#mcp`; docs screenshot redaction; landing smoke - overall **PASS**.
- **Why closed:** All acceptance criteria verified; tester overall PASS; SSE deferral documented intentionally.
- **Closed at (UTC):** 2026-12-05 08:49
---

# MCP hardening: hide tenant id, SSE option, docs screenshots, scope UX

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/495
- **495**
- Labels: `security`, `enhancement` (parent MCP: #494)

## Status
- **Implemented:** 2026-12-05T08:50:00Z (agent 010)
- Streamable HTTP remains the only wired transport; legacy SSE deferred (no half-wired setting).

## Problem / goal
Follow-ups after tenant MCP (#494 / Settings → MCP / Claude, Streamable HTTP `/mcp`):

1. **Security / privacy (must fix):** Bearer MCP client-facing responses must not expose the numeric tenant id. Remove `tenant_id` from `GET /mcp` and any other MCP probe / tool payloads that leak internal tenant numbers. Prefer display name only if a label is useful. Staff JWT Settings APIs may keep server-side tenant context. Cover with pytest that MCP HTTP responses do not contain `tenant_id`.
2. **Configurable transport:** Add a tenant (or platform) setting for MCP transport mode - at least `streamable-http` (default) and `sse` when feasible. Settings UI + client config snippet + `docs/0108-tenant-mcp.md` must reflect the chosen mode / URL. Tests for selected paths.
3. **Docs screenshots:** Capture Settings → MCP / Claude screenshots for `docs/0108` / `docs/screenshots/`; blur or redact `smcp_…` secrets and full tokens.
4. **Scope UX:** Today `mcp:read` and `mcp:write_menu` are exclusive. Clarify in Settings UI + docs that owners typically need two keys, **or** pick a sensible default (e.g. write includes read) and document it; short note in create-key modal / snippet.

Docs: `docs/0108-tenant-mcp.md`. Relevant code areas (for orientation only): `back/app/mcp_routes.py`, `mcp_tools.py`, `mcp_service.py`, Settings MCP component.

## High-level instructions for coder
- Work on **`development`**. Do not paste secrets, live MCP keys, or exploit steps into commits or task files.
- Prioritize removing numeric `tenant_id` from Bearer MCP surfaces first (security label); add/adjust pytest accordingly.
- Implement transport configurability with a sensible default (`streamable-http`); update Settings UI, snippets, and `docs/0108-tenant-mcp.md`. If SSE is not feasible in one pass, document deferral with an issue comment - do not leave the setting half-wired.
- Add blurred screenshots for Settings → MCP / Claude (enable, create-key once, key list, activity).
- Resolve scope exclusivity with one clear product default; update create-key modal / snippet and docs so owners are not surprised.
- Out of scope: re-implementing the whole MCP stack; expanding write beyond menu/price/active; public anonymous OpenAPI.
- After tester PASS and closer CLOSED, loop **009** can auto-promote while **`security`** remains on the issue.
- Check front Docker logs after Settings UI changes (NG8113 / unused `McpSettingsComponent` wiring may be related - fix if the MCP panel is not mounted in Settings).

## What changed (010)

- `GET /mcp` probe: removed `tenant_id`; returns `tenant_name` + `transport: streamable-http`.
- `mcp:write_menu` now includes all read tools (write includes read); Settings hint + docs + i18n updated.
- Transport: documented Streamable HTTP as active; legacy SSE deferred (no half-wired tenant switch).
- Docs screenshots under `docs/screenshots/mcp-settings-*.png` (secrets redacted); capture script `front/scripts/capture-mcp-settings-screenshots.mjs`.
- Pytest: `tests/test_tenant_mcp.py` asserts no `tenant_id` key on Bearer MCP payloads; write scope lists/calls read tools.

## Testing instructions

1. **Backend unit/API:**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back \
     python3 -m pytest tests/test_tenant_mcp.py -q
   ```
   Expect all green (includes no-`tenant_id` probe/tool asserts and write-includes-read).

2. **Bearer probe privacy:** With MCP enabled and a valid key:
   ```bash
   curl -sS -H "Authorization: Bearer <smcp_…>" "$BASE/api/mcp" | python3 -m json.tool
   ```
   Assert JSON has `tenant_name`, `transport`, `tools`; **must not** contain key `tenant_id`.

3. **Write includes read:** Create a `mcp:write_menu` key; `tools/list` via `POST /api/mcp` must include both `get_daily_totals` and `update_product`. Call `get_open_tables` successfully with that key.

4. **Settings UI:** Open `/settings#mcp`. Confirm transport note (Streamable HTTP), scope hint under create-key, create/rotate still show client config with `transport: streamable-http`. Front logs: no NG/TS build errors after reload.

5. **Docs:** Open `docs/0108-tenant-mcp.md` screenshots; confirm secrets show as `smcp_REDACTED_SECRET` (or truncated prefix only in key list).

6. **Smoke (optional):** `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-landing-version.mjs`

## Test report

1. **Date/time (UTC):** start 2026-12-05T08:46:53Z, end 2026-12-05T08:49:13Z. Log window: ~08:46-08:49Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on development host; `BASE_URL=http://127.0.0.1:14202` (HAProxy); branch `development`.
3. **What was tested:** pytest `tests/test_tenant_mcp.py`; live Bearer `GET/POST /api/mcp` (no `tenant_id`, write-includes-read); Settings `/settings#mcp` transport + scope hint; docs screenshots redaction; optional landing smoke.
4. **Results:**
   - Backend pytest (`test_tenant_mcp.py`): **PASS** - 9 passed in 6.83s.
   - Bearer probe privacy (`GET /api/mcp`): **PASS** - JSON had `tenant_name`, `transport=streamable-http`, tools list; deep walk found no `tenant_id` key; HTTP 200.
   - Write includes read (`mcp:write_menu` tools/list + `get_open_tables`): **PASS** - listed tools included `get_daily_totals`, `update_product`, `get_open_tables` (14 tools); `tools/call get_open_tables` succeeded without `tenant_id`; create response `client_config.transport=streamable-http`; test key revoked after checks.
   - Settings UI (`/settings#mcp`): **PASS** - transport note shows Streamable HTTP (SSE deferred); scope hint "Write menu includes all read tools..."; front rebuild logs clean (no NG/TS errors in window).
   - Docs screenshots: **PASS** - create-key capture shows `smcp_REDACTED_SECRET`; key list shows truncated `smcp_…` prefixes only; docs embed the four `mcp-settings-*.png` files.
   - Smoke landing (optional): **PASS** - `RESULT: Landing version OK` with `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`.
   - Contrast: **PASS (N/A for new palette)** - no colour/chrome change; existing MCP settings text readable on light surfaces in UI/screenshots.
5. **Overall:** **PASS**
6. **Product owner feedback:** Tenant MCP Bearer surfaces no longer leak numeric tenant ids, which is the right privacy bar for AI clients. Write-includes-read plus the Settings hint makes key scope choices understandable without forcing two keys for normal menu work. Screenshots and Streamable HTTP-only messaging match what owners will configure today.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings#mcp
   4. http://127.0.0.1:14202/settings?section=mcp#mcp
   5. http://127.0.0.1:14202/api/health (200)
   6. http://127.0.0.1:14202/api/mcp (Bearer probe / tools; no browser)
8. **Relevant log excerpts:**
   - `pos-back`: `GET /mcp` 200, `POST /mcp` 200 (tools/list + tools/call), `POST /tenant/mcp/keys` 200, `DELETE /tenant/mcp/keys/48` 200 (revoke after test).
   - `pos-front`: Application bundle generation complete / Page reload; no NG/TS compile errors in the test window.
