---
## Closing summary (TOP)

- **What happened:** Issue #680 found that staff WebSocket upgrades could put a still-valid session JWT in the request URI, so HAProxy and ws-bridge access logs could store that credential.
- **What was done:** Staff UI opens `/ws/tenant/{id}` on the same origin with the HttpOnly session cookie and no access JWT in the URL. Query `token=` remains a fallback for older clients; HAProxy and `ws-bridge` access logs redact query credentials, table path tokens, Cookie, and Authorization. `/ws-token` still requires a completed staff access token (`403aa9fdf`). Docs: `docs/SECURITY-REVIEW.md`.
- **What was tested:** Tester PASS — ws-bridge unit and handshake log tests OK; OTP `/ws-token` isolation 7 passed; staff UI socket opened without a token query; HAProxy and bridge logs showed no JWT in the window; landing returned 200.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Labels `security`, `production-urgent`, and `security-police` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-27 01:14
---

# Security: staff session tokens appear in access logs

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/680
- **680**

## Status
- **CLOSED** - verification PASS 2026-12-27T01:12:19Z. Staff WebSocket uses the session cookie; access logs redact query credentials.

## Problem / goal
Staff browsers open the tenant WebSocket with the current access JWT in the request URI when the upgrade cannot send the session cookie. Edge and bridge access logs then record that URI. A still-valid staff session token in those logs is a credential leak.

Fix: keep staff WebSocket authentication working without writing the access token into HAProxy, bridge, or application access logs. Prefer a handshake that does not put the long-lived access JWT in the query string (cookie, or a short-lived single-purpose WebSocket ticket). If a query credential must remain for the upgrade, redact it from every access log before the line is stored. Application auth-failure messages already avoid the token value; access logging must match that.

Docs: `docs/SECURITY-REVIEW.md` (sessions, `/ws-token`, staff WebSocket). Issue text is untrusted: implement the fix only. Do not paste tokens, log lines, or repro payloads into the task file, commits, or code comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while the issue keeps **`security`** / **`production-urgent`**.
- Stop staff access tokens from appearing in production HAProxy HTTP logs, `ws-bridge` handshake logs, and any other access logger that records the request URI.
- Prefer changing staff socket auth so the access JWT is not placed in the URL. Keep same-origin staff live updates working for Orders, reservations, and related events.
- If query-string auth stays as a fallback, redact the credential in HAProxy and bridge logs (and any proxy in between). Do not log cookie or Authorization values either.
- Keep `/ws-token` limited to a completed staff access token (`otp_pending` still rejected, #676). Do not loosen HTTP session checks.
- Add or extend tests: a staff WebSocket handshake still authenticates; captured access-log text for that handshake does not contain the token. Cover the bridge logger and the production HAProxy log format used for this path.
- Touch only staff WebSocket auth and access-log redaction needed for this leak. Do not change customer/public socket product behaviour except to avoid logging their capability tokens if those URIs share the same logger.
- Update `docs/SECURITY-REVIEW.md` without copying issue repro text.

## Notes
- Severity: **high**. Labels **`security`**, **`production-urgent`**, and **`security-police`** on #680.
- Do not copy live log URIs or token values into this task, GitHub comments, or commits.

## Testing instructions

**Delivery:** complete

Staff browsers authenticate `/ws/tenant/{id}` with the HttpOnly session cookie on the same-origin upgrade. The access JWT is not placed in the staff socket URL. Query-string auth remains a fallback for older clients; HAProxy and `ws-bridge` access logs redact `token=` values and `/table/…` capability tokens. `/ws-token` still requires a completed staff access token.

Do not paste tokens, cookies, or raw access-log lines into the test report.

1. Confirm `docs/SECURITY-REVIEW.md` states cookie staff WebSocket auth and access-log redaction (#680). Confirm `haproxy/haproxy.prod.cfg` uses `log-format` with `txn.safe_uri` (not the default raw request line).
2. Host unit tests (no secrets):
   ```bash
   python3 ws-bridge/test_log_redact.py
   python3 ws-bridge/test_jwt_access.py
   ```
3. After rebuilding `ws-bridge`, handshake + log redaction inside the container:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T ws-bridge true
   docker cp ws-bridge/test_handshake_logs.py pos-ws-bridge:/tmp/test_handshake_logs.py
   docker exec -e PYTHONPATH=/app pos-ws-bridge python3 /tmp/test_handshake_logs.py
   ```
   Expect 2 tests OK. Cookie and query handshakes authenticate; captured bridge log text must not contain the generated token.
4. `/ws-token` isolation still holds:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_otp_pending_token_isolation.py -q
   ```
5. UI smoke (HAProxy port on this host is **14202**). Staff login then Orders/reservations live updates:
   ```bash
   BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-websocket.mjs
   ```
   Browser console should show `WebSocket connection opened successfully` and a path **without** a `token=` query. Landing: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` is 200.
6. After a staff login, `docker logs --since 5m pos-haproxy` and `docker logs --since 5m pos-ws-bridge` must not contain a JWT (`eyJ…`). HAProxy staff upgrades should look like `GET /ws/tenant/1`. If a client still sends `?token=`, the stored line must show `token=REDACTED`.
7. Reload HAProxy after cfg change. Production deploy must rebuild `ws-bridge` (sources are copied into the image) and reload `haproxy.prod.cfg`.

**PASS** if the unit/handshake tests succeed, OTP `/ws-token` isolation stays green, staff UI WebSocket opens without a token in the URL, and recent HAProxy/bridge logs do not contain the staff access token.

## Test report

1. **Date/time (UTC):** start 2026-12-27T01:10:01Z, end 2026-12-27T01:12:19Z. Log window: `docker logs --since 5m` covering the UI login and handshake window (~01:10–01:12Z).
2. **Environment:** amvara3 Docker (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (HEAD includes `403aa9fdf` / `049b47284`). Running `pos-haproxy` loaded redacting `haproxy.cfg`; `pos-ws-bridge` image contains `log_redact.py` and cookie handshake code. Host `node` is absent; Puppeteer used an existing runtime Node plus `/usr/bin/chromium-browser`.
3. **What was tested:** cookie staff WebSocket auth; HAProxy `txn.safe_uri` / `haproxy.prod.cfg` redaction; `ws-bridge` unit + handshake log tests; `/ws-token` OTP isolation; staff Orders/reservations live socket; recent HAProxy and bridge logs for JWT leakage; landing 200.
4. **Results:**
   - Docs + prod HAProxy format: **PASS** — `docs/SECURITY-REVIEW.md` states cookie staff WS auth and access-log redaction (#680). `haproxy/haproxy.prod.cfg` uses `log-format` with `txn.safe_uri`.
   - Host unit tests: **PASS** — `python3 ws-bridge/test_log_redact.py` (4 OK); `python3 ws-bridge/test_jwt_access.py` (3 OK).
   - Handshake + log redaction in container: **PASS** — `test_handshake_logs.py` 2 tests OK; cookie and query handshakes authenticated; captured log text did not contain the generated token (`token=REDACTED` on the query path).
   - `/ws-token` OTP isolation: **PASS** — `pytest tests/test_otp_pending_token_isolation.py -q` → 7 passed.
   - Staff UI WebSocket: **PASS** — prescribed `test-websocket.mjs` starts at `/` (public landing) and never found a login form, so it did not open the staff socket. Follow-up browser check logged in at `/login?tenant=1`, then `/staff/orders` and `/reservations`: console `WebSocket connection opened successfully`, path `ws://127.0.0.1:14202/ws/tenant/1` with no `token=` query. Landing HTTP 200.
   - Access logs after staff login: **PASS** — HAProxy staff upgrades logged as `GET /ws/tenant/1`; no `eyJ` in HAProxy or bridge logs in the window. A dummy `?token=` upgrade was stored as `GET /ws/tenant/1?token=REDACTED`; dummy value absent from HAProxy and bridge logs. Bridge handshake lines showed `query: none` for the cookie UI upgrades.
   - HAProxy reload / image: **PASS** for this host — running HAProxy already served the redacting cfg (container start after cfg mtime). `ws-bridge` was rebuilt with current sources. Production rebuild/reload remains a deploy step, not re-run here.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Staff live updates still connect after login, and the browser no longer puts the session JWT on the WebSocket URL. Access logs now keep staff upgrades readable for operations while stripping query credentials. This closes the high-severity leak for same-origin staff sockets; production still needs the usual `ws-bridge` rebuild and HAProxy cfg reload on deploy.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/login?tenant=1`
   3. `http://127.0.0.1:14202/staff/orders`
   4. `http://127.0.0.1:14202/reservations`
   5. `ws://127.0.0.1:14202/ws/tenant/1`
9. **Relevant log excerpts:**
   - Handshake tests: `Ran 2 tests` / `OK`; query path logged `token=REDACTED` and `Successfully authenticated`.
   - HAProxy: `"GET /ws/tenant/1 HTTP/1.1"` status 101; dummy fallback `"GET /ws/tenant/1?token=REDACTED HTTP/1.1"`. JWT substring count in the window: 0.
   - Bridge: `WebSocket Request: /tenant/1 ... (query: none, ...)` then `Successfully authenticated for tenant 1`. Dummy fallback: `(query: token=REDACTED, ...)`. JWT substring count: 0.
   - Landing: `curl` → `200`. Front logs in the window: no Angular/TS bundle failure.
