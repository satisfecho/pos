# Tenant MCP server (Claude / integration keys)

Optional **tenant-scoped MCP (Model Context Protocol)** endpoint so restaurant owners can connect Claude (and other MCP clients) to their Satisfecho tenant with **integration keys** (not staff passwords), **scopes**, **audit**, and **dedicated rate limits**.

GitHub: [#494](https://github.com/satisfecho/pos/issues/494).

## Enable and manage keys

1. **Settings → MCP / Claude** (`/settings#mcp`, alias `#integrations`).
2. Toggle **Enable MCP** (default **off**).
3. Create a key: name + scope → secret shown **once** + client config snippet.
4. **Rotate** issues a new key id and revokes the old secret; **Revoke** denies immediately.
5. **Recent activity** lists tool calls (key id, tool, args summary without secrets, IP, success/fail).

### Who may manage keys

- **Owner** always.
- **Admin** when tenant setting **Allow admins…** is on (default on).
- Never waiter / kitchen / accountant for create/rotate/revoke.

Platform kill switch: `MCP_PLATFORM_ENABLED` (default `true`). When false, `/mcp` returns 503 and key create is blocked.

## Client config (Streamable HTTP + Bearer)

Supported transport for Claude Desktop / Claude.ai custom connectors (2026): **Streamable HTTP** at a single hosted URL with `Authorization: Bearer <key>` (never put the secret in the query string). Settings → MCP / Claude shows this as the active transport.

- URL: `{PUBLIC_APP_BASE_URL}{ROOT_PATH}/mcp` (e.g. `https://satisfecho.de/api/mcp` when the API is mounted at `/api`).
- Claude.ai: custom connector → No sign-in / API key → **Request headers** `Authorization: Bearer …`.
- Claude Desktop (header bridge): `npx -y mcp-remote <url> --header Authorization:${AUTH_HEADER}` with `AUTH_HEADER=Bearer <key>`.

Staff Settings shows the URL and a JSON snippet after create/rotate.

**Legacy HTTP+SSE (2024-11-05):** Not enabled in this release (#495). Streamable HTTP is the default and only wired mode; a tenant transport switch for SSE may land later without changing the URL shape for Streamable clients.

## Scopes

| Scope | Tools |
|-------|--------|
| `mcp:read` | Daily totals, payment methods, tips, exceptions / order-change events, discounts, unpaid bills, open tables, reports by category/product/waiter, ticket times |
| `mcp:write_menu` | Everything in `mcp:read`, plus `list_products` and `update_product` (name, price_cents, active only) |

**Default product rule (#495):** write includes read, so one write key is enough when Claude needs both reports and limited menu edits. Prefer a **read-only** key when write is not needed. Write scope still cannot mark paid, delete orders, or manage users.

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

## Screenshots (Settings → MCP / Claude)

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
