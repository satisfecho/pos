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
