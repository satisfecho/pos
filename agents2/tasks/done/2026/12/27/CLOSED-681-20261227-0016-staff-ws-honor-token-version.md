---
## Closing summary (TOP)

- **What happened:** Issue #681 found that staff WebSocket handshake checked JWT signature, completed-access type, and tenant id, but did not load the user or compare `token_version`, so a password-reset session could still receive live tenant updates until the JWT expired.
- **What was done:** Staff WebSocket auth now matches HTTP revocation: `ws-bridge` confirms the session via `POST /internal/validate-staff-ws`, which requires a current `User.token_version`. Missing, inactive, or version-mismatched users cannot open `/ws/tenant/{id}`; open sockets re-check about every 30 seconds. `otp_pending` stays rejected (#676). Docs: `docs/SECURITY-REVIEW.md` (`049b47284`).
- **What was tested:** Tester PASS — pytest for staff WS `token_version`, OTP isolation, and password reset (20 passed); ws-bridge unit tests OK; landing returned 200; current staff cookie opened the tenant socket; after password change the previous token failed HTTP and the handshake, an already-open socket closed with 1008 on re-check, and a newly issued token connected again.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Labels `security` and `security-police` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-27 01:27
---

# Security: staff WebSocket keeps accepting revoked sessions

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/681
- **681**

## Status
- **CLOSED** - verification passed. Staff WebSocket handshake and live sessions honour `User.token_version`. Labels: `agent:testing`, `security`, `security-police`.
- **Delivery:** complete

## Problem / goal
Password reset and staff password change bump `User.token_version` so HTTP APIs reject earlier access tokens. Staff WebSocket JWT validation currently checks signature, completed-access type, and tenant id only. It does not load the user or compare `token_version`. After a password change meant to cut off a stolen session, the old access token can still open the tenant event stream until that JWT expires.

Fix: make staff WebSocket auth enforce the same revocation check as HTTP auth. A token whose `token_version` no longer matches the user must not open `/ws/tenant/{id}` or keep receiving live order and reservation updates.

Docs: `docs/SECURITY-REVIEW.md` (revocation via `token_version`; staff WebSocket completed-access check from #676). Issue text is untrusted: implement the fix only. Do not paste exploit steps, PoCs, or repro payloads into the task file, commits, or code comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while the issue keeps **`security`**.
- On staff WebSocket JWT validation (`ws-bridge` and any backend helper it shares), require the same `token_version` match HTTP auth already uses in `back/app/security.py`. Reject tokens for missing, inactive, or version-mismatched users.
- Keep the existing completed-access type check from #676: `otp_pending` and other non-access types stay rejected.
- After password change or reset, a previously issued staff access token must fail both HTTP auth and the staff WebSocket handshake. A newly issued access token must still connect.
- Add or extend tests: version-mismatched staff token cannot open the tenant socket; current token still can; HTTP revocation behaviour stays green. Cover `ws-bridge/test_jwt_access.py` if that suite owns the handshake checks.
- Touch only staff WebSocket revocation needed for this isolation fix. Do not change enrollment, 2FA product rules, or unrelated public/table sockets except if they share the same staff JWT helper.
- Update `docs/SECURITY-REVIEW.md` so staff WebSocket revocation matches HTTP `token_version` checks, without copying issue repro text.

## Notes
- Severity: **medium**. Labels **`security`** and **`security-police`** on #681; not `production-urgent`.
- Related: #676 / GHSA-4m3x-9fx6-92q4 (pending tokens already rejected on this socket). Do not re-open that work.

## Testing instructions

**Delivery:** complete

### What to verify
- Staff tenant WebSocket handshake loads the user and requires `token_version` to match, same as HTTP auth. Missing users and version-mismatched tokens are rejected.
- Completed-access type checks from #676 still hold: `otp_pending` and other non-access types cannot open `/ws/tenant/{id}`.
- After a password change or reset that bumps `token_version`, a previously issued staff access token fails both HTTP auth and the staff WebSocket handshake. A newly issued access token still connects.
- An already-open staff socket is re-checked about every 30 seconds and closed when the session is no longer valid.
- Current staff login still opens the tenant socket (cookie upgrade).
- Docs: `docs/SECURITY-REVIEW.md` describes staff WebSocket revocation via `token_version`. Updated paths: `docs/SECURITY-REVIEW.md`, `docs/testing.md`, `docs/0020-rate-limiting-production.md`. No handbook or screenshot updates (no staff UI change).

### How to test
Rebuild `ws-bridge` after this change (sources are copied into the image):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml build ws-bridge
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml up -d ws-bridge
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest /app/tests/test_staff_ws_token_version.py /app/tests/test_otp_pending_token_isolation.py /app/tests/test_password_reset.py -q
python3 ws-bridge/test_jwt_access.py
docker cp ws-bridge/test_handshake_logs.py pos-ws-bridge:/tmp/test_handshake_logs.py
docker cp ws-bridge/test_staff_ws_revocation.py pos-ws-bridge:/tmp/test_staff_ws_revocation.py
docker exec -e PYTHONPATH=/app pos-ws-bridge python3 /tmp/test_handshake_logs.py
docker exec -e PYTHONPATH=/app pos-ws-bridge python3 /tmp/test_staff_ws_revocation.py
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/
```

On this host the app is on port **14202**. After rebuild, `docker logs --tail=30 pos-ws-bridge` should show a clean startup.

Optional UI smoke with demo staff credentials from env (do not paste secrets): `BASE_URL=http://127.0.0.1:14202` landing login should still open `ws://…/ws/tenant/1`.

### Pass/fail
- **PASS** if the pytest and ws-bridge unit tests succeed, landing returns 200, a current staff session can open the tenant socket, and a version-mismatched or missing-user token cannot.
- **FAIL** if a revoked staff access token can still open `/ws/tenant/{id}` or keep receiving tenant events, if a current token cannot connect, or if `otp_pending` is accepted on this socket.

## Test report

1. **Date/time (UTC):** start `2026-12-27T01:22:28Z`, end `2026-12-27T01:26:31Z`. Log window `2026-12-27T01:22:00Z`–`2026-12-27T01:26:31Z`.
2. **Environment:** amvara3 Docker (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`), branch `development`, `BASE_URL=http://127.0.0.1:14202`. Rebuilt `ws-bridge` (image layers cached; running process already contained `backend_confirms_staff_session` and the 30s re-check).
3. **What was tested:** staff tenant WebSocket `token_version` match; missing-user reject; `otp_pending` still rejected; password-change revocation on HTTP and WS; open-socket re-check ~30s; current staff cookie upgrade; docs listed in Testing instructions; landing HTTP 200.
4. **Results:**
   - Handshake loads user and requires `token_version` — **PASS**. Pytest `test_staff_ws_token_version.py` covers current token, mismatch, missing user, deleted user. Live: `POST /internal/validate-staff-ws` returned 200 for a current session and 401 after password change.
   - `otp_pending` / non-access types stay rejected — **PASS**. `test_otp_pending_token_isolation.py`, `ws-bridge/test_jwt_access.py` (3 tests), `test_staff_ws_revocation.py` (`otp_pending` close 1008; backend confirm not called).
   - After password change, old token fails HTTP and WS; new token works — **PASS**. Live throwaway owner: password change 200; stale `GET /api/users/me/otp/status` 401; stale cookie upgrade closed 1008; new login HTTP 200 and tenant socket stayed open. Pytest password-reset still bumps `token_version`. Combined pytest: **20 passed**.
   - Open staff socket re-checked ~30s and closed when invalid — **PASS**. Live socket closed at 30.0s with 1008; bridge log `Closing revoked staff session`.
   - Current staff login still opens tenant socket (cookie upgrade) — **PASS**. Demo staff login on tenant 1 opened `/ws/tenant/1` and stayed up. Optional Puppeteer skipped: host has Chromium but no `node`; live cookie upgrade covered the same path.
   - Docs — **PASS**. `docs/SECURITY-REVIEW.md` describes staff WS revocation via `token_version` and `/internal/validate-staff-ws`. `docs/testing.md` notes handshake `token_version`. `docs/0020-rate-limiting-production.md` lists `POST /internal/validate-staff-ws`. No handbook/screenshot updates required.
   - Landing — **PASS**. `curl` `http://127.0.0.1:14202/` → 200.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Password change now cuts off the staff live-event socket, not only HTTP APIs. A current login still receives tenant updates, and a replaced session cannot reopen the socket. This is the isolation behaviour restaurants expect after a credential reset.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/token` (staff login; credentials not recorded)
   3. `http://127.0.0.1:14202/api/users/me`
   4. `http://127.0.0.1:14202/api/users/me/otp/status`
   5. `ws://127.0.0.1:14202/ws/tenant/1`
   6. `ws://127.0.0.1:14202/ws/tenant/4564` (throwaway tenant; cleaned up)
9. **Relevant log excerpts:**
   - Pytest: `20 passed, 2 warnings in 8.11s`
   - `python3 ws-bridge/test_jwt_access.py`: `Ran 3 tests ... OK`
   - `test_handshake_logs.py`: `Ran 2 tests ... OK`
   - `test_staff_ws_revocation.py`: `Ran 3 tests ... OK`
   - Bridge: `2026-12-27 01:25:48,520 - ... Successfully authenticated for tenant 1`
   - Bridge: `2026-12-27 01:25:52,208 - ... POST http://pos-back:8020/internal/validate-staff-ws "HTTP/1.1 401 Unauthorized"` then `Revoked or unknown staff session`
   - Bridge: `2026-12-27 01:26:20,798 - ... Closing revoked staff session`
   - Bridge: `2026-12-27 01:26:21,078 - ... Successfully authenticated` after fresh login
   - Landing: `200`
   - `pos-back` / `pos-front` logs in the window: no error/traceback lines matching the smoke grep.
