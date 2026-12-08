# India POS - System Architecture

**Status:** Phase 1 design baseline
**Scope:** Target architecture, current-to-target mapping, subsystem interactions, single points of failure
**Companion:** `PRODUCT_REQUIREMENTS.md`, `DATA_MODEL_DESIGN.md`, `PAYMENT_ARCHITECTURE.md`, `INDIA_GST_ARCHITECTURE.md`, `DEPLOYMENT_ARCHITECTURE.md`, `OFFLINE_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`

---

## 1. How this document is grounded

Every component below is marked with one of:

- **REUSE** - the existing implementation is kept as-is.
- **EXTEND** - existing module gains fields, endpoints, or behavior.
- **REPLACE** - existing module is replaced behind the same boundary.
- **NEW** - no equivalent exists today.

Facts verified in the repository at baseline commit `89f3dd3e`:

| Fact | Value | Source |
|------|-------|--------|
| Backend HTTP endpoints | 277 `@app.*` in `main.py` plus 139 `@router.*` in `*_routes.py` | `back/app/main.py`, `back/app/*_routes.py` |
| Tenant-scoped tables | 50 (32 `TenantMixin`, 19 explicit, one overlap) | `back/app/models.py` |
| Row-level security | none | migrations and `db.py` |
| Roles | 10 | `UserRole` |
| Permissions | 41 | `back/app/permissions.py` |
| Migrations | 163, latest `20261206140000` | `back/app/migrations/` |
| Backend tests | 150 files, 772 cases in the Phase 0 run | `back/tests/` |
| Browser test scripts | 92 `test-*.mjs` | `front/scripts/` |
| i18n bundles | 10: `ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ur`, `zh-CN` | `front/public/i18n/` |
| Production frontend | prerendered static plus CSR shell served by nginx; no Node server in production | `front/Dockerfile.prod`, `front/nginx.conf` |
| Runtime services | `back`, `front`, `db`, `redis`, `ws-bridge`, `haproxy` | `docker-compose.yml` |

---

## 2. Target logical architecture

```mermaid
flowchart TB
  subgraph terminals [Restaurant LAN terminals]
    T1[Billing terminal 1]
    T2[Billing terminal 2]
    KDS[Kitchen display]
    CDS[Customer display]
    PRN[Thermal printers 58/80 mm]
  end

  subgraph server [Restaurant server - single host]
    HA[HAProxy / nginx edge]
    SPA[Angular SPA static assets]
    API[FastAPI application]
    WS[WebSocket bridge]
    SCHED[Background workers]
    PG[(PostgreSQL)]
    RD[(Redis)]
    PA[Print dispatcher]
    BK[Backup service]
  end

  subgraph external [Optional external dependencies]
    RZP[Razorpay - restaurant account]
    NTP[Time source]
    OBJ[Customer-owned object storage]
    SMTP[Mail relay]
  end

  T1 --> HA
  T2 --> HA
  KDS --> HA
  CDS --> HA
  HA --> SPA
  HA --> API
  HA --> WS
  API --> PG
  API --> RD
  SCHED --> PG
  SCHED --> RD
  PA --> PRN
  API --> PA
  API -. online only .-> RZP
  BK --> PG
  BK -. when WAN up .-> OBJ
  API -. optional .-> SMTP
  RZP -. webhook .-> API
```

### 2.1 Component responsibilities and change classification

| Component | Responsibility | Current | Classification |
|-----------|----------------|---------|----------------|
| Angular SPA | Staff and guest UI, offline browser queue | `front/` | EXTEND (brand layer, i18n, India billing UI) |
| HAProxy | TLS termination, routing `/api`, `/ws`, static | `haproxy/haproxy.cfg` | EXTEND (LAN profile, local TLS) |
| FastAPI app | REST API, auth, business logic | `back/app/main.py` plus routers | EXTEND |
| PostgreSQL | System of record | `docker-compose.yml` | REUSE |
| Redis | Rate limiting, cache, pub/sub | `docker-compose.yml` | REUSE |
| WebSocket bridge | Real-time order and KDS events | `pos-ws-bridge` | REUSE |
| Background workers | Email, digests, reminders, cleanup | `back/app/` | EXTEND (backup, reconciliation, settlement import) |
| Print dispatcher | Job queue to printers | `print_service.py` | EXTEND (LAN delivery, India template, cash drawer) |
| Print agent | Polls backend, writes ESC/POS | `scripts/print-agent/print_agent.py` | EXTEND (local mode, Devanagari) |
| Payment ledger | Payments per order | `order_payment_service.py` | REUSE (add provider metadata) |
| Payment providers | Stripe, Revolut today; Razorpay target | `main.py` endpoints | EXTEND via new abstraction |
| Tax and fiscal | Single-rate tax, VeriFactu invoice | `models.Tax`, `fiscal_invoice_service.py` | EXTEND plus NEW GST domain |
| Offline sync | Browser queue, idempotency ledger | `offline-order-queue.service.ts`, `offline_order_service.py` | EXTEND |
| Branding | CSS tokens, hard-coded name/meta | `styles.scss`, `index.html` | REPLACE with config layer |

---

## 3. Domain boundaries

```mermaid
flowchart LR
  subgraph ui [Presentation]
    StaffUI[Staff SPA]
    GuestUI[Guest SPA]
    KdsUI[KDS SPA]
  end

  subgraph app [Application services]
    OrderSvc[Order service]
    BillSvc[Billing and settlement]
    GstSvc[GST and invoicing]
    PaySvc[Payment orchestration]
    PrintSvc[Print dispatch]
    InvSvc[Inventory]
    RepSvc[Reporting]
    SecSvc[Auth and RBAC]
    OnbSvc[Onboarding and config]
  end

  subgraph data [Data]
    Core[(Core POS tables)]
    Gst[(GST domain tables)]
    Pay[(Payment ledger plus provider events)]
    Aud[(Audit and outbox)]
  end

  StaffUI --> OrderSvc
  GuestUI --> OrderSvc
  KdsUI --> OrderSvc
  OrderSvc --> BillSvc
  BillSvc --> GstSvc
  BillSvc --> PaySvc
  GstSvc --> Gst
  PaySvc --> Pay
  OrderSvc --> PrintSvc
  OrderSvc --> InvSvc
  BillSvc --> RepSvc
  RepSvc --> Gst
  RepSvc --> Pay
  SecSvc --> Core
  OnbSvc --> Core
  OrderSvc --> Core
  BillSvc --> Core
  PrintSvc --> Aud
  PaySvc --> Aud
  GstSvc --> Aud
```

### 3.1 Boundary rules

1. **The ledger is authoritative.** `order_payment_service.order_due_cents` and the `OrderPayment` rows decide what is paid. Providers confirm or deny; they never compute totals.
2. **GST never mutates order totals.** GST reads the settled amounts and produces tax components. If a rate is wrong, a credit note is issued, not a silent recalculation.
3. **Printing is downstream and idempotent.** A print job can fail and be retried; it must not change financial state.
4. **Offline sync enters through one door.** All queued sales pass through `POST /orders/offline-cash` or its successor, keyed by idempotency.
5. **UI does not compute money.** Existing rule; the server returns authoritative totals. India UI keeps this.

---

## 4. Order lifecycle

### 4.1 Current lifecycle (verified)

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> preparing
  preparing --> ready
  ready --> paid: settle
  paid --> completed: close table
  pending --> cancelled
  preparing --> cancelled
  ready --> out_for_delivery: delivery channel
  out_for_delivery --> partially_delivered
  partially_delivered --> paid
  out_for_delivery --> paid
  completed --> [*]
  cancelled --> [*]
```

Item lifecycle: `pending -> preparing -> ready -> delivered`, with `cancelled` reachable and audited.

### 4.2 Target lifecycle changes

| Change | Reason | Classification |
|--------|--------|----------------|
| Takeaway is a first-class channel, not "table named take-away" | GST place of supply and reporting need an explicit channel | EXTEND `OrderChannel` |
| Settlement event emits a GST document request in the same transaction boundary | Invoice must exist for every settled sale | EXTEND |
| Payment leg can be pending while order is `ready` | Online UPI can settle after the food is served | EXTEND |
| Day-close record closes the business day and freezes numbering | Audit and reporting | NEW |

The string heuristics for takeaway live in current helpers (`strict_must_pay_takeaway`). Replacing them with an explicit channel is a behavior change that needs its own migration and test pass.

### 4.3 Lifecycle interactions

| Event | Order service | Payment service | GST service | Print service | Inventory |
|-------|---------------|-----------------|-------------|---------------|-----------|
| Item added | Create `OrderItem`, snapshot price and tax | none | none | Queue KOT if fire | none |
| Item fired | Set item `preparing` | none | none | Queue station ticket | Optional deduction |
| Item ready | Set item `ready` | none | none | none | none |
| Settlement started | Validate must-pay policy | Compute due, create leg | none | none | none |
| Payment confirmed | Update `paid_at` when fully paid | Insert or confirm `OrderPayment` | Issue invoice | Queue receipt | Deduct if configured |
| Refund | Record credit event | Insert negative leg or refund record | Issue credit note | Queue credit slip | Optional restock |
| Day close | Freeze day | Sum by method | Freeze series counters | Print Z report | Snapshot stock |

---

## 5. Payment lifecycle (summary)

Full detail in `PAYMENT_ARCHITECTURE.md`. The architecture is:

```mermaid
sequenceDiagram
  participant Term as Billing terminal
  participant API as FastAPI
  participant Ledger as OrderPayment ledger
  participant Adapter as Provider adapter
  participant Prov as Razorpay
  participant Hook as Webhook endpoint

  Term->>API: POST /orders/{id}/payments (method, amount)
  API->>Ledger: Insert payment leg (pending)
  API->>Adapter: Create provider order (idempotency key)
  Adapter->>Prov: Create order or intent
  Prov-->>Adapter: Provider reference
  Adapter-->>API: Reference plus client payload
  API-->>Term: Payload for checkout
  Prov->>Hook: payment.captured event
  Hook->>Hook: Verify signature, dedupe event id
  Hook->>Ledger: Mark leg confirmed, update order
  Hook->>API: Trigger invoice issuance
  API-->>Term: Realtime update
```

The ledger gains a `provider` and `provider_reference` concept but keeps `amount_cents`, `payment_method`, `voided_at`, and the split allocation tables. No existing financial calculation is replaced.

---

## 6. GST and invoice lifecycle (summary)

Full detail in `INDIA_GST_ARCHITECTURE.md`.

```mermaid
flowchart LR
  Order[Order with tax snapshots] --> Calc[GST calculator]
  Calc --> Doc[GST document draft]
  Doc --> Num[Series allocator per FY and doc type]
  Num --> Issued[Issued invoice or credit note]
  Issued --> Print[Receipt and register]
  Issued --> Rep[GSTR-oriented reports]
  Issued --> Audit[Immutable audit chain]
  Refund[Refund or cancellation] --> Credit[Credit note draft]
  Credit --> Num
```

Key decision: the generic `Tax` table is **supplemented**, not extended, because India needs multiple components per rate, HSN classification, place of supply, and a document series model that the Spanish single-rate model cannot express without breaking existing consumers. ADR-0002 records the reasoning.

---

## 7. Offline and synchronization (summary)

Full detail in `OFFLINE_ARCHITECTURE.md`.

Two distinct capabilities must not be confused:

| Capability | Today | Target |
|------------|-------|--------|
| **LAN operation with WAN down** | Not supported as a product guarantee. Backend is assumed reachable, often in cloud. | Supported. Server is on the LAN; browsers talk to it directly. Only provider calls and remote backup need WAN. |
| **Browser offline queue** | Supported for staff takeaway cash or deferred card, IndexedDB menu cache, 2 hour staleness | Retained as a secondary path for when the local server itself is unreachable |

```mermaid
flowchart TB
  subgraph lan [LAN - normal]
    B1[Browser] -->|HTTP| S[Local server]
    S --> PG[(Postgres)]
  end
  subgraph wanloss [LAN - WAN down]
    B2[Browser] -->|HTTP| S2[Local server]
    S2 --> PG2[(Postgres)]
    S2 -. blocked .-> RZP[Razorpay]
    S2 -. queued .-> BK[Backup to object storage]
  end
  subgraph serverdown [Server unreachable]
    B3[Browser offline queue] --> IDB[(IndexedDB)]
    IDB -->|sync when back| S3[Local server]
  end
```

---

## 8. Printing and hardware (summary)

```mermaid
flowchart LR
  UI[Staff UI] -->|POST print job| API[FastAPI]
  API --> Q[(print_job queue)]
  Q --> D[Dispatcher]
  D -->|LAN TCP 9100| P1[Receipt printer]
  D -->|LAN TCP 9100| P2[Kitchen printer]
  A[Print agent] -->|poll or push| Q
  A -->|TCP 9100| P3[Printer on agent host]
  D -->|fallback| Browser[window.print]
```

Target change: the dispatcher must be able to reach printers directly from the local server, because in Model A the server is on the same LAN. The existing polling agent stays supported for hosts where direct reachability is not possible.

---

## 9. Onboarding and secure bootstrap

```mermaid
flowchart TB
  Start[First boot] --> Check{Secrets present and non-default?}
  Check -- no --> Gen[Generate secrets, write to protected file]
  Check -- yes --> Wizard
  Gen --> Wizard[First-run wizard]
  Wizard --> Owner[Create owner account]
  Owner --> Restaurant[Restaurant profile, GSTIN, state, timezone]
  Restaurant --> Tax[GST rates and HSN defaults]
  Tax --> Print[Add printer and test print]
  Print --> Pay[Connect Razorpay or choose cash only]
  Pay --> Backup[Set backup target and run first backup]
  Backup --> Ready[Mark installation ready]
```

Rules:

1. The application refuses to start in production mode with a default secret. Current gate exists for `SECRET_KEY` and `REFRESH_SECRET_KEY`; extend it to provider secrets and bootstrap completeness.
2. The wizard is local-only and requires a one-time bootstrap token printed to the server console.
3. Razorpay keys are entered by the owner and stored encrypted at rest (proposed), never in `config.env` committed to a repo.
4. First backup runs before the installation is marked ready.

---

## 10. Backup and recovery

| Aspect | Current | Target |
|--------|---------|--------|
| Database backup | Deploy scripts; ad hoc `pg_dump` | Scheduled encrypted `pg_dump` plus WAL archiving option |
| File backup | `back/uploads/` bind mount | Included in backup set |
| Offsite copy | None documented | Customer-owned object storage or USB, owner choice |
| Restore procedure | Not documented as a drill | Documented runbook plus automated verification script |
| Backup encryption | Not present | Age or GPG with owner-held key |
| Retention | None | Configurable, default 30 daily plus 12 monthly |
| Verification | None | Restore into scratch database and compare row counts and day-close totals |

Recovery objectives: RPO 15 minutes (WAL) or 24 hours (dump only), RTO under 60 minutes.

---

## 11. Single points of failure

| SPOF | Impact | Likelihood | Mitigation in design | Residual risk |
|------|--------|------------|----------------------|---------------|
| Local server host | All terminals lose billing | Medium (hardware, power) | UPS guidance, nightly backup, documented restore, optional warm standby | Downtime until hardware replaced |
| PostgreSQL on that host | All data unavailable | Low | Same as above plus WAL | Same |
| Redis | Rate limiting and some cache fail; core billing survives | Medium | App must degrade gracefully; verify no hard dependency in billing path | Degraded limits |
| HAProxy | All HTTP entry fails | Low | Single container; document restart; consider direct backend port as emergency | Short outage |
| LAN switch or Wi-Fi | Terminals cannot reach server | Medium | Wired billing terminals recommended; spare switch | Outage |
| Thermal printer | No receipt or KOT | High (consumables, jams) | Two printers where possible, browser print fallback, reprint | Manual fallback |
| Power | Everything stops | Medium in India | UPS on server and network gear | Runtime of UPS |
| WAN link | Online payments, remote backup, email fail | High | LAN-authoritative design, offline payment methods, queued backup | Deferred online payment |
| Razorpay outage | Online payments fail | Medium | Cash and terminal fallback, retry queue | Customer inconvenience |
| Clock drift | Invoice numbering and report periods wrong | Low | NTP on LAN or local time source, monotonic sequence guard | Manual correction |
| Owner-held encryption key loss | Backups unreadable | Low but severe | Key escrow guidance, printed recovery key | Data loss |
| Single admin account | Lockout | Medium | Second owner or break-glass local recovery procedure | Delayed recovery |

### 11.1 Failure recovery strategies

| Failure | Detection | Automatic response | Manual runbook |
|---------|-----------|--------------------|----------------|
| WAN down | Connectivity probe fails | Show offline banner, disable online payment, queue remote backup | Continue trading |
| Razorpay error | Provider API non-2xx or timeout | Mark leg pending, allow retry, fall back to cash or terminal | Reconcile later |
| Printer offline | Job not claimed or TCP failure | Retry with backoff, fall back to browser print | Reprint from order |
| Server reboot | Health check fails | Containers restart via `restart: unless-stopped` | Verify health, resume |
| DB corruption | Postgres fails to start | None | Restore from latest verified backup |
| Disk full | Write errors, health degraded | Alert | Purge logs and old backups |
| Duplicate offline sync | Idempotency key collision | Return existing order | None needed |

---

## 12. Deployment model consistency

Both models run the same container set. Differences are configuration only:

| Concern | Model A local LAN | Model B customer cloud |
|---------|-------------------|------------------------|
| TLS | Self-signed or local CA certificate, or plain HTTP on trusted LAN with documented risk | Public certificate via ACME |
| DNS | Local hostname or IP | Public or private DNS |
| Backups | USB and optional object storage | Object storage in the same account |
| Updates | Offline bundle, manual apply | Registry pull or CI |
| Razorpay webhook | Requires public reachability; if absent, use polling reconciliation | Public endpoint |
| Email | Optional local relay or disabled | SMTP relay |
| Access from outside | Not exposed by default | Public, behind auth |

A design that only works in Model B is a defect. Reviewers must check every new feature against Model A.

---

## 13. Cross-cutting concerns

| Concern | Approach |
|---------|----------|
| Configuration | `config.env` for infrastructure, database for tenant settings, brand config for product identity |
| Secrets | Generated at bootstrap, encrypted at rest for provider credentials, never in logs |
| Observability | Local logs, health endpoint, optional local metrics; no mandatory cloud telemetry |
| Audit | `OrderChangeEvent`, `TenantActivityEvent`, GST audit chain, provider event store |
| Idempotency | Unique keys at database level, not only in application memory |
| Time | Server is the clock authority; terminals never set invoice timestamps |
| Money | Integer paise end to end; formatting only at the edge |
| Errors | User-facing messages translated; technical detail only in logs |

---

## 14. Open architectural questions

| ID | Question | Impact | Decision owner |
|----|----------|--------|----------------|
| OQ-01 | Should the pilot enforce Postgres RLS in addition to application scoping? | Defense in depth vs migration risk | Architecture, ADR-0001 follow-up |
| OQ-02 | Is a warm standby server justified for the pilot? | Cost vs downtime tolerance | Product |
| OQ-03 | Does the pilot need direct LAN printing from the server, or is the agent on each terminal enough? | Hardware footprint | Deployment, ADR-0009 |
| OQ-04 | Should GST documents be issued per payment leg or per order by default? | Invoice count and reconciliation | CA plus product |
| OQ-05 | Does the pilot need a local mail relay for invoices? | Dependencies | Product |
| OQ-06 | What is the supported printer model list and code page set? | Devanagari printing | Hardware validation |

These are tracked, not silently assumed. Each blocks a milestone and is called out in `IMPLEMENTATION_ROADMAP.md`.
