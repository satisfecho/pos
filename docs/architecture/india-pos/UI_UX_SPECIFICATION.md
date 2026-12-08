# India POS - UI and UX Specification

**Status:** Phase 1 design baseline. No UI changed in this phase.
**Companion:** `PRODUCT_REQUIREMENTS.md`, `adr/ADR-0005-branding-centralization.md`, `adr/ADR-0010-locale-strategy.md`

---

## 1. Current state (verified)

| Area | Current implementation | Coupling problem |
|------|------------------------|------------------|
| Product name and metadata | Hard-coded in `front/src/index.html`: title, description, Open Graph, JSON-LD, canonical URL | Every page carries upstream identity |
| Brand strings | Approximately 192 references in `front/src`, approximately 142 in `back/app` | Mass rename is risky and was forbidden in Phase 1 |
| Colour tokens | `front/src/styles.scss` defines CSS custom properties | Good foundation, single place |
| Typography | `Inter` loaded from Google Fonts CDN | Fails on an isolated LAN; external dependency |
| Icons and favicon | `/favicon.svg` with environment-dependent colour switching | Hard-coded asset path and comments about environments |
| Navigation | Shared sidebar plus mobile header | Labels from i18n, structure fixed |
| Routes | 93 route entries in `front/src/app/app.routes.ts` | Marketing, SaaS, platform routes always present |
| i18n | `TranslateHttpLoader` from `/i18n/`, 10 bundles, `en` and `hi` present, no `mr` | Marathi missing; locale list includes unsold languages |
| Staff home | `Tenant.staff_home_mode`: `dashboard`, `tables_canvas`, `waiter_floor` | Good configurable entry point |
| Responsive | Breakpoint mixins in `front/src/styles/breakpoints` | Good foundation |
| RTL | `front/src/styles/rtl` and RTL language list | Keep for `ur` and `ar`, not used in India |

### 1.1 Existing token values

```
--color-bg: #FAF9F7
--color-surface: #FFFFFF
--color-primary: #D35233
--color-on-primary: #FFFFFF
--color-text: #1C1917
--color-text-muted: #78716C
--color-border: #E7E5E4
--color-success: #16A34A
--color-warning: #F59E0B
--color-error: #DC2626
--font-sans: 'Inter', system-ui, -apple-system, sans-serif
--radius-sm: 6px, --radius-md: 10px, --radius-lg: 16px
--space-1..8: 4, 8, 12, 16, 24, 32, 48 px
```

These are retained. The India brand layer overrides values, it does not replace the token names.

---

## 2. Branding strategy

### 2.1 One configuration source

A single module, for example `front/src/app/brand/brand.config.ts`, exports:

```ts
export interface BrandConfig {
  productName: string;
  shortName: string;
  tagline: string;
  supportEmail: string;
  websiteUrl: string;
  sourceCodeUrl: string;
  logo: { light: string; dark: string; mark: string };
  favicon: string;
  palette: { primary: string; primaryHover?: string; accent?: string };
  typography: { latin: string; devanagari: string };
  legal: { entity: string; jurisdiction: string };
  features: { marketingSite: boolean; saasSignup: boolean; platformPortal: boolean };
}
```

Consumers:

| Consumer | How it reads the config |
|----------|-------------------------|
| `index.html` | Build step injects title, meta, favicon, and JSON-LD from the config; or a small runtime script reads `/brand.json` |
| `BrandService` | Sets document title, meta tags, favicon, and theme variables at runtime |
| Sidebar and login | Product name and logo from the service |
| Footer | Source code link and legal entity |
| Router | Feature flags hide marketing, signup, and platform routes |
| Installer | Generates `/brand.json` from the build so an operator can override without rebuilding |

Decision: support **both** build-time injection and a runtime `/brand.json` override. Runtime override lets a reseller or restaurant group apply its own identity without a rebuild, while the build default keeps the product coherent.

#### 2.1.1 Placeholder values until UQ-01 and UQ-02 close

The final product name and palette (UQ-01) and the Devanagari font redistribution licence (UQ-02) are not decided. Until they are:

- The build ships a **development placeholder** identity: display name `India POS`, the existing token palette, and the system font stack. The placeholder is marked as such in the config file and in `/brand.json` (`status: "development-placeholder"`), and in the milestone report.
- No invented logo, palette, or wordmark is committed. Text-only branding (product name in the sidebar and login) is used.
- No font binary is bundled. The system stack (`system-ui`, `-apple-system`, `Segoe UI`, `Roboto`, `Noto Sans`, `Nirmala UI`, `Mangal`) renders Latin and Devanagari offline with no licence question. Self-hosted fonts are added only when UQ-02 produces a verified redistribution licence; the `@font-face` slot and `typography.devanagari` field exist from M1 so the swap needs no interface change.
- Replacing the placeholder is a configuration change, not a code change, once UQ-01 and UQ-02 are answered.

Runtime values are validated and treated as data, never as executable content: no HTML, no inline event handlers, no `javascript:` URLs, and colour values must match a strict CSS colour pattern before they are written to a custom property.

### 2.2 Logo and icons

| Asset | Requirement |
|-------|-------------|
| Primary logo | SVG, horizontal, light and dark variants |
| Mark | Square SVG for favicon and app icon |
| Favicon | 32 and 180 px, plus SVG |
| Apple touch icon | 180 px PNG |
| OG image | 1200 by 630 PNG, brand neutral |
| Tenant logo | Existing upload path `uploads/{tenant_id}/logo/`, shown on public pages and receipts |

No upstream logo remains visible in the India build. Tenant logo and product logo are distinct: product logo in chrome, tenant logo on guest-facing and printed documents.

### 2.3 Typography

| Script | Font | Weights | Loading |
|--------|------|---------|---------|
| Latin (M1) | System stack, no bundled binary | n/a | Local, always available |
| Devanagari (M1) | System stack, no bundled binary | n/a | Local, always available |
| Latin (after UQ-02) | A licensed self-hosted WOFF2 | 400, 500, 600, 700 | `front/public/fonts/` |
| Devanagari (after UQ-02) | A licensed self-hosted WOFF2 | 400, 500, 600, 700 | `front/public/fonts/`, subset if feasible |
| Fallback | `system-ui`, `-apple-system`, `Segoe UI`, `Roboto`, `Noto Sans`, `Nirmala UI`, `Mangal`, `sans-serif` | | Always available |

**Required change:** remove the Google Fonts `@import` from `front/src/styles.scss`. An isolated LAN cannot reach `fonts.googleapis.com`, and the current import also leaks a request to a third party. M1 removes the import and uses the system stack; no font binary is bundled until UQ-02 is answered with a verified redistribution licence. When a licensed font is approved, declare `@font-face` with `font-display: swap` under `front/public/fonts/` and point `typography.devanagari` at it.

Font stack for Devanagari:

```css
--font-devanagari: 'Noto Sans Devanagari', 'Nirmala UI', 'Mangal', system-ui, sans-serif;
```

Applied automatically through `:lang(hi)` and `:lang(mr)` selectors, so no component needs to know the language.

### 2.4 Colour tokens

Keep the existing token names and add semantic tokens required by India billing:

| Token | Purpose |
|-------|---------|
| `--color-primary` | Brand action colour |
| `--color-primary-hover` | Derived, as today |
| `--color-primary-light` | Subtle fill |
| `--color-accent` | Optional secondary brand colour |
| `--color-success` | Settled, paid |
| `--color-warning` | Pending, offline |
| `--color-error` | Failed, void, over-due |
| `--color-info` | Informational |
| `--color-tax` | Reserved for tax lines in bills, must meet contrast |
| `--color-surface-raised` | Modals and cards |
| `--color-focus-ring` | Visible focus, minimum 3:1 against adjacent colours |

Contrast rules: body text at least 4.5:1, large text and UI boundaries at least 3:1. The existing palette is checked; any new brand palette must be verified before adoption. `--color-on-primary` must be recomputed if the primary colour changes.

### 2.5 Navigation

| Group | Items | Visibility |
|-------|-------|------------|
| Sell | Tables, Billing, Takeaway, Orders | All staff with order permissions |
| Kitchen | KDS, Stations | Kitchen and manager |
| Manage | Products, Inventory, Customers | Manager and owner |
| Analyse | Reports, GST, Day close | Accountant, manager, owner |
| Configure | Settings, Printers, Payments, Staff | Owner and admin |

Rules:

1. Navigation is permission-driven, not role-name-driven, using the existing permission set.
2. Marketing, pricing, signup, and platform items are hidden when `features.marketingSite` and `features.saasSignup` are false.
3. The active group is remembered per user.
4. On a phone, navigation collapses to a bottom bar with the four most used items and a More sheet.
5. Keyboard shortcut hints are shown on hover for desktop.

---

## 3. Screen specifications

Each screen lists purpose, layout, key states, and data. These are specifications, not implementations.

### 3.1 Login

| Aspect | Specification |
|--------|---------------|
| Purpose | Staff sign-in on a LAN terminal |
| Layout | Centred card, product mark, restaurant name, email and password, language selector, offline indicator |
| States | Default, invalid credentials, locked out, server unreachable, offline with cached session |
| Must show | Product name, restaurant name, version and commit hash |
| Must not show | Signup link, marketing navigation, social login unless configured |
| Accessibility | Labels, autocomplete attributes, error announced, focus on first field |

### 3.2 Dashboard

| Aspect | Specification |
|--------|---------------|
| Purpose | Shift overview and entry point |
| Layout | Top row: today sales, orders, average ticket, tax collected. Second row: open tables, pending payments, low stock, offline status. Third row: recent orders, quick actions |
| States | Normal, offline, day closed, no data |
| Money format | Indian grouping, rupee symbol, paise hidden unless non-zero |
| Actions | New order, open day close, print Z report, view GST summary |

### 3.3 Billing terminal (primary workflow)

| Aspect | Specification |
|--------|---------------|
| Purpose | Take order, settle, print |
| Layout | Three regions: category and product grid on the left, current ticket on the right, action bar at the bottom |
| Ticket | Line items with quantity stepper, modifiers, notes, line total, tax indicator |
| Totals | Subtotal, discount, taxable value, CGST, SGST or IGST, cess, round off, total |
| Actions | Send to kitchen, hold, split, discount, settle, print, void |
| Payment modal | Method selector (cash, UPI, card terminal, online), amount, tip, payer label, change due for cash |
| States | Empty ticket, unsent changes, sent, partially paid, paid, offline, printer offline |
| Constraints | Touch targets at least 44 px, no hover-only actions, numeric keypad for amount |
| Failure | If GST profile missing, block settle and list offending products with a link to fix |

Wireframe description:

```
+--------------------------------------------------------------+
| Header: table or takeaway | covers | staff | offline badge    |
+----------------------------+---------------------------------+
| Search                     | Ticket                          |
| [category tabs]            | 2 x Paneer Tikka      520.00    |
| [product grid]             | 1 x Masala Chai        60.00    |
|                            | ------------------------------- |
|                            | Subtotal              580.00    |
|                            | CGST 2.5%              14.50    |
|                            | SGST 2.5%              14.50    |
|                            | Total                 609.00    |
+----------------------------+---------------------------------+
| [Send] [Hold] [Split] [Discount]        [Settle 609.00]     |
+--------------------------------------------------------------+
```

### 3.4 Settlement and payment

| Aspect | Specification |
|--------|---------------|
| Purpose | Collect money and issue the document |
| Layout | Modal with amount due prominent, method tabs, amount entry, tip, reference field, confirm |
| Methods | Cash, UPI, card terminal, online checkout, split |
| States | Idle, waiting for provider, captured, failed, pending webhook, offline disabled |
| Rules | Amount prefilled and editable only within allowed split logic; server revalidates |
| Confirmation | Shows invoice number and print button on success |
| Failure | Clear reason, retry, or switch method; never a silent spinner |

### 3.5 GST invoice preview and print

| Aspect | Specification |
|--------|---------------|
| Purpose | Show exactly what will print and what was issued |
| Layout | Paper-like preview at 80 mm proportions, with zoom for 58 mm |
| Content | Restaurant legal name, address, GSTIN, invoice number and date, place of supply, HSN, quantity, taxable value, CGST, SGST or IGST, cess, round off, total, payment summary, QR if required |
| Actions | Print, reprint, email if configured, download PDF |
| Rules | Issued documents are read-only; a correction links to a credit note |
| Persisted states | `issued`, `cancelled` |
| Derived states | `printed` (print history), `credited` (linked credit notes). There is no `amended` state |
| Display labels | `Draft` (in-memory, not yet issued), `Issued`, `Reprinted`, `Cancelled`, `Credit note issued (₹X)` |

### 3.6 Tables and floor

| Aspect | Specification |
|--------|---------------|
| Purpose | See table state and open tickets |
| Layout | Floor plan canvas with table shapes, status colour, covers, elapsed time, amount |
| States | Free, occupied, bill requested, reserved, cleaning, offline |
| Interactions | Tap to open ticket, long press for actions, drag only in edit mode |
| Accessibility | A list view alternative with the same actions |

### 3.7 Kitchen display

| Aspect | Specification |
|--------|---------------|
| Purpose | Prepare orders |
| Layout | Columns or grid by station, ticket cards ordered by age, colour thresholds |
| Content | Table or takeaway label, item, quantity, modifiers, notes, elapsed timer |
| Actions | Start, ready, recall, bump, reprint |
| States | New, preparing, ready, delayed, offline |
| Rules | No prices on KDS; large type; high contrast; works on a wall-mounted screen |

### 3.8 Inventory

| Aspect | Specification |
|--------|---------------|
| Purpose | Track stock and reorder |
| Layout | Table with filters, low-stock banner, movement drawer per item |
| Content | Item, unit, on hand, reorder level, last movement, value |
| Actions | Receive, adjust with reason, count, export |
| States | Normal, low stock, out of stock, sync pending |

### 3.9 Reports

| Aspect | Specification |
|--------|---------------|
| Purpose | Sales, tax, payments, operations |
| Layout | Report list, date range, filters, chart plus table, export |
| Required reports | Sales summary, payment method, rate-wise GST, HSN summary, invoice register, credit notes, day close, discounts, voids |
| States | Loading, empty, error, exported |
| Rules | Past periods are stable and reproducible |

### 3.10 Settings

| Aspect | Specification |
|--------|---------------|
| Purpose | Configure the restaurant |
| Groups | Business profile, GST, Taxes, Products, Printers, Payments, Staff, Languages, Backup, Devices, About |
| Rules | Destructive changes require confirmation and are audited; secret fields are write-only and masked |
| States | Saved, validation error, requires restart, requires owner |

### 3.11 Onboarding wizard

| Step | Content |
|------|---------|
| 1 | Welcome and language |
| 2 | Restaurant identity, address, state |
| 3 | GST registration and rates |
| 4 | Owner account and 2FA prompt |
| 5 | Printers and test print |
| 6 | Payments or cash-only acknowledgement |
| 7 | Backup target and first backup |
| 8 | Readiness check and go live |

Rules: resumable, progress saved, no step skippable if it is a legal or security prerequisite, exit returns to the same step.

### 3.12 Day close

| Aspect | Specification |
|--------|---------------|
| Purpose | Close the business day |
| Layout | Summary by payment method, tax summary, cash expected, cash counted, variance, unresolved items |
| Actions | Count cash, record variance reason, close, print Z report |
| Rules | Blocks on unresolved payment variance unless an owner override with reason is recorded |

### 3.13 System states and banners

| State | Banner |
|-------|--------|
| WAN down | Amber: "Internet unavailable. Online payments disabled. Billing continues." |
| Server unreachable | Red: "Cannot reach the POS server. Sales are queued locally." |
| Printer offline | Amber with printer name and retry |
| Backup stale | Amber: "Last backup was N hours ago." |
| Clock drift | Amber: "Server time differs from network time by N seconds." |
| Update available | Informational, only when the operator checks |

Banners are dismissible only for informational states. Safety states persist until resolved.

---

## 4. Responsive behaviour

| Breakpoint | Target | Layout |
|------------|--------|--------|
| Phone | Under 640 px | Single column, bottom navigation, full-screen ticket drawer, large keypad |
| Tablet portrait | 640 to 900 px | Two columns, collapsible sidebar, product grid three across |
| Tablet landscape | 900 to 1200 px | Three regions, persistent ticket panel |
| Desktop | Above 1200 px | Full layout, sidebar expanded, grid up to five across |
| KDS wall | 1080p or larger | Card grid, no scrolling for the active queue |

Use the existing breakpoint mixins. Do not introduce new breakpoints without a reason recorded in the design notes.

---

## 5. Hindi and Marathi typography

| Concern | Rule |
|---------|------|
| Font | Noto Sans Devanagari, self-hosted |
| Line height | 1.65 to 1.8 for body, 1.4 for headings |
| Letter spacing | 0 for Devanagari; never apply tracking intended for Latin |
| Text transform | Never uppercase Devanagari; no `text-transform` on translated strings |
| Truncation | Avoid single-line ellipsis on labels; allow two lines |
| Numerals | Use Latin digits for money and quantities for scanning speed; keep grouping Indian |
| Currency | `₹` before the amount, no space in compact contexts, for example `₹1,23,456.78` |
| Mixed script | Keep product names as entered; do not transliterate automatically |
| Line breaking | Use `word-break: normal`; avoid breaking within conjuncts |
| Print | Confirm the printer code page supports Devanagari, or print English fallback with a visible note |
| Input | Support Devanagari keyboard input; do not force transliteration |

Marathi specifics: same font family, check that `ळ` and `ऱ` render, and verify common menu words during translation review. Do not machine-translate the pilot catalogue without a native review.

### 5.1 Marathi acceptance states

Marathi has three separate acceptance states. They are not interchangeable, and an unreviewed bundle is never described as production-ready.

| State | Scope | Pass condition | Evidence |
|-------|-------|----------------|----------|
| MR-1 Technical completeness | Bundle and plumbing | `mr.json` exists, key set is exactly equal to `en.json`, locale `mr-IN` registered, selector lists Marathi, frontend build clean | `scripts/check-i18n-locale-parity.py` output and build log |
| MR-2 Human translation review | Copy quality | A native Marathi reviewer signs off the agreed pilot screens; corrections applied; reviewer and date recorded | Signed review checklist per screen |
| MR-3 Pilot release approval | Release decision | Product owner approves releasing the Marathi surface for the pilot | Recorded approval in the pilot sign-off |

Rules:

- MR-1 is required for M2. It is a technical check, not a quality claim.
- MR-2 is required before Marathi is shown to a pilot user without a "preview" label.
- MR-3 is required before Marathi is counted as a supported pilot language.
- If MR-2 or MR-3 is not met, the pilot launches with English and Hindi, and Marathi is either hidden or labelled "preview (unreviewed)". The bundle still ships so the review can happen without a code change.


---

## 6. Accessibility

| Requirement | Target |
|-------------|--------|
| Contrast | WCAG 2.1 AA |
| Keyboard | Every action reachable, logical order, no traps |
| Focus | Visible ring on all interactive elements |
| Touch | Minimum 44 by 44 px for primary actions |
| Labels | Every input labelled; icon buttons have accessible names |
| Errors | Announced and associated with the field |
| Motion | Respect `prefers-reduced-motion` |
| Language | `html lang` updates with the selected language |
| Zoom | Usable at 200 percent without loss of function |
| KDS | High contrast mode available for bright kitchens |
| Screen reader | Ticket totals and tax lines read in a sensible order |

Accessibility is not optional for billing: a cashier working quickly must never lose focus or tab order.

---

## 7. Content and language rules

1. All user-facing strings go through i18n. No hard-coded English in new components.
2. Money and dates are formatted through a single locale-aware service, not string concatenation.
3. Errors say what happened and what to do, not internal codes.
4. Tax labels use the legal component names: CGST, SGST, IGST, Cess.
5. Avoid abbreviations that do not translate, such as "Qty" where "Quantity" fits.
6. The language selector lists only `English`, `हिन्दी`, `मराठी` in the India build. Marathi is labelled "preview" until MR-2 and MR-3 in section 5.1 are met.

---

## 8. Deliverables for the UI milestone

| Deliverable | Acceptance |
|-------------|------------|
| Brand config module and runtime override | Product name, logo, favicon, and metadata change from one file |
| Self-hosted fonts | No request to an external font host at runtime |
| Marathi bundle | MR-1 complete (registered, selectable, exact key parity); MR-2 and MR-3 recorded before it is called supported |
| India billing screen | Shows GST components and blocks on missing profile |
| Invoice preview | Matches printed output |
| Onboarding wizard | Completes on an isolated LAN |
| Accessibility pass | Documented audit with no critical issues |
| Screenshot set | Login, dashboard, billing, payment, invoice, KDS, tables, inventory, reports, settings, onboarding |

No screen in this document is implemented in Phase 1. This is the contract for the UI milestone.

---

## 9. Open UI questions

| ID | Question | Blocks |
|----|----------|--------|
| UQ-01 | What is the final product name and brand palette? | Brand config values. **Open.** M1 ships the marked development placeholder `India POS` with the existing palette |
| UQ-02 | Which Devanagari font license is acceptable for redistribution? | Font bundling. **Open.** M1 bundles no font and uses the system stack |
| UQ-03 | Is a light and dark theme required for KDS? | KDS design |
| UQ-04 | Should the customer display show GST breakup? | Guest display |
| UQ-05 | Which printer models and code pages are certified for Devanagari? | Print layout |
| UQ-06 | Is a tablet-first or desktop-first billing layout preferred by pilot staff? | Billing layout |
