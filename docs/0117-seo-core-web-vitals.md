# Core Web Vitals measurement (public marketing)

**Created:** 2026-12-05  
**Issue:** [#516](https://github.com/satisfecho/pos/issues/516) (Phase 2 epic [#512](https://github.com/satisfecho/pos/issues/512))

This note explains **how** to measure Core Web Vitals (CWV) for Satisfecho marketing URLs. It does **not** claim ranking wins from CWV alone. Pair lab/field numbers with Search Console / Bing evidence when discussing SEO outcomes ([0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md), [0055-public-seo.md](0055-public-seo.md)).

## What to measure

| Metric | Good (mobile field, typical Google threshold) | Notes |
|--------|-----------------------------------------------|-------|
| **LCP** (Largest Contentful Paint) | ≤ 2.5 s | Hero / main content paint |
| **INP** (Interaction to Next Paint) | ≤ 200 ms | Replaces FID for field CWV |
| **CLS** (Cumulative Layout Shift) | ≤ 0.1 | Layout stability |

Also useful (not CWV trio): TTFB, FCP, Speed Index, total blocking time (lab).

## Surfaces to sample

Prefer locale-prefixed marketing URLs (canonical apex):

1. `https://satisfecho.de/en/` (home)
2. `https://satisfecho.de/en/features`
3. `https://satisfecho.de/en/pricing`
4. Optional: one feature detail, e.g. `/en/features/qr-menu`, and `/de/` or `/es/` for locale parity

Do not treat staff/auth shells (`/login`, `/dashboard`) as CWV accept criteria for public SEO.

## Procedures

### A. PageSpeed Insights (lab + field when available)

1. Open [PageSpeed Insights](https://pagespeed.web.dev/) (or API `pagespeedonline/v5/runPagespeed`).
2. Analyze each sample URL with **Mobile** and **Desktop**.
3. Record **field** data (CrUX) when shown: LCP / INP / CLS category + p75.
4. Record **lab** Lighthouse performance score + LCP / CLS / TBT (lab has no INP; use TBT as a proxy signal only).
5. Paste numbers into the snapshot table below (date + tool + strategy).

API example (optional; subject to Google quota):

```bash
curl -sS "https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=https%3A%2F%2Fsatisfecho.de%2Fen%2F&strategy=mobile&category=PERFORMANCE" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); a=d['lighthouseResult']['audits'];
print('LCP', a['largest-contentful-paint'].get('displayValue'));
print('CLS', a['cumulative-layout-shift'].get('displayValue'));
print('score', d['lighthouseResult']['categories']['performance']['score'])"
```

### B. Chrome UX Report / Search Console (field)

1. Google Search Console → **Experience** → **Core Web Vitals** (or CrUX Dashboard) for `satisfecho.de`.
2. Note URL group (Origin vs URL) and period (28-day rolling).
3. Record share of URLs **Good** / **Needs improvement** / **Poor** for LCP, INP, CLS.
4. Prefer field over a single lab run when discussing real-user experience.

### C. Local / CI lab (optional)

- Production-static dist + `npm run serve:seo-static` exercises JS-off HTML; it is **not** a substitute for CrUX.
- Exhaustive SEO content checks: `npm run test:seo-sitemap` / `npm run test:seo-js-off` ([#516](https://github.com/satisfecho/pos/issues/516)).
- Lighthouse CI may be added later; do not block deploys on a single lab score without a documented budget.

## Snapshot - 2026-12-06 (lab UI) - baseline before #565

Manual **PageSpeed Insights / Lighthouse** on apex home (emulated **Moto G Power**, **Slow 4G**, Lighthouse 13.6.0). Screenshot: [`screenshots/lighthouse-satisfecho-de-mobile-2026-12-06.jpg`](screenshots/lighthouse-satisfecho-de-mobile-2026-12-06.jpg). Tracking fix: **[#565](https://github.com/satisfecho/pos/issues/565)**.

| URL | Strategy | Tool | LCP | INP / TBT | CLS | Perf score | Notes |
|-----|----------|------|-----|-----------|-----|------------|-------|
| `https://satisfecho.de/` (marketing home) | mobile Slow 4G | Lighthouse UI | **5.9 s** | TBT 20 ms | **0.594** | **56** | FCP 0.8 s; Speed Index 1.3 s; A11y 98 / BP 100 / SEO 100. **Agentic 1/3** (must pass - see #565). Hero JPEG opportunity: `hero-pos-restaurant.jpg` ~251 KiB / 1152×864 vs ~362×272 display (~235 KiB savings). Soft HTML 404 on `/.well-known/ai-catalog.json`. A11y: **no main landmark** (`<html lang="en" dir="ltr">` / landing has no `<main>`). |

**Field (CrUX / GSC):** not pulled in this pass. Prefer field for real-user claims after fixes land.

## Fix shipped on development (#565) - 2026-12-06

Code on **`development`** (needs promote + amvara9 deploy before production lab re-run):

- Hero: AVIF/WebP/JPEG `srcset` + `sizes`, compressed display widths (384-1152), `fetchpriority="high"`, LCP preload in landing head.
- CLS: self-hosted Instrument Serif with `font-display: optional`; system UI stack on landing (no Inter remote FOUT); defer orb/tilt motion until after first paint; reserved 4:3 hero box.
- A11y: landing primary content wrapped in `<main id="main-content">`.
- Agentic soft-404: nginx + `serve-seo-static` return **hard JSON 404** for `/.well-known/ard.json` and `/.well-known/ai-catalog.json` (no HTML `error_page` body). No invented WebMCP/ARD catalog.

| URL | Strategy | Tool | LCP | INP / TBT | CLS | Perf score | Notes |
|-----|----------|------|-----|-----------|-----|------------|-------|
| `https://satisfecho.de/en/` (marketing home) | mobile | PSI / Lighthouse UI | *re-measure after deploy* | - | *target ≤0.1* | *target ≥90* | Re-run mobile lab after amvara9 ships this commit; attach screenshot under `docs/screenshots/` and fill this row. |

## Snapshot - 2026-12-05

Recorded while implementing #516. **PageSpeed Insights API** returned HTTP **429** (daily query quota exceeded for the default consumer project). No lab or field numbers are invented below.

| URL | Strategy | Tool | LCP | INP / TBT | CLS | Perf score | Notes |
|-----|----------|------|-----|-----------|-----|------------|-------|
| `https://satisfecho.de/en/` | mobile | PSI API | - | - | - | - | Quota exceeded 2026-12-05; re-run PSI UI manually |
| `https://satisfecho.de/en/features` | mobile | PSI API | - | - | - | - | Same |
| `https://satisfecho.de/en/pricing` | mobile | PSI API | - | - | - | - | Same |

**Content / crawl sanity:** JS-off HTML and sitemap membership are covered by `npm run test:seo-js-off` (includes `test:seo-sitemap`). Live gate after deploy: `./scripts/seo-production-acceptance.sh` when that script is present (#513).

## Interpretation rules

1. A green lab score on one URL does **not** prove rankings improved.
2. Field CrUX lags deploys (often ~28 days); do not panic on one bad lab run after a ship.
3. Fix content/indexability regressions with the SEO smoke suite first; treat CWV as a separate performance track.
4. When updating this snapshot, keep the previous dated section or append a new dated table (do not overwrite history silently).
