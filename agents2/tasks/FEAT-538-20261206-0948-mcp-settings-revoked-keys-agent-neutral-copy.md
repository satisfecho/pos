# MCP settings: revoked keys last; agent-neutral copy

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/538
- **538**

## Problem / goal
On Settings → MCP (`/settings?section=mcp#mcp`): (1) mix of active and revoked keys makes scanning hard — revoked keys should sort last; (2) UI copy is Claude-centric — use agent-neutral wording and list supported agents with open-source first, then commercial (include Grok via Cursor).

Display and copy only; do not change key auth semantics.

## High-level instructions for coder
- Work on **`development`**. Surface: MCP settings component + `SETTINGS.MCP_*` i18n (all locales).
- Sort key overview: active (non-revoked) first, revoked last; document secondary order (e.g. last used / created desc). Optional subtle revoked subheading.
- Rename nav/title/subtitle away from single-vendor lead-in (e.g. MCP / Agents or MCP integrations). Help text: MCP-compatible agents with tenant API keys.
- Show short supported-agents list: OSS first, then commercial including Claude and Grok (Cursor). Keep Streamable HTTP / Bearer instructions accurate; adjust sample client config if it hard-codes one product.
- Align related docs that mirror Settings MCP wording.
- Light smoke or assertion on section + key order if practical.
