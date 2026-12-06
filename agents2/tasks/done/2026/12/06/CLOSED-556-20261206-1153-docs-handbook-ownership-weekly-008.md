---
## Closing summary (TOP)

- **What happened:** Issue #556 asked for docs/handbook ownership gates and a Dec 2026 handbook refresh for Waiter floor, delivery, and service-run.
- **What was done:** Ownership RACI and agent prompt cross-links were added; handbook chips, en/es content, locale fallbacks, and waiter-floor screenshots were updated.
- **What was tested:** Tester PASS on ownership/prompts, Dec 2026 freshness, waiter-floor PNG, and `/manual-usuario` HTTP 200 on amvara3 (`127.0.0.1:14202`).
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 17:25
---

# Docs + user handbook stay current (coder/tester gates + weekly 008)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/556
- **556**

## Status
- **WIP → UNTESTED:** ownership docs + agent prompt cross-links + 008 handbook drift checklist + handbook freshness (Dec 2026 chip, Waiter floor / delivery / service-run in en+es, locale fallback notes, waiter-floor PNG).

## Problem / goal
Keep contributor docs (`docs/`, `ROADMAP.md`, `CHANGELOG.md`) and the public user handbook (`/manual-usuario` → `front/public/manual-usuario/`) in sync with shipped features. Ownership RACI is already sketched on the issue and partly in `docs/agent-loop.md` (**Documentation ownership**): coder authors at ship time, tester gates, **008** weekly drift catch-up, closer and **015** stay out of handbook authorship. Handbook chip still lags (e.g. "Updated: May 2026") while Waiter floor and later 2026 slices shipped. Issue comment also requires layout/screenshot refresh when UI screens change.

## High-level instructions for coder
- Work on **`development`**. Do not invent secrets or paste live PII into handbook screenshots.
- Confirm / complete the short **Documentation ownership** section in `docs/agent-loop.md` and cross-link from `agents2/002-coder` / `010-feature-coder` / `020-test` / `008-enhancement-reviewer` prompts so agents know who authors vs who gates vs who sweeps weekly.
- Extend **008** weekly enhancement reviewer to flag handbook + Features marketing gaps vs recent CLOSED / CHANGELOG (queue `FEAT-0-*` when drift is real). Do **not** overload **015** with docs freshness.
- Refresh handbook freshness: update "Updated" chip / relevant `en.html` + `es.html` sections for major shipped areas that are still missing or stale (Waiter floor, delivery, service-run as called out on the issue). Other locales may fall back to English with a note if needed.
- When touching layout docs: re-capture matching PNGs under `docs/screenshots/` and/or `front/public/manual-usuario/img/` with ~24-48px margin; demo data only; no secrets/PII. Follow `docs/screenshots/how-to-capture-screenshots-automatically.md`.
- Ensure Testing / Acceptance language for feature tasks can list doc + handbook paths so **020** can fail a task when those checks are required and missing.
- Prefer small, clear edits over rewriting the whole handbook in one pass.
- Smoke: handbook route loads (`/manual-usuario` or locale path); spot-check linked images; no need for app code changes unless a doc link is broken in the SPA.

## Out of scope
- Using closer (**030**) or **015** as handbook authors.
- Full marketing rewrite of `/features` beyond noting gaps for **008**.

## What was implemented
- Confirmed **Documentation ownership** in `docs/agent-loop.md`; added pointer to agent prompts.
- Cross-linked ownership + tester gate language in `agents2/002-coder/CODER.md`, `agents2/010-feature-coder.md`, `agents2/020-test.md`.
- Strengthened **008** weekly handbook + Features drift wording; findings template checklist for `#556`.
- Handbook: Updated chip → December 2026 (all locales); Waiter floor + Satisfecho Delivery + service-run coverage in `en.html` / `es.html`; EN/ES fallback callouts on other locales.
- New demo screenshot: `front/public/manual-usuario/img/waiter-floor.png` and `docs/screenshots/waiter-floor.png`; indexed in `docs/screenshots/README.md`.

## Testing instructions

### What to verify
1. Ownership section exists and matches RACI (coder authors, tester gates, 008 weekly, not closer/015).
2. Agent prompts reference that ownership (002 / 010 / 020 / 008).
3. Handbook freshness: chip is December 2026; en+es mention Waiter floor, delivery, service run; other locales have fallback note.
4. Waiter floor PNG exists and loads; no secrets / live PII (demo names OK).
5. `/manual-usuario` loads.

### How to test
- `BASE_URL=http://127.0.0.1:14202` (or local HAProxy port).
- `curl -s -o /dev/null -w "%{http_code}" "$BASE_URL/manual-usuario/"` expect **200**.
- `curl -s -o /dev/null -w "%{http_code}" "$BASE_URL/manual-usuario/img/waiter-floor.png"` expect **200**.
- `curl -s "$BASE_URL/manual-usuario/content/en.html" | grep -E 'December 2026|waiter-floor|Satisfecho Delivery|Service run'`.
- `curl -s "$BASE_URL/manual-usuario/content/es.html" | grep -E 'diciembre de 2026|waiter-floor|Satisfecho Delivery|Service run'`.
- Spot-open `/manual-usuario` in a browser; confirm Waiter floor figure and Updated chip.
- Optional: `rg -n "Documentation ownership|#556|handbook" docs/agent-loop.md agents2/002-coder/CODER.md agents2/010-feature-coder.md agents2/020-test.md agents2/008-enhancement-reviewer.md`.

### Docs / handbook paths to gate
- `docs/agent-loop.md` (Documentation ownership)
- `docs/screenshots/README.md`
- `docs/screenshots/waiter-floor.png`
- `docs/screenshots/how-to-capture-screenshots-automatically.md` (existing framing rules; no rewrite required unless broken)
- `front/public/manual-usuario/content/en.html`
- `front/public/manual-usuario/content/es.html`
- `front/public/manual-usuario/content/{ca,de,fr,bg,hi,ur,zh-CN}.html` (chip + fallback note)
- `front/public/manual-usuario/img/waiter-floor.png`
- `agents2/002-coder/CODER.md`
- `agents2/010-feature-coder.md`
- `agents2/020-test.md`
- `agents2/008-enhancement-reviewer.md`
- `agents2/008-enhancement-reviewer/findings-template.md`

### Pass / fail
- **PASS** if handbook route + waiter-floor image return 200, en/es show Dec 2026 + Waiter/delivery/service-run text, ownership/prompt cross-links present, screenshot is usable demo UI without secrets.
- **FAIL** if chip still says May 2026, Waiter floor section/image missing, or required ownership/008 gate language absent.

## Test report

1. **Date/time (UTC):** 2026-12-06 17:25:04 start - 17:25:40 end. Log window: `docker logs --since 15m` (pos-haproxy / pos-front / pos-back).
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + amvara3 overlay). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` (synced via `./scripts/git-sync-development.sh` before claim).
3. **What was tested:** Documentation ownership RACI + agent prompt cross-links; handbook Dec 2026 freshness (en/es Waiter floor / Satisfecho Delivery / Service run); locale fallback notes + chips; waiter-floor PNG gate; `/manual-usuario` HTTP smoke.
4. **Results:**
   - Ownership RACI in `docs/agent-loop.md` (coder authors, tester gates, 008 weekly, not closer/015): **PASS** - section `## Documentation ownership` present with matching table + rule.
   - Agent prompts 002 / 010 / 020 / 008 reference ownership: **PASS** - CODER.md / 010-feature-coder.md / 020-test.md `#556` sections; 008-enhancement-reviewer.md + findings-template handbook drift checklist.
   - Handbook chip December 2026 (all locales): **PASS** - en `Updated: December 2026`; es `Actualizado: diciembre de 2026`; ca/de/fr/bg/hi/ur/zh-CN chips also Dec 2026; no May 2026 chips remain.
   - en+es Waiter floor / delivery / service-run: **PASS** - en `#waiter-floor`, Satisfecho Delivery, Service run bullets; es `Piso waiter` + same topics; img `waiter-floor.png` referenced.
   - Locale EN/ES fallback notes: **PASS** - `data-note="handbook-en-es-fallback"` on ca/de/fr/bg/hi/ur/zh-CN.
   - Waiter floor PNG exists, loads, demo-only (no secrets/PII): **PASS** - file 1136x665 / 54507 bytes; HTTP 200 `image/png`; identical under `docs/screenshots/` and `manual-usuario/img/`; demo waitlist names (Jonas Berg, Claire Dupont, …); plan + rail visible, not empty desktop.
   - `/manual-usuario` + image HTTP 200: **PASS** - route and PNG both 200 (haproxy access log confirms).
5. **Overall:** **PASS**
6. **Product owner feedback:** Ownership and weekly 008 drift catch-up are documented where agents look, and the public handbook no longer looks stuck in May 2026. Waiter floor screenshot is clear enough for the handbook figure. Ongoing freshness still depends on coders listing paths and 008 sweeping - this slice correctly sets that gate.
7. **URLs tested:**
   1. http://127.0.0.1:14202/manual-usuario/
   2. http://127.0.0.1:14202/manual-usuario
   3. http://127.0.0.1:14202/manual-usuario/img/waiter-floor.png
   4. http://127.0.0.1:14202/manual-usuario/content/en.html
   5. http://127.0.0.1:14202/manual-usuario/content/es.html
8. **Relevant log excerpts:**
```
haproxy: GET /manual-usuario/ HTTP/1.1 -> 200
haproxy: GET /manual-usuario/img/waiter-floor.png HTTP/1.1 -> 200 (54733)
haproxy: GET /manual-usuario/content/en.html HTTP/1.1 -> 200
haproxy: GET /manual-usuario/content/es.html HTTP/1.1 -> 200
curl -sI .../waiter-floor.png -> HTTP/1.1 200 OK content-type: image/png content-length: 54507
```
