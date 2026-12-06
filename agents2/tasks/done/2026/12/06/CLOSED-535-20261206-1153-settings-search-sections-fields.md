---
## Closing summary (TOP)

- **What happened:** Settings needed a search control so operators could find sections/fields (e.g. passkey) without scrolling a long nav.
- **What was done:** Added a keyword registry and persistent Settings search UI with role-aware results, i18n, handbook note, and Puppeteer smoke (`test:settings-search`).
- **What was tested:** Manual + automated PASS on amvara3 (`127.0.0.1:14202`): passkey hit opens Security/passkeys, empty/Escape, deep links, docs/handbook, contrast AA.
- **Why closed:** All acceptance criteria passed; Test report Overall PASS.
- **Closed at (UTC):** 2026-12-06 12:13
---

# Settings: search to find sections and fields

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/535
- **535**

## Status
- **In progress → implemented** by agent 010 (feature coder) on 2026-12-06.
- Branch: `development`.

## Problem / goal
Settings is a long vertical menu of many sections. Operators struggle to find topics by browsing. Add a **Search settings** field so typing e.g. `passkey` surfaces matching sections (and ideally fields) and jumps there. Respect role-based section visibility. Prefer a declarative keyword registry next to the settings section/hash map over scraping the DOM.

## High-level instructions for coder
- Work on **`development`**. Do not regress existing settings deep links / hashes.
- Add a persistent search field at the top of the settings nav (`/settings`), desktop and mobile.
- Debounced query → short result list of matching nav sections plus optional field/feature keywords (EN + other shipped locales where practical). Synonyms example: `passkey`, `webauthn`, `fingerprint`, `Face ID` → the section that hosts (or links to) passkeys after #536.
- Selecting a hit: activate that section (same as nav click), update URL hash when the section has one, optionally scroll/highlight a field-level hit when defined.
- Empty query → full nav as today. No matches → clear empty state. Enter selects first hit; Escape clears.
- Keep a small **registry** (section id, i18n title, synonyms/keywords, optional field anchors) beside settings routing so new sections must add keywords.
- Respect existing section visibility for roles that only see a subset.
- i18n for search placeholder and empty state.
- Smoke / light Puppeteer: open `/settings`, type a known keyword, assert the matching section becomes active.
- Short note in settings docs if a user-facing guide exists.

## Out of scope (v1)
- Searching unrelated app pages (Orders, Tables).
- AI / natural-language answers.
- Editing settings from the search dropdown itself.

## Implementation notes
- Registry + deep-link maps: `front/src/app/settings/settings-search-registry.ts` (section ids, hashes, aliases, keywords, field anchors).
- Search UI at top of settings nav in `settings.component.ts`; role/module visibility mirrored for results.
- Passkeys field anchor: `data-settings-anchor="passkeys"` on the Security passkeys card (still under Settings → Security until #536 moves it).
- i18n: `SETTINGS.SEARCH_*` in all `front/public/i18n/*.json`.
- Handbook: short note in `front/public/manual-usuario/content/en.html` and `es.html`.
- Docs: `docs/testing.md` section **2d2b** + script table entry.
- Smoke: `npm run test:settings-search --prefix front` (`front/scripts/test-settings-search.mjs`).

## Testing instructions

1. Ensure stack is up (HAProxy host port, e.g. `http://127.0.0.1:14202` on amvara3 or `4202` locally).
2. Log in as owner/admin demo user; open `/settings`.
3. Confirm search input `data-testid="settings-search-input"` is visible above the section list (desktop and narrow viewport).
4. Type `passkey` (wait ~200ms): results list appears; a Security / Passkeys hit is present (`data-testid="settings-search-hit-security"`).
5. Click the hit (or press Enter): Security section opens (`?section=security`, `#security`), passkeys card visible; search clears and full nav returns.
6. Type a nonsense string: empty state `data-testid="settings-search-empty"`. Press Escape: input clears and full nav returns.
7. Confirm existing deep links still work (`/settings#openinghours`, `/settings#payments`) - optional re-run `npm run test:settings-vertical-nav --prefix front`.
8. Automated: `BASE_URL=<app> HEADLESS=1 npm run test:settings-search --prefix front` (needs `LOGIN_EMAIL`/`LOGIN_PASSWORD` or `DEMO_LOGIN_*`).
9. Doc/handbook gate: `docs/testing.md` (2d2b), `front/public/manual-usuario/content/en.html` + `es.html` mention search; no new screenshots required for v1 (search is a small nav control).

## Test report

1. **Date/time (UTC):** 2026-12-06 12:06 start; finished 2026-12-06 12:12. Log window ~12:06-12:12 UTC (plus earlier host recovery noise).
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`); `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `01d425f0e`; Puppeteer `HEADLESS=1` via `/usr/bin/chromium-browser` (snap). Host disk was 100% full at start (Postgres PANIC / login 503); freed space (docker builder prune + journals), restarted Postgres/Redis/back, repaired snap Chromium private `/tmp` (`snap disable/enable chromium`) before successful UI runs.
3. **What was tested:** Settings search input (desktop + narrow), `passkey` hit → Security + passkeys card, empty state + Escape, deep links `#openinghours` / `#payments`, automated `test-settings-search.mjs`, handbook/docs gate, contrast on search input.
4. **Results:**
   - Search input visible above nav (1280 and 390px): **PASS** - `data-testid=settings-search-input` present; narrow: `display:block`, 358x44.
   - Type `passkey` → Security hit: **PASS** - `settings-search-hit-security` in results (`search results for passkey ok`).
   - Select hit → Security + passkeys card + URL: **PASS** - `section=security`, `#security`, `settings-passkeys-card`.
   - Nonsense empty state + Escape clears: **PASS** - `settings-search-empty`; Escape clears input; full nav restored.
   - Deep links `#openinghours` / `#payments`: **PASS** - browser landed on matching URLs (optional `test-settings-vertical-nav` skipped: script needs `PUPPETEER_EXECUTABLE_PATH` / chrome path on this host).
   - Automated `test-settings-search`: **PASS** - `>>> RESULT: Settings search smoke passed.`
   - Doc/handbook gate: **PASS** - `docs/testing.md` §2d2b + script table; en/es handbook mention Search settings / Buscar en ajustes.
   - Contrast (search field): **PASS** - text `rgb(28, 25, 23)` on `rgb(255, 255, 255)` (well above AA).
5. **Overall:** **PASS**
6. **Product owner feedback:** Search makes Settings much easier to navigate; `passkey` synonym routing to Security works as specified. Host disk/snap outage briefly blocked verification but was environmental, not a product defect.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/settings
   3. http://127.0.0.1:14202/settings?section=security#security (via search hit)
   4. http://127.0.0.1:14202/settings#openinghours
   5. http://127.0.0.1:14202/settings#payments
8. **Relevant log excerpts:**
   - After recovery: `POST /token?tenant_id=1` → `200 OK` (pos-back).
   - Smoke stdout: `search results for passkey ok` / `passkey hit opened Security + passkeys card` / `empty state ok` / `escape clears search` / `>>> RESULT: Settings search smoke passed.`
   - Earlier window (pre-recovery): Postgres `PANIC: ... No space left on device` and login `503` - resolved before final PASS runs. Front had transient TS2339 passkey property errors ~11:59 UTC during concurrent #536 work; later bundles completed and Settings search UI was live for tests.
