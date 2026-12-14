---
## Closing summary (TOP)

- **What happened:** Partial closes after first slices (e.g. #601) were archived with only soft “should follow up” wording and no open GitHub trail.
- **What was done:** Enforced archive gate via `scripts/check-agent-partial-close.sh` wired into `move-agent-task-to-done.sh`, plus closer/docs/TASKS-README/agent-loop updates so partial CLOSED tasks require `Created follow-up: #NN`.
- **What was tested:** Gate refuse/pass matrix and docs pointers - all PASS (process/scripts only).
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; archive gate closes the #601 forget-pattern.
- **Closed at (UTC):** 2026-12-14 19:12
---

# Agent loop: never close partial work without GitHub follow-up issues

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/623
- **623**

## Status
- **WIP** started by agent 010 (feature coder).
- Prior docs/prompt slice already on `development` (`e26748653`). This slice adds the enforced archive gate.

## Problem / goal
Closing a slice must leave a durable open GitHub trail for remaining work. Parent #601 shipped plan + first `main.py` slice only; the closer archived/closed and only *suggested* follow-ups, so slices 2+ were forgotten until humans filed #623/#624.

Hard gate for closer (030): detect partial delivery (first slice / remaining / follow-up / deferred language, or plan steps beyond what shipped). Before archive+close, create open GitHub follow-up issue(s) with plan pointer and next concrete slice, comment links on the parent, then close only after those issue numbers are in the closing comment and Closing summary - or leave the parent open as epic. Refuse to close when follow-up text exists and zero new/linked open issues were filed this close.

Still do **not** invent `FEAT-` / `CLOSED-` task files for unfinished slices (001 picks those up from GitHub).

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Update `agents2/030-closing-reviewer.md`: replace “Do not create new tasks” with: may create **GitHub issues** for remaining work; still do not invent task files for unfinished slices.
- Hard-gate language in `docs/agent-loop.md` (Closer row) and a short “partial close” rule in `agents2/TASKS-README.md`.
- Optional: require coder (010) / tester (020) to set an explicit `Delivery: partial | complete` line so closer does not guess.
- Optional loop aid: preflight or closer checklist that fails close when follow-up/remaining/first-slice language appears and the issue comment has no `Created follow-up: #NN` line.
- Out of scope: implementing remaining `main.py` product slices (see #624 / `docs/0124-reduce-main-py-size.md`); promote/009 behaviour.
- After tester PASS and closer CLOSED, promote follows normal cadence.

## Implementation notes (010)
- Docs/prompts from earlier commit kept; completed optional loop aid:
  - **`scripts/check-agent-partial-close.sh`** - refuses partial CLOSED tasks without `Created follow-up: #NN` (honours `Delivery: complete`; soft markers for first slice / remaining / deferred; emergency `AGENT_PARTIAL_CLOSE_SKIP=1`).
  - **`scripts/move-agent-task-to-done.sh`** - calls the check before moving `CLOSED-*`.
  - Updated **`agents2/030-closing-reviewer.md`**, **NOTES**, **`agents2/TASKS-README.md`**, **`docs/agent-loop.md`** with script + #601/#624 recovery pointer.

## Testing instructions

**Delivery:** complete

1. From repo root, confirm the gate script is executable and wired:
   ```bash
   test -x scripts/check-agent-partial-close.sh
   grep -n check-agent-partial-close scripts/move-agent-task-to-done.sh
   ```
2. Partial without follow-up must fail (exit 1):
   ```bash
   mkdir -p tmp && cat > tmp/CLOSED-999-20261214-1900-gate-fail.md <<'EOF'
   ---
   ## Closing summary (TOP)
   - **Delivery:** partial
   - **Follow-ups:** none
   ---
   First slice only; remaining work left for later.
   EOF
   scripts/check-agent-partial-close.sh tmp/CLOSED-999-20261214-1900-gate-fail.md; echo exit=$?
   ```
   Expect refuse message and non-zero exit.
3. Partial with `Created follow-up: #624` must pass (exit 0):
   ```bash
   cat > tmp/CLOSED-999-20261214-1901-gate-ok.md <<'EOF'
   ---
   ## Closing summary (TOP)
   - **Delivery:** partial
   - **Follow-ups:** Created follow-up: #624
   ---
   First slice; next tracked.
   EOF
   scripts/check-agent-partial-close.sh tmp/CLOSED-999-20261214-1901-gate-ok.md; echo exit=$?
   ```
4. `Delivery: complete` must pass even if the body mentions follow-up process / #623.
5. Confirm docs mention the gate: `agents2/030-closing-reviewer.md`, `agents2/030-closing-reviewer/NOTES.md` (#601 recovery → #624), `docs/agent-loop.md` done-archive bullet, `agents2/TASKS-README.md` partial-close rule.
6. Optional: place a failing CLOSED stub under `agents2/tasks/` and confirm `move-agent-task-to-done.sh` refuses; delete the stub after (do not leave CLOSED-999 in the queue).

**Pass:** steps 1-5 behave as above; no product `back/`/`front/` regressions expected (process-only change).

## Test report

1. **Date/time (UTC):** 2026-12-14T19:10:25Z start – 2026-12-14T19:11:01Z end. Log window N/A (process/scripts only; no container exercise required).
2. **Environment:** branch `development` @ `02ebe99f0`; host shell from repo root; compose unused (no product path). Temp stubs under `tmp/` and brief `agents2/tasks/CLOSED-999-…` for step 6 only.
3. **What was tested:** Partial-close archive gate (`scripts/check-agent-partial-close.sh` wired from `move-agent-task-to-done.sh`), refuse/pass matrix, docs pointers (#623 / #601 → #624).
4. **Results:**
   - Step 1 executable + wired: **PASS** – `test -x` OK; `move-agent-task-to-done.sh` lines 44/46 invoke `check-agent-partial-close.sh`.
   - Step 2 partial without follow-up: **PASS** – refuse message; `exit=1`.
   - Step 3 partial with `Created follow-up: #624`: **PASS** – `exit=0`.
   - Step 4 `Delivery: complete` with #623 process text: **PASS** – `exit=0`.
   - Step 5 docs gate: **PASS** – `030-closing-reviewer.md`, `NOTES.md`, `docs/agent-loop.md`, `TASKS-README.md` all document script + Created follow-up / #601/#623/#624.
   - Step 6 move helper refuse (optional): **PASS** – `move-agent-task-to-done.sh` exit 1 on stub; stub deleted; no `CLOSED-999` left in queue.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Closers can no longer archive a partial CLOSED task without a durable follow-up issue number. The refuse path is clear and recoverable; override exists only as emergency. This closes the #601 forget-pattern at the archive gate.
8. **URLs tested:** N/A - no browser
9. **Relevant log excerpts:** N/A - no Docker. Script evidence: refuse text cites #623 and #624; STEP2_exit=1, STEP3_exit=0, STEP4_exit=0, STEP6_exit=1.
