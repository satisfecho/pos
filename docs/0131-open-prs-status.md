# Open PRs status (satisfecho/pos)

**Date:** 2026-12-16 (Dependabot majors cleared on `development`)

## Why the queue was stuck

Routine product work does **not** use PRs (agents push `development`). Open PRs were almost all **Dependabot majors**. Agent **017** drains patch/minor only. It **will not** auto-merge majors. That is intentional (exact pins, peer sets, runtime risk). See `agents2/017-dependabot-steward/NOTES.md` and `docs/agent-loop.md` step 017.

Safe greens were squash-merged on 2026-12-14 (`#609`-`#615`). Remaining majors needed a **coordinated upgrade on `development`**, then close/supersede each Dependabot PR.

## Closed / superseded (2026-12-16)

| PR | What | Result |
|----|------|--------|
| [#646](https://github.com/satisfecho/pos/pull/646) | Human: Japanese `ja` i18n | Merged to `development` |
| [#636](https://github.com/satisfecho/pos/pull/636) | Docker `python` 3.12 → 3.15 | Landed on `development`; PR closed |
| [#638](https://github.com/satisfecho/pos/pull/638) | `@ngx-translate/http-loader` 16 → 18 | Landed with **core 18.1.0** + v18 provider/pipe migration; PR closed |
| [#617](https://github.com/satisfecho/pos/pull/617) | `ag-grid-community` 35 → 37 | Landed with matching **`ag-grid-angular` 37.0.0**; PR closed |
| [#637](https://github.com/satisfecho/pos/pull/637) | `jasmine-core` 5 → 7 | Landed with **`@types/jasmine` 7.0.0**; PR closed |
| [#641](https://github.com/satisfecho/pos/pull/641) | `puppeteer-core` 23 → 26 | Landed `26.1.0`; PR closed |
| [#616](https://github.com/satisfecho/pos/pull/616) | `@types/node` 22 → 26 | Landed with Node Docker 26; PR closed |
| [#603](https://github.com/satisfecho/pos/pull/603) | Docker `node` 22 → 26 | Landed `node:26.15.0-alpine` (dev+prod); PR closed |

## Open now

None from the Dependabot major queue above. Re-check with `gh pr list --state open`.

## Smoke notes (local)

- Front image Node **v26.15.0**; Angular bundle OK (NG8113 unused-import warnings only).
- `LANDING_VERSION_ONLY=1` Puppeteer landing smoke **PASS**.
- Staff login smoke may hit `otp_required` for demo MFA users (unrelated to these bumps).
