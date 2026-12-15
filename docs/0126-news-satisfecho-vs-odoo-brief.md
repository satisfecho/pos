# News brief: Satisfecho POS vs Odoo (and related topics)

**Date:** 2026-12-14  
**Audience:** Public `/news` marketing posts (English body under `front/public/news/`).  
**Sources:** Product README / features; industry framing for ERP POS vs standalone hospitality POS (e.g. standalone till vs POS-inside-ERP).

**Published:** `front/public/news/2026-12-14-satisfecho-pos-and-odoo.md` (2026-12-14). This file stays the editorial brief for follow-ups.

Do not invent claims about similar solutions without a current public source check at publish time.

**Copy rules:** ASCII hyphens only (no em dash / en dash). Prefer **similar solution** (or name the product). Do not use **competitor**.

## Goal of a comparison post

Help a restaurant owner answer: **Do I need a hospitality-first POS, or a full ERP with a till?**  
Stay fair. Odoo is a strong ERP. Satisfecho wins on restaurant day-of-service depth and time-to-value for hospitality workflows that already live in this product.

## Core framing (use this angle)

| Lens | Satisfecho POS | Odoo (typical restaurant use) |
|------|----------------|-------------------------------|
| Product type | Restaurant operations stack (floor, kitchen, guests, delivery) | Modular ERP; POS is one app among many |
| Best fit | Hospitality speed: tables, waiter floor, KDS, book/waitlist, QR menu, delivery/courier, restaurant stock + alerts | One database for sales + company warehouses + purchase + accounting across the firm |
| Time to useful | Start with one feature (QR menu, book, or full POS) | Project: apps, config, often implementer |
| Data story | Self-hosted / multi-tenant restaurant SaaS; tenant-scoped ops | Shared ERP database across departments |
| Back office | Restaurant inventory, suppliers, reports, Factura/VeriFactu paths as shipped | Broad finance, multi-warehouse, manufacturing-style BOMs when configured |

**One-line thesis:** Choose **Satisfecho** when the bottleneck is service, guests, and day-to-day restaurant stock. Choose **Odoo** when the bottleneck is company-wide warehouses, purchasing, and accounting in one system (Satisfecho already ships restaurant inventory and low-stock alerts).

## When Satisfecho POS is the better fit

- Single venue or a small group that lives in floor + kitchen + guests every shift.
- Need **waiter floor**, table canvas, course pacing, kitchen/bar stations, public **book** / **waitlist**, QR menu, Satisfecho Delivery / courier without an ERP project.
- Want to go live fast: QR menu only, reservations only, then add POS modules in Settings.
- Prefer hospitality UX over configuring many Odoo apps.
- Spain / EU restaurant fiscal and guest flows that already match shipped product (e.g. Factura, VeriFactu path, multi-language guest UI).
- Self-host or hosted Satisfecho without adopting a full ERP stack.

## When Odoo is the better fit

- POS must post into the **same** books, warehouses, and purchase workflows as the rest of the company.
- Multi-entity or multi-warehouse retail + restaurant mix where ERP is already the system of record.
- Heavy recipe costing / manufacturing-style BOMs and company purchasing already planned on Odoo.
- In-house Odoo team or partner budget for implementation and upgrades.
- Need many non-hospitality modules (HR, projects, manufacturing) in one vendor suite.

## Honest middle ground (good for trust)

- Many groups run a **hospitality POS** for service and export or integrate into accounting/ERP later.
- Hybrid is valid: Satisfecho for FOH/BOH restaurant ops; Odoo (or another ERP) for corporate finance if that split is clear.
- Do not claim Satisfecho replaces full ERP accounting. Do not claim Odoo cannot run a restaurant till.

## Suggested comparison article outline

1. Hook: "ERP till vs restaurant POS - pick the pain you feel tonight."
2. Two product types (standalone hospitality stack vs POS-inside-ERP).
3. Decision table (5-7 rows: go-live speed, floor/KDS, reservations/delivery, inventory depth, accounting, multi-site ERP, cost of change).
4. "Choose Satisfecho if…" / "Choose Odoo if…" (short bullets).
5. Soft CTA: try demo / start with QR menu or `/book` (link `satisfecho.de`).

Tone: helpful buyer guide, not attack piece. ASCII hyphens only in markdown.

## Word count guidance

Current `/news` posts are roughly **230-400 words**. For a comparison piece:

| Format | Words | When |
|--------|-------|------|
| Short news / digest style (match current blog) | **350-500** | Default for `/news`; skimmable on mobile |
| Decision guide (recommended for vs Odoo) | **700-1000** | One table + two "when" lists + CTA |
| Long pillar (SEO) | **1200-1800** | Only if you expand to migration, cost of ownership, and FAQ; split into 2 posts if needed |

**Recommendation for first publish:** aim **800 words** (±100). Enough for a fair table and clear "when". Short enough to match the existing news voice.

SEO description in `index.json`: keep under ~155 characters. Summary: 1-2 sentences.

## Other news ideas (Satisfecho-led, not only vs Odoo)

1. **Start with one feature** - QR menu free path, then reservations, then full POS (matches README story).
2. **Waiter floor as service hub** - day-of-service without leaving the map (build on recent CHANGELOG).
3. **Guest journey in one stack** - book, waitlist, QR order, pay, feedback.
4. **Satisfecho Delivery + courier** - own channel without marketplace lock-in narrative.
5. **Kitchen / bar stations + course pacing** - prep clarity for busy services.
6. **Spain fiscal path** - Factura / VeriFactu at a high level (no credential detail).
7. **Self-host vs hosted** - control of data for operators who care.
8. **Restaurant groups** - multi-location catalog/billing share without full ERP.
9. **Passkeys for staff** - faster, safer sign-in on shared devices.
10. **"ERP later" path** - use Satisfecho now; export reports; add ERP when accounting complexity justifies it (pairs with the Odoo piece).
11. **Vs generic retail POS** - why restaurant needs tables, courses, KDS, no-shows - not only SKUs.
12. **Weekly shipping digest** - keep agent 013 cadence; comparison posts are human/editorial extras.

## Publish checklist (when you write the real post)

1. Sync `development`; add `front/public/news/<slug>.md` + `index.json` entry (newest first).
2. Add URL to `front/public/sitemap.xml`.
3. Follow `docs/0109-public-news-blog.md` (English, no PII, no secrets).
4. Smoke: `npm run test:news --prefix front` with app up.
5. Re-check any Odoo feature claims against current Odoo docs before publish.

## Related docs

- `docs/0109-public-news-blog.md` - news mechanics
- `agents2/013-weekly-blog.md` - weekly CHANGELOG digests (separate from editorial comparison posts)
- README Features / "Start with one feature"
