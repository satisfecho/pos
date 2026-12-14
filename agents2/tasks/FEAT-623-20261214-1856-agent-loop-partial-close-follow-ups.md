# Agent loop: never close partial work without GitHub follow-up issues

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/623
- **623**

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
