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
