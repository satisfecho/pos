---
## Closing summary (TOP)

- **What happened:** MCP settings mixed active/revoked keys and used Claude-centric copy, making the section harder to scan and vendor-neutral.
- **What was done:** Sorted keys active-first then revoked (with secondary last-used/created order and a Revoked keys subheading); rewrote Settings MCP copy and docs as agent-neutral with OSS then commercial agents; added neutral `mcp_remote` client config (Claude Desktop alias kept).
- **What was tested:** Pytest `tests/test_tenant_mcp.py` (10 passed) and Puppeteer smoke on `/settings#mcp` for tab copy, agent order, and key list order - overall PASS.
- **Why closed:** All acceptance criteria passed; tester overall PASS; ready to archive.
- **Closed at (UTC):** 2026-12-06 13:28
---

# MCP settings: revoked keys last; agent-neutral copy

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/538
- **538**

## Status
- **Implemented** on `development` (pending committer). Display/copy only; key auth unchanged.

## Problem / goal
On Settings → MCP (`/settings?section=mcp#mcp`): (1) mix of active and revoked keys makes scanning hard - revoked keys should sort last; (2) UI copy is Claude-centric - use agent-neutral wording and list supported agents with open-source first, then commercial (include Grok via Cursor).

Display and copy only; do not change key auth semantics.

## High-level instructions for coder
- Work on **`development`**. Surface: MCP settings component + `SETTINGS.MCP_*` i18n (all locales).
- Sort key overview: active (non-revoked) first, revoked last; document secondary order (e.g. last used / created desc). Optional subtle revoked subheading.
- Rename nav/title/subtitle away from single-vendor lead-in (e.g. MCP / Agents or MCP integrations). Help text: MCP-compatible agents with tenant API keys.
- Show short supported-agents list: OSS first, then commercial including Claude and Grok (Cursor). Keep Streamable HTTP / Bearer instructions accurate; adjust sample client config if it hard-codes one product.
- Align related docs that mirror Settings MCP wording.
- Light smoke or assertion on section + key order if practical.

## What changed
- **Key order:** API `list_keys` and UI sort **active first**, then **revoked**; secondary: `last_used_at` desc (nulls last), then `created_at` desc. UI shows a **Revoked keys** subheading when any revoked keys exist.
- **Copy:** Tab/title/subtitle and hints are agent-neutral (`MCP / Agents`). Supported-agents block: OSS (Continue, Cline, Goose, mcp-remote) then commercial (Claude, Cursor/Grok).
- **Client config:** adds `mcp_remote`; keeps `claude_desktop_mcp_remote` as alias.
- **Docs:** `docs/0108-tenant-mcp.md` and screenshot capture notes aligned.
- **Tests:** `test_list_keys_active_before_revoked_and_client_config_neutral`; Puppeteer smoke `tmp/test-mcp-538-copy-order.mjs`.

## Testing instructions
1. Open Settings → **MCP / Agents** (`/settings#mcp` on amvara3: `http://127.0.0.1:14202` or `https://pos-dev.157.90.66.148.sslip.io/`).
2. Confirm tab/title/subtitle do **not** lead with Claude-only branding; supported-agents list shows OSS first, then commercial including Claude and Cursor/Grok.
3. With at least one active and one revoked key: active keys appear above the **Revoked keys** heading; revoked below.
4. Create/rotate a key: client config JSON includes `mcp_remote` (and alias `claude_desktop_mcp_remote`).
5. Backend: `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_tenant_mcp.py -q`
6. Optional UI smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node tmp/test-mcp-538-copy-order.mjs` (needs demo login env).

## Test report

1. **Date/time (UTC):** 2026-12-06 13:28:00 - 13:28:20 UTC. Log window: `docker logs --since 15m` around that interval.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). `BASE_URL=http://127.0.0.1:14202`. Branch `development` @ `550f380ef`. `HEADLESS=1`, `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`.
3. **What was tested:** Settings MCP / Agents copy (agent-neutral tab, OSS then commercial agents), active-before-revoked key list order, client_config `mcp_remote` (+ alias), backend `tests/test_tenant_mcp.py`, Puppeteer smoke `tmp/test-mcp-538-copy-order.mjs`.
4. **Results:**
   - Tab/title not Claude-led; **MCP / Agents** - **PASS** (smoke: `OK tab: MCP / Agents`)
   - Supported agents OSS first, then commercial incl. Claude and Cursor/Grok - **PASS** (smoke: `OK OSS agents`, `OK commercial agents`)
   - Active keys above revoked section - **PASS** (smoke: `OK key list order checks 6 items`)
   - Client config includes `mcp_remote` and `claude_desktop_mcp_remote` - **PASS** (`test_list_keys_active_before_revoked_and_client_config_neutral` in pytest)
   - Backend pytest `tests/test_tenant_mcp.py` - **PASS** (10 passed in 7.57s)
   - UI smoke script - **PASS** (`PASS #538 smoke`)
   - Contrast - **N/A** (copy/order only; no colour/chrome change in this task)
5. **Overall:** **PASS**
6. **Product owner feedback:** MCP settings now reads as multi-agent rather than Claude-first, and revoked keys no longer clutter the top of the list. Create/rotate client snippets expose the neutral `mcp_remote` entry while keeping the Claude Desktop alias. Ready to close.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/settings#mcp
8. **Relevant log excerpts:**
   - Front: MCP settings UI loaded successfully during smoke (API 200s below); unrelated concurrent waiter-floor/orders TS errors (`toast` / `waitlistActionError`) appear in front logs from other WIP - not caused by #538 and did not block this flow.
   - Back (smoke window): `GET /tenant/mcp/settings status=200`, `GET /tenant/mcp/keys status=200`, `GET /tenant/mcp/activity status=200` for tenant_id=1.
   - Pytest: `.......... [100%] 10 passed, 2 warnings in 7.57s`
