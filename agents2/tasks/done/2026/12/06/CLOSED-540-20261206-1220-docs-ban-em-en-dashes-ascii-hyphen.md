---
## Closing summary (TOP)

- **What happened:** Docs and agent Markdown banned typographic long dashes in favor of ASCII hyphens, with an enforceable check.
- **What was done:** Swept live `.md`/`.mdc` for U+2014/U+2013/U+2012/U+2212, added `scripts/check-markdown-no-long-dashes.py`, and wired `--staged` into pre-commit; documented the ban in the workspace rule and related docs.
- **What was tested:** Full-tree check exit 0, README clean, rule/docs present, staged negative detection exit 1, pre-commit secret smoke still OK - overall **PASS**.
- **Why closed:** All testing criteria passed; docs/lint only, no product UI risk.
- **Closed at (UTC):** 2026-12-06 12:37
---

# Docs: ban em/en dashes in Markdown - use ASCII hyphen only

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/540
- **540**

## Status
- **Implemented** 2026-12-06 (agent 010) - swept live `.md`/`.mdc`, added check script + pre-commit `--staged` gate

## Problem / goal
Typographic long dashes (em dash U+2014, en dash U+2013, figure dash U+2012, Unicode minus U+2212) appear in first-party Markdown and are harder to edit in terminals. Prefer plain ASCII hyphen `-` (or rephrase). Keep intentional `--` in shell/CLI examples and code fences. Do not change URLs or code identifiers. Workspace rule already exists: `.cursor/rules/markdown-no-long-dashes.mdc`. Root `README.md` should stay clean.

## High-level instructions for coder
- Work on **`development`**. Docs/rules only unless a tiny lint helper is needed; no app behaviour change.
- Sweep first-party `.md` / `.mdc` under `docs/`, `.cursor/rules/`, `agents2/*.md` (not mass-rewrite `agents2/tasks/done/` unless already editing), and confirm root `README.md` stays free of long dashes.
- Optionally add or extend a small check (script / pre-commit / CI) that fails when those code points appear outside ignore paths (`node_modules`, archived done tasks if desired).
- Do not rewrite `node_modules` or vendor trees. Do not alter intentional ASCII `--` in examples.
- Smoke: grep/check script reports clean on swept paths; rule file still documents the ban.

## Out of scope
- Rewriting all historical `agents2/tasks/done/` archives in bulk.
- Changing product UI copy in `front/public/i18n` unless those files are in scope of the same sweep and the issue asks for Markdown only (prefer Markdown / `.mdc` first).

## What was done
- Replaced U+2014 / U+2013 / U+2012 / U+2212 with ASCII `-` in live docs and agent prompts (12 files under `docs/` and `agents2/`; left `agents2/tasks/done/` alone). Root `README.md` / `AGENTS.md` / `CHANGELOG.md` were already clean.
- Added `scripts/check-markdown-no-long-dashes.py` (full tree + `--staged`).
- Wired `--staged` into `scripts/git-hooks/pre-commit` after the secret scan.
- Documented in `.cursor/rules/markdown-no-long-dashes.mdc`, `docs/README.md`, `docs/agent-cursor-rules.md`, `docs/0102-pre-commit-secret-scan.md`.

## Testing instructions
1. From repo root: `python3 scripts/check-markdown-no-long-dashes.py` - expect exit **0** (no output).
2. Confirm root `README.md` has none of U+2014 / U+2013 / U+2012 / U+2212 (e.g. `python3 -c "from pathlib import Path; t=Path('README.md').read_text(); assert not any(c in t for c in '\u2014\u2013\u2012\u2212')"`).
3. Confirm rule still documents the ban: `.cursor/rules/markdown-no-long-dashes.mdc` and row in `docs/agent-cursor-rules.md`.
4. Negative check: create a temp file with an em dash, `git add` it, run `python3 scripts/check-markdown-no-long-dashes.py --staged` - expect exit **1**; unstage/remove after.
5. Optional: `./scripts/test-pre-commit-secrets.sh` still passes (secret scan unchanged; dash check is a no-op on non-md fixtures).
6. Docs paths updated (for tester gate): `docs/README.md`, `docs/agent-cursor-rules.md`, `docs/0102-pre-commit-secret-scan.md`, plus cleaned content under `docs/0020-*.md`, `docs/0059-*.md`, `docs/0074-*.md`, `docs/0091-*.md`, `docs/0094-*.md`, `docs/pos-dev-amvara3.md`.

## Test report

1. **Date/time (UTC):** 2026-12-06 12:37:03 - 12:37:12 UTC. Log window: docs/scripts only (no product UI change); incidental `pos-back` access logs in same minute unrelated to this task.
2. **Environment:** branch `development` (synced). Local check via host `python3` on repo root. App stack up (`BASE_URL=http://127.0.0.1:14202` health 200) but not required for this docs/lint task. Compose: `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay; HAProxy `127.0.0.1:14202`).
3. **What was tested:** Full-tree long-dash check; README free of banned code points; rule + agent-cursor-rules index; staged negative detection; pre-commit secret smoke still OK; listed docs paths exist and clean.
4. **Results:**
   - Full tree `python3 scripts/check-markdown-no-long-dashes.py` exit 0 - **PASS**
   - `README.md` assert no U+2014/U+2013/U+2012/U+2212 - **PASS**
   - `.cursor/rules/markdown-no-long-dashes.mdc` documents ban; `docs/agent-cursor-rules.md` has Markdown dashes row with check script - **PASS**
   - Staged negative: `docs/_tmp-dash-check-540-negative.md` with em dash → `--staged` exit 1 and reports `em dash (U+2014)`; file unstaged and removed - **PASS** (note: `tmp/` is gitignored, so negative fixture used under `docs/` then deleted)
   - `./scripts/test-pre-commit-secrets.sh` - OK: pre-commit secret scan smoke passed - **PASS**
   - Docs gate paths present and free of banned dashes (`docs/README.md`, `docs/agent-cursor-rules.md`, `docs/0102-pre-commit-secret-scan.md`, `docs/0020-*.md`, `0059`, `0074`, `0091`, `0094`, `pos-dev-amvara3.md`); pre-commit hook references check script - **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** The ban is enforceable end-to-end: live tree is clean, the rule is documented, and the staged gate catches a deliberate em dash. No product UI risk from this change; archive under `agents2/tasks/done/` correctly left alone.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts:** N/A for product containers (docs/scripts verification only). Check script negative output: `docs/_tmp-dash-check-540-negative.md:2: em dash (U+2014)`. Full-tree run: exit 0, no output.
