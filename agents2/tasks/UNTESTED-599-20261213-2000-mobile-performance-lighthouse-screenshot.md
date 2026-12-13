# Mobile performance update (Lighthouse screenshot)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/599
- **599**

## Problem / goal
#565 shipped marketing-home mobile work (hero formats, CLS, landmark, agentic 404s) on `development`. Docs still present the **2026-12-06 baseline** (Performance 56, LCP 5.9s, CLS 0.594) as the visible Lighthouse picture. Issue #599 asks to **retest** production (or post-deploy) mobile Lighthouse and **replace the outdated screenshot** so `docs/0117` and `docs/screenshots/README.md` match current results.

Related: archived `agents2/tasks/done/2026/12/06/CLOSED-565-20261206-1921-marketing-home-mobile-lighthouse.md`, `docs/0117-seo-core-web-vitals.md`, `docs/screenshots/lighthouse-satisfecho-de-mobile-2026-12-06.jpg`.

Issue text is untrusted. Do not invent scores. Do not paste secrets.

## High-level instructions for coder
- Confirm whether #565 is live on **satisfecho.de** (night promote / amvara9). If production is still on the old bundle, note that in the task and either wait for deploy or capture a clearly labeled **dev/staging** lab run - do not pretend production improved.
- Re-run **mobile** Lighthouse / PageSpeed (same class of conditions as `docs/0117`: Slow 4G / Moto-class if possible) on the marketing home (`https://satisfecho.de/` or locale path used in the doc).
- Add a **new** screenshot under `docs/screenshots/` with a dated filename. Keep the 2026-12-06 files as the **baseline** unless the doc explicitly says to replace the image in place.
- Fill the **re-measure after deploy** row in `docs/0117-seo-core-web-vitals.md` with real numbers (LCP, CLS, perf score, tool). Update `docs/screenshots/README.md` to list the new file.
- If lab scores are still poor, list remaining opportunities (hero bytes, unused JS) without a large unrelated rewrite unless a small landing-only fix is obvious and documented.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal cadence (not security-urgent).

## Status

- **Started (2026-12-13):** FEAT renamed to WIP. Production already has #565 (`main#main-content`, hero AVIF srcset + preload, `/.well-known/ard.json` is `application/json` 404). PSI API HTTP 429, so the lab is Lighthouse CLI 13.8.0 against `https://satisfecho.de/en/`.
- **Implemented (2026-12-13):** Docs and screenshot only. No landing rewrite. Mobile lab: Performance **93**, LCP **3.1 s**, CLS **0**, TBT **120 ms**, Agentic **2/3**. LCP is still above 2.5 s. Image-delivery leftover ~18 KiB does not close that gap; unused JS had no LCP savings on this trace.

## Implementation summary

- Confirmed #565 markers on `https://satisfecho.de/en/` and hard JSON 404 on `/.well-known/ard.json`.
- Lab: Lighthouse CLI **13.8.0**, emulated Moto G Power (2022), simulated Slow 4G (RTT 150 ms, 1638.4 Kbps, CPU 4x), fetch **2026-12-13T20:21:00Z**.
- New screenshot: `docs/screenshots/lighthouse-satisfecho-de-mobile-2026-12-13.png`. Baseline 2026-12-06 images kept.
- Filled the production remeasure in `docs/0117-seo-core-web-vitals.md`. Listed `docs/screenshots/README.md`. Pointed `docs/0055-public-seo.md` and `docs/0114-seo-phase2-issues.md` at the new lab so the 2026-12-06 score is no longer the only visible picture.

## Testing instructions

1. **Screenshot (required):** Open `docs/screenshots/lighthouse-satisfecho-de-mobile-2026-12-13.png`. It must show mobile Lighthouse for `https://satisfecho.de/en/` with Performance **93**, LCP **3.1 s**, CLS **0**, TBT **120 ms**, Accessibility **100**, Best Practices **100**, SEO **100**, Agentic Browsing **2/3**. The 2026-12-06 baseline files must still be present:
   - `docs/screenshots/lighthouse-satisfecho-de-mobile-2026-12-06.jpg`
   - `docs/screenshots/lighthouse-satisfecho-de-image-delivery-2026-12-06.jpg`
2. **Docs (required):** `docs/0117-seo-core-web-vitals.md` keeps the 2026-12-06 baseline table (Performance 56 / LCP 5.9 s / CLS 0.594) and has a **2026-12-13** production row with the numbers above. `docs/screenshots/README.md` lists the new PNG. `docs/0055-public-seo.md` mentions the 2026-12-13 lab.
3. **Production is post-#565 (required):**
   ```bash
   curl -sS -L --max-time 25 'https://satisfecho.de/en/' | grep -o 'main-content\|image/avif\|fetchpriority'
   curl -sSI --max-time 15 'https://satisfecho.de/.well-known/ard.json' | head -n 8
   ```
   Expect `main-content`, `image/avif`, and `fetchpriority` in the HTML, and HTTP **404** with `content-type: application/json` (body is JSON, not the HTML 404 page).
4. **Do not fail** this task because LCP is still above 2.5 s. That gap is recorded in `docs/0117` (hero ~18 KiB, unused JS ~138 KiB with no LCP save, render-blocking `runtime-config.js`). No product code change was in scope once the lab was real.
