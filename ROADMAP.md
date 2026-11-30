# Development Roadmap

High-level product status for Satisfecho POS. Prefer this file for “what’s done / what’s next”; use `docs/` for how it works and [`CHANGELOG.md`](CHANGELOG.md) for release history.

**Umbrella tracks:** [#52](https://github.com/satisfecho/pos/issues/52)-[#54](https://github.com/satisfecho/pos/issues/54) are **CLOSED**. Theme status lives in [`docs/0032-github-issues-roadmap.md`](docs/0032-github-issues-roadmap.md). File **new child issues** for remaining gaps (do not reopen the umbrellas).

**Last roadmap refresh:** 2026-11-29.

---

## How to keep this current (weekly review)

Refresh **`ROADMAP.md`** and the **#52** table in **`docs/0032-github-issues-roadmap.md`** about **once a week**, and whenever a batch of product issues lands as **`CLOSED-*`** under `agents2/tasks/done/`.

**Weekly checklist (keep it light):**

1. Skim **`CHANGELOG.md`** `[Unreleased]` + latest dated sections vs the tables below - move shipped items out of Deferred / In progress when evidence is clear.
2. Cross-check recent **`CLOSED-*`** under `agents2/tasks/done/` and open GitHub issues; fix obvious contradictions only (do not invent status).
3. Align **`docs/0032-github-issues-roadmap.md`** #52 statuses with what actually shipped.
4. Agent **008** (enhancement reviewer) also watches for roadmap drift on its ~7-day pass - queue a small **`FEAT-…-update-roadmap.md`** (or reopen a roadmap issue) when this file lags.

Do **not** paste implementation howtos, rate-limit strategy drafts, or secrets here - link to `docs/` instead.

---

## Shipped (stable)

Core POS plus Jul-Nov 2026 product slices (through **2026-11-29**). Evidence: `CHANGELOG.md` through **2.1.208** and closed tasks under `agents2/tasks/done/`. Links are the source of detail.

| Area | Notes |
|------|--------|
| Orders & kitchen | Lifecycle, soft-delete, comments, customizations + price deltas ([#50](https://github.com/satisfecho/pos/issues/50), [#451](https://github.com/satisfecho/pos/issues/451)); kitchen display + **SLAs / stations** ([#53](https://github.com/satisfecho/pos/issues/53), [#450](https://github.com/satisfecho/pos/issues/450)) - `docs/0008`, `docs/0015`, `docs/0031` |
| Dine-in QR cart & history | Shared live draft cart for the same table QR ([#349](https://github.com/satisfecho/pos/issues/349)); session- or customer-scoped order history ([#350](https://github.com/satisfecho/pos/issues/350)) - `docs/0008`, `docs/0009` |
| Customer-facing counter display | Public `/display/{table_token}` live order summary (items, discounts, totals, payment labels, optional invoice email); staff opens from Orders ([#434](https://github.com/satisfecho/pos/issues/434)) - `docs/0078` |
| Payments | Stripe; immediate-payment setting; split bill by amount + by line ([#318](https://github.com/satisfecho/pos/issues/318), [#331](https://github.com/satisfecho/pos/issues/331)) - `docs/0071` |
| Reservations & waitlist | Staff + public book/cancel; waiting list - `docs/0011` |
| Delivery | Satisfecho Delivery staff/courier/public; floating order total + CTA on menu/cart/address and QR checkout ([#360](https://github.com/satisfecho/pos/issues/360)) - `docs/0053` |
| Billing / fiscal | Factura customers; VeriFactu prep ([#326](https://github.com/satisfecho/pos/issues/326)); staff anulación UI + Fiskaly multi-rate IVA ([#431](https://github.com/satisfecho/pos/issues/431)); German TSE Phase 1 ([#316](https://github.com/satisfecho/pos/issues/316)); adapters wired ([#342](https://github.com/satisfecho/pos/issues/342)) - `docs/0017`, `docs/0018`, `docs/0065`, `docs/0072`, `docs/0074` |
| Inventory | Multi-warehouse MVP ([#320](https://github.com/satisfecho/pos/issues/320)); product stock alerts on staff Products + "Only X left" on QR/Delivery ([#356](https://github.com/satisfecho/pos/issues/356)) - `docs/0061` |
| Offline | Staff offline cash sale + sync ([#319](https://github.com/satisfecho/pos/issues/319)); deferred-card intent queue (no PAN/CVV) ([#333](https://github.com/satisfecho/pos/issues/333)); IndexedDB menu cache + shell SW ([#461](https://github.com/satisfecho/pos/issues/461)); true offline card / offline fiscal rejected ([#458](https://github.com/satisfecho/pos/issues/458)) - `docs/0063` |
| Migration | Products/categories CSV import ([#321](https://github.com/satisfecho/pos/issues/321)); staff Products bulk CSV/TSV ([#336](https://github.com/satisfecho/pos/issues/336)) - `docs/0062` |
| Promos & loyalty | Category %-off ([#322](https://github.com/satisfecho/pos/issues/322)); club loyalty + birthday bonus ([#327](https://github.com/satisfecho/pos/issues/327), [#331](https://github.com/satisfecho/pos/issues/331)); VIP tiers + referrals ([#334](https://github.com/satisfecho/pos/issues/334)); Wallet pass issuance wired ([#343](https://github.com/satisfecho/pos/issues/343)) - `docs/0068`, `docs/0066` |
| Newsletter | Settings → Newsletter: compose HTML, consent-gated send to billing/reservation emails (~30/min), open/click tracking ([#435](https://github.com/satisfecho/pos/issues/435)) - `docs/0079` |
| End-user customer accounts | First slice shipped ([#340](https://github.com/satisfecho/pos/issues/340)): register/login, email verify, `/customer` portal + orders; separate from staff Factura CRM - `docs/0002`. MFA, self-serve invoices, auto-link of public orders still deferred (see Deferred). |
| Guests | Feedback + Google review URL ([#325](https://github.com/satisfecho/pos/issues/325)); reservation birthdays ([#324](https://github.com/satisfecho/pos/issues/324)); sticky guest header on public tenant pages ([#376](https://github.com/satisfecho/pos/issues/376), [#364](https://github.com/satisfecho/pos/issues/364)) - `docs/0064`, `docs/0067` |
| Multi-site | Restaurant groups; branch hub fulfillment ([#323](https://github.com/satisfecho/pos/issues/323)); floor-plan table join MVP - `docs/0054`, `docs/0069`, `docs/0051` |
| Hardware | LAN print agent / kitchen+receipt jobs ([#317](https://github.com/satisfecho/pos/issues/317)) - `docs/0070` |
| Marketing landings | Public `/features` + `/features/{slug}` with locale copy ([#347](https://github.com/satisfecho/pos/issues/347), [#348](https://github.com/satisfecho/pos/issues/348)); user manual at `/manual-usuario` with multi-locale bodies ([#352](https://github.com/satisfecho/pos/issues/352)-[#354](https://github.com/satisfecho/pos/issues/354)) |
| SaaS / platform | Signup paywall; `/pricing` with **QR Menu - free forever** + optional support tier ([#358](https://github.com/satisfecho/pos/issues/358)); `/about`; platform portal owner/staff login counts ([#315](https://github.com/satisfecho/pos/issues/315)) - `docs/0052`, `docs/0059` |
| Staff UX | Tenant ID in sidebar header ([#357](https://github.com/satisfecho/pos/issues/357)) |
| Docs onboarding | README "Start with one feature" (QR menu or reservations only) ([#355](https://github.com/satisfecho/pos/issues/355)) |
| Security | Rate limiting (Redis/slowapi) + self-hosted login CAPTCHA after failed attempts (#452) - `docs/0020` |
| Talk to POS | Staff voice/text **navigation** demo at `/talk` ([#344](https://github.com/satisfecho/pos/issues/344)) - no LLM / no mutations - `docs/0076` |
| Other | Provider portal, reports, i18n, table PIN, deploy - `docs/0014`, `docs/0016`, `docs/0012`, `docs/0009`, `docs/0004` |

---

## In progress / next

Owner focus: **revenue + ease of use**. **Decisions posted 2026-11-29** on [#463](https://github.com/satisfecho/pos/issues/463)-[#468](https://github.com/satisfecho/pos/issues/468). Rule: if something can vary by restaurant, make it a **tenant Setting** (safe default).

| Item | Status | Tracking |
|------|--------|----------|
| **Post-visit thank-you + review email** | Shipped | [#462](https://github.com/satisfecho/pos/issues/462) - Settings default **off**; reservation-finished trigger; no guest signup |
| **Owner onboarding checklist** | Queued | [#463](https://github.com/satisfecho/pos/issues/463) - SMTP / menu / payments / review link |
| **Daily owner digest email** | Queued | [#464](https://github.com/satisfecho/pos/issues/464) - sales + unpaid + low stock; default **off** |
| **Strict must-pay-to-close** | Shipped (default off) | [#465](https://github.com/satisfecho/pos/issues/465) - Settings → Payments; see `docs/0097-strict-must-pay-to-close.md` |
| **Reservation agent Settings toggle** | Queued | [#466](https://github.com/satisfecho/pos/issues/466) - productize LiveKit pilot; platform holds LiveKit |
| **Migration: tables + customers CSV** | Queued | [#467](https://github.com/satisfecho/pos/issues/467) - extend `docs/0062` |
| **Offline: SW + IndexedDB menu cache** | Implemented (awaiting test) | [#461](https://github.com/satisfecho/pos/issues/461) - `docs/0063` phase 1 |
| **Public logo on marketing pages** | Queued | [#460](https://github.com/satisfecho/pos/issues/460) |
| **Angular 22 upgrade** | WIP | [#459](https://github.com/satisfecho/pos/issues/459) - pin deps; `npm ci` only |
| **VeriFactu / TSE live + Wallet certs** | Ops; waiting on human priority | [#468](https://github.com/satisfecho/pos/issues/468) - code wired; needs creds + tenant order |
| **#52 leftover themes** | Parent **CLOSED** | Transfers/WMS, Uber Eats still open - see `docs/0032` |

Open issues: [github.com/satisfecho/pos/issues](https://github.com/satisfecho/pos/issues).

---

## Deferred

| Item | Why deferred | Notes |
|------|--------------|--------|
| **Customer MFA / self-serve invoices** | After #340 account slice | MFA, tax invoices, auto-link public menu/delivery orders to logged-in customer - `docs/0002` |
| **Order management Phase 4** | Advanced ops | Batch status, audit history, post-payment mods - `docs/0007` |
| **Aggregator delivery (Uber Eats, etc.)** | Distinct from Satisfecho Delivery | Former #52 theme; file a child issue when starting |
| **Warehouse transfers / full WMS** | Beyond multi-warehouse MVP | Former #52 theme; file a child issue when starting |
| **Broader offline staff writes** | After SW/IndexedDB cache | Add item to open table + conflict UI - `docs/0063` phase 2 |
| **Cash-only tips on offline cash path** | After core offline cache | `docs/0063` phase 3 |

---

## Rejected / out of scope

| Item | Why | Notes |
|------|-----|--------|
| **True offline card capture** | PCI / no cardholder data on device | Human decision [#458](https://github.com/satisfecho/pos/issues/458): keep deferred card (#333) only |
| **Offline fiscal numbering** | VeriFactu / sequential online issue | Confirmed rejected [#458](https://github.com/satisfecho/pos/issues/458); `docs/0063`, `docs/0018` |
| **Provider Terminal offline SDK** | Needs named vendor + compliance | Not approved on #458; reopen only with explicit product + compliance reply |

---

## Related

- [`CHANGELOG.md`](CHANGELOG.md) - what shipped in each version
- [`docs/README.md`](docs/README.md) - doc index
- [`docs/0032-github-issues-roadmap.md`](docs/0032-github-issues-roadmap.md) - #52-#54 theme table
- [`docs/agent-loop.md`](docs/agent-loop.md) - agent pipeline (includes roadmap refresh note)
- [`docs/0020-rate-limiting-production.md`](docs/0020-rate-limiting-production.md) - rate limits (implementation guide; not duplicated here)
