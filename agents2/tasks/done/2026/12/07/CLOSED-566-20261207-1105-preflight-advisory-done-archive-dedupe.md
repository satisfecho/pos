---
## Closing summary (TOP)

- **What happened:** 001 preflight kept flagging published advisories as untracked after their FEAT tasks moved to `done/`, re-invoking the log reviewer every loop cycle.
- **What was done:** Extended advisory tracking in `agents2/pos-cursor-loop.sh` to scan `done/**/*.md` and optional `security-advisory:` issue markers; aligned `docs/agent-loop.md` and `agents2/001-gh-reviewer.md`.
- **What was tested:** Preflight harness PASS - `G001_UNTRACKED_ADVISORIES=0` with published `GHSA-x42g-6676-69cj`, including done-only proof after redacting root tasks.
- **Why closed:** All testing criteria passed; false-positive escalate for archived GHSAs is fixed.
- **Closed at (UTC):** 2026-12-07 11:11
---

# 001 preflight: treat archived GHSA tracking as tracked

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/566
- **566**
- **Related advisory (already shipped; do not re-fix):** https://github.com/satisfecho/pos/security/advisories/GHSA-x42g-6676-69cj
- **GHSA:** GHSA-x42g-6676-69cj
- **Prior fix issue:** https://github.com/satisfecho/pos/issues/508 (CLOSED)
- **Prior task:** `agents2/tasks/done/2026/12/05/CLOSED-508-20261205-1558-security-po-supplier-tenant-scope.md`

## Status
- **WIP → UNTESTED:** 2026-12-07T11:08:30Z
- **UNTESTED → TESTING:** 2026-12-07T11:09:59Z
- **TESTING → CLOSED:** 2026-12-07T11:10:46Z (overall PASS)
- Implemented durable GHSA tracking for 001 preflight (`done/` archive + optional `security-advisory:` issue marker). No product security re-fix.

## Problem / goal
Preflight for agent **001** marks repository security advisories as `UNTRACKED_IN_TASKS` when the `GHSA-…` id is missing from **root** `agents2/tasks/*.md`. After a security FEAT is closed and moved to `done/`, **published** advisories stay `published` forever, so `G001_UNTRACKED_ADVISORIES` stays `1` and the loop re-invokes 001 every cycle.

Concrete false positive: `GHSA-x42g-6676-69cj` (medium, published) was fixed and archived via #508 / CLOSED-508; current app is past the patched release. No product vulnerability work remains.

## High-level instructions for coder
- Work on **`development`**. This is agent-loop tooling, not a product security re-fix; normal promote rules apply (not `security` / `production-urgent` unless you intentionally label otherwise).
- Update `advisory_linked_in_root_tasks` in `agents2/pos-cursor-loop.sh` (and the mirrored `agents/pos-cursor-loop.sh` if that copy is still kept in sync) so a GHSA counts as tracked when found in:
  - root `agents2/tasks/*.md`, **or**
  - `agents2/tasks/done/**/*.md` (archived CLOSED/REJECTED tasks), **and/or**
  - optionally: a GitHub issue (any state) whose body contains `security-advisory: <GHSA>` when `gh` is available.
- Keep the check fast (bounded `grep` / globs); do not scrape full advisory bodies into task files.
- Align short notes in `docs/agent-loop.md` and/or `agents2/001-gh-reviewer.md` so 001 knows: skip re-FEAT when the GHSA is already in `done/` or linked from a closed tracking issue with the `security-advisory:` key.
- Do **not** re-open or re-implement the PO supplier tenant-scope fix for `GHSA-x42g-6676-69cj`.
- Smoke: run the 001 preflight path (or the shell helper that builds `/tmp/pos-agent-loop/001-latest-context.txt`) and confirm `G001_UNTRACKED_ADVISORIES=0` while this published GHSA remains and only the archived CLOSED-508 task references it (after this FEAT itself is later archived, `done/` coverage must still clear the flag).

## Notes
- Severity of the *original* advisory was medium; this FEAT is a loop/preflight bug only.
- Leaving the GHSA id in this live FEAT also clears the current false-positive escalate until the durable `done/` scan ships.
- `agents` is a symlink to `agents2/`; only `agents2/pos-cursor-loop.sh` needed editing.

## What changed
- `agents2/pos-cursor-loop.sh`: `advisory_linked_in_root_tasks` now also scans `agents2/tasks/done/**/*.md` and (when `gh` is available) any-state issues matching `"security-advisory: <GHSA>"`.
- `docs/agent-loop.md`: 001 preflight row documents archive + issue-marker coverage.
- `agents2/001-gh-reviewer.md`: advisory dedupe skips re-FEAT when GHSA is in `done/` or on a tracking issue with the `security-advisory:` key.

## Testing instructions
1. Confirm `agents` → `agents2` symlink (one loop script).
2. From repo root, run 001 preflight (or equivalent harness calling `prepare_001_preflight_context`) and assert `G001_UNTRACKED_ADVISORIES=0` while `GHSA-x42g-6676-69cj` remains `published`.
3. Done-only proof: temporarily remove/replace the GHSA id from any **root** live task that mentions it (including this UNTESTED file), re-run preflight, and confirm the flag stays `0` because `agents2/tasks/done/2026/12/05/CLOSED-508-20261205-1558-security-po-supplier-tenant-scope.md` still references the GHSA. Restore the file after.
4. Confirm digest has **no** `UNTRACKED_IN_TASKS advisory GHSA-x42g-6676-69cj` line.
5. Docs gate: skim `docs/agent-loop.md` (001 log invocation row) and `agents2/001-gh-reviewer.md` (advisory dedupe) for the new `done/` / `security-advisory:` rules.
6. Do **not** re-test or re-open the PO supplier tenant-scope product fix for this advisory.

## Test report

1. **Date/time (UTC):** start 2026-12-07T11:09:59Z, end 2026-12-07T11:10:46Z. Log window: 001 preflight digests written to `/tmp/pos-agent-loop/001-latest-context.txt` during that interval.
2. **Environment:** repo root harness `./agents2/pos-cursor-loop.sh log` (calls `prepare_001_preflight_context`); branch `development`; no Docker compose product stack required; `BASE_URL` N/A.
3. **What was tested:** 001 preflight advisory tracking via root tasks + `done/**` archive; done-only proof for `GHSA-x42g-6676-69cj`; digest has no UNTRACKED line for that GHSA; docs gate for `done/` / `security-advisory:` rules; symlink `agents` -> `agents2`.
4. **Results:**
   - Symlink `agents` -> `agents2`: **PASS** - `ls -la agents` shows `agents -> agents2/`.
   - `G001_UNTRACKED_ADVISORIES=0` while advisory remains `published`: **PASS** - digest summary `G001_GH_OK=1 ... G001_UNTRACKED_ADVISORIES=0`; advisory JSON shows `state":"published"` for `GHSA-x42g-6676-69cj`.
   - Done-only proof (GHSA redacted from all root `agents2/tasks/*.md`, `CLOSED-508` still references it): **PASS** - re-run summary still `G001_UNTRACKED_ADVISORIES=0`; root live matches = 0 before restore; task file restored after.
   - Digest has no `UNTRACKED_IN_TASKS advisory GHSA-x42g-6676-69cj`: **PASS** - neither preflight run emitted that line (grep on digest/stdout empty for that pattern).
   - Docs gate (`docs/agent-loop.md` 001 log row + `agents2/001-gh-reviewer.md` advisory dedupe): **PASS** - both document `done/**/*.md` archive scan and `security-advisory: GHSA-...` issue marker.
   - Do not re-test PO supplier tenant-scope product fix: **PASS** (skipped by design; out of scope).
5. **Overall:** **PASS**
6. **Product owner feedback:** The false-positive escalate for a published-but-archived GHSA is fixed. Preflight correctly treats `done/` archive coverage as tracked, so 001 will not keep re-FEATing `GHSA-x42g-6676-69cj` once this task itself is archived. Docs for 001 and the loop match the shell helper behavior.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts (last section):**
```
=== GitHub (repository security advisories; open = triage|draft|published) ===
{"ghsa_id":"GHSA-x42g-6676-69cj",...,"state":"published",...}

=== Preflight summary ===
G001_GH_OK=1 G001_GH_AUTH_FAILED=0 G001_UNTRACKED_ISSUES=0 G001_UNTRACKED_ADVISORIES=0 G001_LOG_SIGNALS=0 G001_SEVERE_LOG_SIGNALS=0

# done-only re-run (root GHSA redacted):
G001_GH_OK=1 G001_GH_AUTH_FAILED=0 G001_UNTRACKED_ISSUES=0 G001_UNTRACKED_ADVISORIES=0 G001_LOG_SIGNALS=0 G001_SEVERE_LOG_SIGNALS=0
----- log reviewer (001) (skip: nothing for 001 - no open issues/advisories missing a task link, ...)
```
