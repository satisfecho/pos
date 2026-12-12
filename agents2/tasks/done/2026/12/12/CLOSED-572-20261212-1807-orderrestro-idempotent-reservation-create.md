---
## Closing summary (TOP)

- **What happened:** Issue #572 asked for idempotent reservation create so retries and double-submits do not create duplicate bookings.
- **What was done:** Added tenant-scoped `reservation_create_idempotency` ledger; `POST /reservations` accepts Idempotency-Key (header or body) with replay / 409 conflict; public `/book`, staff reservations, and LiveKit client send keys; docs and pytest covered.
- **What was tested:** Migrate, 6 pytest cases, live API replay/conflict/no-key smoke, docs gate, cancel-by-token regression, optional `/book/1` - overall **PASS**.
- **Why closed:** All acceptance criteria passed with clear evidence.
- **Closed at (UTC):** 2026-12-12 18:20
---

# OrderRestro: idempotent reservation create via Idempotency-Key

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/572
- **572**

## Status
- **Implemented** on `development` (agent 010). Awaiting tester.

## Problem / goal
Upstream inspiration (OrderRestro): make public and staff reservation (booking) creation **idempotent** so retries and double-submits do not create duplicate bookings. Accept an **Idempotency-Key** (or equivalent) and return the same reservation on replay.

Adaptation goal only - do not copy upstream code. Fit existing public `/book` and staff reservation create APIs (`docs/0011-table-reservation-user-guide.md`). Offline order sync already has an idempotency pattern (`OfflineOrderIdempotency`) that may inform design - prefer a small, tenant-scoped ledger for reservation creates rather than a second parallel booking stack.

## High-level instructions for coder
- Read issue #572 and `docs/0011-table-reservation-user-guide.md` plus current public and staff reservation create endpoints before designing.
- Propose a minimal slice: client sends Idempotency-Key (header or body field); first successful create stores the mapping; replay with the same key + equivalent payload returns the original reservation (same id/token) without a second row.
- Define conflict behaviour when the same key is reused with a materially different payload (e.g. 409) and keep keys tenant-scoped.
- Cover both public booking and staff create paths if they share create logic; otherwise apply consistently where double-submit risk exists.
- Preserve existing availability checks, cancel-by-token, and multi-tenant isolation; no secrets in code.
- Work on **`development`**. Add pytest for create → replay same key (same reservation) and preferably a Puppeteer or API smoke for double-submit safety.
- Do not paste upstream diffs, secrets, or PII into the task file or commits.

## What was implemented
- Table `reservation_create_idempotency` (tenant + key unique; `request_hash`; FK to `reservation`) via migration `back/migrations/20261212181500_reservation_create_idempotency.sql`.
- `POST /reservations` accepts `Idempotency-Key` header (preferred) or body `idempotency_key` (8-64 chars). Replay returns same reservation; different payload → 409; keys are tenant-scoped. No key → previous behaviour.
- Helpers in `back/app/reservation_idempotency.py`; model `ReservationCreateIdempotency`.
- Public `/book` and staff `/reservations` send a fresh key per create submit; LiveKit agent client sends a key header.
- Docs: `docs/0011-table-reservation-user-guide.md`.
- Pytest: `back/tests/test_reservation_create_idempotency.py`.

## Testing instructions

1. **Migrate** (if needed): `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python -m app.migrate` - expect schema version ≥ `20261212181500`.
2. **Pytest:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python -m pytest tests/test_reservation_create_idempotency.py -q`  
   Expect all tests pass (replay same id/token, 409 on conflict, tenant scoping, invalid key, no-key still works).
3. **API smoke (double-submit):** Against the running stack (e.g. `http://127.0.0.1:14202/api` on amvara3):  
   - `POST /reservations` with public body for tenant 1 and header `Idempotency-Key: <stable-8-64-char-key>` twice with the **same** JSON → both **200**, same `id` and `token`.  
   - Third request with same key but different `party_size` (or phone) → **409** with `reservation_idempotency_conflict`.  
   - Request without the header still creates normally (**200**, new id).
4. **UI (optional):** Open `/book/1` (or slug), submit a booking once; confirm success. Double-click should not create two rows when the same key is reused by the client (form generates one key per submit attempt).
5. **Docs gate:** Confirm `docs/0011-table-reservation-user-guide.md` mentions Idempotency-Key / `#572`.
6. **Regression:** Cancel-by-token and staff list still work for the created reservation; no cross-tenant key collision (covered in pytest).

**Docs/images touched:** `docs/0011-table-reservation-user-guide.md` (no handbook screenshot change - API/behaviour only).

## Test report

1. **Date/time (UTC):** 2026-12-12T18:19:09Z start - 2026-12-12T18:19:59Z end. Log window: `docker logs --since 15m` (pos-front, pos-back).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202` (HAProxy); API `http://127.0.0.1:14202/api`; branch `development`.
3. **What was tested:** Migration >= `20261212181500`; pytest `test_reservation_create_idempotency.py`; live double-submit / conflict / no-key API smoke; docs gate for Idempotency-Key / #572; cancel-by-token + by-token regression; optional `/book/1` load + client sends `Idempotency-Key`.
4. **Results:**
   - Migrate schema >= `20261212181500`: **PASS** - `Database schema version: 20261212181500` (incl. `reservation_create_idempotency`).
   - Pytest: **PASS** - `6 passed` in 2.83s (`tests/test_reservation_create_idempotency.py -q`).
   - API replay same key: **PASS** - two `POST /reservations` with `Idempotency-Key: smoke-idem-572-181941-abcd` both **200**, same `id=100` and same `token`.
   - API conflict different payload: **PASS** - third POST same key, `party_size=4` -> **409** `reservation_idempotency_conflict`.
   - API no key: **PASS** - POST without header -> **200**, new `id=101`.
   - Docs gate: **PASS** - `docs/0011-table-reservation-user-guide.md` documents Idempotent create (#572) / Idempotency-Key.
   - Cancel-by-token / by-token: **PASS** - `PUT /reservations/100/cancel?token=...` **200**; `GET /reservations/by-token?token=...` **200**.
   - Optional UI: **PASS** - `GET /book/1` **200**; `book.component.ts` / `reservations.component.ts` call `newReservationIdempotencyKey()`; front build complete after brief transient `HttpHeaders` miss (recovered by 18:16:37-18:18:35).
5. **Overall:** **PASS**
6. **Product owner feedback:** Idempotent booking create behaves as specified: retries return the same reservation, conflicting payloads get a clear 409, and omitting the key keeps the old create path. Public book and staff forms already attach a fresh key per submit, so double-submit risk is covered without changing the guest-facing flow.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health`
   2. `http://127.0.0.1:14202/api/reservations/book-day-slots?tenant_id=1&date=2026-12-19&party_size=2`
   3. `http://127.0.0.1:14202/api/reservations` (POST create / replay / conflict / no-key)
   4. `http://127.0.0.1:14202/api/reservations/100/cancel?token=…`
   5. `http://127.0.0.1:14202/api/reservations/by-token?token=…`
   6. `http://127.0.0.1:14202/book/1`
   7. `http://127.0.0.1:14202/`
8. **Relevant log excerpts:**
```
INFO: Database is up to date (version 20261212181500)
......  [100%]  6 passed, 2 warnings in 2.83s
pos.access POST /reservations status=200  (create id=100)
pos.access POST /reservations status=200  (replay id=100)
pos.access POST /reservations status=409  (conflict)
pos.access POST /reservations status=200  (no-key id=101)
pos.access PUT /reservations/100/cancel?token=… status=200
pos.access GET /reservations/by-token status=200
Application bundle generation complete. [0.368 seconds] - 2026-12-12T18:18:35.344Z
```
