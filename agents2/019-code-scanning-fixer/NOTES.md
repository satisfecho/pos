# 019 Code Scanning fixer - notes

Drains GitHub **Code scanning** alerts **one per full cycle**, prioritizing real security findings.

## Why this exists

CodeQL alerts on this repo include **path injection**, **clear-text logging of secrets**, and **URL redirection** in production paths. Treat them as serious. Test-script warnings are secondary.

## Lessons (2026-12-14)

| Lesson | Fix |
|--------|-----|
| Alert open on UI but **fixed on `development`**, open on `master` | Preflight marks **PROMOTE_PENDING**; do not pick; do not open a blocking issue |
| Opening `code-scanning` issue for “wait for promote” | **Paused the whole 019 queue** - forbidden |
| Hard skip on any open `code-scanning` issue | Softened: only **agent:wip** / task queue blocks |
| One alert per cycle | Keep - but do not stall on promote-pending |
| UI still shows 25 open after fixes | Code Scanning default branch is **master**. If **009** fails, alerts stay open even when `actionable_count=0` on development |
| 009 dirty-tree block (2026-12-15) | Steward `last-scan.json` / `last-actions.json` were **not** in promote stamp allowlist → promote failed every cycle. Fixed in `scripts/promote-development-to-master.sh` |

## Defaults

| Decision | Choice |
|----------|--------|
| Cadence | Every full loop when actionable alerts exist |
| Cap | **1** alert per run |
| Order | error first, then warning; skip promote-pending |
| Dismiss | Test scripts OK; never path-injection / secret logs / redirects without fix |

## Related

- Dependabot: **017**
- Security hunt (non-CodeQL): **016**
- Promote: **009** (clears master instances after development fixes)
- Policy: `docs/0114-security-program.md`
