# India POS - Offline Architecture

**Status:** Phase 1 design baseline
**Companion:** `DEPLOYMENT_ARCHITECTURE.md`, `SYSTEM_ARCHITECTURE.md`, `PAYMENT_ARCHITECTURE.md`, `adr/ADR-0004-offline-scope.md`

---

## 1. Two different problems, often confused

| Problem | What fails | What must keep working | Current support |
|---------|------------|------------------------|-----------------|
| **WAN outage on a LAN deployment** | Internet link, Razorpay, remote backup, email | Billing, KOT, settlement, GST invoice, printing, day close | Not a product guarantee today; backend is usually remote |
| **Local server unreachable** | The backend itself | Takeaway cash sale, then sync | Browser queue exists for a narrow case |

The commercial promise is the first problem. The second is a degraded fallback.

```mermaid
flowchart TB
  subgraph A [Normal]
    BA[Terminal] -->|LAN HTTP| SA[Local server]
    SA --> PA[(Postgres)]
    SA -. optional .-> WAN[WAN services]
  end
  subgraph B [WAN down]
    BB[Terminal] -->|LAN HTTP| SB[Local server]
    SB --> PB[(Postgres)]
    SB -. blocked .-> WANB[Razorpay and remote backup]
  end
  subgraph C [Server down]
    BC[Terminal] --> IDB[(IndexedDB queue)]
    IDB -->|when server returns| SC[Local server]
  end
```

---

## 2. Current implementation (verified)

| Component | File | Behavior |
|-----------|------|----------|
| Connectivity signal | `front/src/app/services/connectivity.service.ts` | Browser online and offline events |
| Queue | `front/src/app/services/offline-order-queue.service.ts` | Durable queue in IndexedDB, legacy `localStorage` mirror |
| Menu cache | `front/src/app/services/offline-menu-idb.ts` | Database `pos_offline_v1`, store `menu_cache`, key `staff_menu`, tenant id, 2 hour staleness |
| Service worker | `front/src/app/services/offline-service-worker.service.ts` | Shell caching |
| Offline sale UI | `front/src/app/orders/offline-cash-sale.component.ts` | Takeaway cash or deferred card |
| Sync endpoint | `POST /orders/offline-cash` | `back/app/main.py` |
| Sync logic | `back/app/offline_order_service.py` | Server resolves products and prices, creates order, idempotent |
| Idempotency ledger | `offline_order_idempotency` | Unique `(tenant_id, idempotency_key)` |
| Payment intent | `cash` or `card` | `card` means unpaid deferred, no card data stored |

### 2.1 Verified properties that are good and must be preserved

1. **The client sends product ids and quantities, not prices.** The server resolves prices from the catalog, so a stale menu cache cannot change the amount charged.
2. **Idempotency is enforced in the database.** A duplicate sync returns the existing order, and an orphaned key is an error, not a silent duplicate.
3. **No card data is stored offline.** Deferred card creates an unpaid order with a note.
4. **Cash sync writes a payment leg**, so the ledger is consistent with online settlement.
5. **Tenant scoping is checked** on the table and product resolution.

### 2.2 Verified limitations

| Limitation | Consequence |
|------------|-------------|
| Takeaway only | Dine-in tables cannot be settled offline in the browser path |
| No offline invoice | Numbering and GST issuance require the server |
| No offline KOT | Kitchen ticket printing requires the server queue |
| 2 hour menu staleness | A product removed or repriced may still appear offline |
| No split bill | One cash amount per queued sale |
| No conflict resolution beyond idempotency | Two terminals can queue the same intent with different keys |
| Browser storage can be cleared | Data loss if the device is wiped before sync |
| No visible queue health | Staff cannot see what is pending |

These limitations are acceptable **only** if the LAN server is the normal path. They are not acceptable as the offline story for a LAN deployment.

---

## 3. Target offline architecture

### 3.1 Capability tiers

| Tier | Definition | Requirement |
|------|------------|-------------|
| T0 | Full function | Server and WAN reachable |
| T1 | LAN degraded | Server reachable, WAN down |
| T2 | Server unreachable | Only browser queue |
| T3 | Terminal offline and server offline | Nothing works; manual paper fallback |

The product must be explicit about the tier it is in.

### 3.2 Tier 1: LAN degraded (the core promise)

| Capability | Behavior |
|------------|----------|
| Login | Works; JWT issued by local server |
| Order taking | Works |
| KOT printing | Works through server to LAN printer |
| Settlement cash | Works |
| Settlement card terminal | Works if terminal is standalone; recorded manually |
| Settlement UPI or online | Disabled with a clear message |
| GST invoice | Works, local numbering |
| Receipt printing | Works |
| Split bill | Works |
| Inventory deduction | Works |
| Day close | Works; provider settlement reconciliation deferred |
| Backup | Queued to local disk; offsite deferred |
| Email invoice | Disabled; queued or printed |
| Reports | Works from local data |

Implementation requirements:

1. The UI must detect **WAN reachability separately from server reachability**. Today `connectivity.service.ts` distinguishes browser online state from backend reachability through a `/health` probe, but it has no concept of WAN or provider reachability.
2. The server exposes a capability document, for example `GET /system/capabilities`, listing which payment methods and integrations are currently usable. The UI caches it and refreshes on reconnect.
3. Provider calls are never attempted when the WAN probe fails. They are queued or refused, not left to time out.
4. Remote backup and email are queued with bounded retry and visible status.
5. No core billing action depends on an external HTTP call.

### 3.3 Tier 2: server unreachable

Keep the existing browser queue, harden it:

| Change | Reason |
|--------|--------|
| Support dine-in table orders, not only takeaway | A terminal may lose the server while a table is open |
| Show pending queue count and oldest age | Staff must know what is unsynced |
| Warn before closing the browser or clearing data | Prevent accidental loss |
| Include a device identifier in the idempotency key | Prevent two terminals producing the same key |
| Server re-resolves prices and rejects unknown products | Already true; keep and surface the error |
| Sync result screen with per-item outcome | Staff must know what failed |

Tier 2 is a fallback. It must not be marketed as the offline guarantee.

### 3.4 Tier 3: both down

No software guarantee. The runbook provides a paper pad with pre-printed bill numbers and a manual reconciliation procedure. This is honest and matches how restaurants actually operate.

---

## 4. Synchronization model

### 4.1 No field-level merge

Orders are created on one device and synced once. There is no distributed editing of the same order across devices while offline. This avoids conflict resolution entirely.

Rule: an order that exists on the server can only be modified while the device is online. Offline devices may create new orders, not edit existing ones.

### 4.2 Sync protocol

```mermaid
sequenceDiagram
  participant Dev as Terminal
  participant Q as Local queue
  participant API as Server
  participant Led as Idempotency ledger

  Dev->>Q: enqueue sale with key
  Note over Q: retry with backoff
  Q->>API: POST /orders/offline-cash
  API->>Led: lookup key
  alt key exists
    Led-->>API: existing order
    API-->>Q: duplicate plus order id
  else new
    API->>API: resolve products and prices
    API->>API: create order and payment leg
    API->>Led: insert key and order id
    API-->>Q: created plus order id
  end
  Q->>Dev: mark synced or show error
```

### 4.3 Ordering and time

- Queued items carry the device timestamp for display only.
- The server sets `created_at`, `business_date`, and invoice time.
- A device with a wrong clock cannot corrupt reports.
- Queue drains oldest first.

### 4.4 Failure handling

| Error | Response |
|-------|----------|
| Network failure | Retry with exponential backoff, keep in queue |
| 5xx | Retry, surface after threshold |
| 4xx validation | Mark as failed, require staff action, never retry blindly |
| Unknown product | Mark failed, show product, allow removal and re-sync |
| Duplicate | Treat as success, show existing order |
| Auth expired | Pause queue, prompt login, resume |

---

## 5. Numbering and fiscal integrity offline

| Concern | Design |
|---------|--------|
| Invoice number | Allocated by the local server at issuance; never by the browser |
| Offline browser sale | No invoice until sync; then issued normally |
| Deferred card | Unpaid, so no invoice until captured |
| Restore | Numbering restored with data; integrity check on start |
| Duplicate sync | One order, one invoice |

There is no client-side invoice numbering. This is deliberate: a browser cannot be trusted to allocate a legal sequence.

---

## 6. Menu and price cache

| Aspect | Design |
|--------|--------|
| Scope | Active products, categories, modifiers, tax profiles, printer routing |
| Storage | IndexedDB, tenant-scoped |
| Staleness | 2 hours currently; configurable |
| Refresh | On login, on reconnect, on demand, and after any catalog change event |
| Price authority | Server on sync; cached price is display only |
| Tax authority | Server on sync |
| Removed product | Sync rejects the line with a clear error |

The cache must include GST profile data for correct display, but the server recomputes tax on sync.

---

## 7. Device and identity

| Concern | Design |
|---------|--------|
| Device identity | `device_registration` with stable device id and role |
| Offline login | Not supported. A user must have logged in at least once on the device; the JWT refresh window governs how long the session survives |
| Token lifetime | Short access token, refresh rotation; offline queue pauses when refresh fails |
| Shared terminal | Staff switch user while online; queue is attributed to the user who created it |
| Device loss | Owner can deactivate the device; queued unsynced data is lost, which is documented |

---

## 8. Testable requirements

Each requirement is written so it can become an automated or scripted test.

| ID | Requirement | Test |
|----|-------------|------|
| OF-01 | With WAN blocked and LAN up, a dine-in order can be created, fired, settled in cash, invoiced, and printed | Scripted chaos test with network namespace blocking egress |
| OF-02 | With WAN blocked, UPI and online card options are disabled in the UI within 10 seconds of detection | UI test with stubbed probe |
| OF-03 | With WAN blocked, no request to Razorpay is attempted | Proxy log assertion |
| OF-04 | With WAN blocked, day close completes and totals match settled orders | Integration test |
| OF-05 | With the server stopped, a takeaway cash sale queues and survives a browser restart | Puppeteer test with server stopped |
| OF-06 | Restarting the server and restoring connectivity syncs the queue exactly once | Integration test with duplicate POST |
| OF-07 | A queued sale with an unknown product fails visibly and does not create a partial order | Integration test |
| OF-08 | Two terminals queue sales with distinct keys and both sync | Integration test |
| OF-09 | Server clock is authoritative; a device with a skewed clock does not alter `business_date` | Integration test with manipulated client time |
| OF-10 | Queue drains in order and reports per-item outcome | Unit plus UI test |
| OF-11 | Restore from backup preserves invoice numbering continuity | Restore drill plus integrity check |
| OF-12 | Capability document reflects WAN state and provider health | API test |

---

## 9. Observability

| Signal | Where |
|--------|-------|
| Current tier | Header badge in staff UI |
| Pending queue count and age | Billing screen |
| Last successful sync | Queue screen |
| Last backup success | Dashboard |
| Provider reachability | Capability document and diagnostics page |
| Clock drift | Warning at login and day close |

Staff must never wonder whether a sale is recorded. The UI answers that question directly.

---

## 10. Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| Browser storage cleared before sync | High | Warn, block clear, keep queue small, sync aggressively |
| Two terminals create duplicate real-world sales | Medium | Distinct keys, staff training, day-close reconciliation |
| Stale menu shows removed item | Medium | Short staleness, server rejection with clear message |
| Server disk full during offline period | High | Disk alerts, log rotation, backup pruning |
| Local server clock drift | Medium | NTP, drift warning, monotonic sequence |
| Staff assume online payment worked offline | High | Explicit disabled state, no silent retry |
| Power loss mid-transaction | Medium | PostgreSQL durability, UPS |
| Backup not verified | High | Weekly automated restore check |

---

## 11. Open offline questions

| ID | Question | Blocks |
|----|----------|--------|
| OQ-01 | Is the browser queue needed at all in Model A, or should terminals fail closed when the server is down? | Tier 2 scope |
| OQ-02 | Should dine-in offline ordering be supported, given table state conflicts? | Tier 2 expansion |
| OQ-03 | What is the maximum acceptable queue age before the UI blocks new offline sales? | Policy |
| OQ-04 | Is a local Wi-Fi access point allowed for terminals, or must they be wired? | Deployment |
| OQ-05 | Who is authorized to force-sync or discard a stuck queue item? | Permissions |
