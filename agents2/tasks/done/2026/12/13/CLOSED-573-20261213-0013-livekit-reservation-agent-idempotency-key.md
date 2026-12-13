---
## Closing summary (TOP)

- **What happened:** LiveKit reservation agent minted a new Idempotency-Key on every call, so timeouts/retries could double-book.
- **What was done:** Optional stable `idempotency_key` on `ReservationAgentClient.create_reservation`; LiveKit tool reuses one key across retries; docs and CHANGELOG updated.
- **What was tested:** Pytest (25 passed) including key reuse + helper replay + public ledger replay; docs gate PASS; overall PASS.
- **Why closed:** All testing criteria passed.
- **Closed at (UTC):** 2026-12-13 00:34
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-13T00:33:29Z, end 2026-12-13T00:34:10Z. Log window: `docker logs --since 2026-12-13T00:33:00Z` for `pos-back` / `pos-front`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; branch `development` @ `105858c94`; pytest inside `pos-back`. No browser `BASE_URL` (backend-only).
3. **What was tested:** Pytest for LiveKit agent client + reservation create idempotency; docs gate for #573 key reuse; optional public replay covered by pytest.
4. **Results:**
   - Pytest suite (`test_livekit_reservation_agent.py` + `test_reservation_create_idempotency.py`): **PASS** - 25 passed in 3.33s.
   - `TestReservationAgentClient::test_create_reservation_reuses_passed_idempotency_key`: **PASS**
   - `TestReservationCreateIdempotency::test_agent_client_helper_same_key_replays`: **PASS**
   - Docs gate `docs/0011-table-reservation-user-guide.md` (LiveKit / #573 reuse): **PASS** - bullet under Idempotent create mentions optional key + agent reuse across retries.
   - Docs gate `docs/0093-livekit-reservation-agents.md` (stable Idempotency-Key on retry): **PASS** - `POST /reservations` note cites stable key / #573.
   - Optional API smoke (same key → same id/token): **PASS** - `test_public_create_replay_same_key_same_reservation` PASSED (1.92s with named trio).
   - Contrast / handbook screenshots: **N/A** - no frontend UX change.
5. **Overall:** **PASS**
6. **Product owner feedback:** Voice-agent retries no longer mint a new Idempotency-Key per attempt, so timeouts should replay the same booking instead of double-confirming. Coverage is solid (unit header reuse + helper + public ledger replay). Docs call out the #573 behavior clearly for operators and agent authors.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts:**
   ```
   .........................                                                [100%]
   25 passed, 2 warnings in 3.33s
   TestReservationAgentClient::test_create_reservation_reuses_passed_idempotency_key PASSED
   TestReservationCreateIdempotency::test_agent_client_helper_same_key_replays PASSED
   TestReservationCreateIdempotency::test_public_create_replay_same_key_same_reservation PASSED
   pos-back / pos-front since 00:33Z: no error/exception/traceback/TS build failures in window (access logs only).
   ```
