# India POS - Implementation Roadmap

**Status:** Phase 1 planning baseline. No milestone started.
**Companion:** `PRODUCT_REQUIREMENTS.md`, `SYSTEM_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`

---

## 1. How milestones are defined

Each milestone is independently deliverable: it can be merged, tested, and shipped behind a flag without the next milestone. Complexity is relative, not a time estimate.

| Complexity | Meaning |
|------------|---------|
| S | One subsystem, low risk, few files |
| M | Two or three subsystems, migration or API change, moderate risk |
| L | Multiple subsystems, data migration, user-visible behavior change |
| XL | Cross-cutting, financial or legal impact, requires staged rollout |

Ordering rule: a milestone may depend only on earlier milestones, never on a later one.

---

## 2. Dependency graph

```mermaid
flowchart LR
  M1[M1 Brand and surface] --> M12[M12 Pilot packaging]
  M2[M2a Locale currency money date] --> M3[M3 GST data and calculator]
  M3 --> M4[M4 GST invoicing and receipt]
  M2 --> M5[M5 Payment abstraction and Razorpay]
  M4 --> M5
  M5 --> M6[M6 Webhooks refunds reconciliation]
  M2 --> M7[M7 LAN deployment and bootstrap]
  M7 --> M8[M8 LAN printing and hardware]
  M4 --> M8
  M7 --> M9[M9 Offline resilience]
  M9 --> M10[M10 Backup restore updates]
  M5 --> M11[M11 Security hardening]
  M6 --> M11
  M7 --> M11
  M11 --> M12
  M10 --> M12
  M1 -. M2b typography .-> M2
```

M2b (typography) is a sub-step of M2, not a separate milestone, and is the only part of M2 that depends on M1.

Parallel tracks that do not conflict:

- Track A: M1, then M2b, then M12 preparation.
- Track B: M2a, M3, M4.
- Track C: M7, M8, M9, M10.
- Track D: M5, M6.
- Convergence: M11, then M12.

---

## 3. Milestones

### M1 - Brand identity and product surface

| Field | Content |
|-------|---------|
| **Objective** | Make product identity configurable and hide surfaces that do not belong in a single-restaurant product |
| **Business requirement** | FR-BRAND-01, FR-BRAND-02, FR-BRAND-03, FR-BRAND-04 |
| **Modules affected** | `front/src/index.html`, `front/src/styles.scss`, new brand module, `front/src/app/app.routes.ts`, sidebar and login, footer, `front/public/fonts/`, backend edition gate |
| **Architecture** | Brand config module plus runtime `/brand.json`, system font stack (no bundled binary until UQ-02), feature flags for marketing, signup, and platform routes (ADR-0005) |
| **Database impact** | None |
| **API impact** | Optional `GET /system/brand` if runtime override is server-driven; otherwise static file. Backend rejects disabled India capabilities |
| **Frontend impact** | Title, meta, favicon, logo, palette, navigation groups, route availability, font loading |
| **Security impact** | Removes third-party font request; removes public signup and platform surfaces from the product. Route hiding is not authorization: the matching backend endpoints are gated too |
| **Dependencies** | None |
| **Tests** | Build succeeds; no `fonts.googleapis.com` request; marketing and platform routes return 404 or redirect; brand values appear in DOM; screenshot baseline |
| **Acceptance criteria** | One file changes product name, logo, and palette; no upstream name in chrome; LAN load works without Internet |
| **Definition of done** | Merged, build clean, smoke tests pass, screenshots reviewed |
| **Complexity** | M |

### M2 - India locale and currency foundation

M2 has two sub-steps. Only the typography sub-step depends on M1.

| Sub-step | Scope | Dependency |
|----------|-------|------------|
| **M2a** Locale, currency, money, and date | Locale registration, money and date services, `mr.json`, language selector, INR and `Asia/Kolkata` defaults | None. Can run in parallel with M1 |
| **M2b** Typography integration | Apply the brand typography stack to `:lang(hi)` and `:lang(mr)`; bundle a font only after UQ-02 | M1 (brand/font interface and licence decision) |

| Field | Content |
|-------|---------|
| **Objective** | Make INR, Indian formatting, timezone, and the three languages first-class |
| **Business requirement** | FR-LOC-01 to FR-LOC-06, NFR-I18N-01 |
| **Modules affected** | Angular locale registration, a money and date formatting service, `front/public/i18n/mr.json`, language service, tenant onboarding defaults, receipt number formatting |
| **Architecture** | One formatting service used by every surface; `en-IN`, `hi-IN`, `mr-IN` locale data; tenant timezone default `Asia/Kolkata` (ADR-0010) |
| **Database impact** | No schema change; default values for new tenants |
| **API impact** | None, or a formatting hint in tenant settings |
| **Frontend impact** | All money and date rendering, language selector, number input; Devanagari font application (M2b only) |
| **Security impact** | None directly; reduces input errors from misformatted amounts |
| **Dependencies** | M2a: none. M2b: M1 |
| **Tests** | Unit tests for Indian grouping and paise; locale switch test; Marathi bundle key parity; timezone boundary test |
| **Acceptance criteria** | `12345678` paise renders `₹1,23,456.78`; date and business day use `Asia/Kolkata`; all three languages selectable; no missing key fallback in pilot screens; Marathi meets MR-1 (section 5.1 of the UI spec) |
| **Definition of done** | Merged, i18n parity check passes, screenshots in three languages |
| **Complexity** | M |

### M3 - GST data model and calculator

| Field | Content |
|-------|---------|
| **Objective** | Model India GST and compute correct components without touching legacy tax |
| **Business requirement** | FR-GST-01, FR-GST-02, FR-MENU-01, FR-MENU-02 |
| **Modules affected** | `back/app/models.py`, new GST service, product and tax settings endpoints, migrations, product admin UI |
| **Architecture** | New `gst_registration`, `gst_rate`, `gst_rate_component`, `product_gst_profile`; additive snapshot columns on `order_item`; calculator with deterministic rounding (ADR-0002) |
| **Database impact** | New tables and nullable columns; backfill not required for pilot tenants; migration additive only |
| **API impact** | CRUD for GST registration, rates, and product profiles; calculator used internally; validation on settlement |
| **Frontend impact** | Settings screens for GST identity and rates; product form fields for HSN and rate |
| **Security impact** | Owner-only writes for GST identity; audit on rate change |
| **Dependencies** | M2 |
| **Tests** | Unit tests for every worked example in `INDIA_GST_ARCHITECTURE.md`; concurrency not applicable yet; missing profile blocks settlement |
| **Acceptance criteria** | Intra-state and inter-state calculations match the documented examples to the paise; no 21 percent fallback in India mode; existing Spain behavior unchanged |
| **Definition of done** | Merged behind `india_gst_enabled`; tests green; migration reversible by rollback without data loss |
| **Complexity** | L |

### M4 - GST invoicing, numbering, credit notes, and receipt

| Field | Content |
|-------|---------|
| **Objective** | Issue immutable, numbered GST documents and print them |
| **Business requirement** | FR-GST-03 to FR-GST-08, FR-PRT-04 |
| **Modules affected** | New `gst_document`, `gst_document_line`, `gst_series`; settlement hook; receipt renderer; reports; print jobs |
| **Architecture** | Series allocator with `UPDATE ... RETURNING`, document issuance in the settlement transaction, credit note flow, hash chain, immutability guard |
| **Database impact** | Three new tables plus indexes and uniqueness constraints |
| **API impact** | Issue, fetch, cancel, credit note, invoice register; settlement response includes document id |
| **Frontend impact** | Invoice preview, print, reprint, credit note dialog, GST reports |
| **Security impact** | Immutability, permission for cancel and credit, audit trail |
| **Dependencies** | M3 |
| **Tests** | Numbering under 100 parallel settlements; FY rollover; credit note limits; immutability; print content; report stability |
| **Acceptance criteria** | Every settled India order has exactly one invoice; numbers are consecutive per FY; credit notes reference the original; past reports do not change |
| **Definition of done** | Merged behind the flag; print verified on 58 and 80 mm; CA review checklist attached |
| **Complexity** | XL |

### M5 - Payment provider abstraction and Razorpay checkout

| Field | Content |
|-------|---------|
| **Objective** | Add Razorpay without changing the ledger or totals |
| **Business requirement** | FR-PAY-01, FR-PAY-02, FR-PAY-03, FR-PAY-08, FR-PAY-09 |
| **Modules affected** | `order_payment_service.py`, payment endpoints, new provider package, `payment_provider_config`, `order_payment` columns |
| **Architecture** | `PaymentProvider` protocol and registry; Stripe and Revolut wrapped first for equivalence; Razorpay adapter; encrypted secrets; idempotency (ADR-0003) |
| **Database impact** | Nullable columns plus provider config table |
| **API impact** | Provider-neutral create and confirm endpoints; legacy endpoints kept during transition |
| **Frontend impact** | Method selector, Razorpay checkout, pending and failed states |
| **Security impact** | Secret encryption, no client-trusted amount, rate limits |
| **Dependencies** | M2, M4 |
| **Tests** | Provider stub tests; equivalence tests for Stripe and Revolut; duplicate create; timeout retry; INR enforcement |
| **Acceptance criteria** | A payment can be created and confirmed with a stub and with Razorpay test mode; ledger outcome identical to today for Stripe; no plaintext secret in a database dump |
| **Definition of done** | Merged behind `payment_provider_razorpay`; legacy paths still pass tests |
| **Complexity** | XL |

### M6 - Webhooks, refunds, and reconciliation

| Field | Content |
|-------|---------|
| **Objective** | Close the loop on asynchronous payments and money movement |
| **Business requirement** | FR-PAY-04, FR-PAY-05, FR-PAY-06 |
| **Modules affected** | New webhook endpoint, `payment_event`, `payment_refund`, settlement tables, background jobs, day close, reports |
| **Architecture** | Signed webhook pipeline with raw body, event store, replay guard; refund to credit note; polling fallback for LAN; settlement import and variance |
| **Database impact** | Four new tables plus indexes |
| **API impact** | `POST /webhooks/payments/{provider}`; refund endpoints; reconciliation endpoints |
| **Frontend impact** | Refund dialog, pending payment view, reconciliation report |
| **Security impact** | Signature verification, replay protection, refund permission and approval |
| **Dependencies** | M5 |
| **Tests** | Signature rejection, duplicate event, refund limits, settlement matching, polling fallback with WAN blocked |
| **Acceptance criteria** | A captured payment is recorded even if the browser closes; duplicate webhooks do nothing; refunds produce credit notes; variance report explains every settlement line |
| **Definition of done** | Merged; webhook disabled unless a secret is configured; polling works without public reachability |
| **Complexity** | L |

### M7 - LAN deployment profile and secure bootstrap

| Field | Content |
|-------|---------|
| **Objective** | Make a single-server LAN installation installable and safe |
| **Business requirement** | FR-OPS-01, FR-OPS-02, FR-SEC-04, FR-SEC-05, NFR-OPS-01 |
| **Modules affected** | Compose profile, HAProxy local TLS, bootstrap service, first-run wizard, secret generation, capability endpoint, diagnostics |
| **Architecture** | Local CA and certificate, static LAN addressing, startup order with migrations, bootstrap token, secret store, `/system/capabilities` (ADR-0006) |
| **Database impact** | `device_registration`, installation readiness record |
| **API impact** | Bootstrap endpoints, capability endpoint, extended health |
| **Frontend impact** | Wizard, offline and capability banners, device list |
| **Security impact** | No default secrets, TLS on LAN, device inventory, no inbound exposure |
| **Dependencies** | M2 |
| **Tests** | Cold start on an isolated network; TLS trust on a terminal; default secret refusal; wizard resume; capability reflects WAN state |
| **Acceptance criteria** | A non-technical owner can install from a USB bundle and reach a working login without Internet; no default secret is accepted |
| **Definition of done** | Merged; installer runbook; isolation test recorded |
| **Complexity** | XL |

### M8 - LAN printing and hardware integration

| Field | Content |
|-------|---------|
| **Objective** | Print reliably from the local server without Internet |
| **Business requirement** | FR-PRT-01 to FR-PRT-06, NFR-I18N-02 |
| **Modules affected** | Print dispatcher, print agent, printer settings, receipt renderer, KOT renderer, cash drawer |
| **Architecture** | Server-direct TCP delivery, agent fallback, printer roles and addresses in tenant settings, capability checks, Devanagari handling (ADR-0009) |
| **Database impact** | Printer settings and job metadata; no new core tables |
| **API impact** | Printer CRUD, test print, queue status, reprint |
| **Frontend impact** | Printer setup, test print, queue screen, reprint action |
| **Security impact** | Printer VLAN isolation guidance; no credentials in job payloads |
| **Dependencies** | M4, M7 |
| **Tests** | Direct print on 58 and 80 mm; agent fallback; offline printer retry; cash drawer kick; Devanagari legibility |
| **Acceptance criteria** | Receipt and KOT print with WAN disconnected; failed jobs retry and are visible; cash drawer opens on cash settlement |
| **Definition of done** | Merged; certified printer list; test prints archived |
| **Complexity** | L |

### M9 - Offline resilience and synchronization hardening

| Field | Content |
|-------|---------|
| **Objective** | Make offline behavior explicit, testable, and safe |
| **Business requirement** | FR-OFF-01 to FR-OFF-05, NFR-AVL-01 |
| **Modules affected** | Connectivity service, capability handling, offline queue, sync endpoint, UI banners, day close |
| **Architecture** | Separate WAN and server reachability; capability document; queue with device id; visible queue health; server-authoritative time and price (ADR-0004) |
| **Database impact** | None beyond device id usage |
| **API impact** | Capability endpoint consumed; sync response detail |
| **Frontend impact** | Banners, queue screen, disabled payment methods, failure reporting |
| **Security impact** | Queue tamper resistance, token expiry handling |
| **Dependencies** | M7 |
| **Tests** | OF-01 to OF-12 from `OFFLINE_ARCHITECTURE.md` |
| **Acceptance criteria** | WAN-blocked shift completes with no lost sale and no attempted provider call; queue syncs exactly once |
| **Definition of done** | Merged; chaos test recorded; runbook updated |
| **Complexity** | L |

### M10 - Backup, restore, and offline updates

| Field | Content |
|-------|---------|
| **Objective** | Protect data and allow patching without Internet |
| **Business requirement** | FR-OPS-03, FR-OPS-04, NFR-AVL-02, NFR-AVL-03 |
| **Modules affected** | Backup service, encryption, scheduling, restore script, update bundle, installer |
| **Architecture** | Encrypted dump plus uploads, retention, verification restore, signed offline bundle, rollback rules (ADR-0006) |
| **Database impact** | Backup metadata table optional |
| **API impact** | Backup status and trigger endpoints |
| **Frontend impact** | Backup status card, restore instructions |
| **Security impact** | Encryption, key handling, signed bundles |
| **Dependencies** | M7 |
| **Tests** | Backup, encrypt, restore, numbering integrity, update and rollback drill |
| **Acceptance criteria** | Restore into a clean host reproduces day-close totals and invoice numbering; update applies without Internet |
| **Definition of done** | Merged; drill report signed; runbook published |
| **Complexity** | L |

### M11 - Security hardening and dependency remediation

| Field | Content |
|-------|---------|
| **Objective** | Close the security gaps that block a commercial pilot |
| **Business requirement** | NFR-SEC-01, NFR-SEC-02, T-SEC, T-LAN, T-LIC |
| **Modules affected** | Auth, permissions, secrets, logging, CI, dependency manifests, release notices |
| **Architecture** | Cross-tenant contract tests, permission coverage, secret encryption, redaction, dependency batches, license notices |
| **Database impact** | None or encryption columns |
| **API impact** | None expected |
| **Frontend impact** | 2FA prompts, secret masking, source link |
| **Security impact** | This milestone is security |
| **Dependencies** | M5, M6, M7 |
| **Tests** | ST-01 to ST-12, ST-M01 to ST-M12 from the threat model |
| **Acceptance criteria** | No open high exploitable issue in shipped runtime; backend dependency report exists; cross-tenant tests pass; AGPL notices present |
| **Definition of done** | Merged; security sign-off; residual risks accepted in writing |
| **Complexity** | L |

### M12 - Pilot packaging and release engineering

| Field | Content |
|-------|---------|
| **Objective** | Ship a repeatable pilot release |
| **Business requirement** | NFR-LIC-01, pilot success criteria |
| **Modules affected** | Build, installer, docs, smoke tests, release notes, support bundle |
| **Architecture** | Versioned offline bundle, reproducible build, release checklist, rollback plan |
| **Database impact** | None |
| **API impact** | None |
| **Frontend impact** | About screen with version, source link, and licenses |
| **Security impact** | Signed artifacts, checksums, secret-free bundles |
| **Dependencies** | M1, M10, M11 |
| **Tests** | Full installation from bundle on clean hardware; end-to-end trading day; restore drill; AGPL notice review |
| **Acceptance criteria** | Two consecutive clean installs succeed; pilot checklist complete; support runbook ready |
| **Definition of done** | Release tagged, bundle published, source offer verified, pilot scheduled |
| **Complexity** | M |

---

## 4. Priority order

| Rank | Milestone | Why this rank |
|------|-----------|---------------|
| 1 | M2 Locale and currency | Everything financial depends on correct INR and paise handling |
| 2 | M3 GST data and calculator | Legal core; blocks invoicing and settlement |
| 3 | M4 GST invoicing and receipt | Without a compliant document there is no product |
| 4 | M7 LAN deployment and bootstrap | The commercial differentiator and the pilot's operating model |
| 5 | M5 Razorpay | Required for UPI and online card, but cash-only can trade |
| 6 | M8 LAN printing | Required for a real service, follows LAN profile |
| 7 | M1 Brand and surface | Needed before any customer sees the product, can run in parallel |
| 8 | M9 Offline resilience | LAN profile already removes most WAN dependence; hardening follows |
| 9 | M6 Webhooks and reconciliation | Polling fallback can carry the pilot; needed for clean day close at scale |
| 10 | M10 Backup and updates | Non-negotiable before go-live, not before development |
| 11 | M11 Security hardening | Continuous, with a gate before pilot |
| 12 | M12 Packaging | Last, depends on the rest |

Note: M2a (locale, currency, money, date) and M1 can start immediately in parallel. M2b (typography) follows M1 because it consumes the brand font interface. M7 can start once M2a lands and does not need GST.

---

## 5. Smallest practical commercial pilot

### 5.1 Included

| Capability | Milestone |
|------------|-----------|
| Single restaurant, one LAN server, two billing terminals, one KDS, two printers | M7, M8 |
| INR, `en` and `hi` UI, `Asia/Kolkata` | M2 |
| GST rates, HSN, CGST/SGST/IGST, invoice numbering, credit notes | M3, M4 |
| Cash and card terminal settlement; Razorpay UPI and online card | M5 |
| Thermal GST receipt and KOT | M8 |
| Offline cash and terminal settlement with WAN down | M7, M9 |
| Daily encrypted backup and documented restore | M10 |
| Branded product identity | M1 |
| Security gate and release bundle | M11, M12 |

### 5.2 Deliberately deferred from the pilot

| Deferred | Reason |
|----------|--------|
| Webhooks as the only confirmation path | Polling reconciliation covers LAN-only sites |
| Settlement auto-import | Manual report import is acceptable for one restaurant |
| Dine-in browser offline queue | LAN server is authoritative; browser queue stays takeaway-only |
| Marathi UI | MR-1 (technical completeness) ships in M2. MR-2 human review and MR-3 approval are release gates; the pilot can launch with `en` and `hi` and Marathi hidden or labelled preview |
| E-invoice | Below threshold assumption; requires CA confirmation |
| Multi-outlet | Out of product scope |
| Warm standby server | Cost; backup and restore covers the risk |

### 5.3 Pilot exit criteria

1. One full trading week with no lost sale.
2. One full day with WAN disconnected for at least two hours.
3. Zero unexplained payment variance at day close.
4. Restore drill passes.
5. No high exploitable security issue open.
6. Owner can add a terminal and a printer unaided.

---

## 6. Cross-milestone engineering standards

| Standard | Applies to |
|----------|------------|
| Additive migrations only | All |
| Feature flag per milestone | M3 to M9 |
| Backend tests for every new endpoint | All |
| Puppeteer smoke test for every new screen | M1, M2, M4, M5, M7, M8, M9 |
| No new dependency without license and security review | All |
| No hard-coded money or tax rate | All |
| No new UI string outside i18n | All |
| Document rollback for every migration | All |
| Update `docs/architecture/india-pos/` when a decision changes | All |

---

## 7. Risks to the roadmap

| Risk | Impact | Mitigation |
|------|--------|------------|
| CA review changes the GST model | Rework in M3 and M4 | Get written answers before M4 starts |
| Printer hardware cannot render Devanagari | Receipt redesign | Certify hardware in M8 discovery |
| Razorpay onboarding for the restaurant is slow | Blocks M5 pilot use | Start account setup during M3 |
| Upstream merges conflict with fork changes | Maintenance cost | Keep changes additive and isolated; document divergences |
| LAN TLS complexity confuses owners | Installation failure | Wizard automation and a tested certificate flow |
| Backend dependency audit reveals high issues | Release gate | Run early in M11, not at the end |
| Scope creep from preserved upstream features | Delay | Hide unused modules by default in M1 |

---

## 8. Recommended next milestone

**Start with M2a (locale, currency, money, date) and M1 in parallel. M2b (typography) follows M1.**

Reasoning:

- M2a is the smallest change that removes a whole class of financial and formatting bugs, and every later milestone depends on it.
- M1 is independent, low risk, and unblocks any customer-facing demonstration.
- M2b consumes M1's brand typography interface and the UQ-02 font-licence decision, so it cannot precede M1.
- M3 should not start until the CA questions GST-01, GST-02, GST-03, GST-04, and GST-08 have written answers, because a wrong rate model invalidates the calculator and the document schema.

M7 discovery can begin at the same time: confirm printer models, terminal hardware, and whether the pilot site has a managed switch and UPS. Hardware lead times are the most likely schedule risk, and they are outside engineering control.
