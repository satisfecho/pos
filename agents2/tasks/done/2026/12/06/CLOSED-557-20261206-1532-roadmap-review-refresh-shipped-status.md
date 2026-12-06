---
## Closing summary (TOP)

- **What happened:** Docs-only roadmap refresh so ROADMAP and docs/0032 match Dec 2026 shipped reality instead of a false #459-#468 backlog.
- **What was done:** Updated ROADMAP.md and docs/0032-github-issues-roadmap.md (refresh 2026-12-06); moved #459-#467 to Shipped; listed current open tracks as awaiting test; kept #468 as ops waiting-human.
- **What was tested:** Docs-only rg/package/CHANGELOG/gh checks - overall PASS (no browser).
- **Why closed:** All testing criteria passed; roadmap now reflects shipped vs current tracks.
- **Closed at (UTC):** 2026-12-06 16:22
---

# Roadmap review: refresh ROADMAP vs shipped (Dec 2026)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/557
- **557**

## Status
- **Implemented** 2026-12-06 (docs-only).
- **CLOSED** since 2026-12-06T16:21:45Z (agent 020) - overall PASS

## Problem / goal
Human asked on #557 to review the product roadmap against what is actually implemented. Root **`ROADMAP.md`** (and **`docs/0032-github-issues-roadmap.md`**) still say **Last refresh: 2026-11-29** and list **#459-#468** as In progress / Queued / WIP, but those GitHub issues are all **CLOSED** and the product work largely shipped (evidence: `CHANGELOG.md` through **2.3.x**, Angular **22.3.0**, closed tasks under `agents2/tasks/done/`). Contributors reading ROADMAP get a false backlog.

Current open GitHub product queue (as of 2026-12-06) is already coded into root **`UNTESTED-*`** tasks (waiter floor, passkeys, docs/handbook #556) - do not re-file those. Deferred themes (Uber Eats, warehouse transfers/WMS, customer MFA, order Phase 4, SMS/win-back) still have **no** open child issues; do **not** invent new product issues for Deferred without a human priority pick.

## High-level instructions for coder
- Work on **`development`**. Docs-only: update **`ROADMAP.md`** and **`docs/0032-github-issues-roadmap.md`** only (plus this task file when renaming). No `back/` / `front/` product code.
- Bump **Last roadmap refresh** / **Last refresh** to **2026-12-06** (or the UTC day you land the edit).
- **Shipped:** Move or mark as shipped the closed In-progress rows that have clear evidence (#459 Angular 22, #460 public logo, #461 offline SW/IndexedDB, #462 thank-you email, #463 onboarding checklist, #464 owner digest, #465 must-pay-to-close, #466 reservation agent Settings, #467 tables/customers CSV migration). Keep short doc links. Bump the Shipped intro "through ..." date and CHANGELOG evidence to current (**2.3.x** / Dec 2026).
- **In progress / next:** Replace the stale #459-#468 table with the **current** open tracks (waiter floor #531/#534/#546-#561 family, passkeys #536/#537, docs/handbook #556, register WebAuthn virgin-tenant #553) as "implemented / awaiting test" or "open" based on GitHub labels + root `UNTESTED-*` / `WIP-*` - do not invent status. Note **#468** VeriFactu/TSE/Wallet ops unlock remains **ops / waiting-human** (issue CLOSED; parked `FEAT-468` if still present) - do not claim live fiscal unlock shipped.
- **Deferred / Rejected:** Keep; only fix contradictions if CLOSED evidence clearly moved something. Do **not** open Uber Eats / WMS / MFA child issues in this task.
- Align **`docs/0032`** #52/#54 leftover wording with the same evidence (offline SW cache shipped via #461; thank-you via #462; migration tables/customers via #467).
- ASCII hyphens only in markdown (no em/en dashes) per repo markdown rule.
- Smoke: no app change required; after edit, `rg` checks in Testing instructions should pass.

## Out of scope
- Implementing waiter/passkey/docs product issues already in **`UNTESTED-*`**.
- Filing new Deferred-theme GitHub issues (Uber Eats, WMS, MFA, SMS) - human picks next.
- Closing or relabeling the open waiter issues from this task.

## What changed
- **`ROADMAP.md`:** Last roadmap refresh **2026-12-06**; Shipped through Dec 2026 / CHANGELOG **2.3.x**; moved #459-#467 into Shipped (Angular 22, public logo, offline SW/IndexedDB, thank-you, onboarding checklist, owner digest, must-pay-to-close, reservation agent Settings, tables/customers CSV); In progress now lists waiter floor / passkeys / #553 / #556 / #557 as implemented awaiting test; #468 stays ops waiting-human (parked FEAT-468).
- **`docs/0032-github-issues-roadmap.md`:** Last refresh **2026-12-06**; offline SW/IndexedDB (#461) and tables/customers CSV (#467) marked shipped; #54 slice (3) thank-you marked shipped; recommendation no longer asks to file offline SW cache.

## Testing instructions

Docs-only; no app smoke required.

1. From repo root, confirm refresh dates and no stale Queued backlog for #459-#467:

```bash
rg -n "Last (roadmap )?refresh" ROADMAP.md docs/0032-github-issues-roadmap.md
# expect both: 2026-12-06

rg -n "Queued|#459|#460|#461|#462|#463|#464|#465|#466|#467" ROADMAP.md
# expect #459-#467 only under Shipped (or shipped narrative), not as Queued/WIP rows in In progress

rg -n "tables/customers queued|Next: SW \\+ IndexedDB|MVP started \\(#319" docs/0032-github-issues-roadmap.md
# expect no matches (stale #52 wording gone)

rg -n "waiting on human|FEAT-468|awaiting test" ROADMAP.md
# expect #468 ops waiting-human + current UNTESTED tracks listed as awaiting test
```

2. Spot-check: `front/package.json` still has `"@angular/core": "22.3.0"` and latest CHANGELOG section is **2.3.x** (evidence cited in ROADMAP Shipped intro).

3. Confirm no new Deferred child issues were filed for Uber Eats / WMS / MFA / SMS as part of this task.

4. Optional: `python3 scripts/check-markdown-no-long-dashes.py` should not flag new long dashes in the two roadmap files (ASCII hyphens only).

## Test report

1. **Date/time (UTC):** start 2026-12-06T16:21:18Z; end 2026-12-06T16:21:45Z. Log window N/A (docs-only).
2. **Environment:** repo root on branch `development` @ `60c381f75`. Docs-only verification (`rg`, `package.json`, CHANGELOG, `gh issue list`, markdown long-dash scan). No `BASE_URL` / browser.
3. **What was tested:** ROADMAP / docs/0032 refresh dates; #459-#467 no longer Queued/WIP in In progress; stale #52 wording gone; #468 waiting-human + current tracks awaiting test; Angular 22.3.0 + CHANGELOG 2.3.x evidence; no new Deferred child issues; ASCII hyphens in roadmap files.
4. **Results:**
   - Refresh dates 2026-12-06 in `ROADMAP.md` and `docs/0032-github-issues-roadmap.md`: **PASS** - both files show Last (roadmap) refresh 2026-12-06.
   - #459-#467 only under Shipped / shipped narrative (not Queued/WIP In progress rows): **PASS** - matches are Shipped table + "Nov 2026 batch #459-#467 is shipped"; no Queued/WIP pairing for those ids.
   - Stale #52 wording in docs/0032: **PASS** - `rg` for `tables/customers queued|Next: SW + IndexedDB|MVP started (#319` returned no matches.
   - #468 ops waiting-human + FEAT-468 + awaiting test tracks: **PASS** - Billing/fiscal row and In progress table (#531 family, passkeys, #553, #556, #557, #468); `FEAT-468-…` still parked in `agents2/tasks/`.
   - Angular `22.3.0` + CHANGELOG **2.3.x**: **PASS** - `front/package.json` `@angular/core` = 22.3.0; latest section `## [2.3.52] - 2026-12-06`.
   - No new Deferred Uber Eats / WMS / MFA / SMS child issues from this task: **PASS** - open-issue search returned only #557 itself.
   - Markdown long dashes in roadmap files: **PASS** - full-tree check reported no hits for `ROADMAP.md` / `0032`.
5. **Overall:** **PASS**
6. **Product owner feedback:** Roadmap now matches Dec 2026 reality: closed Nov batch is Shipped, current open tracks are listed as awaiting test, and #468 stays correctly parked as ops/human. Contributors will no longer see a false #459-#468 backlog.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts:** N/A - docs-only; evidence is `rg` / `gh` / package + CHANGELOG spot-checks above.
