# Docs + user handbook stay current (coder/tester gates + weekly 008)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/556
- **556**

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
