# Hardware printing ADR and runbook (#317)

**Status:** shipped (MVP Phase 1)

## Phase 0 decision (ADR)

| Option | Summary | Decision |
|--------|---------|----------|
| **A** - WebApp Hardware Bridge | Browser → `ws://localhost:8443` → local bridge → printer | Deferred (good for staff-PC-only; no cloud queue) |
| **B** - Browser extension + native host | Extension + Native Messaging | Rejected for MVP (extra install surface) |
| **C** - Headless LAN agent | Staff UI → `POST /print-jobs` → cloud queue → agent poll → ESC/POS `:9100` | **Chosen default** |

**Why C:** Backend already runs outside the restaurant WiFi (`docs/PRINTING.md`). Staff-triggered and automatic kitchen tickets share one authenticated queue. The agent only needs outbound HTTPS. Browser `window.print()` remains the fallback when no agent has heartbeated within 60s.

Option A remains a future enhancement for venues that prefer a local WebSocket bridge without polling.

Out of scope for this slice: cash-drawer kick, ZPL/label printers, per-station ticket split.

## Architecture

```
[Staff Angular] --POST /print-jobs--> [Backend queue] <--poll Bearer token-- [print agent on LAN] --TCP :9100--> [thermal printer]
                     |                                              |
                     +-- if agent offline → window.print() + warning
```

## API

### Staff (JWT / cookie, `order:read` or `settings:update`)

| Method | Path | Notes |
|--------|------|--------|
| `POST` | `/print-jobs` | Body: `job_type` `kitchen`\|`receipt`, optional `order_id`, `printer_role`, `payload` |
| `GET` | `/print-jobs/status` | `{ agent_online, last_seen_at, … }` |
| `GET` | `/print-jobs` | Recent jobs |
| `GET` | `/tenant/print-agents` | List agents (`settings:update`) |
| `POST` | `/tenant/print-agents` | Create; returns `token` **once** |
| `DELETE` | `/tenant/print-agents/{id}` | Revoke |

### Agent (Bearer token or `X-Print-Agent-Token`)

| Method | Path | Notes |
|--------|------|--------|
| `POST` | `/print-agent/heartbeat` | Updates `last_seen_at` |
| `GET` | `/print-agent/jobs` | Claims pending jobs |
| `POST` | `/print-agent/jobs/{id}/complete` | `{ status: done\|failed }` |

Unauthenticated print endpoints are not exposed. Agent routes are SaaS-paywall exempt (own token).

## Install / runbook

1. **Create agent** in Settings → Printing (owner/admin). Copy the one-time token. The Printing tab links to this runbook on GitHub (`docs/0070-hardware-printing.md`).
2. **On a LAN machine** (Pi / staff PC), set env and run. Create the agent first and copy the one-time token. Run `python3 scripts/print-agent/print_agent.py -h` for the same examples.

**Linux / macOS (bash/zsh):**

```bash
# API base: production or local HAProxy
export PRINT_AGENT_API_BASE=https://satisfecho.de/api
# or: export PRINT_AGENT_API_BASE=http://127.0.0.1:4202/api
export PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE
export KITCHEN_PRINTER_HOST=192.168.1.50
# optional bar station (falls back to kitchen host when unset):
# export BAR_PRINTER_HOST=192.168.1.52
export RECEIPT_PRINTER_HOST=192.168.1.51
# optional dry-run (writes tmp/print-agent-last.bin):
export PRINT_AGENT_DRY_RUN=1
python3 scripts/print-agent/print_agent.py
```

**Windows PowerShell:**

```powershell
$env:PRINT_AGENT_API_BASE = 'https://satisfecho.de/api'
# or: $env:PRINT_AGENT_API_BASE = 'http://127.0.0.1:4202/api'
$env:PRINT_AGENT_TOKEN = 'YOUR_TOKEN_HERE'
$env:KITCHEN_PRINTER_HOST = '192.168.1.50'
# optional: $env:BAR_PRINTER_HOST = '192.168.1.52'
$env:RECEIPT_PRINTER_HOST = '192.168.1.51'
$env:PRINT_AGENT_DRY_RUN = '1'
python scripts\print-agent\print_agent.py
```

**Windows cmd.exe:**

```bat
set PRINT_AGENT_API_BASE=https://satisfecho.de/api
set PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE
set KITCHEN_PRINTER_HOST=192.168.1.50
set RECEIPT_PRINTER_HOST=192.168.1.51
set PRINT_AGENT_DRY_RUN=1
python scripts\print-agent\print_agent.py
```

3. On start, the agent prints the resolved **kitchen**, **bar**, and **receipt** targets (host:port and which env var was used). Confirm those match your LAN printers.
4. Confirm **online** in Settings → Printing (`last_seen` within ~60s). The agent heartbeat also reports hosts / model probe into the agent list.
5. In Settings → Printing, set **thermal paper width** (58 mm = 32 columns, 80 mm = 48 columns) and optional **Kitchen ticket layout** (Classic default, or Compact). Use **Test kitchen / bar / receipt** to enqueue sample jobs (`POST /print-jobs/test`).
6. From Orders, **Print invoice / Factura** always opens the **browser** HTML invoice (`window.print()`). If an agent is online, a thermal **receipt** job may also enqueue (#529). Kitchen tickets prefer the agent; if the agent is offline, kitchen falls back to `window.print()` with a bridge-offline warning.
7. If the invoice popup is blocked, the UI shows a clear toast (`ORDERS.PRINT_POPUP_BLOCKED`).

### Why printer IPs are env on the agent (not the cloud DB)

Private LAN addresses (`192.168.x.x`) belong on the machine that can reach the printers. The cloud only stores the agent token and job queue. Keeping hosts in `KITCHEN_PRINTER_HOST` / `RECEIPT_PRINTER_HOST` means:

- Each site / Pi can use different IPs without cloud edits
- DHCP or router changes stay local
- The agent still only needs outbound HTTPS to Satisfecho

A later option can push optional printer targets from Settings into the agent (config on heartbeat). That is not required for MVP and must not replace local overrides.

## Pre-cuenta / guest bill disclaimer (#475)

Non-fiscal guest bills (browser invoice print **without** a VeriFactu fiscal alta, and ESC/POS **receipt** jobs) can show a clear non-invoice disclaimer (Spanish: «Documento no válido como factura»).

| Setting | Behaviour |
|---------|-----------|
| `precuenta_print_disclaimer_mode=auto` (default) | Show when tenant `country_code` or `fiscal_country` is `ES` |
| `on` | Always show on non-fiscal guest / receipt prints |
| `off` | Never show |

Configure under **Settings → Printing**. Fiscal Factura / VeriFactu browser prints keep their own verification block and do **not** use this disclaimer. Kitchen tickets never include it. See also `docs/0017-billing-customers-factura.md`.

### Merge identical items on guest bills (#650)

Guest-facing bills and receipts can print identical lines as **one row** with summed quantity and line total. Identical means the same product, same unit price, and same notes. Notes include customization and modifiers (joined when both are set) on thermal receipts, browser Factura, invoice email HTML, and the customer-portal invoice. Lines stay separate when product, price, or notes differ.

| Setting | Behaviour |
|---------|-----------|
| `receipt_merge_identical_items=true` (default) | Merge identical lines on browser Factura / guest bill, invoice email HTML, customer portal invoice, and thermal **receipt** jobs |
| `false` | Print each order line separately (legacy layout) |

Configure under **Settings → Printing**. Stored order items, tax, and payable totals stay based on the **unmerged** lines. **Kitchen** `job_type` tickets and the browser kitchen fallback keep original line order and do not merge.

### Compact kitchen tickets (#674)

Busy kitchen and bar stations can print a shorter slip. **Classic** remains the default.

| Setting | Behaviour |
|---------|-----------|
| `kitchen_ticket_layout=classic` (default) | Long header: business name, address, tax bits, title, order number, table, customer, printed time, then items |
| `compact` | Station, time, table or order type (dine-in table vs Takeaway / Delivery), item lines, and a short order number. Drops the repeated business/tax header |

Configure under **Settings → Printing → Kitchen ticket layout**. The same choice applies to LAN-agent kitchen and bar jobs (including Settings test kitchen/bar prints) and to the Orders browser kitchen fallback when the agent is offline. Guest bills, Factura, and thermal **receipt** jobs keep their current layouts. Kitchen lines stay unmerged. Ready-made items that skip kitchen tickets stay skipped. Compact lines clip to the tenant paper width (58 mm = 32 columns, 80 mm = 48 columns). Thermal compact rendering needs print agent **1.4.0** or newer (`kitchen_layout` on the job payload). Restart the agent after updating the script.

Kitchen and bar ticket lines print customization, modifiers, and the trimmed item comment (`OrderItem.notes`) when any of those are set, joined with ` · `. Empty comments are omitted. Classic and compact hardware layouts both use that line text. Guest bills and receipts still print customization and modifiers only; comments stay on kitchen and bar slips.

![Settings → Printing with kitchen ticket layout](screenshots/settings-printing.png)

### Printed date/time

Every agent ticket includes a **`Printed: YYYY-MM-DD HH:MM`** line (tenant timezone when configured). Kitchen and bar staff can see when the slip was made under rush.

### Agent version check

The agent reports `AGENT_VERSION` (and a short script SHA) on each heartbeat. The API compares it to `EXPECTED_PRINT_AGENT_VERSION` in `back/app/print_agent_version.py` (must match `scripts/print-agent/print_agent.py`).

If they differ, Settings → Printing shows an update banner with the GitHub script URL, and the agent logs the same hint once. Bump **both** constants when you change the agent.

### Office printers (HP ENVY, etc.) vs thermal

The LAN agent defaults to **ESC/POS** for kitchen/receipt **thermal** printers. An office inkjet (e.g. HP ENVY 5000) on raw `:9100` will:

- Print control bytes as glyphs (☺ is often `0x01` from “bold on”)
- Split one ticket across several A4 pages

**Fix for testing on an office printer:** Settings → Printing → **Printer protocol** → **Plain text**. Restart is not required for the next job (protocol rides on the job payload). For production kitchen tickets, use a real ESC/POS thermal.

### Browser preview vs agent print

Staff UI can show a **browser HTML** preview (logo, CSS tables, proportional fonts). That looks “modern” because Chrome/Edge lay out HTML.

The LAN agent talks to a **thermal receipt printer** on TCP `:9100` with **ESC/POS** (monospace columns, bold/double-size, cut). That is the same class of output restaurants have used for decades. It cannot replay the browser CSS page as HTML.

Other POS systems make thermal tickets look nicer in two ways (see research note `docs/0071-thermal-receipt-layout-research.md`):

1. **Richer ESC/POS** - logo bitmap / NV logo, QR/barcode, better columns (Epson ePOS, CatzPrint-style command lists)
2. **Raster the whole receipt** - render HTML/canvas to a 1-bit image (~576 dots on 80 mm), send `GS v 0` (Clover custom PNG receipts, many “pretty receipt” libraries)

Modern thermals **can** print sharp logos and layouts; they stay black-and-white on a fixed dot grid. Our agent is still mostly text ESC/POS today.

| | Browser / preview | Print agent (today) | Nice thermal (industry) |
|---|-------------------|---------------------|-------------------------|
| Engine | HTML + CSS | ESC/POS text | ESC/POS + graphics and/or full raster |
| Logo | Yes | Not yet | `GS v 0` or NV logo |
| Layout | Flexible | ~32-48 character columns | Columns + optional full-width bitmap |
| Target | A4 / system dialog | 58/80 mm roll | Same roll, higher visual density |

The agent still improves the ticket when possible: business name header, CR+LF (no staircase), centered title, price columns, bold TOTAL. Restart `print_agent.py` after updates.

### Printer model detection

**Off by default.** Raw JetDirect `:9100` is usually write-only. An Epson-style `GS I` inquiry (`PRINT_AGENT_PROBE=1`) can make many printers **print garbage** (blank pages or a single glyph) instead of answering. Do **not** enable probe unless you know the device answers without printing.

Normal start only logs host:port. Live paper checks use **Settings → Printing → Test kitchen / bar / receipt**.

Keep setting `KITCHEN_PRINTER_HOST` / `BAR_PRINTER_HOST` / `RECEIPT_PRINTER_HOST` yourself.

Future options (not MVP): SNMP / mDNS discovery, CUPS queues, or optional Settings fields for model hints.

### Security (who can print)

| Surface | Auth | Notes |
|---------|------|-------|
| `POST /print-jobs` | Staff JWT + `order:read` | Tenant-scoped; rate-limited (~30/min/user); pending-queue cap |
| `POST /print-jobs/test` | Staff JWT + `settings:update` | Stricter 10/min/user |
| `POST /tenant/print-agents` | Staff JWT + `settings:update` | Token shown once; store hash only |
| `/print-agent/*` | Agent Bearer token | Tenant-scoped jobs only; SaaS-exempt path |

There is **no public** enqueue endpoint. An anonymous internet client cannot push tickets to a restaurant printer without a stolen staff session or agent token. Protect agent tokens like passwords; revoke in Settings if leaked. The agent only opens outbound HTTPS + LAN `:9100` (printers are not exposed to the internet by this design).

### Troubleshooting

| Symptom | Check |
|---------|--------|
| Agent never online | Token revoked? Wrong `PRINT_AGENT_API_BASE`? Firewall blocking HTTPS outbound? |
| Jobs stay `pending` | Agent process running? Heartbeat succeeding? |
| TCP print fails | Printer IP/port `:9100`, same LAN as agent; try `PRINT_AGENT_DRY_RUN=1` first |
| Browser dialog still appears | Expected when `agent_online` is false |
| Staircase / skewed text | Old agent binary still running? Update/restart `print_agent.py` (CR+LF fix). Confirm dry-run file uses `\r\n` |
| Blank pages / one glyph on agent start | Old agent with auto `GS I` probe. Update agent (probe off by default). Do not set `PRINT_AGENT_PROBE=1` unless safe for that model. |

See also `docs/PRINTING.md` (design background) and `docs/0015-kitchen-display.md` / `docs/0017-billing-customers-factura.md`.
