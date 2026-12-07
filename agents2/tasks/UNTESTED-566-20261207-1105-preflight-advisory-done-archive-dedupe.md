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
