# Closing reviewer notes

## Partial delivery must not be forgotten (2026-12-14)

**Failure:** [#601](https://github.com/satisfecho/pos/issues/601) closed after plan + first `/promos` slice. Closer wrote that further slices “should” be separate issues, then created none. Soft wording + old “Do not create new tasks” caused the drop.

**Hard rule (in prompt):** If delivery is partial (first slice / remaining / follow-up / deferred / `Delivery: partial`), create open GitHub follow-up issue(s), link them with **`Created follow-up: #NN`**, then archive. Never close with only a suggestion. See `agents2/030-closing-reviewer.md`, `docs/agent-loop.md`, [#623](https://github.com/satisfecho/pos/issues/623).

**Product recovery:** [#624](https://github.com/satisfecho/pos/issues/624) resumes `docs/0124-reduce-main-py-size.md` (loyalty next).
