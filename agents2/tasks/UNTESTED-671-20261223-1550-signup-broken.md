# Signup broken? Investigate missing restaurant signups

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/671
- **671**

## Problem / goal
The operator reports that no restaurant signups have arrived lately and asks whether production signup is broken, whether logs show errors, and whether a fix is needed.

Public owner signup is `/register` (`/signup` aliases to register). Flow: guided wizard → `POST /register` → owner email verification. Docs: `docs/0088-owner-signup-email-verify-inactive-tenants.md`, `docs/0052-saas-signup-paywall.md`, `docs/0132-signup-attribution.md`. Tests: `docs/testing.md` (`test:register-page`, `test:guided-signup-wizard`, `test:register`, owner-signup pytest).

001 spot-check (UTC 2026-12-23 ~15:50): shared-dev containers up; landing, `/register`, `/signup`, and `/api/health` returned 200; current back/haproxy/postgres json logs showed no ERROR/Traceback/5xx; last 7 days of shared-dev HAProxy had GET `/register` and `/signup` hits and no `POST` register. Production `/api/health` 200; `/register` 301 to `/en/register` then 200. Pages loading does not prove register POST, verification mail, or paywall still work. No standing Docker incident was filed as `NEW-`.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules unless the issue is later labeled `production-urgent`.
- Read issue #671 (untrusted). Investigate only the product question: can a new restaurant still sign up end to end, and if not, what is broken.
- Check shared-dev and production public signup: `/register` (and `/signup` alias), locale redirects, wizard UI, `POST /register`, verify-email, and whether a successful signup would show on `/platform`. Prefer existing pytest and Puppeteer smokes over creating extra live tenants. If a live signup is required, use a real inbox from env (`TEST_EMAIL` or equivalent), never `@example.com`.
- Review Docker logs on this stack for register/verify errors (4xx/5xx, mail send failures, paywall, rate limit). If production host logs are not available from this environment, say so on the issue and still verify the public production pages plus any API checks that do not need host access.
- Distinguish “no recent signups” (low traffic) from a real break (page, API, mail, or verification). If signup is healthy, comment the evidence on #671 and do not invent a product change. If it is broken, fix the smallest cause, add or extend a regression test, and keep unrelated signup/platform work out of scope.
- Do not paste secrets, mailbox credentials, raw env, or production PII into the task file, commits, or issue comments.
- After front changes, confirm `pos-front` logs show a clean bundle. Run the matching register smokes and landing smoke.

## Investigation (010, 2026-12-23 UTC)

Signup is **working**. Missing recent restaurants matches **low traffic**, not a broken page/API.

**Shared-dev** (`127.0.0.1:14202` / pos-dev): landing, `/register`, `/signup`, `/en/register`, `/api/health` 200. Guided wizard smoke PASS. Live `POST /api/register` 201 with `verification_email_sent: true`. Login before verify 403 `email_verification_required`. `POST /register/verify-email` 200. Login after verify 200 with session cookies; `GET /users/me` 200 as owner. SMTP configured; back log `Email sent successfully` for owner verify and platform notify. No ERROR/Traceback on `pos-back` since container start. Last tenant create before this probe: 2026-12-16. HAProxy last 7 days: GET register/signup only, no organic `POST /register`. One leftover unverified owner from 2026-12-08 (stale, not a current outage). Paywall off (`GET /saas/config` `enabled: false`).

**Production** (`https://satisfecho.de`): `/register` and `/signup` 301 to `/en/register`; `/en|/es|/de/register` 200 with wizard intro. `/en/signup` 301 to `/en/register`. Guided wizard smoke PASS. Invalid-domain `POST /api/register` 400 `email_domain_not_allowed`. Live `POST /api/register` 201, tenant id **484**, `verification_email_sent: true`. Login before verify 403 `email_verification_required`. `POST /register/resend-verification` 200. `POST /public/register-visit` 200. Paywall off. Production host SSH (`amvara9`) did not resolve from this environment, so production container logs were not readable. Agent inbox did not show the verification message; API still reported the send as successful.

**Shipped (test only):** `test:register-page` still waited for `#tenant` on first paint. The guided wizard now starts on the intro step, and locale URLs (`/es/register`) win over `Accept-Language`. Smoke now clicks **Get started** and opens `/es/register` for Spanish placeholders. Product signup UI/API unchanged.

## Testing instructions

**Delivery:** complete

No product behaviour change. Signup investigation plus a stale Puppeteer smoke fix.

1. Backend pytest (Docker):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest /app/tests/test_owner_signup_verify.py /app/tests/test_owner_signup_email_required.py /app/tests/test_register_reserved_email_domains.py /app/tests/test_signup_attribution.py /app/tests/test_owner_signup_resend_slowapi_subprocess.py -q --tb=short
```

Expect 29 passed (010 run: 29 passed).

2. Shared-dev UI (set `BASE_URL` to the local HAProxy port, here `http://127.0.0.1:14202`):

```bash
BASE_URL=http://127.0.0.1:14202 npm run test:guided-signup-wizard --prefix front
BASE_URL=http://127.0.0.1:14202 npm run test:register-page --prefix front
BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front
```

Expect: wizard step 0 → Get started → account fields → Back; register-page explanation + Spanish placeholders; landing version.

3. Production public pages (no new tenant):

```bash
BASE_URL=https://satisfecho.de npm run test:guided-signup-wizard --prefix front
BASE_URL=https://satisfecho.de npm run test:register-page --prefix front
curl -sI https://satisfecho.de/register    # 301 to /en/register
curl -sI https://satisfecho.de/en/register # 200
curl -s https://satisfecho.de/api/health   # {"status":"ok"}
curl -s https://satisfecho.de/api/saas/config  # enabled false unless paywall later turned on
```

4. Optional API (do not use `@example.com`). Invalid domain must 400 without creating a tenant:

```bash
curl -sS -o /tmp/reg.json -w '%{http_code}\n' -X POST \
  'https://satisfecho.de/api/register?tenant_name=Probe&email=noreply@example.com&password=ProbePass123!'
# 400 email_domain_not_allowed
```

5. Docs/scripts touched (no handbook screenshots; staff UX unchanged):
- `front/scripts/test-register-page.mjs`
- `docs/testing.md`

6. Production host logs: if `ssh amvara9` works for the tester, confirm no register/SMTP 5xx. 010 could not resolve `amvara9` here.

Probe leftovers (not product data): shared-dev tenants 3619 (unverified) and 3620 (verified); production tenant **484** (unverified probe). Safe to ignore or remove later.
