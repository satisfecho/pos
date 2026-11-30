# Productize reservation voice/chat agent (#466)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/466
- **466**

## Status
- **WIP** → implementation complete; awaiting tester
- **Human decisions posted:** 2026-11-29 on #466 (Decision comment). Prefer **tenant Settings** whenever a behavior can vary by restaurant.

## Problem / goal
Productize reservation voice/chat agent. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## What was implemented
- Migration `20261130171827_tenant_reservation_agent_settings.sql`: `reservation_agent_enabled` (default false), `reservation_agent_chat_enabled` / `reservation_agent_voice_enabled` (default true).
- Enablement: platform LiveKit creds + env allowlist (empty = all) + tenant master toggle; channels from chat/voice toggles.
- `GET/PUT /tenant/settings` expose toggles + read-only `reservation_agent_platform_configured` / `reservation_agent_platform_allowlisted`.
- Settings → Reservations UI with platform/allowlist hints and test join link.
- Public `/book` CTA when status API reports enabled; guest join remains `/reservation-agent-pilot.html`.
- Docs `docs/0093-livekit-reservation-agents.md`, CHANGELOG, README, `config.env.example`.
- Pytest: `back/tests/test_livekit_reservation_agent.py` (17 passed).

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/466 end to end.
- Follow the **Decision (human)** comment on the issue (answers + configurability).
- If something can vary by restaurant, make it a **tenant Setting** (safe default). Do not hard-code policy.
- Work on **`development`**. Update docs + CHANGELOG. Add tests/smoke as fits the slice.
- Do not commit secrets. Do not use `@example.com` as a mail recipient in tests.

## Testing instructions

1. **Migration / API gated (no LiveKit):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python -m app.migrate --check
   curl -s http://127.0.0.1:14202/api/public/tenants/1/reservation-agent
   # expect {"enabled":false,"channels":[],"actions":[]}
   curl -s -o /dev/null -w "%{http_code}\n" -X POST \
     http://127.0.0.1:14202/api/public/tenants/1/reservation-agent/session
   # expect 404
   ```

2. **Pytest:**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back \
     python3 -m pytest tests/test_livekit_reservation_agent.py -q
   # expect 17 passed
   ```

3. **Settings UI:** Log in as owner/admin → Settings → Reservations → section **Reservation voice & chat assistant**. Confirm master toggle default off; when LiveKit unset, platform hint is visible; save toggle without breaking the page.

4. **Book CTA:** With agent disabled, `/book/1` has no assistant CTA. (Full enable path needs LiveKit secrets + toggle on - optional for this slice.)

5. **Pilot harness (API part):** Status gated check must pass:
   ```bash
   BASE_URL=http://127.0.0.1:14202 npm run test:reservation-agent-pilot --prefix front
   ```
   If Chromium cannot launch on the host, confirm Status API gated check OK from script output or curl above.

6. **Front build:** `docker logs --since 5m pos-front` shows no lasting TypeScript/Angular errors after the Settings/Book edits.
