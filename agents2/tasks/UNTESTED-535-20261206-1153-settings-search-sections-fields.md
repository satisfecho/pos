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
