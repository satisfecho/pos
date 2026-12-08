# India POS - Payment Architecture

**Status:** Phase 1 design baseline (no Razorpay code, no payment calculation change)
**Companion:** `DATA_MODEL_DESIGN.md`, `INDIA_GST_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`, `adr/ADR-0003-payment-provider-abstraction.md`

---

## 1. What exists today (verified)

### 1.1 Ledger and calculations

| Concern | Implementation | Location |
|---------|----------------|----------|
| Payment legs | `OrderPayment` with `amount_cents`, free-form `payment_method`, `paid_at`, `voided_at`, `tip_amount_cents` | `back/app/models.py` |
| Line allocation | `OrderPaymentItem` maps a leg to `order_item_id` with an amount | `back/app/models.py` |
| Due computation | `order_due_cents` includes items, discounts, delivery fee, floor surcharge, tip | `back/app/order_payment_service.py` |
| Paid computation | `amount_paid_cents` sums non-voided legs | same |
| Reconciliation payload | `reconciliation_dict` returns due, paid, remaining, payments, unallocated lines, guest sessions | same |
| Status transition after payment | `status_after_full_payment` | same |
| Settlement method summary | `settlement_payment_method` returns the single method or `split` | same |
| Endpoints | `GET/POST /orders/{id}/payments`, `DELETE /orders/{id}/payments/{payment_id}`, `GET /tenant/order-payment-policy` | `back/app/main.py` |
| Mark paid | `mark_order_paid` | `back/app/main.py` |
| Offline cash sync | `POST /orders/offline-cash` with idempotency | `back/app/main.py`, `back/app/offline_order_service.py` |

### 1.2 Online providers

| Provider | Flow | Verification | Storage |
|----------|------|--------------|---------|
| Stripe | `POST /orders/{id}/create-payment-intent` returns a client secret; `POST /orders/{id}/confirm-payment` verifies | Server-side retrieve of the PaymentIntent | `Tenant.stripe_secret_key`, `Tenant.stripe_publishable_key`, `OrderPayment.stripe_payment_intent_id` |
| Revolut | `POST /orders/{id}/create-revolut-order`, then checkout, then `POST /orders/{id}/confirm-revolut-payment` | Server-side order retrieval | `Tenant.revolut_merchant_secret`, `Order.revolut_order_id` |

### 1.3 Properties and gaps

| Property | Today | Implication |
|----------|-------|-------------|
| Inbound webhooks | None in repository | Confirmation depends on the client returning; a closed tab leaves a paid provider order unrecorded |
| Idempotency | Offline sync only | Retries on provider endpoints can duplicate provider objects |
| Provider secrets | Plaintext columns in `tenant` | Database read equals payment credential theft |
| Refunds | No online refund endpoint | Refunds are manual in provider dashboard, unlinked to ledger |
| Settlement reconciliation | None | Cash-up cannot explain provider fees or payout timing |
| Currency | `STRIPE_CURRENCY` env, default `usd` | Must be `INR` per tenant and per intent |
| Rate limits | 10 per minute and 3 per hour per order for payment intent creation | Keep; apply to Razorpay creation |
| Card data | Never stored | Preserve. Razorpay Checkout or terminal handles PAN |
| Split bill | Amount, line, guest session | Reuse; each leg may have its own provider reference |

### 1.4 Verified payment endpoints

```
POST /orders/{order_id}/create-payment-intent
POST /orders/{order_id}/confirm-payment
POST /orders/{order_id}/create-revolut-order
POST /orders/{order_id}/confirm-revolut-payment
GET  /orders/{order_id}/payments
POST /orders/{order_id}/payments
DELETE /orders/{order_id}/payments/{payment_id}
GET  /tenant/order-payment-policy
POST /orders/offline-cash
```

---

## 2. Design goal

Add Razorpay, refunds, webhooks, and reconciliation **without replacing the ledger or changing any total calculation**. The ledger stays the source of truth for what is owed and what has been collected. Providers are asked to collect a specific amount and report back.

Non-goals for the pilot:

- Storing card data.
- Supporting multiple providers simultaneously for one leg.
- Automatic payouts or settlement transfers to the restaurant's bank account.
- Cryptocurrency or stablecoin payments (Stripe crypto exists upstream, out of India pilot scope).

---

## 3. Provider abstraction

### 3.1 Boundary

```mermaid
flowchart TB
  subgraph app [Application]
    Bill[Billing service]
    Orch[Payment orchestration]
    Ledger[(OrderPayment ledger)]
    Hook[Webhook receiver]
    Recon[Reconciliation job]
  end
  subgraph adapters [Adapters]
    RZ[Razorpay adapter]
    ST[Stripe adapter]
    RV[Revolut adapter]
    MN[Manual cash and terminal adapter]
  end
  Bill --> Orch
  Orch --> Ledger
  Orch --> RZ
  Orch --> ST
  Orch --> RV
  Orch --> MN
  Hook --> RZ
  Hook --> ST
  Hook --> RV
  Hook --> Ledger
  Recon --> RZ
  Recon --> Ledger
```

### 3.2 Interface

```python
class PaymentProvider(Protocol):
    name: str

    def create_payment(self, ctx: PaymentContext) -> ProviderPayment: ...
    def fetch_payment(self, ctx: PaymentContext, reference: str) -> ProviderPayment: ...
    def refund(self, ctx: PaymentContext, reference: str, amount_paise: int,
               idempotency_key: str) -> ProviderRefund: ...
    def verify_webhook(self, ctx: PaymentContext, headers: Mapping[str, str],
                       body: bytes) -> WebhookVerification: ...
    def parse_webhook(self, ctx: PaymentContext, body: bytes) -> ProviderEvent: ...
    def list_settlements(self, ctx: PaymentContext, day: date) -> list[ProviderSettlement]: ...
```

`PaymentContext` carries tenant id, provider config, currency, order reference, payment leg id, and correlation id. It never carries card data.

### 3.3 Registry and selection

- A tenant has zero or one active config per provider and mode.
- Selection order: explicit request, then tenant default, then cash.
- `payment_method` values used in the ledger: `cash`, `upi`, `card_terminal`, `card_online`, `wallet`, `other`. Provider is separate metadata.
- Existing free-form strings remain valid for historical rows. New code writes the enumerated values.

### 3.4 Razorpay specifics (proposed)

| Step | Call | Notes |
|------|------|-------|
| Create | `POST /v1/orders` with amount in paise, currency `INR`, receipt, notes | `receipt` is the internal payment leg id |
| Client | Razorpay Checkout with `order_id` and `key_id` | UPI, cards, netbanking, wallets |
| Confirm | `GET /v1/orders/{id}` and `GET /v1/payments/{id}` | Server-side; never trust the client callback alone |
| Webhook | `payment.captured`, `payment.failed`, `refund.processed`, `settlement.processed` | Signature header `X-Razorpay-Signature` over raw body with tenant webhook secret |
| Refund | `POST /v1/payments/{id}/refund` with amount and idempotency | Partial refunds allowed |
| Settlement | `GET /v1/settlements` or imported report | Match by payment id |

Amounts are sent in paise, matching internal storage. No conversion layer is needed, which removes a common source of rounding bugs.

---

## 4. Payment states

### 4.1 Leg states

```mermaid
stateDiagram-v2
  [*] --> created
  created --> pending: provider order created
  created --> recorded: manual cash or terminal
  pending --> authorized: provider authorized
  pending --> failed: provider declined or expired
  authorized --> captured: provider captured
  captured --> recorded: ledger reconciled
  recorded --> voided: staff void before day close
  captured --> refunded_partial: partial refund
  captured --> refunded_full: full refund
  refunded_partial --> refunded_full: remaining refunded
  failed --> [*]
  voided --> [*]
  refunded_full --> [*]
```

`recorded` is the state that contributes to `amount_paid_cents`. Before that, the leg is informational and does not mark an order paid.

### 4.2 Order-level effect

| Condition | Order effect |
|-----------|--------------|
| Sum of recorded legs below due | Order stays unpaid, remaining shown |
| Sum equals due | `paid_at` set, status moves to `paid` when business rules allow |
| Sum exceeds due | Rejected unless tip or overpayment mode explicitly enabled |
| Any leg captured then refunded | Due reopens; credit note required |
| All legs voided | Order returns to pre-payment state, audited |

The existing `status_after_full_payment` logic is reused. Only the definition of "recorded" is tightened.

### 4.3 Transition authority

| Transition | Allowed actor |
|------------|---------------|
| created to pending | Payment orchestration |
| pending to authorized or captured | Provider adapter, webhook, or server-side confirm |
| captured to recorded | Ledger service only |
| recorded to voided | Roles with `order:mark_paid` and within day-close window |
| captured to refunded | Roles with refund permission plus manager approval |

---

## 5. Idempotency rules

| Operation | Key source | Enforcement |
|-----------|------------|-------------|
| Offline order sync | Client generated | Unique `(tenant_id, idempotency_key)` in `offline_order_idempotency` (exists) |
| Create payment leg | Client request id, or server hash of order id plus amount plus method plus minute bucket | Unique `(tenant_id, idempotency_key)` on `order_payment` |
| Provider create | Same key forwarded as provider idempotency header or receipt | Provider dedupe plus local check |
| Webhook | Provider event id | Unique `(tenant_id, provider, provider_event_id)` |
| Refund | Client request id | Unique `(tenant_id, provider, idempotency_key)` |
| Confirm | Order id plus provider reference | Natural idempotent read |

Rules:

1. A duplicate request returns the existing resource with `200`, not a new one.
2. Keys are stored before the provider call, in the same transaction as the leg row.
3. If the provider call fails, the leg stays `created` and the key is reusable only for the same parameters. Different parameters with the same key return `409`.
4. Webhook processing is idempotent by event id and by state transition guard: `captured` cannot be applied twice.

---

## 6. Webhook processing

### 6.1 Endpoint

```
POST /webhooks/payments/{provider}
```

Public route, no JWT, excluded from CSRF, rate-limited by IP and provider.

### 6.2 Pipeline

```mermaid
sequenceDiagram
  participant P as Provider
  participant H as Webhook endpoint
  participant E as payment_event
  participant L as Ledger
  participant G as GST
  participant Q as Realtime

  P->>H: POST raw body plus signature
  H->>H: Resolve tenant from payload reference
  H->>H: Verify signature with tenant webhook secret
  alt invalid
    H-->>P: 400
  else valid
    H->>E: Insert event, unique provider_event_id
    alt duplicate
      E-->>H: existing row
      H-->>P: 200
    else new
      H->>L: Apply state transition
      L->>G: Issue invoice if captured and not issued
      L->>Q: Publish update
      H-->>P: 200
    end
  end
```

### 6.3 Rules

1. Read the raw body before JSON parsing. Signature is over exact bytes.
2. Resolve the tenant from the provider reference already stored on the leg. Never trust a tenant id in the payload.
3. Verify signature with the tenant's own webhook secret.
4. Insert into `payment_event` first, then process. A crash after insert is retried safely.
5. Return `2xx` within a few seconds. Heavy work goes to a background job.
6. Unknown event types are stored with `result = ignored`, not dropped.
7. Signature failures are stored with `signature_valid = false` and counted for alerting.

### 6.4 When there is no public reachability (Model A)

A LAN-only installation cannot receive Razorpay webhooks. Two supported options:

| Option | Behavior |
|--------|----------|
| Polling reconciliation | Background job calls `GET /v1/payments` for pending legs every 60 seconds and on reconnect |
| Relay | A small customer-owned relay endpoint forwards events to the LAN, out of pilot scope |

The pilot must work with polling. Webhooks are an optimization and a safety net, not the only path to settlement.

---

## 7. Refunds and credit notes

```mermaid
flowchart LR
  Req[Refund request] --> Auth[Permission plus manager approval]
  Auth --> Prov[Provider refund call]
  Prov --> Leg[Ledger refund row]
  Leg --> CN[Credit note draft]
  CN --> Issue[Issue credit note]
  Issue --> Print[Print or email credit slip]
  Issue --> Report[Reduce GST liability]
```

Rules:

1. A refund cannot exceed the captured amount minus prior refunds.
2. Every refund creates a credit note when GST was charged, because the tax liability changes.
3. Cash refunds are recorded as a negative settlement entry in the day close, not as a void of the original sale.
4. Refund of a payment that was never captured is a void, not a refund.
5. Refund reason is mandatory and appears on the credit note.

---

## 8. Reconciliation

### 8.1 Daily flow

```mermaid
flowchart TB
  Import[Import settlement report] --> Parse[Parse provider lines]
  Parse --> Match[Match to order_payment by provider reference]
  Match --> Classify{Matched}
  Classify -- yes --> Fee[Record fee and net]
  Classify -- no --> Unmatched[Unmatched queue]
  Classify -- amount differs --> Variance[Variance queue]
  Fee --> Report[Day close payment summary]
  Unmatched --> Report
  Variance --> Report
```

### 8.2 Invariants

- Sum of matched settlement lines equals settlement gross.
- Sum of recorded ledger legs for the day equals expected provider gross plus cash plus terminal.
- Unexplained variance must be zero before day close is marked clean.
- Fee amounts are recorded but never deducted from the order total. The restaurant bears the fee; the customer paid the gross.

### 8.3 Reporting

| Report | Content |
|--------|---------|
| Payment method summary | Cash, UPI, card online, card terminal, wallet, other |
| Provider settlement summary | Gross, fees, tax on fees, net, payout date |
| Unmatched payments | Provider payments with no ledger leg |
| Unmatched legs | Ledger legs with no provider payment |
| Refund register | Refunds by date, method, reason |

---

## 9. Offline capability matrix

| Capability | WAN down, LAN up | Local server down |
|------------|------------------|-------------------|
| Cash sale | Yes, full | Yes, browser queue then sync |
| Card terminal sale | Yes, terminal is on LAN or standalone; recorded manually | Same, queued |
| UPI via Razorpay | No | No |
| Card online via Razorpay | No | No |
| Split bill | Yes | No |
| GST invoice issue | Yes, local numbering | No; queued order issues invoice on sync |
| Receipt print | Yes | No, unless browser print to a LAN printer from the terminal |
| Refund of online payment | No, queue request | No |
| Refund of cash | Yes | No |
| Settlement reconciliation | No, runs on reconnect | No |
| Day close | Yes | No |

Design rule: a capability that cannot be honored offline must be visibly disabled, not silently failing. The UI reads a capability document from the server, which is itself cached for offline display.

### 9.1 Queued online payment intent

If a customer insists on online payment while WAN is down, the terminal records a **deferred online payment** leg. On reconnect the system creates the provider order and sends a payment link by SMS or shows a QR. The order stays unpaid until captured. This is a new behavior and is not part of the pilot's core promise; it is documented so support staff do not improvise.

---

## 10. Security requirements specific to payments

| ID | Requirement | Verification |
|----|-------------|--------------|
| PAY-SEC-01 | Provider secrets encrypted at rest with a key outside the database | Code review plus test that DB dump lacks plaintext |
| PAY-SEC-02 | Webhook signature verified over raw bytes | Unit test with tampered body |
| PAY-SEC-03 | Webhook replay rejected by unique event id | Duplicate delivery test |
| PAY-SEC-04 | No card data or UPI PIN enters the backend | Network capture review of checkout flow |
| PAY-SEC-05 | Payment endpoints rate-limited per tenant, user, and order | Load test |
| PAY-SEC-06 | Refunds require permission plus explicit confirmation | UI and API test |
| PAY-SEC-07 | Provider responses logged without secrets or full payloads | Log review |
| PAY-SEC-08 | Currency is enforced as INR for India mode | Attempt to create non-INR intent fails |
| PAY-SEC-09 | Amount sent to provider equals ledger due to the paise | Property test on split and discount cases |
| PAY-SEC-10 | Timeout and retry policy never double-charges | Fault injection with provider stub |

---

## 11. Test plan

| Test | Type | Pass condition |
|------|------|----------------|
| Create leg then confirm with provider stub | Integration | One leg recorded, order paid |
| Duplicate create with same key | Integration | Single leg, `200` with same id |
| Duplicate create with different amount and same key | Integration | `409` |
| Webhook captured then duplicate | Integration | One transition, one invoice |
| Webhook with bad signature | Integration | `400`, event stored as invalid, no ledger change |
| Partial refund then full refund | Integration | Credit notes sum to original taxable value and tax |
| Refund exceeding captured | Integration | `400` |
| Split bill with two providers | Integration | Ledger sums correct, settlement lines match |
| Settlement import with one unmatched line | Integration | Variance report lists it, day close blocked or flagged |
| WAN blocked during UPI attempt | System | UI disables UPI, cash still works |
| Provider timeout during create | Fault injection | Leg stays `created`, retry safe, no duplicate charge |

Provider calls are stubbed in tests. No test hits Razorpay live or test endpoints without explicit credentials, and no credentials are committed.

---

## 12. Migration and rollout

| Step | Change | Reversible |
|------|--------|------------|
| 1 | Add nullable columns to `order_payment`, create provider config, event, refund, settlement tables | Yes |
| 2 | Introduce provider registry; wire Stripe and Revolut behind it with identical behavior | Yes, feature flag |
| 3 | Add Razorpay adapter behind `payment_provider_razorpay` flag | Yes |
| 4 | Add webhook endpoint, disabled until a tenant configures a secret | Yes |
| 5 | Add reconciliation job, read-only first | Yes |
| 6 | Enable refunds with permission gate | Yes |
| 7 | Remove legacy direct Stripe and Revolut code paths only after a full release cycle | Needs approval |

Existing Stripe and Revolut behavior must be byte-for-byte equivalent in step 2, verified by tests that compare ledger outcomes.

---

## 13. Open payment questions

| ID | Question | Blocks |
|----|----------|--------|
| PQ-01 | Does the restaurant want UPI dynamic QR from Razorpay, a static UPI ID, or both? | Checkout UI |
| PQ-02 | Are card terminals in scope for the pilot, and which make and model? | Hardware integration |
| PQ-03 | Who bears the payment gateway fee in reporting: gross or net presentation? | Day close report |
| PQ-04 | Is a payment link by SMS needed, or is on-screen QR enough? | Deferred payment flow |
| PQ-05 | Does Razorpay settlement data arrive by API or only by report download for this account type? | Reconciliation implementation |
| PQ-06 | Should tips be charged through the provider or collected separately? | Amount sent to provider, GST treatment |
