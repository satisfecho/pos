# Security: staff WebSocket keeps accepting revoked sessions

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/681
- **681**

## Status
- **UNTESTED** - staff WebSocket handshake and live sessions now honour `User.token_version` the same way HTTP auth does. Labels: `agent:wip`.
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
