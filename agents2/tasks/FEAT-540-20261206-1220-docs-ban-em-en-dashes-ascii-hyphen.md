# Docs: ban em/en dashes in Markdown - use ASCII hyphen only

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/540
- **540**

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
