---
## Closing summary (TOP)

- **What happened:** Issue #675 auto-filed a severe `asgi-exception+internal-server` fingerprint for `pos-back`; investigation found no standing ASGI/500 on accessible hosts, so this was a false re-file.
- **What was done:** Shared-dev `pos-back` 6h/24h counts stayed at 0; production public health and historically fragile combine-open-orders / password-reset paths were not 500; existing lookback, cooldown, and ASGI-family guards were left in place. No `back/` or `front/` change.
- **What was tested:** Tester PASS — cooldown/lookback scripts, 6h ASGI/ISE counts 0, shared-dev and production `/api/health` 200, related pytest green, escalate skip on a clean digest. Filing-host Docker logs were unreachable (SSH publickey denied); that is not a FAIL per the testing instructions.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. False re-file; no product handler regression.
- **Closed at (UTC):** 2026-12-26 19:23
---

# Production log incident: asgi-exception+internal-server (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/675
- **675**

## Status
- **FEAT → WIP** (010 feature coder, 2026-12-26T18:58:25Z)
- **WIP → UNTESTED** (010 feature coder, 2026-12-26T18:59:28Z)
- **UNTESTED → TESTING** (020 tester, 2026-12-26T19:21:49Z)
- **TESTING → CLOSED** (020 tester, 2026-12-26T19:22:47Z): overall **PASS**. False re-file on accessible hosts; filing-host Docker logs still unreachable (SSH publickey denied).
- **Verdict:** No standing ASGI/500 on accessible hosts. Filing-host Docker logs were not readable (SSH publickey denied). No product handler change. Existing lookback / cooldown / ASGI-family guards still green.
- **Delivery:** complete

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

## What was done (010)
- Re-checked **amvara3** `pos-back` (container started `2026-12-21T20:21:38Z`): **6h / 24h / 48h / since start** = **0** `Exception in ASGI`, **0** `Internal Server Error`. `500 Internal Server Error` access lines in 24h: **0**.
- Shared-dev HAProxy last 6h parsed statuses: **200** / **304** / **101** only; parsed **5xx = 0**.
- Local 001 digest (`2026-12-26T18:54:01Z`): pos-back section `(no heuristic matches in sampled window)`; **`G001_SEVERE_LOG_SIGNALS=0`**. Escalate dry-run of that digest: `SKIP=no-severe-pattern`.
- Shared-dev landing + `/api/health` via HAProxy **200** (`127.0.0.1:14202`). Puppeteer `test:landing-version` (`LANDING_VERSION_ONLY=1`) PASS (footer **2.3.156**).
- Production public checks: `https://satisfecho.de/api/health` **200** `{"status":"ok"}`; landing `/en/`, `/book/1`, `/waitlist/1`, `/delivery/1`, `/features`, `/login`, `/news`, `/manual-usuario` **200**. Puppeteer `test:amvara9-smoke` PASS. Unauthenticated `POST /api/tables/1/combine-open-orders` **401** (not 500). Invalid-token `POST /api/password-reset/confirm` **400** `password_reset_invalid` (the #477 SlowAPI 500 is not reproducing).
- Last successful **Deploy to amvara9** was `2026-12-26T01:12:20Z`. Last closed ASGI-family issue is **#518** at `2026-12-06T00:19:25Z` (~20 days before this file), so the default 48h family cooldown would not block a new escalate if the filing-host digest matched.
- Filing host **amvara9**: `ssh amvara9` does not resolve here; port 22 refused; port 60022 **Permission denied (publickey)**. Could not count filing-host `pos-back` ASGI/ISE lines.
- Shared-dev `Failed to send email` last line `2026-12-26 18:35:03`; count after 18:36Z = **0**. Did not reopen the archived SMTP work.
- Guards still present: lookback clamp, 48h closed-fingerprint cooldown, ASGI/ISE family match, loop self-reexec. `./scripts/test-001-severe-cooldown-lookback.sh` PASS (includes related ASGI family cooldown #518). `./scripts/test-001-last-review-iso.sh` PASS.
- Related pytest `-k 'combine_open or db_pool'`: **5 passed**.
- No `back/` / `front/` change. No standing request failure on accessible hosts or current public production paths.

**Delivery:** complete

## Testing instructions

1. **Severe cooldown / lookback / self-reexec / related ASGI family regression:**
   ```bash
   ./scripts/test-001-severe-cooldown-lookback.sh
   ```
   Expect `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509) + related ASGI family cooldown (#518)` (exit 0).

2. **Stamp lookback regression:**
   ```bash
   ./scripts/test-001-last-review-iso.sh
   ```
   Expect `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).

3. **No fresh ASGI/ISE on the coding-host stack (short window):**
   ```bash
   docker logs --since 6h pos-back 2>&1 | grep -c 'Exception in ASGI' || true
   docker logs --since 6h pos-back 2>&1 | grep -c 'Internal Server Error' || true
   ```
   Expect **0** and **0**.

4. **Smoke (shared-dev HAProxy):**
   ```bash
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health
   ```
   Expect **200** / **200**. Optional landing Puppeteer (`LANDING_VERSION_ONLY=1`) on that base URL.

5. **Production public smoke (no login):**
   ```bash
   curl -s https://satisfecho.de/api/health
   ```
   Expect `{"status":"ok"}`. Optional: `BASE_URL=https://www.satisfecho.de HEADLESS=1` production smoke script `front/scripts/test-amvara9-smoke.mjs`. Unauthenticated `POST /api/tables/1/combine-open-orders` should be **401**, not **500**. Invalid-token password-reset confirm should be **400**, not **500**.

6. **Related pytest (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python -m pytest -q --tb=no -k 'combine_open or db_pool'
   ```
   Expect all selected tests passed.

7. **Optional filing-host logs:** if the tester can SSH to amvara9, count `Exception in ASGI` / `Internal Server Error` on `pos-back` for `--since 6h`. If those counts are **> 0**, FAIL and return to WIP with the failing route (no raw log paste). If SSH is unavailable, PASS criteria 1-6 plus this note.

8. **Escalate skip on a clean digest:** a local 001 digest with no `Exception in ASGI` / `Internal Server` must print `SKIP=no-severe-pattern` from `scripts/agent-001-escalate-severe-logs.sh`. Confirm the escalate script still contains `asgi_family` and the three fingerprint names.

## Pass/fail criteria
- Criteria 1-6 PASS as written.
- Criterion 7: FAIL only if filing-host short-window counts are non-zero; unreachable SSH is not a FAIL by itself when 1-6 pass.
- Criterion 8: family fingerprints remain in the escalate script.

## Test report

1. **Date/time (UTC):** start `2026-12-26T19:21:49Z`, end `2026-12-26T19:22:47Z`. Log window: `pos-back` / `pos-front` / `pos-haproxy` `--since 6h` (and `--since 15m` recheck) around that interval. `pos-back` started `2026-12-21T20:21:38Z`.
2. **Environment:** host `amvara3`; branch `development` (`bbd66acaf`); compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; shared-dev `BASE_URL=http://127.0.0.1:14202`; production `https://satisfecho.de`. Last **Deploy to amvara9** success `2026-12-26T01:12:20Z` (`https://github.com/satisfecho/pos/actions/runs/51875807846`). No product deploy was required for this false re-file.
3. **What was tested:** 001 severe cooldown/lookback + related ASGI family (#518); last-review ISO stamp rotate; 6h ASGI/ISE counts on shared-dev `pos-back`; landing + `/api/health` smoke; production public health plus unauthenticated combine-open-orders and invalid-token password-reset; related pytest (`combine_open or db_pool`); optional filing-host SSH; escalate skip on a clean local 001 digest plus family fingerprints.
4. **Results:**
   - Criterion 1 (severe cooldown lookback + ASGI family): **PASS** - `./scripts/test-001-severe-cooldown-lookback.sh` exit 0; `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509) + related ASGI family cooldown (#518)`.
   - Criterion 2 (stamp lookback): **PASS** - `./scripts/test-001-last-review-iso.sh` exit 0; `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines`.
   - Criterion 3 (no fresh ASGI/ISE 6h): **PASS** - `Exception in ASGI` count **0**; `Internal Server Error` count **0**. Recheck 24h both **0**; `500 Internal Server Error` access lines 24h **0**. 15m recheck both **0**.
   - Criterion 4 (shared-dev smoke): **PASS** - `GET /` → **200**; `GET /api/health` → **200** `{"status":"ok"}`. Optional landing Puppeteer skipped: host has no `node`/`npm` (no host install).
   - Criterion 5 (production public smoke): **PASS** - `https://satisfecho.de/api/health` **200** `{"status":"ok"}`. Unauthenticated `POST /api/tables/1/combine-open-orders` **401** `Not authenticated`. Invalid-token `POST /api/password-reset/confirm` **400** `password_reset_invalid`. Optional `test-amvara9-smoke` skipped for the same missing host Node.
   - Criterion 6 (related pytest): **PASS** - `5 passed, 992 deselected` in the back container.
   - Criterion 7 (optional filing-host logs): **PASS** (SSH unavailable) - hostname `amvara9` did not resolve; production SSH port **Permission denied (publickey)**. Unreachable SSH is not a FAIL when 1-6 pass. Counts on filing-host `pos-back` were not collected.
   - Criterion 8 (escalate skip + family fingerprints): **PASS** - local digest `/tmp/pos-agent-loop/001-latest-context.txt` (`2026-12-26T19:20:23Z`) has **0** `Exception in ASGI` and **0** `Internal Server`; `pos-back` section `(no heuristic matches in sampled window)`; `G001_SEVERE_LOG_SIGNALS=0`. Escalate printed `SKIP=no-severe-pattern`. Script still contains `asgi_family` and fingerprints `asgi-exception`, `internal-server`, `asgi-exception+internal-server`.
5. **Overall:** **PASS**
6. **Delivery:** **complete**
7. **Product owner feedback:** This filing looks like another false re-file: shared-dev `pos-back` is clean for 6h/24h, public production health and the historically fragile combine-open-orders / password-reset paths are not 500ing, and the loop guards still skip a clean digest. Filing-host Docker logs remain unreadable from this tester host, so a true standing 500 on amvara9 is not independently counted; public paths and the last successful deploy do not show a live outage.
8. **URLs tested:** N/A - no browser. Curl checks:
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
   3. `https://satisfecho.de/api/health`
   4. `https://satisfecho.de/api/tables/1/combine-open-orders` (POST, unauthenticated)
   5. `https://satisfecho.de/api/password-reset/confirm` (POST, invalid token)
9. **Relevant log excerpts (last section):**
   - `pos-back` 6h: `Exception in ASGI` **0**; `Internal Server Error` **0**.
   - `pos-back` 24h: same counts **0**; `500 Internal Server Error` **0**.
   - `pos-haproxy` 6h parsed HTTP statuses: **101** / **200** / **304** / **400** / **401** / **404** / **422**; parsed **5xx = none**. A naive ` 5xx ` grep matched 5 lines whose quoted status was not 5xx (false positives).
   - `pos-front` 15m: error/TS/NG/bundle-failed matches **0**.
   - 001 digest `2026-12-26T19:20:23Z`: `G001_SEVERE_LOG_SIGNALS=0`; escalate `SKIP=no-severe-pattern`.
   - Smoke: shared-dev and production `/api/health` both `{"status":"ok"}`.
