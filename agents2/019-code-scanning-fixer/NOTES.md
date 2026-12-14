# 019 Code Scanning fixer - notes

Silent-ish loop agent. Drains GitHub **Code scanning** alerts **one per full cycle**.

## Defaults (2026-12-14)

| Decision | Choice |
|----------|--------|
| Cadence | Every full loop when open alerts exist |
| Cap | **1** alert per run |
| Order | `error` first, then `warning` / `note`; then alert number |
| Fix vs FEAT | Fix in-tree when clear; open `code-scanning` issue when large |
| Dismiss | Allowed for test-script false positives with reason |
| Serial gate | Skip while any open issue has label **`code-scanning`** |

## Commands

```bash
# List open alerts
gh api 'repos/satisfecho/pos/code-scanning/alerts?state=open&per_page=100'

# Dismiss
gh api -X PATCH "repos/satisfecho/pos/code-scanning/alerts/N" \
  -f state=dismissed \
  -f dismissed_reason='used in tests' \
  -f dismissed_comment='Puppeteer test helper only.'
```

## Related

- Dependabot merges: **017**
- Security hunt issues: **016**
- Policy: `docs/0114-security-program.md`, `SECURITY.md`
