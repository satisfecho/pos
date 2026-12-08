# India POS — Repository Audit

- **Repository:** `yashmagar02/pos` (fork of `satisfecho/pos`)
- **Audited commit:** `89f3dd3e4ffc155c9d75aba8759bd4c92c4d32d8` (`master`, front version `2.3.53`)
- **Audit date:** 2026-12-08
- **Method:** source inspection plus a running development stack. Counts below are measured from the checked-out tree or the running containers, not estimated.

## 1. Stack and runtime

| Layer | What the repo uses | Observed at baseline |
|---|---|---|
| Frontend | Angular 22.3.0 SPA with SSR support, `@ngx-translate/core` 16.0.4, AG Grid 35, `angularx-qrcode`, `html5-qrcode` | Builds and serves through HAProxy |
| Frontend runtime | `node:22.23.4-alpine` (`front/Dockerfile`) | Container build OK |
| Backend | FastAPI, SQLModel, SQLAlchemy, psycopg 3, slowapi, Redis, Stripe SDK, ReportLab, openpyxl | Python 3.12.16, FastAPI 0.165.2, SQLModel 0.0.50, SQLAlchemy 2.1.10, slowapi 0.1.10 |
| Database | PostgreSQL 18 | `postgres:18-alpine3.23` |
| Cache / pub-sub | Redis 7 | `redis:7-alpine` |
| Edge | HAProxy 2.8 | `haproxy:2.8-alpine`, app on `:4202` in dev |
| Realtime | Separate `ws-bridge` service | `pos-ws-bridge` container |

Backend size: **173 Python files** under `back/app`, **279** `@app.*` route decorators and **139** `@router.*` route decorators. `back/app/main.py` is ~18,270 lines and `back/app/models.py` ~2,722 lines. This is a large single-application codebase, not a set of small services.

## 2. Repository layout

```
back/            FastAPI app, models, services, 163 SQL migrations, 150 test files
front/           Angular app, 92 Puppeteer scripts, 10 i18n bundles
haproxy/         Edge configuration
ws-bridge/       WebSocket fan-out service
scripts/         Dev, sync, deploy, agent-loop shell scripts
docs/            104 Markdown documents
agents2/         Agent task workflow (not product code)
docker-compose.yml + dev/prod overlays
run.sh           Local orchestration entry point
```

## 3. Multi-tenancy

- `Tenant` is the isolation root. Models use `TenantMixin` (`back/app/models.py:720`), and there are **36** `tenant_id: int` declarations across models.
- Tenant scoping is enforced in application code: JWT claims carry `tenant_id`, and route handlers filter by the authenticated user's tenant. Provider and platform-operator users are explicit exceptions (`tenant_id = None`).
- **No PostgreSQL Row-Level Security.** `grep "ROW LEVEL SECURITY" back/migrations` returns 0 matches. A missed `WHERE tenant_id = ...` in a new endpoint is a cross-tenant data leak, so every new India-specific endpoint needs the same scoping discipline and tests.
- One deployment can host several tenants (used for the demo/landing page). The target operating model of "one restaurant per deployment" is compatible with this, but it is a deployment policy, not something the code enforces.

## 4. Authentication and RBAC

- JWT bearer tokens, bcrypt password hashing, optional TOTP, WebAuthn support, token versioning for invalidation.
- **10 roles** (`back/app/models.py:76`): `owner`, `admin`, `kitchen`, `bartender`, `waiter`, `receptionist`, `accountant`, `courier`, `provider`, `platform_operator`.
- **41 permissions** in the `Permission` enum and `ROLE_PERMISSIONS` matrix (`back/app/permissions.py`), enforced through `require_permission(...)` / `require_role(...)`.
- Separate portals exist for staff, customers, couriers, providers, and platform operators, each with its own login route.

This layer is reusable as-is for India. GST-specific permissions are not present and would be additive.

## 5. Money and tax

- Money is stored as integer minor units: `price_cents`, `amount_cents`, `tip_amount_cents`, `discount_cents`, `delivery_fee_cents`, `*_cents` throughout `models.py`. No float money columns were found.
- Prices are **tax-inclusive** by convention (`Tax` docstring, `models.py:20`), with a per-tenant `price_display_mode` (`inclusive` / `exclusive`).
- Tax rates live in a generic `Tax` table (`models.py:17`): `name`, integer `rate_percent`, `valid_from` / `valid_to`. The table can hold GST rates, but its vocabulary and consumers are Spanish (`IVA 10%`, `IVA 21%`), and invoice/report code assumes that model.
- Currency is an ISO-4217 `currency_code` on `Tenant` plus a legacy `currency` symbol. The frontend derives the symbol through `Intl`, so `INR`/`₹` is a data change, not a hard-coded constant.
- Rounding helpers exist in `back/app/pricing_service.py`; tax splitting is done in the order/invoice services.

## 6. Payments

- `OrderPayment` (`models.py:1683`) stores each payment leg: `amount_cents`, `payment_method`, payer label, tip, Stripe PaymentIntent id, void timestamp.
- `OrderPaymentItem` allocates a leg to order lines. `order_payment_service.py` implements `order_due_cents` and `record_payment`, including split-by-amount, split-by-line, and split-by-guest-session.
- Payment methods are free-form strings, currently used as `cash`, `terminal`, `stripe`, `revolut`, `other`. There is no UPI or Indian card-terminal integration.
- Stripe is the only bundled online gateway. Revolut appears as an order id field, not a generic provider abstraction.

## 7. Fiscal invoicing

- `back/app/fiscal_invoice_service.py` (~34 KB) implements the Spanish VeriFactu flow. `invoice_email.py` handles invoice delivery.
- There is **no GST invoice model**, no HSN/SAC codes, no CGST/SGST/IGST split, no e-invoice/IRN, and no GSTR export. This is a replace/extend area, not a configuration change.

## 8. Printing

- `print_service.py` and `print_routes.py` implement print agents and print jobs.
- Paper widths **58 mm / 80 mm**, mapped to **32 / 48** monospace columns (`PAPER_MM_COLUMNS`).
- Protocols: `escpos` and `plain`. Receipt text is rendered server-side; the `ws-bridge` container pushes jobs to agents.
- This is a usable base for Indian thermal printers (58/80 mm are common), but receipt content and legal footer text are Spain-oriented.

## 9. Offline behavior

Client-side offline support exists but is partial:

- `front/src/app/services/connectivity.service.ts`
- `offline-menu-idb.ts` (IndexedDB menu cache)
- `offline-order-queue.service.ts`
- `offline-service-worker.service.ts`
- `front/src/app/orders/offline-cash-sale.component.ts`

The services cover caching and queued cash orders. End-to-end offline ordering, conflict resolution, and sync guarantees were **not** verified in this baseline. Treat offline as "present but unproven" until Phase 0/1 tests define the required behavior.

## 10. Localization

- Frontend: 10 bundles in `front/public/i18n/` — `en`, `es`, `ar`, `fr`, `ca`, `de`, `bg`, `zh-CN`, `hi`, `ur`.
- **Hindi (`hi`) is present. Marathi (`mr`) is not.** `SUPPORTED_LANGUAGES` in `front/src/app/services/language.service.ts` has no `mr` entry, and there is no `mr.json`.
- Backend user-facing strings live in `back/app/messages.py` with a `SUPPORTED_LANGUAGES` list in `back/app/language_service.py`; `hi` is present there too.
- RTL support exists for Arabic and Urdu, which is useful evidence that the UI can handle non-Latin scripts.

## 11. Branding coupling

The upstream brand is spread through the product, not isolated in a config file:

- **142** backend matches for `Satisfecho`/`satisfecho` under `back/app`.
- **192** frontend matches under `front/src` (components, templates, styles, i18n, legal pages).
- Also present in `front/src/index.html`, landing/feature pages, about/paywall/customer-home screens, and email templates.

Rebranding is a mechanical but wide change. It is not a one-file constant.

## 12. Database migrations

- **163 SQL migration files** in `back/migrations`, applied by the custom runner `python -m app.migrate`.
- Applied versions are tracked in `schema_version`; the runner supports `--check`, `--sync-idempotent`, and a dry run.
- No Alembic. This matches the project constraint and should be kept.

## 13. Tests and quality gates

- **150** backend test files, **772** `test_*` functions (pytest, mostly `unittest` style).
- **92** Puppeteer scripts in `front/scripts`.
- Backend tests mostly run against PostgreSQL through `PgClientTestCase`, which wraps each test in a rolled-back transaction. Some tests read seeded data and therefore depend on database state.
- Frontend has no meaningful unit-test suite in use; the practical gate is the Angular build plus Puppeteer flows.

## 14. Deployment and operations

- Compose base plus `docker-compose.dev.yml` (local, HAProxy `:4202`, no TLS) and `docker-compose.prod.yml` (80/443, certs).
- `scripts/deploy-amvara9.sh` starts only DB/Redis, runs migrations (including `--sync-idempotent` repair), then starts the app.
- `run.sh` orchestrates local development, disables SSR for dev, and restores SSR files on exit.
- Host-specific operator details live outside the repo task files and were not copied here.

## 15. Gaps relative to an India-first POS

These are audit findings, not approved features. They define where the fork must diverge.

| Area | Current state | Gap |
|---|---|---|
| Tax | Spanish IVA table, tax-inclusive prices | GST rates/slabs, CGST/SGST/IGST split, HSN/SAC, composition scheme, inclusive vs exclusive per item |
| Invoicing | VeriFactu (Spain) | GST invoice format, sequential numbering rules, e-invoice/IRN, credit notes |
| Payments | Cash, terminal, Stripe, Revolut | UPI (QR/intent), Indian card terminals, settlement/reconciliation |
| Currency | ISO code supported, `Intl` symbol | Default `INR`, Indian digit grouping (lakh/crore), paise display conventions |
| Language | 10 languages incl. Hindi | Marathi and other state languages, India-specific wording |
| Legal/ops | Spanish receipt footer and fiscal assumptions | FSSAI licence display, Indian address/phone validation, GSTIN validation |
| Isolation | App-level `tenant_id` filtering, no RLS | Defense-in-depth if one restaurant per deployment is relaxed |
| Offline | Partial cache/queue services | Proven offline order capture and sync for unreliable LAN/power |
| Branding | ~334 references | Full rebrand |
| Hardware | 58/80 mm ESC/POS | Verify against common Indian printer models and cash drawers |

## 16. Reusable vs replace

**Reusable with configuration or small extensions**

- Tenant model, roles, permissions, staff/customer/courier portals.
- Integer-cents money handling and split-payment engine.
- Product/catalog, tables/floors, orders, reservations, waiting list, kitchen/bar displays.
- Print agent/job pipeline and 58/80 mm rendering.
- Migration runner, Docker/HAProxy deployment, test harness.

**Must be extended or replaced**

- Spanish fiscal invoicing and tax vocabulary.
- Payment gateway layer for UPI and Indian terminals.
- Receipt/invoice templates and legal text.
- Branding and default locale/currency.
- Any India-specific compliance reporting.

## 17. Audit conclusion

The codebase is a mature, feature-rich restaurant platform with sound primitives for this fork: integer money, per-tenant data, a real permission matrix, a working print pipeline, and a repeatable migration runner. The India work is concentrated in tax/invoicing, payments, localization, branding, and hardening of tenant isolation and offline behavior — not in rebuilding the core POS.

The virgin-database bootstrap defect found during this audit is documented and fixed in `BASELINE_REPORT.md`.
