# Offline-capable POS client (#319, #333, #461)

**Status:** Phase 0 ADR + MVP cash sync + deferred card (#333) + IndexedDB menu cache + shell service worker (#461) + open-table add-item with conflict UI (#590) + cash-only tips on offline cash path (#591)  
**Related:** umbrella [#52](https://github.com/satisfecho/pos/issues/52) Issue 4 in [0050](0050-github-issue-52-split-plan.md); fiscal caveats [#203](https://github.com/satisfecho/pos/issues/203) / [0018](0018-verifactu-fiscal-invoicing.md); card/fiscal slice [#333](https://github.com/satisfecho/pos/issues/333); policy confirm [#458](https://github.com/satisfecho/pos/issues/458); menu cache [#461](https://github.com/satisfecho/pos/issues/461); add-item [#590](https://github.com/satisfecho/pos/issues/590); cash tips [#591](https://github.com/satisfecho/pos/issues/591)

## Decision summary

| Topic | Choice |
|-------|--------|
| **MVP surface** | Staff-only: take-away sale queued offline, synced with an **idempotency key**. |
| **Cash** | On sync: paid cash order (`POST /orders/offline-cash`, `payment_intent=cash`); optional `tip_amount_cents` (#591). |
| **Card** | **Deferred online card** only: queue `payment_intent=card` (metadata). On sync: **unpaid** open order; staff collects card/terminal/Stripe/Revolut **after reconnect**. No PAN/CVV on device. |
| **True offline card** | **Blocked / out of scope** (confirmed [#458](https://github.com/satisfecho/pos/issues/458)). Stripe/Revolut PaymentIntents and certified terminals need connectivity; storing card data locally is unsafe and not PCI-friendly. Keep deferred card only. |
| **Fiscal / VeriFactu** | **Online-only, after payment** (confirmed [#458](https://github.com/satisfecho/pos/issues/458)). Offline queue and sync **must not** allocate fiscal series or call issue. Staff issues invoices when online on a **paid** order ([0018](0018-verifactu-fiscal-invoicing.md)). Deferred numbering is **not** approved. |
| **German TSE** | Auto-sign on **paid** offline-cash sync only; deferred-card orders sign on later mark-paid. |
| **Target offline duration** | **Minutes to ~2 hours** of intermittent Wi‑Fi / backend blips during service - not “full day airplane mode”. |
| **Read path** | Product + take-away table + **open-table snapshots** (order id, fingerprint, line summary) in **IndexedDB** (`pos_offline_v1`), mirrored to `localStorage` for fast first paint; refreshed while online. Shell assets: network-first **service worker** (`/sw-offline-cache.js`). |
| **Write path** | Browser `localStorage` queue → authenticated `POST /orders/offline-cash` (new take-away sale) or `POST /orders/offline-add-items` (append to open table) on reconnect. |
| **Conflict rule (cash sale)** | Server wins on idempotency key: first accepted payload is canonical; retries with the **same key** return the existing order (no double sale). |
| **Conflict rule (add-item)** | Client stores an order **fingerprint** at enqueue. On sync, if the server fingerprint differs (or the order is paid/cancelled), API returns **409** and the UI asks Discard vs Apply anyway (`force`). Never silent clobber. |

## Architecture (MVP + deferred card)

```text
Staff device                    Backend (tenant-scoped)
─────────────                   ───────────────────────
ConnectivityService ──ping──►   GET /health
SW (shell) network-first        (no /api/ caching)
Product/table cache (IndexedDB + LS mirror)
Offline sale UI ──enqueue──►    localStorage queue
  op: cash_sale | add_item
  payment_intent: cash|card (cash_sale)
  tip_amount_cents (cash_sale, cash only, optional)
  expected_fingerprint (add_item)
     │ online + auth
     └─ flush ───────────────►  POST /orders/offline-cash
                                   idempotency_key UNIQUE(tenant_id, key)
                                   cash → paid order (+ optional tip) + OfflineOrderIdempotency
                                   card → unpaid order + ledger (needs_payment); tip rejected
                                POST /orders/offline-add-items
                                   fingerprint match → append lines
                                   mismatch / not open → 409 conflict UI
                                   force=true → append despite fingerprint
                                   → staff mark-paid / card online (no fiscal offline)
```

- Reuses existing auth, tenant scoping, product resolution - **no parallel unauthenticated order API**.
- Fiscal numbering stays **online-only**: do not call fiscal issue from the offline queue.
- Stripe/Revolut intents require connectivity; offline UI offers **cash** (paid on sync) or **card intent** (pay after sync).

## Card / fiscal policy (#333, confirmed #458)

| Option | Decision |
|--------|----------|
| Capture card PAN/CVV offline | **No** - never store cardholder data in `localStorage`, IndexedDB, or the queue. |
| Stripe Terminal / Revolut offline mode | **Not implemented** - needs a named provider SDK plus compliance review; [#458](https://github.com/satisfecho/pos/issues/458) did not approve that path. |
| Deferred card after reconnect | **Yes** - queue intent; sync creates unpaid take-away order with `[offline-card-intent]` note; staff uses existing pay flows. |
| Issue VeriFactu / live fiscal number while offline | **No** - regulators expect sequential online issuance; unpaid orders cannot issue. |
| Deferred fiscal numbering while disconnected | **Rejected** (confirmed [#458](https://github.com/satisfecho/pos/issues/458)). Needs a future explicit policy + legal review before any reopen. |

## Threat model (MVP)

| Risk | Mitigation |
|------|------------|
| **Duplicate orders** on flaky sync | Client UUID `idempotency_key`; unique `(tenant_id, key)`; replay returns same `order_id`. |
| **Fraud / forged offline sales** | Same JWT + `order:update_status` + `order:mark_paid` as finish/cash pay; no public offline write. |
| **Fiscal/VeriFactu gaps** | Offline sync does **not** allocate fiscal numbers; staff issue invoices after pay when online. |
| **Card data theft from device** | Queue holds product ids + quantities + `payment_intent` (+ optional cash tip cents) only - **no card numbers**. |
| **Unpaid deferred-card tickets** | Order stays open on Take Away `active_order_id`; staff must collect payment online; TSE/inventory follow paid path. |
| **Clock skew** | Server `paid_at` / `created_at` use server UTC; optional `client_created_at` is advisory only. |
| **Stale prices** | Cache may be outdated; server re-prices from current `Product` at sync time. |
| **Wrong table** | MVP prefers take-away table names; table must belong to tenant. |
| **Device theft with queue** | Queue holds product ids + quantities (no card data); auth token still required to sync. |

## Conflict / double-submit rules

1. Generate `idempotency_key` **once** when the staff confirms the offline sale; never regenerate on retry.
2. Successful HTTP 200/201 with that key → mark queue item synced; do not re-POST.
3. Network error / 5xx → keep queued; retry with same body + key (including `payment_intent`).
4. 4xx validation (unknown product, bad table, bad intent) → mark failed with server detail; do not infinite-retry.
5. Do **not** invent a second client-side “local order id” as the business key - only the idempotency key + server `order_id` after sync.

## Phases (beyond current ship)

1. Service worker + IndexedDB for menu assets - **shipped** ([#461](https://github.com/satisfecho/pos/issues/461); keep cash + deferred-card paths; no PAN/CVV; no offline fiscal).
2. Broader staff writes (add item to open table) with richer conflict UI - **shipped** ([#590](https://github.com/satisfecho/pos/issues/590)).
3. Optional cash-only tips on offline cash path - **shipped** ([#591](https://github.com/satisfecho/pos/issues/591)). Tip amount (cents) on cash queue only; sync sets `Order.tip_amount_cents` and the cash payment leg. Deferred-card + tip → 400. No offline card tips; no fiscal offline.
4. Provider-certified offline card (Terminal SDK) only if product + compliance later name a vendor and approve it (#458 left this closed). Still separate from VeriFactu offline (rejected).

## Add-item fingerprint (#590)

Canonical string (UTF-8), then SHA-256 hex truncated to 32 chars (front + back must match):

```text
paid|id:qty:status|id:qty:status|...
```

- `paid` is `1` if `order.paid_at` is set, else `0`.
- Parts are non-cancelled, non-customer-removed lines, sorted lexicographically as `id:qty:status`.
- Enqueue captures `expected_fingerprint` from the cached open order.
- Sync without `force`: mismatch → HTTP 409 `{ code: order_changed, current_fingerprint, items_summary }`.
- Paid / completed / cancelled → 409 `{ code: order_not_open }` (Apply anyway hidden in UI).
- Staff may **Discard** or **Apply anyway** (`force: true`, same idempotency key; no ledger row until success).

## Acceptance

- [x] Written ADR + threat model (this doc).
- [x] Prototype: staff cash sale offline → sync on reconnect via idempotent API (#319).
- [x] Deferred card intent: unpaid order on sync; collect card online (#333).
- [x] Fiscal policy documented: online-only after payment; no offline series allocation.
- [x] Clear UI indicator for offline / pending sync + payment intent in queue list.
- [x] While online, staff app refreshes product + take-away table cache into IndexedDB (#461).
- [x] With backend unreachable, offline sale UI still lists cached products/tables and can enqueue cash or deferred-card intents (#461).
- [x] Sync on reconnect still uses idempotent `POST /orders/offline-cash` (#461).
- [x] No cardholder data in cache, queue, logs, or IndexedDB; no fiscal issue from offline path (#461).
- [x] Clear UI when cache is missing / stale (cannot sell offline without products + Take Away table) (#461).
- [x] While online, cache includes open-table snapshots with fingerprints (#590).
- [x] Staff can enqueue add-item for a cached open table; sync uses `POST /orders/offline-add-items` (#590).
- [x] Fingerprint mismatch / not-open returns 409 and conflict UI (Discard / Apply anyway) - no silent clobber (#590).
- [x] Optional tip_amount_cents on offline cash sync; payment leg covers tip; card+tip rejected (#591).
