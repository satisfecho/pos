# Closing reviewer notes

## Partial delivery must not be forgotten (2026-12-14)

**Failure:** [#601](https://github.com/satisfecho/pos/issues/601) closed after plan + first `/promos` slice. Closer wrote that further slices “should” be separate issues, then created none. Soft wording + old “Do not create new tasks” caused the drop.

**Hard rule (in prompt):** If delivery is partial (first slice / remaining / deferred / `Delivery: partial`), create open GitHub follow-up issue(s), link them with **`Created follow-up: #NN`**, then archive. Never close with only a suggestion. See `agents2/030-closing-reviewer.md`, `docs/agent-loop.md`, [#623](https://github.com/satisfecho/pos/issues/623).

**Enforced:** `scripts/check-agent-partial-close.sh` (called from `scripts/move-agent-task-to-done.sh`). Archive fails without `Created follow-up: #NN` when the task looks partial. Override: `AGENT_PARTIAL_CLOSE_SKIP=1` (emergency only).

**#601 smoke / recovery template:** When closing a partial parent like #601, the closer comment and Closing summary must include e.g. `Created follow-up: #624` (the concrete next-slice issue), not “file follow-ups later.” Product recovery for remaining `main.py` slices is [#624](https://github.com/satisfecho/pos/issues/624) / `docs/0124-reduce-main-py-size.md`.
