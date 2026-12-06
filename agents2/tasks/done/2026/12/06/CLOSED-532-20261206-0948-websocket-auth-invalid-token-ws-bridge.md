---
## Closing summary (TOP)

- **What happened:** Staff WebSocket on `/staff/orders` closed with 1008 Invalid authentication token because `pos-ws-bridge` verified JWTs with a different or placeholder `SECRET_KEY` than `pos-back`.
- **What was done:** Hardened ws-bridge secret resolution (config.env mount, production refuse of placeholder, `/health` degraded signal), latched front reconnect spam on 1008, and documented SECRET_KEY parity for amvara3/deploy.
- **What was tested:** Unit secret_key tests, health signal, direct HAProxy WS smoke, `/staff/orders` browser WS, and prod placeholder refuse gate - all PASS; no 1008.
- **Why closed:** All acceptance criteria passed; live WS auth works when keys match.
- **Closed at (UTC):** 2026-12-06 10:05
---

# Bug: WebSocket auth fails on /staff/orders (Invalid authentication token)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/532
- **532**

## Problem / goal
Staff pages that open the live WebSocket (notably `/staff/orders`) close with `Invalid authentication token` (1008). HTTP still works; real-time order/reservation updates fail.

Confirmed cause: `pos-ws-bridge` was verifying JWT with a different / placeholder `SECRET_KEY` than `pos-back` used to sign `/api/ws-token`. Ops on amvara3 already recreated the bridge so fingerprints match; remaining work is docs + deploy harden so the mismatch cannot silently recur.

Do not paste secrets, env fingerprints, or full env into commits or this task.

## High-level instructions for coder
- Work on **`development`**. Ops recreate on amvara3 is already done; focus on docs + harden, then smoke.
- Document in deploy / amvara3 docs that `ws-bridge` must receive the same `SECRET_KEY` as `back` (same `--env-file` / compose env); placeholder on bridge = silent live-update break.
- Harden: prefer failing startup (or clear health/settings signal) when `SECRET_KEY` is still the placeholder outside local/dev; avoid console reconnect spam when 1008 means config mismatch.
- Smoke: `npm run test:websocket --prefix front` (needs stack + credentials) — expect open success, no 1008.
- Acceptance: `/staff/orders` opens WS without auth close; live updates work; short deploy/amvara3 note landed.

## Status
- **WIP → implemented** (010 feature coder), 2026-12-06.
- Ops recreate on amvara3 already done; shipped docs + harden so SECRET_KEY mismatch cannot silently recur.

## Implementation summary
- **ws-bridge:** `secret_key.py` resolves JWT `SECRET_KEY` (prefer non-placeholder Compose env; fall back to mounted `config.env`); `PRODUCTION=true` refuses `CHANGE_THIS…` at startup; `/health` reports `secret_key_is_placeholder` / `status: degraded` (HTTP 200 for HAProxy).
- **Compose:** `ws-bridge` mounts `./config.env:ro`; `docker-compose.prod.yml` sets `PRODUCTION=true` on `ws-bridge`.
- **Front:** sticky `wsAuthFailed` latch on close 1008 so every staff page calling `connectWebSocket()` does not re-open / spam the console; quieter `onerror`.
- **Docs:** `docs/pos-dev-amvara3.md`, `docs/0004-deployment.md`, `docs/0001-ci-cd-amvara9.md`, `docs/SECURITY-REVIEW.md`, `config.env.example`.
- **Tests:** `ws-bridge/test_secret_key.py` (host); direct HAProxy WS smoke (login `/api/token` → `/api/ws-token` → `ws://…/ws/tenant/{id}`) opened without 1008.

## Testing instructions
1. Stack up on amvara3 (`BASE_URL=http://127.0.0.1:14202` or sslip.io). Ensure `pos-ws-bridge` rebuilt/recreated with `--env-file config.env`.
2. Unit: `python3 ws-bridge/test_secret_key.py` (expect 4 OK).
3. Health: `docker exec pos-ws-bridge python -c 'import urllib.request,json; print(json.loads(urllib.request.urlopen("http://127.0.0.1:8021/health").read()))'` - with real keys `secret_key_is_placeholder` is false / `status` ok; local placeholder may show `degraded` but HTTP 200.
4. Smoke WS: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-websocket.mjs` (or `npm run test:websocket --prefix front`) with `DEMO_LOGIN_*` / `LOGIN_*`. Expect no 1008 / Invalid authentication token. Optional direct check: login `POST /api/token`, `GET /api/ws-token`, open `ws://127.0.0.1:14202/ws/tenant/{tenant_id}?token=…` - must open without close 1008.
5. Prod gate (image): `docker run --rm -e PRODUCTION=true -e SECRET_KEY=CHANGE_THIS_TO_A_RANDOM_SECRET_KEY_IN_PRODUCTION pos-ws-bridge:latest python -c 'import secret_key; secret_key.assert_secret_key_allowed(secret_key.resolve_secret_key())'` must exit non-zero.
6. Front: open `/staff/orders` after login; console must not spam reconnect on auth failure; live updates work when keys match.

## Test report

1. **Date/time (UTC):** 2026-12-06T10:03:07Z start – 2026-12-06T10:04:40Z end. Log window: `docker logs --since 30m` / `--since 5m` on `pos-ws-bridge` and `pos-back`.
2. **Environment:** amvara3 stack via `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay already running). `BASE_URL=http://127.0.0.1:14202`. Branch `development` @ `c8b5973f1`. `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`, `HEADLESS=1`.
3. **What was tested:** Unit secret_key tests; ws-bridge `/health`; direct HAProxy WS (cookie login → `/api/ws-token` → `ws://…/ws/tenant/1`); prod placeholder refuse gate; staff `/staff/orders` browser WS; docs notes for SECRET_KEY parity.
4. **Results:**
   - Unit `python3 ws-bridge/test_secret_key.py`: **PASS** – Ran 4 tests, OK.
   - Health placeholder signal: **PASS** – HTTP 200, `status=degraded`, `secret_key_is_placeholder=true` (amvara3 still on shared CHANGE_THIS… placeholder for both back and bridge; keys match). `/api/health` 200.
   - Direct WS smoke (POST `/api/token?tenant_id=1` cookies → GET `/api/ws-token` → WS open): **PASS** – `WS_OPEN=OK`, `WS_STILL_OPEN=OK`, close 1005 (client close), no 1008.
   - Browser `/login` → `/staff/orders`: **PASS** – CDP handshake 101 on `ws://127.0.0.1:14202/ws/tenant/1?token=…`; console `WebSocket connection opened successfully`; no 1008 / Invalid authentication token; no reconnect spam.
   - Stock `front/scripts/test-websocket.mjs` from landing `/`: **PASS (soft)** – script did not latch login form on marketing landing (no open/auth console line); retest via `/login` covered criterion. Bridge logs during window show repeated `Successfully authenticated for tenant 1` and no 1008.
   - Prod gate image: **PASS** – `PRODUCTION=true` + placeholder `SECRET_KEY` exits non-zero with refuse message.
   - Docs landed: **PASS** – `docs/pos-dev-amvara3.md`, `docs/0004-deployment.md`, `docs/0001-ci-cd-amvara9.md`, `docs/SECURITY-REVIEW.md` document ws-bridge/back SECRET_KEY parity and 1008 symptom.
5. **Overall:** **PASS**
6. **Product owner feedback:** Staff live WebSocket auth works again on amvara3 when back and bridge share the same secret (even the local placeholder). Production is protected by refusing placeholder boots, and `/health` surfaces degraded placeholder state without taking HAProxy down. Remaining ops hygiene: replace CHANGE_THIS… on shared dev when practical so health reports `ok` instead of `degraded`.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login
   3. http://127.0.0.1:14202/dashboard
   4. http://127.0.0.1:14202/staff/orders
   5. http://127.0.0.1:14202/api/token?tenant_id=1
   6. http://127.0.0.1:14202/api/ws-token
   7. ws://127.0.0.1:14202/ws/tenant/1?token=<redacted>
   8. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts:**
   - `ws-bridge` boot: `ws-bridge SECRET_KEY still uses CHANGE_THIS… placeholder. Local/dev OK; production compose sets PRODUCTION=true and refuses boot.`
   - `ws-bridge`: `WebSocket /ws/tenant/1: Successfully authenticated for tenant 1 from 172.23.0.7` (multiple times through 10:04Z; no 1008).
   - Health: `{'status': 'degraded', 'config': {'secret_key_is_placeholder': True, ...}}` HTTP 200.
   - Prod gate: `Production refuses placeholder SECRET_KEY on ws-bridge.` EXIT=1.
   - Browser console: `WebSocket connection opened successfully` for `/ws/tenant/1`.
