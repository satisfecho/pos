---
## Closing summary (TOP)

- **What happened:** Public signup accepted reserved RFC 2606 email domains (e.g. `@example.com`), so verification mail could never succeed and fake accounts polluted the DB.
- **What was done:** Shared reserved-domain checks on restaurant, provider, customer, and WebAuthn signup APIs plus client validators; docs note the rule and keep the clear `email_domain_not_allowed` code.
- **What was tested:** Pytest (23 passed), API 400 on reserved domains / 201 on `@amvara.de`, UI blocked submit on three register forms, docs gate PASS.
- **Why closed:** All criteria passed; `security` label retained for night promote after archive.
- **Closed at (UTC):** 2026-12-08 07:01
---

# Prevent signup with reserved email domains (@example.com)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/567
- **567**

## Status
- **Implemented:** 2026-12-08T06:57:31Z (UTC)
- Shared helper `normalize_signup_email` / `is_reserved_email_domain` in `back/app/contact_validation.py`
- Wired on `POST /register`, `POST /register/provider`, `POST /customer/register`, WebAuthn `POST /webauthn/signup/options`
- Client `signupEmailValidator` on restaurant / provider / customer register forms
- Error code `email_domain_not_allowed` (API messages + front `API_ERRORS` / `AUTH`)

## Problem / goal
Public self-serve signup still accepts reserved example domains (RFC 2606), especially `@example.com`. Those addresses never receive mail, so verification and operational email cannot succeed, and accidental/fake signups pollute the DB.

Internal rule `.cursor/rules/no-example-com-email.mdc` already bans `@example.com` as a real recipient in tests/docs; owner digest already skips those recipients. Register APIs must reject them at signup.

Related docs: `docs/0088-owner-signup-email-verify-inactive-tenants.md`, `docs/0052-saas-signup-paywall.md`, `docs/testing.md` (register / provider / customer register tests).

## High-level instructions for coder
- Add one shared backend helper (near email normalize) that rejects reserved domains: at least `example.com` / `example.net` / `example.org`, and optionally other RFC 2606 special-use domains (`.invalid`, `.test`, `.localhost`) when used as the email domain. Match whole domain only (do not block custom domains that merely contain the substring `example`).
- Call that helper from all public register entry points that create accounts: restaurant `POST /register`, provider register, customer register, and any other public self-serve register that stores email.
- Return **400** with a clear, i18n-friendly error code (e.g. `email_domain_not_allowed`, or reuse `invalid_email` if product prefers one code).
- Show a short client-side validation message on restaurant `/register` (and provider/customer register if they already have client checks). Do not treat UI placeholder hints as blocked unless the user submits that address.
- Pytest: accept/reject cases for restaurant register at minimum; thin coverage for provider/customer if easy. Do not use `@example.com` as a live mail recipient in delivery tests.
- Short docs note that reserved example domains are rejected on signup.
- Out of scope: full disposable-email blocklists; rewriting existing DB rows; inventing spam filters beyond reserved domains.
- Work on **`development`**. Issue has label **`security`**: after tester PASS and closer CLOSED, loop **009** may auto-promote to **`master`** while that label remains.
- Keep tenant scoping and rate limits unchanged. Do not commit secrets.

## Testing instructions

1. **Pytest (required):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_contact_validation.py tests/test_register_reserved_email_domains.py -q
   ```
   Expect all pass (reserved domains rejected; `myexample.com` still accepted).

2. **API smoke (HAProxy, e.g. `http://127.0.0.1:14202`):**
   - `POST /api/register?...&email=owner@example.com` → **400** `email_domain_not_allowed`
   - `POST /api/customer/register` JSON `{"email":"x@example.net","password":"secretpass1"}` → **400** same code
   - `POST /api/register/provider` JSON with `email` `@foo.test` → **400** same code
   - Confirm a normal `@amvara.de` register still returns **201** (or existing rate-limit / duplicate rules).

3. **UI (optional but preferred):** Open `/register`, advance past intro, enter `user@example.com` → client shows reserved-domain message and submit stays blocked. Same on `/provider/register` and `/customer/register`.

4. **Docs to gate:**
   - `docs/0088-owner-signup-email-verify-inactive-tenants.md` (Reserved email domains section)
   - `docs/0052-saas-signup-paywall.md` (step 1 note + link to 0088)

5. **Smoke already run by coder:** landing version OK; guided signup wizard OK; API reserved-domain curls returned 400 with `email_domain_not_allowed`.

## Test report

1. **Date/time (UTC):** 2026-12-08 06:59:30Z start - 2026-12-08 07:00:36Z end. Log window: `docker logs --since 2026-12-08T06:59:30` (plus prior coder smoke ~06:56 for context).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202` (HAProxy amvara3-style); branch `development`.
3. **What was tested:** Pytest contact/register reserved domains; API 400 on restaurant/customer/provider reserved emails and 201 on normal `@amvara.de`; client validation on `/register`, `/provider/register`, `/customer/register`; docs gate for 0088 + 0052.
4. **Results:**
   - Pytest `tests/test_contact_validation.py` + `tests/test_register_reserved_email_domains.py`: **PASS** - 23 passed in 1.83s.
   - API `POST /api/register` `owner@example.com`: **PASS** - HTTP 400 `email_domain_not_allowed`.
   - API `POST /api/customer/register` `x@example.net`: **PASS** - HTTP 400 same code.
   - API `POST /api/register/provider` `user@foo.test`: **PASS** - HTTP 400 same code.
   - API `POST /api/register` `tester+…@amvara.de`: **PASS** - HTTP 201 created (tenant_id 1159).
   - UI reserved-domain message + submit blocked on restaurant/provider/customer register: **PASS** - banner "Example and other reserved email domains cannot be used for signup."; submit disabled; ng-invalid.
   - Docs `docs/0088-…` Reserved email domains section + `docs/0052-…` step 1 note/link: **PASS** - present and accurate.
5. **Overall:** **PASS**
6. **Product owner feedback:** Reserved example/special-use domains are blocked consistently on API and the three public signup UIs, with a clear shared error code. Legitimate domains still register. Docs call out the rule for operators. Ready to close; `security` label remains for night promote after closer archive.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/register` (POST, reserved + normal)
   2. `http://127.0.0.1:14202/api/customer/register` (POST)
   3. `http://127.0.0.1:14202/api/register/provider` (POST)
   4. `http://127.0.0.1:14202/en/register`
   5. `http://127.0.0.1:14202/provider/register`
   6. `http://127.0.0.1:14202/customer/register`
8. **Relevant log excerpts:**
   ```
   pos-back: POST /register … email=owner@example.com → 400
   pos-back: POST /customer/register → 400
   pos-back: POST /register/provider → 400
   pos-back: POST /register … tester+20261208065953@amvara.de → 201
   pos-front: Application bundle generation complete (06:58:35Z / 06:58:36Z) before UI check
   ```
