---
## Closing summary (TOP)

- **What happened:** Dashboard Need help? under Urdu showed English/Urdu mash-ups that broke RTL readability.
- **What was done:** Updated `DASHBOARD.HELP_*` (and a few same-surface leftovers) in `front/public/i18n/ur.json` to natural Urdu aligned with issue #488.
- **What was tested:** Locale string match, `ur` i18n parity OK, Puppeteer RTL dashboard help PASS, landing smoke PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-01 22:51
---

# Fix dashboard Need help? Urdu copy (mixed EN/UR)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/488
- **488**

## Status
- **Implemented:** 2026-12-01T22:50:00Z (UTC)
- Fixed `DASHBOARD.HELP_TITLE` / `HELP_DESC` / `HELP_INVITE` in `front/public/i18n/ur.json` using the issue's suggested natural Urdu.
- Light same-surface cleanup: `WELCOME_TEXT`, `WHATS_NEW_TITLE`, `WHATS_NEW_DESC`, `MY_SHIFT_OVERTIME` (clear EN leftovers on the dashboard). Left broader `ur.json` mash-ups (LEGAL docs, AUTH, etc.) untouched.

## Problem / goal
Staff dashboard **Need help?** block under locale **Urdu (`ur`)** shows broken copy: `DASHBOARD.HELP_DESC` and `HELP_INVITE` are English/Urdu mash-ups, so RTL layout shows English fragments mid-sentence. Title/button keys are mostly fine; WhatsApp labels can stay as brand + names.

Fix the Urdu strings so the help block reads as natural Urdu (issue suggests starting translations). Optionally scan other `ur.json` strings for the same leftover-English pattern; the reported surface is the dashboard help block.

Acceptance on the issue: coherent `HELP_DESC` / `HELP_INVITE`, no English filler mid-sentence in RTL, and `scripts/check-i18n-locale-parity.py` still passes.

## High-level instructions for coder
- Work on **`development`** only; sync before edits.
- Update Urdu keys under `DASHBOARD` in `front/public/i18n/ur.json` (`HELP_TITLE`, `HELP_DESC`, `HELP_INVITE` as needed). Prefer the issue's suggested Urdu as a starting point; keep meaning aligned with `en.json`.
- Follow `.cursor/rules/angular-ngx-translate.mdc` (no hard-coded user-facing strings; edit locale JSON, not TS copy).
- Light scan of other `ur.json` values for the same EN leftovers; fix only clear mash-ups, do not rewrite the whole locale file.
- Run locale parity (`scripts/check-i18n-locale-parity.py` or the project's documented i18n check) and confirm front build logs are clean after the change.
- Smoke: sign in, set language to Urdu, open dashboard **Need help?** and confirm readable RTL Urdu with no English filler words in the description/invite lines.
- Do not invent new help flows or change GitHub/WhatsApp link behavior.

## Testing instructions
1. Confirm `front/public/i18n/ur.json` `DASHBOARD.HELP_TITLE` / `HELP_DESC` / `HELP_INVITE` match the natural Urdu from issue #488 (no `We're` / `idea` / `discussion` / `enhancements` / `we'd`).
2. Run `python3 scripts/check-i18n-locale-parity.py` - `ur` must be OK (overall script may still FAIL on pre-existing `ar` missing keys; that is out of scope).
3. Sign in as staff on `http://127.0.0.1:14202` (or local HAProxy port). Set language to **Urdu (`ur`)**. Open `/dashboard` and scroll to **Need help?** (`.help-section`).
4. Assert `html[lang=ur]` and `dir=rtl`, and that `.help-title` / `.help-desc` / `.help-invite` show coherent Urdu with no English filler mid-sentence.
5. Optional one-off: `BASE_URL=http://127.0.0.1:14202 node tmp/test-dashboard-urdu-help.mjs` (needs Chromium/Puppeteer; coder verified PASS via `ghcr.io/puppeteer/puppeteer` image).
6. Smoke: `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front` (or equivalent with a working Chrome path).

## Test report

1. **Date/time (UTC):** start 2026-12-01T22:49:41Z, end 2026-12-01T22:50:39Z. Log window: `docker logs --since 2026-12-01T22:49:00Z` for `pos-front` / `pos-back`.
2. **Environment:** amvara3-style stack (`pos-*` containers; HAProxy `127.0.0.1:14202`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced via `./scripts/git-sync-development.sh` before rename).
3. **What was tested:** Urdu `DASHBOARD.HELP_*` strings vs issue #488; i18n leaf parity for `ur`; staff login + Urdu locale on `/dashboard` Need help? (lang/dir + copy); optional Puppeteer one-off; landing-version smoke.
4. **Results:**
   - HELP_* match issue #488 natural Urdu, no banned EN fillers (`We're` / `idea` / `discussion` / `enhancements` / `we'd`): **PASS** - exact string match in `front/public/i18n/ur.json`.
   - `check-i18n-locale-parity.py` `ur` OK: **PASS** - `ur OK missing=0 extra=0` (script overall FAIL only on pre-existing `ar` missing keys; out of scope).
   - Browser Urdu dashboard help RTL: **PASS** - `tmp/test-dashboard-urdu-help.mjs` via `ghcr.io/puppeteer/puppeteer` reported `lang=ur`, `dir=rtl`, expected title/desc/invite, `found=[]`, exit 0.
   - Landing smoke: **PASS** - `scripts/test-landing-version.mjs` RESULT OK (landing, demo card, login, sidebar).
5. **Overall:** **PASS**
6. **Product owner feedback:** The Need help? block under Urdu now reads as coherent RTL Urdu and matches the issue's suggested copy. Staff should no longer see English fragments mid-sentence on the dashboard help surface. Remaining `ar` parity gaps are unrelated and can stay on their own track.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login
   3. http://127.0.0.1:14202/dashboard
   4. http://127.0.0.1:14202/my-shift
   5. http://127.0.0.1:14202/talk
   6. http://127.0.0.1:14202/staff/orders
   7. http://127.0.0.1:14202/tables
   8. http://127.0.0.1:14202/kitchen
   9. http://127.0.0.1:14202/bar
   10. http://127.0.0.1:14202/customers
8. **Relevant log excerpts:**
   - `pos-front`: no TS/build errors in the test window (empty error grep).
   - `pos-back` during Urdu dashboard visit: `GET /tenant/onboarding-checklist` 200, `GET /tenant/settings` 200, `GET /public/platform-support-contacts` 200 for staff user on tenant 1.
   - Puppeteer: `PASS: dashboard Need help? Urdu copy is coherent RTL Urdu`
   - Landing: `>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
