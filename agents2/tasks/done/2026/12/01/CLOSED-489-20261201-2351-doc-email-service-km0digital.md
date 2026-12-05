---
## Closing summary (TOP)

- **What happened:** Docs-only request to add km0digital as an email-sending option in `docs/0005-email-sending-options.md` (#489).
- **What was done:** Documented km0digital (mail.km0digital.com, 587/465) as Option 2 with pointer to `0098`, updated recommendations and `docs/README.md` Email & SMTP index; no runtime SMTP code changes.
- **What was tested:** Tester verified banner/links, km0digital section (host/ports/placeholders), production recommendations, README row, and linked docs - overall **PASS**.
- **Why closed:** All testing criteria passed; feature fully delivered.
- **Closed at (UTC):** 2026-12-01 23:54
---

# DOC: email service - add km0digital to 0005

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/489
- **489**

## Status
- **Implemented:** 2026-12-01T23:53:06Z (UTC)
- Docs-only: `docs/0005-email-sending-options.md` + Email & SMTP index row in `docs/README.md`.

## Problem / goal
Document **km0digital** (domain mailbox SMTP) as an email-sending option in `docs/0005-email-sending-options.md`. The issue asks to add `km0digital.com` to that research/options doc. Ops already use km0digital as primary SMTP with optional Gmail fallback; details live in `docs/0098-smtp-fallback-and-env.md` and are referenced from `docs/0056-gmail-setup.md` / `config.env.example`. `0005` still compares Proton / SendGrid / Resend / Gmail without naming the current primary provider.

Keep `0005` as a **research / options comparison** (existing banner); do not invent a new product backlog or change runtime SMTP code unless the doc edit requires a one-line cross-link only.

## High-level instructions for coder
- Read issue #489 and skim `docs/0005-email-sending-options.md`, `docs/0098-smtp-fallback-and-env.md`, and the Email & SMTP row in `docs/README.md`.
- Add a clear **km0digital** option (host `mail.km0digital.com`, STARTTLS **587** preferred vs SMTPS **465**) into `0005`, with a short pointer to **`docs/0098-smtp-fallback-and-env.md`** for current ops layout (primary + optional `SMTP_FALLBACK_*`).
- Preserve the research banner at the top of `0005`; do not treat this as switching production providers or rewriting `0056`.
- Do **not** paste live passwords, app tokens, or full `config.env` / `.env` values into the doc or commits. Use placeholders only.
- Optionally mention km0digital in the production recommendation section if it still only lists SendGrid/Resend/Gmail, without deleting other research options.
- Work on **`development`**. Docs-only; no `back/` / `front/` changes expected.
- Smoke: confirm links resolve; no need for Puppeteer unless something else is touched.

## What was done
- Banner on `0005` now points at **0098** for current ops (km0digital primary + optional Gmail fallback).
- New **Option 2: Domain mailbox SMTP (km0digital)** with host/port table (587 preferred vs 465), placeholder env, and link to `0098`.
- Gmail/Outlook and self-hosted renumbered to Options 3 and 4; Gmail noted as optional fallback.
- Production recommendation, cost table, decision matrix, Phase 2 env sample, and final recommendation updated to name km0digital without removing other research options.
- `docs/README.md` Email & SMTP row for `0005` lists km0digital and links **0098**.

## Testing instructions

1. Open `docs/0005-email-sending-options.md` and confirm the top banner still says research/options only, and links to `0098`, `0056`, and `0030` resolve.
2. Confirm a dedicated **km0digital** section exists with `mail.km0digital.com`, preferred port **587**, and SMTPS **465** called out; placeholders only (no live secrets).
3. Confirm production / final recommendation sections mention km0digital as current ops primary and still list SendGrid/Resend/Proton as research alternatives.
4. Confirm `docs/README.md` Email & SMTP table row for `0005` mentions km0digital and links to `0098`.
5. Optional: `test -f docs/0098-smtp-fallback-and-env.md && test -f docs/0056-gmail-setup.md` from repo root.

## Test report

1. **Date/time (UTC):** 2026-12-01T23:53:34Z start - 2026-12-01T23:53:44Z end. Log window N/A for docs-only (no app UI change).
2. **Environment:** branch `development` (synced via `./scripts/git-sync-development.sh`); local compose up (`pos-back`, `pos-front`, `pos-haproxy`, `pos-postgres`, `pos-redis`); docs verification from repo root; **BASE_URL** N/A (no browser).
3. **What was tested:** Testing instructions 1-5 for #489 - banner/links on `docs/0005-email-sending-options.md`, km0digital Option 2 (host/ports/placeholders), production/final recommendations, `docs/README.md` Email & SMTP row, linked file existence.
4. **Results:**
   - Banner still research/options only; links to `0098`, `0056`, `0030` - **PASS** (banner line 3; `test -f` for all three targets OK).
   - Dedicated km0digital Option 2 with `mail.km0digital.com`, preferred **587**, SMTPS **465**; placeholders only - **PASS** (lines 120-143; `SMTP_PASSWORD=<mailbox_app_password>`; no live secrets found).
   - Production / final recommendation name km0digital as current ops primary; SendGrid/Resend/Proton remain research alternatives - **PASS** (lines 211-227, 411-413; cost table includes km0digital + vendors).
   - `docs/README.md` Email & SMTP row for `0005` mentions km0digital and links `0098` - **PASS** (README line 62).
   - Optional linked files exist - **PASS** (`0098`, `0056`, `0030` all present).
5. **Overall:** **PASS**
6. **Product owner feedback:** Docs now match how ops actually send mail (km0digital primary + optional Gmail fallback) without turning the research doc into a shipping backlog. Readers can find host/port and the pointer to 0098 quickly. No product code risk; safe to close.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts:** N/A - docs-only verification; no front/back log evidence required.
