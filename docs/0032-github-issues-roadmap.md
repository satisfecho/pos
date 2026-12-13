# GitHub issues roadmap - [#52](https://github.com/satisfecho/pos/issues/52), [#53](https://github.com/satisfecho/pos/issues/53), [#54](https://github.com/satisfecho/pos/issues/54)

This file **summarizes** large, multi-track items that were tracked on GitHub. It is not a commitment order; use it for planning and to split work into smaller issues.

**Parents #52, #53, and #54 are CLOSED.** Keep this table for theme status. File **new child issues** for remaining gaps. Do not reopen the umbrellas for routine work.

**Keep in sync with** root [`ROADMAP.md`](../ROADMAP.md): after a batch of product **`CLOSED-*`** tasks (or on the weekly **008** enhancement pass), update this table so “Status in product” matches what actually shipped. Do not leave shipped MVPs listed as “Not started”.

**Last refresh:** 2026-12-13. Leftover child issues: [`0121-deferred-product-backlog.md`](0121-deferred-product-backlog.md).

---

## [#52 - Various topics to enhance](https://github.com/satisfecho/pos/issues/52) (CLOSED)

Umbrella list (historical). **This table is the source of truth** for theme status. Remaining gaps need **new** GitHub issues.

| Theme | Status in product | Docs / notes |
|--------|-------------------|--------------|
| **Multiple warehouses (“almacenes”)** | MVP shipped (#320); transfers + thin pick lists (#588) | Named warehouses; receive/adjust/stock filter; same-tenant transfers draft→ship→receive; pick lists - [0061](0061-multi-warehouse-inventory.md). |
| **Split invoice** | Shipped (#318, by-line #331, #443) | Partial payments by amount, line, and guest session; Stripe multi-intent legs; optional per-payer Factura prep; Features marketing - [0071](0071-split-bill.md). |
| **Join tables** | Floor-plan MVP shipped + Features marketing (#443) | Join/unjoin on `/tables/canvas` - [0051](0051-table-groups-mvp.md); `/features/join-tables`. |
| **Offline operation** | MVP + SW/IndexedDB cache shipped (#319, deferred-card #333, shell SW + menu cache #461) | ADR + staff cash sale queue/idempotent sync; deferred-card intent (no PAN/CVV); TSE auto-sign on sync (#331); IndexedDB menu cache + shell service worker (#461). True offline card capture and offline fiscal numbering rejected (#458). Broader write queue / conflict UI later - [0063](0063-offline-capable-client.md). |
| **Migrate from existing system** | MVP shipped (#321); tables/customers CSV shipped (#467) | Products + categories CSV CLI + cutover runbook ([0062](0062-pos-migration-import.md)); tables + billing customers CSV (#467) with dry-run/apply + staff UI. Orders history import still open. |
| **Opinion surveys / Google** | **Partial** | Guest feedback `/feedback/:id`, Google review URL, staff trends + CSV (#325 / [0064](0064-guest-feedback-analytics.md)). Post-visit thank-you email shipped (#462). NPS / SMS still open → [#54](https://github.com/satisfecho/pos/issues/54). |
| **Birthdays (“cumpleaños”)** | **Partial** | Reservation month/day (#324 / [0067](0067-guest-birthday.md)); billing-customer `birth_date`; loyalty birthday bonus once/year (#331 / [0066](0066-club-loyalty.md)). Automated outbound campaigns → [#54](https://github.com/satisfecho/pos/issues/54). |
| **Marketing / special offers** | MVP shipped (#322); newsletter MVP (#435) | Category %-off promotions - [0068](0068-price-promotions.md). Staff newsletter compose/send (consent, ~30/min, open/click) - [0079](0079-newsletter.md). Post-visit thank-you email (#462). SMS / win-back series still open → [#54](https://github.com/satisfecho/pos/issues/54). |
| **Central kitchen → branches** | MVP started (#323) | Linked tenants via restaurant groups + hub kitchen; fulfillment record with prepared-at-HQ - [0069](0069-branch-hub-fulfillment.md). |
| **Satisfecho Delivery (first-party)** | **Partial / shipped core** | Own-channel delivery (API + staff UI + courier + public `/delivery/{tenantId}`). See [0053](0053-satisfecho-delivery-order-channel.md). Not the same as aggregator integrations below. |
| **Uber Eats interface** | Not started | Aggregator menu sync / orders - see `docs/0031-order-customizations-plan.md` (delivery integrations). Distinct from first-party Satisfecho Delivery. |

**Dedicated issues & phased plan:** Specs (copy-paste titles/bodies), dependency graph, and filing instructions are in **[0050-github-issue-52-split-plan.md](0050-github-issue-52-split-plan.md)**. After creating the GitHub issues, add their numbers in a comment on [#52](https://github.com/satisfecho/pos/issues/52) and optionally add an **Issue** column to the table above.

**Recommendation:** Parent **#52 is CLOSED**. Child issues for leftovers: transfers/WMS [#588](https://github.com/satisfecho/pos/issues/588), Uber Eats [#587](https://github.com/satisfecho/pos/issues/587), orders-history import [#589](https://github.com/satisfecho/pos/issues/589). Offline SW + IndexedDB menu cache (#461) and tables/customers CSV (#467) are shipped. Keep this table updated.

---

## [#53 - Kitchen tickets (time gradients & stations)](https://github.com/satisfecho/pos/issues/53) (CLOSED)

**Intent:** Tickets **change appearance by age** (fresh → orange → red), with **category-aware** expected times (starters vs mains), **priority/claim** by staff, **clear order time** on every ticket, and eventually **station-specific** views (kitchen / bar / grill / cold / desserts).

**Status in product:** **Shipped.** Slices (1)-(5) are done (#450 / `docs/0015-kitchen-display.md`). Tenant timer + expected-prep config via `/tenant/kitchen-display-settings`. Parent **#53 is CLOSED**.

**Dependencies / design:**

- Per-order-item or per-ticket **timestamps** and **expected prep** (category map + product override) are in place.
- Kitchen UI: `docs/0015-kitchen-display.md`, `front` kitchen component + WebSocket.
- **Printing** routes may need separate layouts per station (future).

**Suggested slices:** (1) display placed time + SLA badge - shipped, (2) CSS gradients from elapsed time - shipped, (3) product/category SLA config - shipped, (4) priority flag + API - shipped, (5) filter tickets by station/tag - shipped (kitchen/bar stations).

---

## [#54 - Client satisfaction & post-purchase comms](https://github.com/satisfecho/pos/issues/54) (CLOSED)

**Intent:** Automated **SMS/email** campaigns from triggers; **feedback link** after visit; optional **contact capture**; tie-in to **Google Maps** reviews; loyalty / win-back / special occasions.

**Status in product (partial):** Parent **#54 is CLOSED**. Guest feedback + Google review URL shipped (#325). Manual staff **newsletter** compose/send MVP shipped (#435 / [0079](0079-newsletter.md)). Auto thank-you + Google review email after reservation finished shipped (#462 / [0064](0064-guest-feedback-analytics.md); Settings default off; no guest signup). First **SMS win-back** slice shipped (#592 / [0125](0125-sms-win-back-marketing.md): Twilio SMS, consent, unsubscribe, inactivity trigger). Still open later: birthday SMS, richer segmentation UI, order-paid thank-you trigger.

**Overlap with codebase:**

- Guest feedback and public tenant branding may already cover part of "feedback link"; extend rather than duplicate.
- Newsletter MVP reused tenant SMTP, consent, queue, and open/click tracking; **trigger-based** campaigns and SMS still need new work.
- **Marketing automation** beyond manual send implies: event triggers, SMS gateway, richer unsubscribe/segmentation UI.

**Suggested slices:** (1) feedback URL + optional contact on existing flow - largely shipped, (2) tenant-configurable **Google review** deep link + optional **Google Maps place/directions** link on public book / reservation / feedback pages - largely shipped, (3) outbound email for one trigger (post-visit thank-you + review) - shipped [#462](https://github.com/satisfecho/pos/issues/462), (4) SMS provider + compliance, (5) segmentation / campaigns UI.

**Note:** Google does **not** allow third parties to **post** reviews via API; only to **link** guests to the official “Write a review” / Maps listing flow.

---

## Related

- [#50](https://github.com/satisfecho/pos/issues/50) - order customizations: [0031-order-customizations-plan.md](0031-order-customizations-plan.md)
- [ROADMAP.md](../ROADMAP.md) - high-level product status (refresh cadence documented there)
- [All issues](https://github.com/satisfecho/pos/issues)
