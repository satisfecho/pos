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
