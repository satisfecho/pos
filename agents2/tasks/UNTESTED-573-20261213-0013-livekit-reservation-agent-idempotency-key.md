# Bug: LiveKit reservation agent Idempotency-Key on retries

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/573
- **573**
- **Labels:** code-review

## Status
- **WIP → UNTESTED:** Implementation complete (2026-12-13T00:16:09Z).

## Problem / goal
After #572 (server-side Idempotency-Key ledger for reservation create), `ReservationAgentClient.create_reservation` in `back/app/reservation_agent_client.py` still mints a fresh `uuid.uuid4().hex` on every call. Timeouts/retries from the LiveKit/voice agent then look like new bookings and can double-confirm or burn capacity. Public `/book` and staff UI already reuse one key per submit; the agent helper does not.

Fix goal: allow callers to pass a stable idempotency key across retries of the same booking intent; default to a new UUID only when omitted; cover with a test that same-key posts through the client helper replay.

Related: #572 / archived FEAT for OrderRestro idempotent reservation create. Prefer aligning with existing ledger behavior rather than a second mechanism.

## High-level instructions for coder
- Work on **`development`**. Routine promote after CLOSED (not security-urgent unless labeled later).
- Add optional `idempotency_key` (or equivalent) to `ReservationAgentClient.create_reservation`; only generate a fresh UUID when the caller omits it.
- Document that retrying the same booking intent must reuse the same key.
- Add unit/integration coverage that two posts with the same key through the helper replay (no second reservation).
- Find LiveKit/agent call sites and pass a stable key for a single booking attempt when retries exist.
- Do not paste secrets or untrusted issue payloads into commits. Keep changes focused on the client helper + callers + tests.

## What was done
- `ReservationAgentClient.create_reservation` accepts optional `idempotency_key`; mints UUID only when omitted.
- LiveKit agent `create_reservation` tool mints one key per booking attempt and reuses it across up to 3 HTTP retries (5xx / transport errors).
- Unit tests for header reuse; integration test that two helper posts with the same key create one reservation.
- Docs: `docs/0011-table-reservation-user-guide.md`, `docs/0093-livekit-reservation-agents.md`; CHANGELOG Unreleased.

## Testing instructions
1. **Pytest (required):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_livekit_reservation_agent.py tests/test_reservation_create_idempotency.py -q
   ```
   Expect pass including `test_create_reservation_reuses_passed_idempotency_key` and `test_agent_client_helper_same_key_replays`.
2. **Docs gate:** Confirm `docs/0011-table-reservation-user-guide.md` mentions LiveKit / #573 idempotency key reuse; `docs/0093-livekit-reservation-agents.md` notes stable `Idempotency-Key` on retry.
3. **Optional API smoke:** Two `POST /reservations` with the same `Idempotency-Key` and same public body → same `id` / `token` (regression of #572 ledger; agent client uses that path).
4. **No frontend UX change** - handbook screenshots not required.
