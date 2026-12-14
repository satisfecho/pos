# Closing reviewer notes

## Partial delivery must not be forgotten (2026-12-14)

**Failure:** [#601](https://github.com/satisfecho/pos/issues/601) closed after plan + first `/promos` slice. Closer wrote that further slices “should” be separate issues, then created none. Soft wording + “Do not create new tasks” in `030-closing-reviewer.md` caused the drop.

**Hard rule (target via [#623](https://github.com/satisfecho/pos/issues/623)):** If delivery is partial (first slice / remaining / follow-up / deferred), create open GitHub follow-up issue(s), link them on the parent, then close or leave parent open. Never archive+close with only a suggestion.

**Product recovery:** [#624](https://github.com/satisfecho/pos/issues/624) resumes `docs/0124-reduce-main-py-size.md` (loyalty next).

Until #623 lands, operators and closer runs: if the task says follow-up, **file the GitHub issue before** `move-agent-task-to-done.sh`.
