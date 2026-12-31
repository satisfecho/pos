# Development Roadmap

High-level product status for Satisfecho POS. Prefer this file for “what’s done / what’s next”; use `docs/` for how it works and [`CHANGELOG.md`](CHANGELOG.md) for release history.

**Umbrella tracks:** [#52](https://github.com/satisfecho/pos/issues/52)-[#54](https://github.com/satisfecho/pos/issues/54) are **CLOSED**. Theme status lives in [`docs/0032-github-issues-roadmap.md`](docs/0032-github-issues-roadmap.md). File **new child issues** for remaining gaps (do not reopen the umbrellas).

**Last roadmap refresh:** 2026-12-13. Deferred gaps now have child issues; index [`docs/0121-deferred-product-backlog.md`](docs/0121-deferred-product-backlog.md).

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

Core POS plus Jul-Dec 2026 product slices (through **2026-12-06**). Evidence: `CHANGELOG.md` through **2.3.x** and closed tasks under `agents2/tasks/done/`. Links are the source of detail.

| Area | Notes |
|------|--------|
| Orders & kitchen | Lifecycle, soft-delete, comments, customizations + price deltas ([#50](https://github.com/satisfecho/pos/issues/50), [#451](https://github.com/satisfecho/pos/issues/451)); kitchen display + **SLAs / stations** ([#53](https://github.com/satisfecho/pos/issues/53), [#450](https://github.com/satisfecho/pos/issues/450)) - `docs/0008`, `docs/0015`, `docs/0031` |
| Dine-in QR cart & history | Shared live draft cart for the same table QR ([#349](https://github.com/satisfecho/pos/issues/349)); session- or customer-scoped order history ([#350](https://github.com/satisfecho/pos/issues/350)) - `docs/0008`, `docs/0009` |
| Customer-facing counter display | Public `/display/{table_token}` live order summary (items, discounts, totals, payment labels, optional invoice email); staff opens from Orders ([#434](https://github.com/satisfecho/pos/issues/434)) - `docs/0078` |
| Payments | Stripe; immediate-payment setting; split bill by amount + by line ([#318](https://github.com/satisfecho/pos/issues/318), [#331](https://github.com/satisfecho/pos/issues/331)); optional strict must-pay-to-close (default off) ([#465](https://github.com/satisfecho/pos/issues/465)) - `docs/0071`, `docs/0097` |
| Reservations & waitlist | Staff + public book/cancel; waiting list; reservation agent Settings toggle (LiveKit pilot, default off) ([#466](https://github.com/satisfecho/pos/issues/466)) - `docs/0011`, `docs/0093` |
| Delivery | Satisfecho Delivery staff/courier/public; floating order total + CTA on menu/cart/address and QR checkout ([#360](https://github.com/satisfecho/pos/issues/360)) - `docs/0053` |
| Billing / fiscal | Factura customers; VeriFactu prep ([#326](https://github.com/satisfecho/pos/issues/326)); staff anulación UI + Fiskaly multi-rate IVA ([#431](https://github.com/satisfecho/pos/issues/431)); German TSE Phase 1 ([#316](https://github.com/satisfecho/pos/issues/316)); adapters wired ([#342](https://github.com/satisfecho/pos/issues/342)). Live fiscal/Wallet **ops unlock** still needs human creds ([#468](https://github.com/satisfecho/pos/issues/468); waiting FEAT archived after 30 days) - `docs/0017`, `docs/0018`, `docs/0065`, `docs/0072`, `docs/0074` |
| Inventory | Multi-warehouse MVP ([#320](https://github.com/satisfecho/pos/issues/320)); product stock alerts on staff Products + "Only X left" on QR/Delivery ([#356](https://github.com/satisfecho/pos/issues/356)) - `docs/0061` |
| Offline | Staff offline cash sale + sync ([#319](https://github.com/satisfecho/pos/issues/319)); deferred-card intent queue (no PAN/CVV) ([#333](https://github.com/satisfecho/pos/issues/333)); IndexedDB menu cache + shell SW ([#461](https://github.com/satisfecho/pos/issues/461)); true offline card / offline fiscal rejected ([#458](https://github.com/satisfecho/pos/issues/458)) - `docs/0063` |
| Migration | Products/categories CSV import ([#321](https://github.com/satisfecho/pos/issues/321)); staff Products bulk CSV/TSV ([#336](https://github.com/satisfecho/pos/issues/336)); tables + billing customers CSV ([#467](https://github.com/satisfecho/pos/issues/467)) - `docs/0062` |
| Promos & loyalty | Category %-off ([#322](https://github.com/satisfecho/pos/issues/322)); club loyalty + birthday bonus ([#327](https://github.com/satisfecho/pos/issues/327), [#331](https://github.com/satisfecho/pos/issues/331)); VIP tiers + referrals ([#334](https://github.com/satisfecho/pos/issues/334)); Wallet pass issuance wired ([#343](https://github.com/satisfecho/pos/issues/343)) - `docs/0068`, `docs/0066` |
| Newsletter & post-visit email | Settings → Newsletter: compose HTML, consent-gated send ([#435](https://github.com/satisfecho/pos/issues/435)); auto thank-you + Google review email after reservation finished (default off) ([#462](https://github.com/satisfecho/pos/issues/462)) - `docs/0079`, `docs/0064` |
| Owner ops email | Owner onboarding checklist (SMTP / menu / payments / review) ([#463](https://github.com/satisfecho/pos/issues/463)); daily owner digest (sales + unpaid + low stock; default off) ([#464](https://github.com/satisfecho/pos/issues/464)) - `docs/0103`, `docs/0095` |
| End-user customer accounts | First slice shipped ([#340](https://github.com/satisfecho/pos/issues/340)): register/login, email verify, `/customer` portal + orders; optional TOTP MFA ([#583](https://github.com/satisfecho/pos/issues/583)) - `docs/0002`, `docs/0122`. Self-serve invoices and auto-link of public orders still deferred (see Deferred). |
| Guests | Feedback + Google review URL ([#325](https://github.com/satisfecho/pos/issues/325)); reservation birthdays ([#324](https://github.com/satisfecho/pos/issues/324)); sticky guest header on public tenant pages ([#376](https://github.com/satisfecho/pos/issues/376), [#364](https://github.com/satisfecho/pos/issues/364)) - `docs/0064`, `docs/0067` |
| Multi-site | Restaurant groups; branch hub fulfillment ([#323](https://github.com/satisfecho/pos/issues/323)); floor-plan table join MVP - `docs/0054`, `docs/0069`, `docs/0051` |
| Hardware | LAN print agent / kitchen+receipt jobs ([#317](https://github.com/satisfecho/pos/issues/317)) - `docs/0070` |
| Marketing landings | Public `/features` + `/features/{slug}` with locale copy ([#347](https://github.com/satisfecho/pos/issues/347), [#348](https://github.com/satisfecho/pos/issues/348)); public logo on marketing pages ([#460](https://github.com/satisfecho/pos/issues/460)); user manual at `/manual-usuario` with multi-locale bodies ([#352](https://github.com/satisfecho/pos/issues/352)-[#354](https://github.com/satisfecho/pos/issues/354)) |
| SaaS / platform | Signup paywall; `/pricing` with **QR Menu - free forever** + optional support tier ([#358](https://github.com/satisfecho/pos/issues/358)); `/about`; platform portal owner/staff login counts ([#315](https://github.com/satisfecho/pos/issues/315)) - `docs/0052`, `docs/0059` |
| Staff UX | Tenant ID in sidebar header ([#357](https://github.com/satisfecho/pos/issues/357)); waiter floor MVP at `/waiter` (epic [#519](https://github.com/satisfecho/pos/issues/519) / [#520](https://github.com/satisfecho/pos/issues/520)-[#523](https://github.com/satisfecho/pos/issues/523)) - `docs/0116` |
| Frontend stack | Angular **22.3.0** ([#459](https://github.com/satisfecho/pos/issues/459)); pin deps; `npm ci --ignore-scripts` only |
| Docs onboarding | README "Start with one feature" (QR menu or reservations only) ([#355](https://github.com/satisfecho/pos/issues/355)) |
| Security | Rate limiting (Redis/slowapi) + self-hosted login CAPTCHA after failed attempts (#452) - `docs/0020`; passkeys / WebAuthn MVP (#517) - `docs/0115` |
| Talk to POS | Staff voice/text **navigation** demo at `/talk` ([#344](https://github.com/satisfecho/pos/issues/344)) - no LLM / no mutations - `docs/0076` |
| Other | Provider portal, reports, i18n, table PIN, deploy - `docs/0014`, `docs/0016`, `docs/0012`, `docs/0009`, `docs/0004` |

---

## In progress / next

Owner focus: **revenue + ease of use**. Rule: if something can vary by restaurant, make it a **tenant Setting** (safe default). Nov 2026 batch [#459](https://github.com/satisfecho/pos/issues/459)-[#467](https://github.com/satisfecho/pos/issues/467) is **shipped** (see Shipped above). Current open GitHub product queue (as of **2026-12-06**) is mostly **implemented / awaiting test** (`UNTESTED-*` under `agents2/tasks/`).

| Item | Status | Tracking |
|------|--------|----------|
| **Waiter floor polish** | Implemented (awaiting test) | Themes/chrome [#531](https://github.com/satisfecho/pos/issues/531); tables canvas soft snap [#534](https://github.com/satisfecho/pos/issues/534); strip waiting time [#546](https://github.com/satisfecho/pos/issues/546); new order + history [#547](https://github.com/satisfecho/pos/issues/547); waitlist in reservations [#551](https://github.com/satisfecho/pos/issues/551); picked-up takeaway [#554](https://github.com/satisfecho/pos/issues/554); service-run checklist/VIP [#555](https://github.com/satisfecho/pos/issues/555); waitlist phone/WhatsApp/soft-delete [#558](https://github.com/satisfecho/pos/issues/558); pay dialog [#559](https://github.com/satisfecho/pos/issues/559); waitlist seat pick table [#561](https://github.com/satisfecho/pos/issues/561) - `docs/0116`, `docs/0119` |
| **Passkeys account UX** | Implemented (awaiting test) | Move management to Account security [#536](https://github.com/satisfecho/pos/issues/536); login register-after-verify [#537](https://github.com/satisfecho/pos/issues/537) - `docs/0115` |
| **Register WebAuthn virgin-tenant count** | Implemented (awaiting test) | [#553](https://github.com/satisfecho/pos/issues/553) - COUNT queries; no full-table User/Tenant loads - `docs/0115` |
| **Docs + handbook ownership** | Implemented (awaiting test) | [#556](https://github.com/satisfecho/pos/issues/556) - coder/tester gates + weekly **008**; not closer / not **015** - `docs/agent-loop.md` |
| **Roadmap review (this file)** | Implemented (awaiting test) | [#557](https://github.com/satisfecho/pos/issues/557) - refresh vs shipped Dec 2026 |
| **VeriFactu / TSE live + Wallet certs** | Ops; waiting FEAT archived | [#468](https://github.com/satisfecho/pos/issues/468) **CLOSED** on GitHub; product/Settings readiness shipped; live unlock still needs human creds (stale `FEAT-468` archived 2026-12-31) - `docs/0074` |
| **#52 leftover themes** | Child issues filed | Transfers/WMS [#588](https://github.com/satisfecho/pos/issues/588); Uber Eats [#587](https://github.com/satisfecho/pos/issues/587); SMS/win-back [#592](https://github.com/satisfecho/pos/issues/592). Historical orders CSV [#589](https://github.com/satisfecho/pos/issues/589) shipped on `development`. Index: `docs/0121`. |

Open issues: [github.com/satisfecho/pos/issues](https://github.com/satisfecho/pos/issues).

---

## Deferred

| Item | Why deferred | Notes |
|------|--------------|--------|
| **Customer self-serve invoices / auto-link orders** | After #340 account slice | Invoices [#584](https://github.com/satisfecho/pos/issues/584); auto-link public orders [#585](https://github.com/satisfecho/pos/issues/585) - `docs/0002`. MFA shipped [#583](https://github.com/satisfecho/pos/issues/583) (`docs/0122`). |
| **Order management Phase 4** | Advanced ops | Batch status, post-payment mods [#586](https://github.com/satisfecho/pos/issues/586) (audit already #473) - `docs/0007` |
| **Aggregator delivery (Uber Eats, etc.)** | Distinct from Satisfecho Delivery | [#587](https://github.com/satisfecho/pos/issues/587); `docs/0032` |
| **Full WMS / barcode multi-bin** | Beyond transfers + thin pick lists (#588 shipped) | [#588](https://github.com/satisfecho/pos/issues/588) leftovers; `docs/0061` |
| **Broader offline staff writes** | After SW/IndexedDB cache | Add item to open table + conflict UI [#590](https://github.com/satisfecho/pos/issues/590) - `docs/0063` phase 2 |
| **Cash-only tips on offline cash path** | After core offline cache | [#591](https://github.com/satisfecho/pos/issues/591) - `docs/0063` phase 3 |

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
- [`docs/0121-deferred-product-backlog.md`](docs/0121-deferred-product-backlog.md) - open issues for deferred work
- [`docs/agent-loop.md`](docs/agent-loop.md) - agent pipeline (includes roadmap refresh note)
- [`docs/0020-rate-limiting-production.md`](docs/0020-rate-limiting-production.md) - rate limits (implementation guide; not duplicated here)
