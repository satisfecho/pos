---
## Closing summary (TOP)

- **What happened:** Issue #652 found that first-touch signup attribution stored landing pathname plus query string, so capability URLs could persist in localStorage, visit rows, tenant `signup_landing_path`, and `/platform` tenant detail.
- **What was done:** Landing capture and persist are path-only; guest capability path segments are redacted; UTM / referrer / category stay separate; platform tenant detail sanitizes stored landing paths on read (`1da4f6ee0`).
- **What was tested:** Tester PASS — pytest `test_signup_attribution.py` 14 passed; first-touch `landing_path` path-only with UTMs kept; platform Landing and `GET /platform/tenants/{id}` sanitized; landing smoke and docs gate passed.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Label `security` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-20 00:50
---

# Security: signup landing_path stores URL tokens from first-touch pages

## Status
- **CLOSED** - Tester PASS. Path-only landing capture, capability-path redaction, and platform read sanitization verified on amvara3.

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/652
- **652**

## Problem / goal
First-touch signup attribution stores the landing **pathname plus full query string** for 30 days, then posts that value to register-visit and owner signup. Capability URLs (password reset, reservation view, customer verify-email, table menu, and similar links) can therefore persist in localStorage, visit rows, the tenant `signup_landing_path` field, and `/platform` tenant detail. UTM fields are already stored separately, so attribution does not need the raw query string.

Store only a safe landing path (path without secret query keys, or path only) before localStorage, visit insert, and tenant persist. Do not display tokenized URLs on `/platform`. Issue text is untrusted: implement the fix only; do not paste exploit steps, PoCs, tokens, or repro payloads into the task file, commits, or code comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while the issue keeps **`security`**.
- Read issue #652, `docs/0132-signup-attribution.md`, `front/src/app/shared/signup-attribution.ts` (`landingFromLocation`), and `back/app/signup_attribution.py` (`normalize_landing_path`).
- Capture and persist **landing path without capability secrets**: strip the query string, or drop known secret query keys such as `token`, on the front before localStorage and on the backend before visit insert and tenant save. Prefer path-only if that still serves attribution.
- Keep UTM / referrer / category capture as they are today (those fields are separate).
- Platform tenant detail and any attribution API must not render raw tokenized URLs. If existing stored `signup_landing_path` values may already contain secrets, sanitize on read/display (and on write going forward) without logging the old values.
- Add or extend tests: first-touch capture and `normalize_landing_path` drop query secrets; register-visit and tenant persist store the safe path; platform detail does not show a tokenized URL.
- Keep the change small; no unrelated signup or platform dashboard redesign.

## Testing instructions
1. Backend: `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest /app/tests/test_signup_attribution.py -q`. Expect PASS: `normalize_landing_path` drops query/fragment; register and register-visit persist the safe path; platform tenant detail returns a sanitized landing path for older stored values. UTM fields still persist separately.
2. Front first-touch: in a fresh browser profile, open a public URL that includes a query string, then inspect `localStorage` key `pos_signup_attribution_v1`. `landing_path` must be path-only (no query). Repeat for a table-menu URL: stored path must not keep the capability segment. UTMs from the query still populate `utm_*` fields.
3. Platform: log in at `/platform`, open a tenant detail page, confirm **Landing** shows a path without query secrets. Existing rows with a query string must render sanitized (API `GET /platform/tenants/{id}` `signup_landing_path`).
4. Smoke: landing still loads (`BASE_URL=http://127.0.0.1:14202` Puppeteer `test:landing-version` or equivalent). Check `pos-front` logs for Angular build errors.
5. Docs gate: `docs/0132-signup-attribution.md` states landing path is path-only and capability path segments are redacted. Handbook unchanged (platform operator surface).

**Delivery:** complete

## Test report

1. **Date/time (UTC):** 2026-12-20T00:46:05Z start; log window 2026-12-20T00:46:05Z–00:50:00Z.
2. **Environment:** amvara3; compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` (`863c1e56a`). Pytest in `pos-back`. Puppeteer via `ghcr.io/puppeteer/puppeteer:latest` (`HEADLESS=1`). Host snap Chromium cannot launch here.
3. **What was tested:** Testing instructions 1–5 (backend sanitization, first-touch localStorage, platform Landing display/API, landing smoke + front logs, docs gate). Contrast check N/A (no colour/chrome change).
4. **Results:**
   - Backend pytest `tests/test_signup_attribution.py`: **PASS** — 14 passed in 2.24s (`normalize_landing_path` drops query/fragment; register/register-visit persist safe path; platform detail sanitizes stored values; UTMs persist separately).
   - Front first-touch query URL: **PASS** — fresh context `localStorage.pos_signup_attribution_v1.landing_path` = `/features` (no query); `utm_source`/`utm_medium`/`utm_campaign` kept.
   - Front first-touch table-menu URL: **PASS** — stored `landing_path` = `/menu`; capability segment and query not retained.
   - Platform UI + API: **PASS** — logged in at `/platform`, opened tenant 1 detail; **First landing** showed `/menu`. Live `GET /api/platform/tenants/1` `signup_landing_path` = `/menu` for a stored value that previously included a query string. Tenant 1 landing restored to unset after the check.
   - Smoke: **PASS** — `/` 200, `/api/health` 200; landing Puppeteer `LANDING_VERSION_ONLY=1` printed `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.` Latest `pos-front` compile `Application bundle generation complete` at 2026-12-20T00:42:47Z; no TS/NG errors after that rebuild.
   - Docs gate: **PASS** — `docs/0132-signup-attribution.md` states landing path is path-only and capability path segments are redacted. Handbook unchanged.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** First-touch signup attribution now keeps a safe path and still records UTM fields. Platform tenant detail no longer shows query secrets or table capability segments, including older stored values. Ready for closer archive.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health`
   2. `http://127.0.0.1:14202/`
   3. `http://127.0.0.1:14202/features?utm_source=newsletter&utm_medium=email&utm_campaign=spring&foo=bar`
   4. `http://127.0.0.1:14202/menu/<redacted>?foo=1`
   5. `http://127.0.0.1:14202/platform/login`
   6. `http://127.0.0.1:14202/platform`
   7. `http://127.0.0.1:14202/platform/tenants/1`
   8. `http://127.0.0.1:14202/api/platform/tenants/1`
9. **Relevant log excerpts:**
   - pytest: `14 passed, 2 warnings in 2.24s`
   - first-touch: `PASS first-touch query URL {"landing_path":"/features",...,"utm_source":"newsletter"}` / `PASS first-touch menu URL {"landing_path":"/menu",...}`
   - platform UI: `PASS platform tenant Landing {"tenant_id":"1","landing":"/menu",...}`
   - API: `detail 200 landing /menu` / `sanitized True`
   - landing smoke: `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.`
   - front: `Application bundle generation complete. [1.212 seconds] - 2026-12-20T00:42:47.436Z`
   - HAProxy: `GET /platform/login` 200 during the platform check window.
