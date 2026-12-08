# India POS - Product Requirements

**Status:** Phase 1 design baseline (documentation only, no product code changed)
**Baseline commit:** `89f3dd3e4ffc155c9d75aba8759bd4c92c4d32d8` (front `2.3.53`)
**Branch:** `india-pos-development`
**Companion documents:** `SYSTEM_ARCHITECTURE.md`, `DATA_MODEL_DESIGN.md`, `PAYMENT_ARCHITECTURE.md`, `INDIA_GST_ARCHITECTURE.md`, `DEPLOYMENT_ARCHITECTURE.md`, `OFFLINE_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`, `UI_UX_SPECIFICATION.md`, `IMPLEMENTATION_ROADMAP.md`, `adr/`

---

## 1. Product definition

An India-first restaurant point-of-sale product, distributed commercially as a fork of Satisfecho POS (AGPL-3.0). One restaurant per commercial installation. The software runs on infrastructure the restaurant owns or rents: a single local server on the restaurant LAN, or a customer-owned cloud account, or both.

| Dimension | Decision | Rationale |
|-----------|----------|-----------|
| Market | India, single-outlet restaurants (independent and small chains) | Avoids multi-tenant SaaS complexity; matches the "one restaurant per deployment" requirement |
| Tenancy | One restaurant per installation; the existing `tenant` row remains as the data-isolation root | Reuses 50 tenant-scoped tables and all tenant-scoped queries instead of a risky rewrite (ADR-0001) |
| Currency | INR, stored as integer paise | Existing code already stores minor units in `*_cents` columns and `currency_code` is ISO-4217 aware |
| Languages | English (`en`), Hindi (`hi`), Marathi (`mr`) | `en` and `hi` bundles already exist; `mr` must be added |
| Tax | India GST: CGST, SGST, IGST, cess, HSN/SAC, place of supply | Current `Tax` model is single-rate Spanish-IVA shaped; India needs a separate domain (ADR-0002) |
| Payments | Cash, UPI, card (POS terminal or online), customer-owned Razorpay | Provider abstraction over the existing `OrderPayment` ledger (ADR-0003) |
| Printing | Thermal receipt 58/80 mm and kitchen tickets (KOT), LAN printers | Existing job queue and ESC/POS agent are reusable; LAN-first topology required |
| Offline | LAN operations must survive WAN loss; billing continues on the local server | Current offline support is browser-only and insufficient (ADR-0004) |
| Distribution | Commercial, AGPL-compatible, corresponding source available | `LICENSE` is AGPL-3.0 (ADR-0007) |

### 1.1 Deployment models

- **Model A - Local LAN (primary).** One server (mini-PC or small tower) inside the restaurant. Billing terminals, KDS screens, and printers connect over the LAN. WAN is optional and used only for online payments, remote backup, and remote support.
- **Model B - Customer-owned cloud (secondary).** The same container stack runs in the restaurant's own cloud account or VPS. Terminals connect over the Internet. Used when the restaurant wants multi-location visibility or has no reliable on-site power/network.
- **Model C - Hybrid (supported, not required).** Local server is authoritative; it pushes encrypted backups and reports to customer-owned object storage when WAN is available.

The architecture must not assume Model B. Every core workflow (billing, KOT, settlement, GST invoice, day close) must complete in Model A with WAN down.

---

## 2. Personas and roles

Roles exist today in `back/app/models.py` (`UserRole`) and are enforced by `back/app/permissions.py` (41 permissions). No new role is required for the pilot.

| Persona | Existing role | Primary jobs in this product |
|---------|---------------|------------------------------|
| Owner | `owner` | Configure GST identity, connect Razorpay, review reports, approve refunds, manage backups |
| Manager / admin | `admin` | Day close, discounts, void/refund, staff and printer setup |
| Cashier / billing | `waiter`, `receptionist` | Take orders, settle bills, print GST invoice, split bills |
| Kitchen | `kitchen`, `bartender` | KDS tickets, item status, KOT reprint |
| Accountant | `accountant` | GST reports, invoice register, exports (read-only today) |
| Customer (guest) | none (token-scoped) | Self-order, request bill, pay online |
| Support engineer (vendor) | none | Remote diagnostics with explicit, time-boxed owner consent |

**Proposed (not implemented):** a vendor support role or consent-based support session. Today `platform_operator` exists for the upstream SaaS portal, which this product does not need. Removing or hiding it is part of M1.

---

## 3. Scope

### 3.1 In scope for the commercial product

1. Single-restaurant installation with owner-managed onboarding.
2. INR pricing, paise precision, Indian number and date formats.
3. English, Hindi, Marathi staff and guest surfaces.
4. India GST calculation, invoice numbering, credit notes, and reports.
5. Cash, UPI, card, and customer-owned Razorpay online payments.
6. Thermal receipt and kitchen printing on LAN hardware.
7. Billing that continues when WAN is down.
8. Encrypted backup and documented restore.
9. Centralized branding so the fork can ship its own identity.
10. Security baseline: no default secrets, no cross-tenant exposure, validated webhooks.

### 3.2 Explicitly out of scope for the pilot

| Excluded | Why | Revisit |
|----------|-----|---------|
| Multi-outlet consolidated reporting | One restaurant per installation | Post-pilot, if demand appears |
| GST e-invoice / IRP integration | Needs GSTIN, API credentials, and legal sign-off | Phase 3, behind a flag |
| E-way bill | Not applicable to dine-in/takeaway | Not planned |
| True offline card payments | Requires certified terminal SDK; PCI scope | Not planned |
| Aggregator integrations (Swiggy, Zomato) | Contractual and API-specific | Post-pilot |
| Loyalty, reservations, courier, marketplace, SaaS signup | Upstream features that add surface without pilot value | Kept in code, hidden by default |
| Fiscal device / TSE (Spain) | Not applicable to India | Keep code, disable by default |
| Arabic/European languages | Not sold in this product | Bundles retained, not advertised |

### 3.3 Features preserved from upstream

Order lifecycle, tables and floors, KDS, split bill, product catalog and modifiers, inventory, reports, reservations, customer display, staff scheduling, audit events, 2FA and passkeys, rate limiting, and the print job queue. Preserving them is a product requirement because it keeps the fork maintainable against upstream.

---

## 4. Functional requirements

Legend for **State**: `exists` = verified in current code, `partial` = exists but insufficient for India or LAN, `new` = proposed.

### 4.1 Identity, branding, and product surface

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-BRAND-01 | Product name, logo, favicon, and metadata come from one configuration source, not hard-coded strings | partial | `front/src/index.html` hard-codes title/meta; `~192` Satisfecho references in `front/src`, `~142` in `back/app` | One brand config consumed by build and runtime |
| FR-BRAND-02 | Colour tokens and typography are defined once and override per tenant only through documented tokens | exists | `front/src/styles.scss` CSS custom properties | Keep; add brand layer above tenant layer |
| FR-BRAND-03 | Marketing, pricing, signup, and platform-operator surfaces are disabled for single-restaurant builds | partial | Routes exist in `front/src/app/app.routes.ts` (93 route entries) | Build-time and runtime flag hides them; routes 404; matching backend endpoints reject the capability (route hiding is not authorization) |
| FR-BRAND-04 | Public guest pages (menu, booking, waitlist) carry the restaurant's own identity | exists | `Tenant.logo_filename`, `public_primary_color`, `public_background_color` | Keep |

### 4.2 Locale, currency, and time

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-LOC-01 | Amounts stored and computed in integer paise; no floating point in money paths | exists | `*_cents` integer columns; `currency_code` accepts `INR` | Rename semantics in docs only; keep integer storage |
| FR-LOC-02 | Display uses Indian digit grouping (1,23,456.78) and the rupee symbol | partial | Front derives symbol via `Intl`; grouping depends on locale passed | `en-IN`, `hi-IN`, `mr-IN` locale mapping |
| FR-LOC-03 | Staff UI available in `en`, `hi`, `mr`; guest pages in `en`, `hi`, `mr` | partial | `front/public/i18n/` has `en`, `hi`; no `mr` | Add `mr` bundle with exact key parity (MR-1); human review (MR-2) and pilot approval (MR-3) are release gates, not code |
| FR-LOC-04 | Tenant timezone defaults to `Asia/Kolkata`; business day and GST period use it | partial | `Tenant.timezone` exists, default null | Onboarding sets it; reports use it |
| FR-LOC-05 | Number, date, and time input accept Indian conventions | partial | Angular locale data | Explicit `en-IN` locale registration |
| FR-LOC-06 | Devanagari renders correctly in UI and on 58/80 mm thermal receipts | new | Receipt renderer uses ESC/POS code pages | Font/code-page selection and test print |

### 4.3 Menu, catalog, and tax classification

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-MENU-01 | Product carries a GST classification: HSN or SAC code, GST rate components, and price basis | new | `Product.tax_id` points at a single `Tax` row | New GST classification fields and models |
| FR-MENU-02 | Product price may be GST-inclusive or GST-exclusive per tenant policy, with correct extraction | partial | `price_display_mode` exists but storage is always inclusive | `exclusive` is a display basis only; stored unit price and `order_due_cents` stay inclusive |
| FR-MENU-03 | Menu supports categories, subcategories, modifiers, availability windows, station routing | exists | `Product`, `ProductQuestion`, `kitchen_station_id` | Keep |
| FR-MENU-04 | Composite/combo products can declare component GST rates | new | Not present | Deferred; document as pilot exclusion unless required |

### 4.4 Orders, tables, and kitchen

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-ORD-01 | Order lifecycle covers pending, preparing, ready, out for delivery, partially delivered, paid, completed, cancelled | exists | `OrderStatus` in `back/app/models.py` | Keep; map to India channel names |
| FR-ORD-02 | Item lifecycle covers pending, preparing, ready, delivered, cancelled with audit | exists | `OrderItemStatus`, `OrderChangeEvent` | Keep |
| FR-ORD-03 | Dine-in, takeaway, and delivery are distinguishable and drive tax place of supply | partial | `OrderChannel` has `table`, `satisfecho_delivery`, `marketplace` | Add takeaway semantics and GST place-of-supply mapping |
| FR-ORD-04 | Split bill by amount, by line, and by guest session | exists | `OrderPayment`, `OrderPaymentItem`, `docs/0071-split-bill.md` | Keep; surface in India billing UI |
| FR-ORD-05 | KDS shows tickets with timers and course pacing | exists | `front/src/app/kitchen-display/`, `course_pacing_enabled` | Keep |
| FR-ORD-06 | Strict must-pay-to-close is enforceable per channel | exists | `strict_must_pay_*` fields, `docs/0097-strict-must-pay-to-close.md` | Default on for pilot |

### 4.5 Billing, GST, and invoicing

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-GST-01 | Compute CGST/SGST for intra-state and IGST for inter-state supply | new | `Tax.rate_percent` is one integer | Separate GST domain (ADR-0002) |
| FR-GST-02 | Snapshot tax components per line at order time so later rate changes never rewrite history | partial | `OrderItem.tax_rate_percent`, `tax_amount_cents` (single rate) | Component-level snapshot |
| FR-GST-03 | Issue a numbered GST invoice per order or per payment leg, with financial-year-aware series | partial | `FiscalInvoice` (series, `doc_number`, hash chain) is VeriFactu-shaped | India invoice series and numbering rules |
| FR-GST-04 | Issue credit notes for refunds, cancellations, and rate corrections | new | Only invoice cancellation exists | Credit-note entity and numbering |
| FR-GST-05 | Print a GST-compliant receipt with GSTIN, invoice number, HSN, taxable value, tax split, place of supply | partial | Receipt layout exists for Spain | India receipt template |
| FR-GST-06 | Produce GST reports: rate-wise summary, HSN summary, invoice register, day close | partial | Reports module exists | India-specific report set |
| FR-GST-07 | Support financial-year transition without breaking numbering | new | No FY concept | Series reset rules per FY |
| FR-GST-08 | Keep an immutable audit trail of every issued, cancelled, and credited document | partial | Hash chain exists | Extend to credit notes; no `amended` state |

### 4.6 Payments

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-PAY-01 | Record payment legs against the existing ledger without changing financial math | exists | `OrderPayment`, `order_payment_service.py` | Keep ledger; add provider metadata |
| FR-PAY-02 | Support cash, UPI, card-terminal, and online checkout as distinct methods | partial | `payment_method` is free text; Stripe and Revolut online flows exist | Enumerated methods plus provider reference |
| FR-PAY-03 | Create and confirm Razorpay payments using the restaurant's own Razorpay account | new | No Razorpay code | Provider adapter |
| FR-PAY-04 | Process Razorpay webhooks with signature validation and replay protection | new | No inbound payment webhooks in repo | Webhook endpoint with event store |
| FR-PAY-05 | Refund full or partial amounts, linked to the original payment and to a credit note | partial | No refund endpoint for online providers | Refund flow plus credit note |
| FR-PAY-06 | Reconcile provider settlements against recorded payments daily | new | No reconciliation job | Settlement import and variance report |
| FR-PAY-07 | Cash and card-terminal settlement work with WAN down | partial | Cash offline queue exists; terminal is manual | Server-local recording |
| FR-PAY-08 | Never store card PAN, CVV, or UPI credentials | exists | No card data stored | Keep; document PCI scope |
| FR-PAY-09 | Rate-limit and idempotency-protect payment creation and confirmation | exists | `limiter.limit`, idempotency for offline sync | Extend idempotency to provider calls |

### 4.7 Printing and hardware

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-PRT-01 | Queue print jobs server-side and deliver them to LAN printers reliably | exists | `PrintJob`, `back/app/print_service.py`, `scripts/print-agent/print_agent.py` | Keep queue; add LAN-direct delivery path |
| FR-PRT-02 | Support 58 mm (32 col) and 80 mm (48 col) thermal printers | exists | `print_agent.py` width handling | Keep; add Devanagari capability check |
| FR-PRT-03 | Print kitchen tickets per station, with reprint and duplicate suppression | exists | `printer_role`, job types | Keep |
| FR-PRT-04 | Print GST receipt with QR and invoice number | partial | Receipt template exists for Spain | India template |
| FR-PRT-05 | Open cash drawer on cash settlement | new | Explicitly out of scope upstream | Add via ESC/POS kick command |
| FR-PRT-06 | Printing works when WAN is down and the backend is on the LAN | partial | Agent polls backend over HTTPS | Local agent or backend-direct printing |

### 4.8 Inventory

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-INV-01 | Track ingredients, stock movements, and reorder levels | exists | Inventory module, `docs/0061-multi-warehouse-inventory.md` | Keep |
| FR-INV-02 | Deduct stock on settlement or on item fire, configurable | partial | Module exists; enablement flag commented out | Verify and document actual behavior before pilot |
| FR-INV-03 | Show low-stock alerts on dashboard and daily digest | exists | `stock_alert_*`, owner digest | Keep |

### 4.9 Reporting and day close

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-RPT-01 | Sales, tax, payment-method, and product reports | exists | `front/src/app/reports/` | Keep |
| FR-RPT-02 | Day close with cash-drawer expected vs counted | partial | Cash control settings exist | Add explicit day-close record |
| FR-RPT-03 | GST returns support: outward supply summary by rate and HSN | new | None | New report set |
| FR-RPT-04 | Export to CSV/Excel for the accountant | exists | Reports export | Keep; add GST columns |

### 4.10 Offline and resilience

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-OFF-01 | Billing, KOT, and settlement continue when the Internet link is down | partial | Browser queue for takeaway cash only | LAN-authoritative operation |
| FR-OFF-02 | Queued offline sales sync exactly once after reconnect | exists | `OfflineOrderIdempotency` unique `(tenant_id, idempotency_key)` | Keep; extend to settlements |
| FR-OFF-03 | Offline mode is visible to staff and blocks actions that cannot be honored | partial | Connectivity service exists | Explicit offline banner and capability matrix |
| FR-OFF-04 | Server restart does not lose committed sales | exists | PostgreSQL with WAL | Add documented backup/restore proof |
| FR-OFF-05 | Clock drift and timezone changes do not corrupt invoice numbering or reports | new | No guard | Monotonic sequence and server clock checks |

### 4.11 Onboarding, bootstrap, and operations

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-OPS-01 | First-run wizard creates the restaurant, owner account, GST identity, and printer setup | partial | SaaS signup and owner onboarding checklist exist | Local first-run wizard |
| FR-OPS-02 | No default or placeholder secrets can reach a running installation | partial | `SECRET_KEY` default is `CHANGE_THIS_IN_PRODUCTION`; production gate exists | First-run generation and refusal to start |
| FR-OPS-03 | Encrypted backup runs on a schedule and restore is documented and tested | partial | Deploy scripts exist; no documented restore drill | Backup service plus drill |
| FR-OPS-04 | Application updates can be applied on the LAN without Internet, with rollback | partial | Docker images pulled from registry | Offline update bundle and rollback |
| FR-OPS-05 | Health and diagnostics are available locally without cloud | partial | `/health`, `/docs`, logs | Local diagnostics page |

### 4.12 Security and administration

| ID | Requirement | State | Current evidence | Target |
|----|-------------|-------|------------------|--------|
| FR-SEC-01 | Every tenant-scoped query filters by tenant | exists | 50 tenant-scoped tables, `TenantMixin`; no RLS | Keep; evaluate RLS in ADR-0001 |
| FR-SEC-02 | Role and permission enforcement on every mutating endpoint | exists | `permissions.py`, `require_permission` | Keep; audit new endpoints |
| FR-SEC-03 | Staff 2FA optional, enforceable per tenant | exists | `require_staff_otp`, TOTP, passkeys | Keep; recommend for owner |
| FR-SEC-04 | LAN exposure limited to intended hosts and ports | partial | HAProxy publishes app port | Firewall and TLS guidance |
| FR-SEC-05 | Secrets encrypted at rest and never logged | partial | Secrets in DB and `config.env` | Encrypt provider secrets; redact logs |
| FR-SEC-06 | Webhook and callback inputs validated and replay-safe | new | No inbound provider webhooks | Signed, timestamped, deduplicated |

---

## 5. Non-functional requirements

| ID | Requirement | Target | Verification |
|----|-------------|--------|--------------|
| NFR-PERF-01 | Order add and bill print perceived latency on LAN | p95 under 300 ms for add, under 1 s to printer job queued | Puppeteer timing plus backend log sampling |
| NFR-PERF-02 | Settlement and invoice issuance | p95 under 1 s server-side | Timed test |
| NFR-AVL-01 | Local billing availability during WAN outage | 100 percent of core flows | Chaos test: block WAN, run full shift script |
| NFR-AVL-02 | Recovery point objective on local server | 15 minutes with WAL archiving or scheduled dump | Restore drill |
| NFR-AVL-03 | Recovery time objective | Under 60 minutes with documented runbook | Restore drill |
| NFR-DATA-01 | Money precision | Integer paise, no float | Code review and tests |
| NFR-DATA-02 | Historical tax integrity | Issued documents never recomputed | Snapshot tests |
| NFR-SEC-01 | No critical or high exploitable vulnerability in shipped runtime | Zero known high in shipped path | Dependency audit in CI |
| NFR-SEC-02 | Least privilege for DB and container users | Non-superuser app role | Deployment review |
| NFR-I18N-01 | No untranslated hard-coded user-facing string in pilot flows | Zero in en, hi, mr for pilot screens | i18n lint or manual checklist |
| NFR-I18N-02 | Devanagari legibility on thermal print | Readable at 58 mm | Physical test print |
| NFR-A11Y-01 | Keyboard reachable billing flow, visible focus, contrast AA | WCAG 2.1 AA for staff screens | Manual audit plus axe scan |
| NFR-LIC-01 | AGPL compliance | Source offer and notices shipped | Release checklist |
| NFR-OPS-01 | No Internet required to start the stack | Cold start on isolated LAN | Isolation test |

---

## 6. Assumptions requiring external verification

These are product and legal assumptions. They must be confirmed by a Chartered Accountant and, where relevant, by the GST portal documentation before implementation is declared compliant.

| ID | Assumption | Owner | Blocks |
|----|------------|-------|--------|
| ASM-01 | Restaurant service (dine-in) SAC and food HSN classification used in the pilot are correct | CA | GST classification, invoice print |
| ASM-02 | The restaurant's GST registration state determines intra-state vs inter-state for dine-in | CA | CGST/SGST vs IGST logic |
| ASM-03 | Invoice series and numbering satisfy Rule 46(b) for the restaurant's turnover and POS context | CA | Numbering design |
| ASM-04 | Whether a POS-generated receipt must carry a dynamic QR or a static B2C QR for the pilot | CA | Receipt layout, e-invoice deferral |
| ASM-05 | Composition-scheme restaurants are out of pilot scope and must be blocked at onboarding | CA | Onboarding validation |
| ASM-06 | Service charge treatment and its GST applicability, if the restaurant levies one | CA | Charges model |
| ASM-07 | Discount and comp treatment for GST (pre-supply vs post-supply) | CA | Discount model |
| ASM-08 | Retention period for invoices and records | CA | Backup and purge policy |
| ASM-09 | Whether UPI collections through Razorpay need separate reconciliation for settlement timing | CA and restaurant | Reconciliation design |
| ASM-10 | Data residency expectations for customer-owned cloud | Restaurant | Deployment guidance |

Nothing in this document asserts legal compliance. It defines the engineering contract that compliance work will target.

---

## 7. Success criteria

### 7.1 Pilot success (one restaurant, one month)

1. A full trading day runs on the LAN with WAN disconnected for at least two hours, including settlement and printing.
2. Every settled order has a GST invoice with correct component split for its place of supply.
3. Cash, UPI, and online Razorpay payments reconcile to the day-close report with zero unexplained variance.
4. Restore from backup into a clean host reproduces the same day-close totals.
5. No high or critical exploitable dependency in the shipped runtime.
6. Owner can onboard a second terminal and a printer without vendor intervention.

### 7.2 Product success

1. Owner can install and operate without a vendor engineer on site.
2. Support load per installation stays low enough for commercial viability.
3. Fork remains mergeable with upstream for security fixes.

---

## 8. Traceability

Each requirement maps to a milestone in `IMPLEMENTATION_ROADMAP.md`. Each architectural decision maps to an ADR:

| ADR | Decision |
|-----|----------|
| ADR-0001 | One tenant per installation, keep tenant scoping, no RLS in pilot |
| ADR-0002 | Separate India GST domain, supplement `Tax` |
| ADR-0003 | Provider abstraction over the existing `OrderPayment` ledger |
| ADR-0004 | LAN-authoritative offline, browser queue as a secondary path |
| ADR-0005 | Centralized brand configuration layer |
| ADR-0006 | Single-server LAN topology with documented SPOFs |
| ADR-0007 | AGPL distribution and corresponding-source policy |
| ADR-0008 | Integer paise and INR as the only pilot currency |
| ADR-0009 | Print through server queue plus LAN delivery, not cloud polling |
| ADR-0010 | Locale strategy for `en`, `hi`, `mr` |
