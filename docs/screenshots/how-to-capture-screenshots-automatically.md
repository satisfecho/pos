# How to capture screenshots

This document covers automatic (Puppeteer) and manual capture of PNGs stored in [docs/screenshots/](./). For the inventory of files and where each is used, see [README.md](README.md).

## Capturing screenshots automatically

With the app running at `http://127.0.0.1:4202` (or set `BASE_URL`), run:

```bash
# From repo root; uses LOGIN_EMAIL and LOGIN_PASSWORD from .env or environment
LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/capture-screenshots.mjs
# Or: npm run capture-screenshots --prefix front
```

Optional captures (skipped with a clear log line when unset or login fails):

- `PROVIDER_TEST_EMAIL` / `PROVIDER_TEST_PASSWORD` - provider dashboard
- `COURIER_EMAIL` / `COURIER_PASSWORD` (or `COURIER_TEST_*`) - courier portal home
- `PLATFORM_OPERATOR_EMAIL` / `PLATFORM_OPERATOR_PASSWORD` - platform operator dashboard

Public **delivery** and **waitlist** use `TENANT_ID` (default `1`) and need no extra credentials. Runs headless by default; set `HEADLESS=0` to open a visible browser.

### Reports payment method only (#470)

Refresh `reports.png` (full page) and `reports-payment-method.png` (section crop). Uses a ~1 year date range so demo paid legs are visible:

```bash
LOGIN_EMAIL=... LOGIN_PASSWORD=... BASE_URL=http://127.0.0.1:4202 \
  node front/scripts/capture-reports-payment-screenshots.mjs
# Or: npm run capture-reports-payment --prefix front
```

### Waiter floor only (#577)

Refresh `waiter-floor.png` (full hub; also copied to the handbook), plus table detail, overflow/themes, waitlist Seat, and Pay:

```bash
LOGIN_EMAIL=... LOGIN_PASSWORD=... BASE_URL=http://127.0.0.1:14202 \
  node front/scripts/capture-waiter-floor-screenshots.mjs
# Or: npm run capture-waiter-floor --prefix front
```

### MCP / Agents settings only (#495, #538)

Captures Settings → MCP / Agents and redacts `smcp_…` secrets in the DOM before saving:

```bash
LOGIN_EMAIL=... LOGIN_PASSWORD=... BASE_URL=http://127.0.0.1:14202 \
  node front/scripts/capture-mcp-settings-screenshots.mjs
# Or: npm run capture-mcp-settings --prefix front
```

## Framing, margin, and privacy (#556)

Use the same rules for **`docs/screenshots/`** and the public handbook images under **`front/public/manual-usuario/img/`** (and `docs/manual-usuario/img/` when that tree is edited).

| Rule | Detail |
|------|--------|
| **Layout changes** | When UI layout or chrome changes, **re-capture** the related PNGs and update handbook/doc text so readers see the current screen. |
| **Relevant crop** | Prefer the feature panel/section over a full multi-monitor desktop. Include enough chrome to orient the reader (nav/title) when useful. |
| **Margin** | Leave about **24-48px** of padding around the subject so edges and labels are not clipped. Avoid zero-margin crops. |
| **Size** | Target about **1200-1600px** width for full staff pages; section crops may be narrower. Avoid oversized full-page dumps that bury the subject. |
| **Sensitive data** | Prefer the **demo** tenant. Before save: redact or avoid API keys/tokens, real guest emails/phones, tax IDs, card data, private addresses, and production secrets. Blur or replace in the DOM when needed (see MCP capture script for a redaction pattern). |
| **Staff dashboard** | Do not publish a full staff **dashboard** dump with operational guest data (see #441). Prefer focused feature shots. |

## Adding screenshots manually

1. Run the app locally or use a staging / demo instance (not production with live guests).
2. Capture PNG (or WebP), framed per **Framing, margin, and privacy** above (~1200-1600px wide when full page).
3. Save under this folder (docs) and/or **`front/public/manual-usuario/img/`** with the name used by the handbook/doc.
4. Strip or blur sensitive data before commit.
