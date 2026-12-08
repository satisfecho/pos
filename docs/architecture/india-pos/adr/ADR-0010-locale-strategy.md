# ADR-0010 - Locale strategy

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `UI_UX_SPECIFICATION.md`, `PRODUCT_REQUIREMENTS.md`

## Context

The frontend uses `@ngx-translate` with bundles served from `/i18n/`. Ten bundles exist: `ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ur`, `zh-CN`. There is no `mr` bundle. The language list is hard-coded in `language.service.ts`. Money formatting depends on the locale passed to `Intl`. Fonts are loaded from Google Fonts, which fails on an isolated LAN.

## Decision

1. Support exactly `en`, `hi`, and `mr` in the India build, while leaving other bundles in the repository for upstream compatibility.
2. Register `en-IN`, `hi-IN`, and `mr-IN` Angular locale data.
3. Add `mr.json` with key parity against `en.json`, reviewed by a native speaker.
   - Acceptance is staged: MR-1 technical completeness (exact key parity, registered locale), MR-2 human review, MR-3 pilot release approval. See `UI_UX_SPECIFICATION.md` section 5.1. MR-1 is code; MR-2 and MR-3 are release gates.
4. Self-host Latin and Devanagari fonts and apply the Devanagari stack through `:lang(hi)` and `:lang(mr)`.
5. Use Latin digits for money and quantities in all three languages for scanning speed, with Indian digit grouping.
6. Keep RTL support intact for upstream languages but do not expose them in the India build.
7. Store tenant default language and timezone, defaulting to `en` and `Asia/Kolkata`.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep all ten languages visible | Confusing product surface, unsupported translations |
| Machine-translate Marathi without review | Quality and trust risk in a commercial product |
| Devanagari digits for money | Slower to scan at the counter, and printers may not support them |
| Runtime translation service | External dependency, offline failure, data leakage |

## Consequences

Positive:

- A coherent language surface.
- Correct Indian formatting.
- Offline-safe fonts.

Negative:

- Translation maintenance for three languages.
- Marathi review is a schedule dependency.
- Other bundles become dead weight, retained only for merges.

## Enforcement

- i18n key parity test for `en`, `hi`, `mr`.
- Smoke test that no external font request is made.
- Formatting unit tests for Indian grouping and paise.
