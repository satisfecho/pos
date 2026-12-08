# Phase 1 - Architecture and Product Design Report

**Product:** India-first restaurant POS, fork of Satisfecho POS
**Baseline commit:** `89f3dd3e4ffc155c9d75aba8759bd4c92c4d32d8` (front `2.3.53`)
**Branch:** `india-pos-development`
**Date:** 2026-12-08
**Status:** Phase 1 documentation complete. No application code, migration, deployment config, branding, payment calculation, or module removed or changed.

---

## 1. Executive summary

The repository is a mature, feature-rich multi-tenant restaurant POS with a FastAPI backend, Angular frontend, PostgreSQL, Redis, a WebSocket bridge, HAProxy, and a print job queue. It already contains most of the operational surface an Indian restaurant needs: order lifecycle, tables, KDS, split bill, inventory, reports, audit events, 2FA, rate limiting, and a printing pipeline.

What it does not contain is India. Tax is a single-rate Spanish-IVA model. Invoicing is VeriFactu-shaped. Payments are Stripe and Revolut with no webhooks, refunds, or reconciliation. Printing assumes a cloud backend. Offline support is a browser queue for takeaway cash only. Branding is hard-coded upstream. The production frontend is static and safe, but the development profile has no TLS.

The recommended target keeps the existing stack and adds four bounded domains:

1. **India GST domain** that supplements, rather than mutates, the legacy `Tax` table.
2. **Payment provider abstraction** over the existing ledger, adding Razorpay, webhooks, refunds, and reconciliation.
3. **LAN-first deployment profile** with local TLS, secure bootstrap, server-direct printing, encrypted backup, and offline updates.
4. **Locale and brand layer** for INR, `en`/`hi`/`mr`, self-hosted fonts, and one identity configuration.

This is deliberately not a rewrite. Every recommendation names the existing code it reuses, extends, or replaces. The largest risks are legal (GST rate and place-of-supply assumptions), hardware (Devanagari thermal printing), and process (backend dependency audit not yet run).

The recommended next milestone is **M2a India locale and currency foundation** (locale, currency, money, date) in parallel with **M1 brand identity and product surface**; **M2b typography** follows M1. GST modelling (M3) should wait for written Chartered Accountant answers to GST-01, GST-02, GST-03, GST-04, and GST-08.

---

## 2. Scope and method

### 2.1 What Phase 1 required

- Understand the existing architecture.
- Design the target architecture for local LAN and customer-owned cloud.
- Define GST and payment domain boundaries.
- Document branding, security, offline, and deployment strategy.
- Produce a prioritized, independently deliverable backlog.
- Make no product changes.

### 2.2 What was done

| Activity | Output |
|----------|--------|
| Read Phase 0 audit and baseline | Constraints and known failures carried forward |
| Read repository rules, README, roadmap, security review | Engineering standards and current controls |
| Read payment, fiscal, printing, offline, deployment docs | Current behavior and its limits |
| Inspected backend models, payment service, endpoints, tax helpers, invoice builder | Verified facts, not assumptions |
| Inspected frontend offline services, i18n, styles, routes, build | Verified offline and branding coupling |
| Inspected compose, HAProxy, print agent | Verified deployment and printing topology |
| Measured route, model, role, permission, migration, test, i18n counts | Quantitative baseline |
| Ran frontend dependency audits (all and production-only) | Evidence-based vulnerability classification |
| Attempted backend dependency audit | Tool unavailable; recorded as a blocking gap |
| Wrote 11 required documents plus 10 ADRs | This deliverable |

### 2.3 What was not done, by design

- No Razorpay code, no GST code, no migration.
- No branding change, no mass rename.
- No payment calculation change.
- No deployment configuration change.
- No module removal.
- No dependency upgrade.
- No claim of legal compliance.

---

## 3. Verified repository baseline

| Fact | Value | Source |
|------|-------|--------|
| Backend endpoints | 277 `@app.*` in `main.py` plus 139 `@router.*` in `*_routes.py` | `back/app/main.py`, `back/app/*_routes.py` |
| Tenant-scoped tables | 50 (32 `TenantMixin`, 19 explicit, one overlap) | `back/app/models.py` |
| Row-level security | None | Migrations and `db.py` |
| Roles | 10 | `UserRole` |
| Permissions | 41 | `back/app/permissions.py` |
| Migrations | 163, latest `20261206140000` | `back/app/migrations/` |
| Backend tests | 150 files, 772 cases in the Phase 0 run | `back/tests/` |
| Browser test scripts | 92 `test-*.mjs` | `front/scripts/` |
| i18n bundles | 10, no `mr` | `front/public/i18n/` |
| Upstream name references | about 192 frontend, about 142 backend | Repository scan |
| Production frontend | Static prerender plus CSR, nginx | `front/Dockerfile.prod`, `front/nginx.conf` |
| Runtime services | `back`, `front`, `db`, `redis`, `ws-bridge`, `haproxy` | `docker-compose.yml` |
| Licence | AGPL-3.0 | `LICENSE` |
| Git tags | None fetched | `git describe --tags` empty |

### 3.1 Verified current behavior that the design depends on

| Behavior | Evidence |
|----------|----------|
| Amounts are integer minor units | `OrderPayment.amount_cents`, `OrderItem.price_cents` |
| Server is authoritative for totals | `order_payment_service.order_due_cents` |
| Split bill by amount, line, guest session | `OrderPaymentItem`, `docs/0071-split-bill.md` |
| Offline sync is idempotent at database level | unique `(tenant_id, idempotency_key)` |
| Offline sync re-resolves prices server-side | `offline_order_service._resolve_product_lines` |
| Tax is one integer rate | `Tax.rate_percent` |
| Invoice builder defaults missing rate to 21 percent | `fiscal_invoice_service.build_fiscal_line_items` |
| Payment confirmation is server-side retrieve | `create-payment-intent` and `confirm-payment` |
| No inbound payment webhooks | Repository scan |
| Provider secrets are plaintext tenant columns | `Tenant.stripe_secret_key`, `Tenant.revolut_merchant_secret` |
| Print queue is server-side, agent polls | `PrintJob`, `print_agent.py` |
| Fonts load from Google Fonts | `front/src/styles.scss` |
| Production does not run Node | `front/Dockerfile.prod` |

---

## 4. Current versus target architecture

### 4.1 Current

```mermaid
flowchart LR
  Term[Billing terminals] --> HA[HAProxy]
  HA --> FE[Angular static]
  HA --> API[FastAPI]
  HA --> WS[WebSocket bridge]
  API --> PG[(Postgres)]
  API --> RD[(Redis)]
  API --> Stripe
  API --> Revolut
  Agent[Print agent on LAN] -->|HTTPS poll| API
  Agent --> Printer[Thermal printer]
```

Characteristics: cloud-oriented, single-rate tax, provider-specific endpoints, no webhooks, browser-only offline, upstream branding.

### 4.2 Target

```mermaid
flowchart LR
  subgraph lan [Restaurant LAN]
    Term[Billing terminals] --> Edge[HAProxy local TLS]
    Edge --> FE[Angular static]
    Edge --> API[FastAPI]
    Edge --> WS[WebSocket bridge]
    API --> PG[(Postgres)]
    API --> RD[(Redis)]
    API --> Disp[Print dispatcher]
    Disp --> Printer[Thermal printers]
    API --> GST[GST domain]
    API --> Pay[Payment orchestration]
    API --> Off[Offline and capability service]
  end
  Pay -. WAN up .-> RZP[Razorpay customer account]
  RZP -. webhook or polling .-> Pay
  API --> BKP[Encrypted backup]
```

Characteristics: LAN-authoritative, India GST documents, provider-neutral payments, direct printing, explicit offline tiers, centralized brand.

### 4.3 Reuse, extend, replace summary

| Area | Decision |
|------|----------|
| Ledger and due calculation | Reuse unchanged |
| Order and item lifecycle | Reuse, add explicit channel and GST snapshot |
| Split bill | Reuse |
| KDS and tables | Reuse |
| Inventory and reports | Reuse, extend reports with GST |
| `Tax` and `FiscalInvoice` | Retain for Spain, not used in India mode |
| India GST | New domain |
| Payments | Extend behind an abstraction |
| Printing | Extend with LAN-direct delivery |
| Offline | Extend the queue, rely on LAN server for the core promise |
| Branding | Replace the hard-coded identity with a config layer |
| i18n | Extend with `mr`, self-host fonts |
| Deployment | Extend with a LAN profile |

---

## 5. Key design decisions

| ADR | Decision | Consequence |
|-----|----------|-------------|
| 0001 | One tenant per installation, keep application scoping, no RLS in pilot | Minimal divergence, weaker defense in depth |
| 0002 | Separate India GST domain, supplement `Tax` | No breakage of Spain, two tax concepts |
| 0003 | Provider abstraction over the existing ledger | Razorpay without changing money math |
| 0004 | LAN-authoritative offline, browser queue secondary | Requires local server and UPS |
| 0005 | Centralized brand config, self-hosted fonts | One file controls identity, offline-safe |
| 0006 | Single-server LAN topology with documented SPOFs | Cost-effective, host is a single point of failure |
| 0007 | AGPL distribution with source offer | Commercial model relies on brand and support |
| 0008 | Integer paise, keep `*_cents` names | Exact math, slightly imprecise naming |
| 0009 | Server-direct printing plus agent fallback | Printing works without WAN |
| 0010 | `en`, `hi`, `mr`, `en-IN` locale data | Coherent surface, Marathi review needed |

### 5.1 GST boundary

The generic `Tax` table is **supplemented**, not extended. Reasons:

- India needs four components and HSN/SAC classification.
- Existing consumers read `rate_percent` as the whole rate.
- The Spanish invoice builder would silently mis-handle India.
- A separate domain allows immutable documents and FY-aware series without touching legacy code.

The India domain has its own registration, rate, component, product profile, document, document line, and series tables. It raises an error on missing configuration and never falls back to 21 percent.

### 5.2 Payment boundary

The ledger stays authoritative. Providers are adapters that create, fetch, refund, verify webhooks, and list settlements. New columns on `order_payment` add provider metadata; new tables hold provider configuration, events, refunds, and settlements. Amounts sent to providers are derived server-side. Webhooks are signed and deduplicated; polling covers LAN-only sites. Refunds produce credit notes.

### 5.3 Deployment consistency

The same images, migrations, and tests run in Model A (local LAN) and Model B (customer cloud). Differences are TLS, DNS, backup target, webhook reachability, and update mechanism. A feature that only works in Model B is a defect.

### 5.4 Branding

One typed brand configuration, build-time plus runtime override, consumed by a service. Tenant branding remains a separate layer for guest pages and receipts. No mass rename. Fonts self-hosted. SaaS, marketing, and platform routes hidden by feature flag.

---

## 6. Security findings

### 6.1 Design-level findings

| Finding | Severity | Action |
|---------|----------|--------|
| No database row-level security | Medium | Accepted for pilot; contract tests added |
| Payment secrets stored plaintext | Critical | Encrypt in M5; key outside database |
| No inbound webhooks | High | Add signed, deduplicated endpoint in M6 |
| No refund or settlement reconciliation | High | Add in M6 |
| Dev HAProxy has no TLS | High for LAN | Local TLS in M7 |
| No backup encryption | Critical | Encrypt in M10 |
| No verified restore | High | Weekly restore check in M10 |
| Browser queue can lose data | High | Documented fallback; M9 hardening |
| Backend dependency audit not run | Blocking | Must run before pilot |
| Default secret gate is partial | High | Extend in M7 |

### 6.2 Dependency findings (measured)

Frontend `npm audit`: 32 advisories, 1 low, 10 moderate, 21 high. Production-only `npm audit --omit=dev`: 3 advisories, 2 high (`body-parser`, `path-to-regexp`), 1 moderate (`qs`), all reachable only through the optional Express SSR path. The shipped production frontend is static and served by nginx, so the runtime exposure is low. No dependency was upgraded; bulk fixes include semver-major downgrades that would break Angular 22.

Backend: `pip-audit` is not installed in the container, so no backend claim is made. This is a release gate, not an optional task.

### 6.3 Licensing

AGPL-3.0 requires a corresponding-source offer for network users. The plan includes a source link in the product, notices, per-release changes, and a release checklist. Trademark clearance is separate from code licensing.

---

## 7. Offline testability

The design defines twelve testable requirements, OF-01 to OF-12, covering:

- WAN blocked and LAN up: full sale, settle, invoice, print.
- Online payment methods disabled within 10 seconds and no provider call attempted.
- Day close with WAN down.
- Server stopped: queue survives a browser restart.
- Restart and reconnect: exactly-once sync.
- Unknown product fails visibly without a partial order.
- Two terminals with distinct keys both sync.
- Device clock skew cannot alter the business date.
- Queue drains in order with per-item outcome.
- Restore preserves invoice numbering continuity.
- Capability document reflects WAN and provider state.

These are scriptable and become the pilot's chaos test suite.

---

## 8. Implementation backlog summary

Twelve milestones, each independently deliverable:

| Milestone | Focus | Complexity |
|-----------|-------|------------|
| M1 | Brand identity and product surface | M |
| M2 | India locale and currency foundation | M |
| M3 | GST data model and calculator | L |
| M4 | GST invoicing, numbering, credit notes, receipt | XL |
| M5 | Payment abstraction and Razorpay checkout | XL |
| M6 | Webhooks, refunds, reconciliation | L |
| M7 | LAN deployment and secure bootstrap | XL |
| M8 | LAN printing and hardware | L |
| M9 | Offline resilience hardening | L |
| M10 | Backup, restore, offline updates | L |
| M11 | Security hardening and dependency remediation | L |
| M12 | Pilot packaging and release engineering | M |

Recommended order: M2a and M1 in parallel, then M2b, M3, M4, M7, M5, M8, M9, M6, M10, M11, M12. The rationale and dependency graph are in `IMPLEMENTATION_ROADMAP.md`.

### 8.1 Smallest commercial pilot

One restaurant, one LAN server, two billing terminals, one KDS, two thermal printers. Cash, card terminal, and Razorpay UPI and online card. GST invoice with CGST/SGST/IGST. Offline cash and terminal settlement with WAN down. Daily encrypted backup with a tested restore. English and Hindi UI. Branded product identity. Security gate passed.

Deferred: webhook-only confirmation, settlement auto-import, dine-in browser offline queue, Marathi UI beyond MR-1 until MR-2 and MR-3 are met, e-invoice, multi-outlet, warm standby.

---

## 9. Internal consistency checks performed

| Check | Result |
|-------|--------|
| Entity names match across `DATA_MODEL_DESIGN.md`, `INDIA_GST_ARCHITECTURE.md`, `PAYMENT_ARCHITECTURE.md` | Verified: `gst_document`, `gst_document_line`, `gst_series`, `gst_rate`, `gst_rate_component`, `gst_registration`, `product_gst_profile`, `payment_provider_config`, `payment_event`, `payment_refund`, `payment_settlement`, `payment_settlement_line`, `day_close`, `device_registration` |
| Milestone IDs match across `PRODUCT_REQUIREMENTS.md`, `IMPLEMENTATION_ROADMAP.md`, `SYSTEM_ARCHITECTURE.md`, ADRs | Verified M1 to M12 |
| Requirement IDs referenced by milestones exist | Verified FR groups and NFR IDs |
| ADR references resolve to files | Verified 10 ADRs plus index |
| Payment states consistent between `PAYMENT_ARCHITECTURE.md` and ADR-0003 | Verified |
| GST calculation examples consistent with rounding rules | Verified by manual recomputation |
| Offline tiers consistent with deployment and payment matrices | Verified T0 to T3 |
| No claim of legal compliance | Verified; assumptions listed as requiring CA review |
| No claim of backend dependency cleanliness | Verified; gap recorded |
| No long dashes in new Markdown | Checked with the repository script |

---

## 10. Open questions that block implementation

| ID | Question | Blocks | Owner |
|----|----------|--------|-------|
| GST-01 to GST-05 | Applicable rates, HSN/SAC, place of supply, numbering, B2C QR | M3, M4 | CA |
| PQ-01 | UPI presentation: dynamic QR, static ID, or both | M5 | Product and restaurant |
| PQ-02 | Card terminal make and model | M5, M8 | Hardware |
| PQ-05 | Settlement data by API or report | M6 | Razorpay account review |
| DQ-01 | Plain HTTP allowed on trusted LAN? | M7 | Product |
| DQ-02 | Certified printer models and Devanagari support | M8 | Hardware |
| UQ-01 | Final product name and palette | M1 | Business |
| SQ-06 | Approved backend dependency scanner | M11 | Engineering |
| OQ-01 | Is browser queue needed in Model A? | M9 | Product |

A decision is not silently assumed. Each is listed in the relevant document and repeated here.

---

## 11. Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| CA answers change the GST model | Medium | High | Get written answers before M4 |
| Printer hardware cannot render Devanagari | Medium | High | Certify hardware during M8 discovery |
| Razorpay onboarding delay | Medium | Medium | Start account setup during M3 |
| Local server failure at a site | Medium | High | UPS, backup, restore drill, optional standby |
| Upstream merge conflicts | Medium | Medium | Additive changes, isolated modules, documented divergence |
| Scope creep from preserved features | High | Medium | Hide unused modules by default |
| Backend vulnerability found late | Medium | High | Run audit at the start of M11, not the end |
| Legal assumption wrong | Low | Critical | CA review as a gate, not a formality |

---

## 12. What this report does not claim

- It does not claim the product is GST compliant. Compliance requires CA review and, where applicable, portal or API verification.
- It does not claim the backend dependencies are free of vulnerabilities. That audit could not be run.
- It does not claim the LAN deployment is production-ready. It is designed, not built.
- It does not claim Razorpay integration exists. It is specified.
- It does not claim the UI is branded. It specifies the branding layer.
- It does not claim test coverage for future code. It defines the tests each milestone must add.

---

## 13. Phase 1 completion checklist

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Existing architecture understood | Met | Section 3 and 4, source inspection |
| Target architecture documented | Met | `SYSTEM_ARCHITECTURE.md` |
| Local and cloud designs consistent | Met | `DEPLOYMENT_ARCHITECTURE.md` section 9 |
| GST and payment boundaries defined | Met | ADR-0002, ADR-0003, dedicated documents |
| Branding strategy documented | Met | `UI_UX_SPECIFICATION.md`, ADR-0005 |
| Security risks documented | Met | `SECURITY_THREAT_MODEL.md` |
| Offline requirements testable | Met | OF-01 to OF-12 |
| Implementation dependencies identified | Met | Roadmap dependency graph and open questions |
| Prioritized backlog exists | Met | 12 milestones with full fields |
| Each major decision has reasoning | Met | 10 ADRs |
| No undocumented application code changes | Met | Only files under `docs/architecture/india-pos/` added |

---

## 14. Recommendation

Proceed to **M2a India locale and currency foundation** (locale, currency, money, date), in parallel with **M1 brand identity and product surface**. **M2b typography** follows M1.

Do not start GST implementation until the CA answers GST-01, GST-02, GST-03, GST-04, and GST-08 in writing. Do start hardware discovery and Razorpay account onboarding now, because those have external lead times that engineering cannot compress.

The first engineering deliverable should be small, verifiable, and reversible: a money formatting service with Indian grouping and paise, registered `en-IN`, `hi-IN`, and `mr-IN` locales, and a Marathi bundle with exact key parity. M1 removes the external font request by using the system font stack; a licensed self-hosted font is added only after UQ-02.
