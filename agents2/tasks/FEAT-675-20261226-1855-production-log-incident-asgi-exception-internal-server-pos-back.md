# Production log incident: asgi-exception+internal-server (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/675
- **675**

## Problem / goal
Severe Docker log fingerprint **`asgi-exception+internal-server`** was auto-filed for **`pos-back`** at ~2026-12-26T18:23:12Z (`agent-log-incident: severe`). Confirm whether `Exception in ASGI` / `Internal Server Error` is a **standing** failure on the filing host, fix any real regression on **`development`**, or close as a false re-file if short-window logs are clean.

Do not paste raw production log blobs, PII, secrets, or mailbox addresses into this task, commits, or the issue.

Related prior work (do not blindly re-implement):
- Archived `CLOSED-518-20261205-2216-production-log-incident-asgi-exception-pos-back.md` (false re-file; ASGI/ISE fingerprint family cooldown).
- Archived `CLOSED-509` / `CLOSED-493` / `CLOSED-492` / `CLOSED-491` (lookback clamp, closed-fingerprint cooldown, loop self-reexec).
- Archived `CLOSED-486-20261201-2216-asgi-exception-internal-server-pos-back.md` (real SlowAPI / `combine-open-orders` 500).

Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

Agent 001 check at ~2026-12-26T18:55Z on the shared-dev stack:
- **`pos-back --since 6h` / `24h` / `48h`:** **0** `Exception in ASGI`, **0** `Internal Server Error`.
- Landing and `/api/health` via the local HAProxy port returned **200**. Production public landing and `/api/health` also returned **200** (health 200 is not proof that no ASGI 500 occurred on the filing host).
- HAProxy last 6h: **200** / **304** / **101** only; no **5xx**.
- Platform SMTP retry storm from earlier today is already archived (`CLOSED-0-20261226-1822-platform-smtp-congrats-retry-gmail-connection-lost.md`). No `Failed to send email` after 18:36Z.
- Front: mid-impl `TS2339` on `kitchen_ticket_layout` at 18:26Z recovered; last bundle complete ~18:48Z. Remaining front warnings are unused `TranslateDirective` (NG8113), not a standing incident.
- Filing-host Docker logs were not reachable from this coding host. Prefer those logs if they become available.

Last closed ASGI-family issues are from 2026-12-06, so the 48h severe cooldown would not block a new file. That does not by itself prove a live 500.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules unless the issue is later labeled `production-urgent`.
- Re-check recent `pos-back` logs for fresh `Exception in ASGI` / `Internal Server Error` and the failing route. Prefer a short window (e.g. 6h) plus health/landing smoke. If the filing host is reachable, prefer that host's logs for this fingerprint.
- If there is still **no** fresh ASGI/500, document false re-file evidence (short-window counts, health smoke, cooldown/lookback/family guards) and move to tester so #675 can close cleanly. Confirm `scripts/test-001-severe-cooldown-lookback.sh` still passes.
- If a **new** standing failure exists, fix the handler / middleware path and add a regression test when feasible.
- Do not re-open the archived SMTP retry work unless a new standing mail failure appears.
- Do not paste secrets, PII, or raw Docker log blobs into commits or this task file.
