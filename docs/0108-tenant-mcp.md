# Tenant MCP server (agents / integration keys)

Optional **tenant-scoped MCP (Model Context Protocol)** endpoint so restaurant owners can connect **MCP-compatible agents** to their Satisfecho tenant with **integration keys** (not staff passwords), **scopes**, **audit**, and **dedicated rate limits**.

Public discovery (#706): visitors can start at [`/en/features/mcp-agents`](https://satisfecho.de/en/features/mcp-agents). Owners follow the **MCP / Agents** subsection in the [user manual](https://satisfecho.de/en/manual-usuario) (Settings). This file remains the technical source of truth. MCP stays optional, per-tenant, **default off**, and requires a restaurant-issued key. It is not a public unauthenticated agent API.

Supported agents (Settings lists these with open source first): **Continue**, **Cline**, **Goose**, and other OSS MCP clients; commercial including **Claude** (Anthropic) and **Cursor** (including **Grok**).

GitHub: [#494](https://github.com/satisfecho/pos/issues/494), UI copy/order [#538](https://github.com/satisfecho/pos/issues/538).

## Enable and manage keys

1. **Settings → MCP / Agents** (`/settings#mcp`, alias `#integrations`).
2. Toggle **Enable MCP** (default **off**).
3. Create a key: name + scope → secret shown **once** + client config snippet.
4. **Rotate** issues a new key id and revokes the old secret; **Revoke** denies immediately.
5. **Key list** shows **active keys first**, then a **Revoked keys** section (secondary order: last used desc, then created desc).
6. **Recent activity** lists tool calls (key id, tool, args summary without secrets, IP, success/fail).

### Who may manage keys

- **Owner** always.
- **Admin** when tenant setting **Allow admins…** is on (default on).
- Never waiter / kitchen / accountant for create/rotate/revoke.

Platform kill switch: `MCP_PLATFORM_ENABLED` (default `true`). When false, `/mcp` returns 503 and key create is blocked.

## Client config (Streamable HTTP + Bearer)

Supported transport for MCP agents (2026): **Streamable HTTP** at a single hosted URL with `Authorization: Bearer <key>` (never put the secret in the query string). Settings → MCP / Agents shows this as the active transport.

- URL: `{PUBLIC_APP_BASE_URL}{ROOT_PATH}/mcp` (e.g. `https://satisfecho.de/api/mcp` when the API is mounted at `/api`).
- Agents with custom connectors / request headers: set `Authorization: Bearer …` (e.g. Claude.ai custom connector).
- Local bridge (`mcp-remote`): `npx -y mcp-remote <url> --header Authorization:${AUTH_HEADER}` with `AUTH_HEADER=Bearer <key>` (works with Claude Desktop, Cursor, and other clients that can spawn the bridge).

Staff Settings shows the URL and a JSON snippet after create/rotate (`mcp_remote`; `claude_desktop_mcp_remote` remains as an alias).

**Legacy HTTP+SSE (2024-11-05):** Not enabled in this release (#495). Streamable HTTP is the default and only wired mode; a tenant transport switch for SSE may land later without changing the URL shape for Streamable clients.

## Scopes

| Scope | Tools |
|-------|--------|
| `mcp:read` | Daily totals, payment methods, tips, exceptions / order-change events, discounts, unpaid bills, open tables, reports by category/product/waiter, ticket times |
| `mcp:write_menu` | Everything in `mcp:read`, plus `list_products` and `update_product` (name, price_cents, active only) |

**Default product rule (#495):** write includes read, so one write key is enough when an agent needs both reports and limited menu edits. Prefer a **read-only** key when write is not needed. Write scope still cannot mark paid, delete orders, or manage users.

Tenant is resolved **only** from the key; client-supplied tenant ids are ignored. Bearer MCP probe/tool responses expose **tenant display name** only - never the numeric `tenant_id`.

## Rate limits

Dedicated Redis buckets (env overrides `RATE_LIMIT_MCP_*`):

| Bucket | Default |
|--------|---------|
| Per key | 60 / minute, 1000 / hour |
| Per tenant (all keys) | 120 / minute |
| Heavy report tools | 10 / minute / key |
| Write-menu tools | 20 / minute / key |

Also SlowAPI on `POST /mcp` keyed by bearer hash. Responses use **429** + `Retry-After` when exceeded.

## API surface

| Method | Path | Auth |
|--------|------|------|
| GET/PUT | `/tenant/mcp/settings` | Staff JWT + settings permission |
| GET/POST | `/tenant/mcp/keys` | Staff; manage = owner/admin rule |
| POST | `/tenant/mcp/keys/{id}/rotate` | Manage |
| DELETE | `/tenant/mcp/keys/{id}` | Manage |
| GET | `/tenant/mcp/activity` | Staff settings read |
| POST/GET | `/mcp` | Bearer MCP key |

MCP tools are an **allowlist**, not a proxy to all FastAPI routes. Production still hides `/api/docs` unless `ENABLE_API_DOCS`.

## Screenshots (Settings → MCP / Agents)

Secrets (`smcp_…`) are redacted in these captures.

![MCP settings - enable and server URL](screenshots/mcp-settings-overview.png)

![MCP create key - scope hint and one-time secret (redacted)](screenshots/mcp-settings-create-key.png)

![MCP key list](screenshots/mcp-settings-keys.png)

![MCP recent activity](screenshots/mcp-settings-activity.png)

## Security notes

- Secrets: high-entropy `smcp_…` token; SHA-256 hash + prefix fingerprint in DB (same idea as print-agent tokens, `docs/0070-hardware-printing.md`).
- Audit: `tenant_mcp_audit` append-only; no raw secrets in args summary.
- Bearer MCP surfaces (`GET/POST /mcp`) must not return numeric `tenant_id` (#495); staff JWT Settings APIs may keep server-side tenant context.
- SaaS paywall exempts `/mcp` (auth is the integration key).
- See `docs/SECURITY-REVIEW.md` and `docs/0020-rate-limiting-production.md`.

## Tests

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back \
  python3 -m pytest back/tests/test_tenant_mcp.py -q
# or from /app in the container:
python3 -m pytest tests/test_tenant_mcp.py -q
```

## Related

- Rate limits: [0020-rate-limiting-production.md](0020-rate-limiting-production.md)
- Print-agent token pattern: [0070-hardware-printing.md](0070-hardware-printing.md)
- Reports: [0016-reports.md](0016-reports.md)
- Order change audit: [0096-order-change-audit.md](0096-order-change-audit.md)
