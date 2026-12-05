---
## Closing summary (TOP)

- **What happened:** Follow-up on #488 for leftover EN/UR mash-ups on the staff dashboard home under Urdu (onboarding checklist + related chrome).
- **What was done:** Translated `ONBOARDING_CHECKLIST.*` and Settings `SETUP_*` in `ur.json` to natural Urdu; verified welcome / What's New already coherent; copy only.
- **What was tested:** Locale parity (`ur` OK), Puppeteer dashboard RTL Urdu onboarding + Open Setup, landing smoke, clean front logs - overall **PASS**.
- **Why closed:** All testing criteria passed.
- **Closed at (UTC):** 2026-12-01 23:08
---

# Fix remaining dashboard Urdu mash-ups (onboarding + home)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/488
- **488**

## Status
- **Implemented:** 2026-12-01T23:06:59Z (UTC)
- Translated full `ONBOARDING_CHECKLIST.*` block in `front/public/i18n/ur.json` to natural Urdu (title, subtitle, Optional, Open Setup, Dismiss, item labels). Brand tokens Stripe / Revolut / SMTP / Google / Satisfecho kept Latin.
- Translated Settings `SETUP_TAB` / `SETUP_TITLE` / `SETUP_SUBTITLE` / `SETUP_LOADING` / `SETUP_SHOW_ON_HOME` / `SETUP_VISIBLE_ON_HOME` (Open Setup surface chrome).
- Verified live UI: `DASHBOARD.WELCOME_TEXT`, `WHATS_NEW_TITLE`, `WHATS_NEW_DESC` already coherent Urdu from prior pass; no further EN filler mid-sentence on those keys.
- Copy only; no checklist / dismiss / payment logic changes.

## Problem / goal
Issue #488 closed after fixing `DASHBOARD.HELP_*`, but a human follow-up (2026-12-01T22:57Z) posted a screenshot of the staff home under Urdu and asked to fix the same class of EN/UR mash-up on that viewport.

Still broken / leftover English on the Urdu dashboard home (matches screenshot + current `ur.json`):

- **`ONBOARDING_CHECKLIST.*`** in `front/public/i18n/ur.json` is still full English (title, subtitle, item labels, Dismiss / Open Setup) - identical to `en.json`.
- Confirm **`DASHBOARD.WHATS_NEW_*`** and **`DASHBOARD.WELCOME_TEXT`** render as coherent Urdu after a hard refresh (prior pass touched these; screenshot still showed mixed "What's …" style copy - verify live UI, not only JSON).
- Optional same-surface: Settings **`SETUP_*`** strings linked from Open Setup if they stay English when opened from the checklist.

Out of scope: rewriting all of `ur.json` (LEGAL, AUTH, etc.). Brand names (Stripe, Revolut, SMTP, WhatsApp, GitHub, Satisfecho) may stay Latin where natural.

Prior closed task: `agents2/tasks/done/2026/12/01/CLOSED-488-20261201-2246-dashboard-need-help-urdu-copy.md` (HELP_* only).

## High-level instructions for coder
- Work on **`development`** only; sync with `./scripts/git-sync-development.sh` before edits.
- Translate **`ONBOARDING_CHECKLIST`** keys in `front/public/i18n/ur.json` to natural Urdu aligned with `en.json` meaning; keep product names where appropriate.
- Re-check dashboard home keys already touched (`WELCOME_TEXT`, `WHATS_NEW_TITLE`, `WHATS_NEW_DESC`) against the live Urdu UI; fix any remaining English filler mid-sentence.
- If Open Setup shows English checklist chrome, translate the matching Settings `SETUP_*` Urdu strings for that surface only.
- Follow `.cursor/rules/angular-ngx-translate.mdc` (locale JSON, no hard-coded UI strings).
- Run `python3 scripts/check-i18n-locale-parity.py` - `ur` must stay OK (`ar` gaps out of scope).
- Smoke: staff login, locale Urdu, `/dashboard` - onboarding card + What's New + welcome read as coherent RTL Urdu; front Docker logs clean; landing smoke OK.
- Do not change checklist logic, dismiss behavior, or payment/setup flows - copy only.

## Testing instructions
1. Confirm `front/public/i18n/ur.json` `ONBOARDING_CHECKLIST.*` is Urdu (not identical to `en.json`): title `ریستوران سیٹ اپ`, Open Setup `سیٹ اپ کھولیں`, Dismiss `ابھی کے لیے چھپائیں`.
2. Confirm Settings `SETUP_TITLE` is `سیٹ اپ چیک لسٹ` (and sibling `SETUP_*` keys are Urdu).
3. Confirm `DASHBOARD.WELCOME_TEXT` / `WHATS_NEW_TITLE` / `WHATS_NEW_DESC` remain coherent Urdu (no `What's new` / `Latest changes` / `Manage your business`).
4. Run `python3 scripts/check-i18n-locale-parity.py` - `ur` must be OK (`ar` gaps out of scope).
5. Sign in as staff on `http://127.0.0.1:14202`. Set language to **Urdu (`ur`)**. Open `/dashboard`.
6. Assert `html[lang=ur]` and `dir=rtl`. Onboarding card (if visible) shows Urdu title/subtitle/actions; What's New + welcome read as RTL Urdu with no English filler phrases from step 3.
7. Click Open Setup and assert Settings setup chrome is Urdu (`سیٹ اپ چیک لسٹ`), not `Setup checklist`.
8. Optional one-off: `BASE_URL=http://127.0.0.1:14202 node tmp/test-dashboard-urdu-onboarding.mjs` via `ghcr.io/puppeteer/puppeteer:24.2.0` with `NODE_PATH=/home/pptruser/node_modules` (coder verified PASS).
9. Smoke: landing version via Puppeteer image against `BASE_URL=http://127.0.0.1:14202` (coder verified RESULT OK for version + demo card).
10. Front Docker logs clean (no TS/NG build errors in the change window).

## Test report

1. **Date/time (UTC):** start 2026-12-01T23:07:17Z, end 2026-12-01T23:08:08Z. Log window: `docker logs --since 40m pos-front`.
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml` (pos-haproxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced). Puppeteer via `ghcr.io/puppeteer/puppeteer:24.2.0` (`NODE_PATH=/home/pptruser/node_modules`, Chrome `/home/pptruser/.cache/puppeteer/chrome/linux-133.0.6943.53/chrome-linux64/chrome`).
3. **What was tested:** Urdu `ONBOARDING_CHECKLIST.*` / Settings `SETUP_*` / `DASHBOARD.WELCOME_TEXT`+`WHATS_NEW_*` in `ur.json`; i18n leaf parity for `ur`; staff login locale Urdu dashboard RTL; Open Setup settings chrome; optional onboarding Puppeteer; landing-version smoke; front build logs.
4. **Results:**
   - ONBOARDING_CHECKLIST Urdu (title / Open Setup / Dismiss match expected): **PASS** - `ur.json` not identical to `en.json`; live UI title `ریستوران سیٹ اپ`, Open Setup `سیٹ اپ کھولیں`, Dismiss `ابھی کے لیے چھپائیں`.
   - Settings SETUP_* Urdu: **PASS** - `SETUP_TITLE=سیٹ اپ چیک لسٹ`; Open Setup navigated to `/settings?section=setup#setup` with Urdu chrome, no `Setup checklist`.
   - DASHBOARD welcome / What's New coherent Urdu: **PASS** - welcome `یہاں سے اپنے کاروبار کے آپریشنز منظم کریں`; What's New title/desc Urdu; no leftover English fragments (`found: []`).
   - i18n parity `ur` OK: **PASS** - `ur OK missing=0 extra=0` (`ar` gaps out of scope; script overall FAIL only due to `ar`).
   - `html[lang=ur]` + `dir=rtl`: **PASS** - Puppeteer evaluate `lang=ur`, `dir=rtl`.
   - Open Setup settings chrome: **PASS** - `hasSetupTitle=true`, `hasEnglishSetupTitle=false`.
   - Optional `tmp/test-dashboard-urdu-onboarding.mjs`: **PASS** - script printed `PASS: dashboard onboarding / What's new Urdu copy is coherent RTL Urdu`.
   - Landing smoke: **PASS** - `RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
   - Front Docker logs clean: **PASS** - no TS/NG/`Application bundle generation failed` in window; last rebuild `Application bundle generation complete` at 2026-12-01T23:06:10.641Z.
5. **Overall:** **PASS**
6. **Product owner feedback:** Staff home under Urdu now shows a coherent RTL onboarding card and What's New instead of EN/UR mash-ups. Open Setup lands on the settings checklist with matching Urdu chrome. Copy-only fix; no checklist behavior change noticed.
7. **URLs tested:**
   1. http://127.0.0.1:14202/api/health
   2. http://127.0.0.1:14202/
   3. http://127.0.0.1:14202/login
   4. http://127.0.0.1:14202/dashboard
   5. http://127.0.0.1:14202/settings?section=setup#setup
   6. http://127.0.0.1:14202/my-shift (landing smoke nav)
   7. http://127.0.0.1:14202/talk
   8. http://127.0.0.1:14202/staff/orders
   9. http://127.0.0.1:14202/tables
   10. http://127.0.0.1:14202/kitchen
   11. http://127.0.0.1:14202/bar
   12. http://127.0.0.1:14202/customers
8. **Relevant log excerpts:**
```
Application bundle generation complete. [0.095 seconds] - 2026-12-01T23:06:10.641Z
Page reload sent to client(s).
```
Puppeteer onboarding excerpt: `"lang":"ur","dir":"rtl","checklistTitle":"ریستوران سیٹ اپ","openSetup":"سیٹ اپ کھولیں","dismiss":"ابھی کے لیے چھپائیں","found":[]` then `SETUP surface: {"hasSetupTitle":true,"hasEnglishSetupTitle":false,"url":"http://127.0.0.1:14202/settings?section=setup#setup"}` / `PASS: dashboard onboarding...`.
