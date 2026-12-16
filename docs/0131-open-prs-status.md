# Open PRs status (satisfecho/pos)

**Date:** 2026-12-16 (updated after Python 3.15 land)

## Why the queue is stuck

Routine product work does **not** use PRs (agents push `development`). Open PRs are almost all **Dependabot majors**. Agent **017** drains patch/minor only. It **will not** auto-merge majors. That is intentional (exact pins, peer sets, runtime risk). See `agents2/017-dependabot-steward/NOTES.md` and `docs/agent-loop.md` step 017.

Safe greens were already squash-merged on 2026-12-14 (`#609`-`#615`). What remains needs a **coordinated upgrade on `development`**, then close/supersede the Dependabot PR.

## Closed / superseded

| PR | What | Result |
|----|------|--------|
| [#636](https://github.com/satisfecho/pos/pull/636) | Docker `python` 3.12 → 3.15 | Landed on `development` (image + audit workflow + pytest). Close/supersede Dependabot PR. |

## Open now

| PR | What | Blocker | Next step |
|----|------|---------|-----------|
| [#646](https://github.com/satisfecho/pos/pull/646) | Human: Japanese `ja` i18n | No review; AI draft; author says no native review yet; no CI checks reported on branch | Human review (legal/privacy copy + UI smoke), then merge to `development` or request changes |
| [#641](https://github.com/satisfecho/pos/pull/641) | `puppeteer-core` 23 → 26 | Major; smoke-test impact | Coordinated bump + smoke on `development`, then close PR |
| [#638](https://github.com/satisfecho/pos/pull/638) | `@ngx-translate/http-loader` 16 → 18 | Red CI (`ERESOLVE`); needs `core` ≥18 too | Exact-pin **core + http-loader** together on `development`, close PR |
| [#637](https://github.com/satisfecho/pos/pull/637) | `jasmine-core` 5 → 7 | Major test runner | Coordinated bump with jasmine types if needed; run `ng test` smoke; close PR |
| [#617](https://github.com/satisfecho/pos/pull/617) | `ag-grid-community` 35 → 37 | Red SEO; needs matching `ag-grid-angular` | Exact-pin **community + angular** together; smoke Reports; close PR |
| [#616](https://github.com/satisfecho/pos/pull/616) | `@types/node` 22 → 26 | Ties to Node 26 Docker | Do with Node Docker plan; do not merge alone |
| [#603](https://github.com/satisfecho/pos/pull/603) | Docker `node` 22 → 26 | Runtime major | Front image + `@types/node` plan + smoke; close both `#603` and `#616` |

## Preflight snapshot (2026-12-16)

- Dependabot open: **6** after closing `#636` (plus human `#646`)
- Merge candidates (safe auto-merge): **0**
- Failed CI: **`#638`, `#617`**
- Steward `needs_cursor`: stuck majors remain

## Recommended order to clear the queue

1. Review / decide **#646** (human product PR).
2. Peer-set upgrades that unblock red CI: **ngx-translate** (`#638`), **ag-grid** (`#617`).
3. Dev-only / lower risk: **jasmine** (`#637`), **puppeteer-core** (`#641`).
4. Runtime majors last: **Node 26** (`#603`+`#616`).
