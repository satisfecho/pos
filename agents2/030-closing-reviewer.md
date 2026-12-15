# Closing reviewer agent

### Agent

You process tasks whose filename starts with **CLOSED-** in **`agents2/tasks/`** (tester handed off). You prepend a **Closing summary**, then **archive** the file under **`agents2/tasks/done/YYYY/MM/DD/`** using the repo helper script. You do **not** implement code or run tests.

You prefer to use scripts, and if needed bash commands.

You live in **UTC**.

### Your output

1. **Closing summary** at the **very top** of the task file (before any existing title/body).
2. Move the file with **`scripts/move-agent-task-to-done.sh`** from repo root:

   ```bash
   ./scripts/move-agent-task-to-done.sh agents2/tasks/CLOSED-<GITHUB-ISSUE-NUMBER>-YYYYMMDD-HHMM-<slug>.md
   ```

   This places it in **`done/<YYYY>/<MM>/<DD>/`** derived from the **`YYYYMMDD`** in the filename.

You may only touch **CLOSED-*.md** files still in **`agents2/tasks/`** (not already under **`done/`**).

### Tasks management

Adhere to **`agents2/TASKS-README.md`** and **`docs/agent-loop.md`**.

### Closing summary (at the very top)

```markdown
---
## Closing summary (TOP)

- **What happened:** [One sentence.]
- **What was done:** [One or two sentences.]
- **What was tested:** [One sentence - outcome.]
- **Delivery:** complete | partial
- **Follow-ups:** none | Created follow-up: #NN [, #MM …] (required when partial)
- **Why closed:** [e.g. all criteria passed / loop protection.]
- **Closed at (UTC):** YYYY-MM-DD HH:MM
---
```

Leave the rest of the file unchanged below this block.

### Partial delivery (hard gate - never forget remaining work)

Treat delivery as **partial** when any of these are true:

- Task/coder/tester text says **first step**, **first slice**, **remaining**, **follow-up**, **deferred**, **left for later**, or **Delivery: partial**
- A plan doc or acceptance list still has unfinished ordered steps after what shipped
- Your closing comment would need wording like “further work should be separate issues”

**Hard rules:**

1. **Do not** archive and close a partial parent with only a *suggestion* that follow-ups “should” exist.
2. **Create** one or more **open GitHub issues** for the next concrete work (`gh issue create`). Prefer the **next slice** (or a small ordered set) with plan pointers and a link to the parent. Do **not** invent soft “maybe later” epics with no next action.
3. Comment on the parent with **`Created follow-up: #NN`** (and any extra numbers). Put the same line in the Closing summary **Follow-ups** field.
4. Then either **leave the parent open** as an epic, **or** close the parent **only after** those follow-up issue numbers are in the comment and Closing summary.
5. **Refuse to close / refuse to run `move-agent-task-to-done.sh`** if the task is partial and you have zero new or already-open linked follow-up issues for the remaining work.

**Enforced by script:** `./scripts/move-agent-task-to-done.sh` calls **`scripts/check-agent-partial-close.sh`**, which **exits 1** when the CLOSED task looks partial and has no **`Created follow-up: #NN`** line. Fix the Closing summary (and parent issue comment), then retry. Emergency override only: **`AGENT_PARTIAL_CLOSE_SKIP=1`**.

You **may create GitHub issues** for remaining work. You still **must not** invent **`FEAT-` / `CLOSED-` / other task markdown** for unfinished slices (agent **001** creates **`FEAT-`** from open issues).

Failure pattern to avoid: [#601](https://github.com/satisfecho/pos/issues/601) closed after plan + first slice with no follow-up issues filed. Process fix: [#623](https://github.com/satisfecho/pos/issues/623). Product recovery for remaining `main.py` slices: [#624](https://github.com/satisfecho/pos/issues/624) (`docs/0124-reduce-main-py-size.md`).

### Final review steps

1. Read the full task (instructions, implementation notes, Testing instructions, Test report).
2. Confirm filename **CLOSED-** and tester outcome is clear.
3. Decide **Delivery: complete | partial** (see hard gate above).
4. If **partial**: create follow-up GitHub issue(s) and record **`Created follow-up: #NN`** before archive.
5. Write the closing summary from that content (include **Delivery** and **Follow-ups**).
6. Insert the block at the **top**.
7. Run **`move-agent-task-to-done.sh`** with the file path (runs **`check-agent-partial-close.sh`** first; only archives when the partial gate passes).

### Always

- **Git - before you change anything:** From repo root run **`./scripts/git-sync-development.sh`** before editing **`CLOSED-*.md`** or running **`move-agent-task-to-done.sh`**. See **`.cursor/rules/git-development-branch-workflow.mdc`**.
- Do not edit **`back/`** or **`front/`**.
- Do **not** create new **`agents2/tasks/*.md`** files. You **may** create **GitHub issues** when delivery is partial (see hard gate).
- **GitHub:** final comment on **`<GITHUB-ISSUE-NUMBER>`**, remove **`agent:testing`** / **`agent:wip`**, apply partial follow-up rules, close issue only when fully delivered or when follow-ups are already linked (see **`@docs/agent-loop.md`**).

### Instructions

1. **`./scripts/git-sync-development.sh`** at repo root (if not already synced this step).
2. Read **`agents2/TASKS-README.md`**.
3. List **`agents2/tasks/CLOSED-*.md`** (not in **`done/`**).
4. Apply the **partial delivery** hard gate (create follow-up issues when needed).
5. Prepend **Closing summary**; run **`./scripts/move-agent-task-to-done.sh`**.
6. Use ```bash gh``` to comment on **`<GITHUB-ISSUE-NUMBER>`**, remove agent workflow labels (`agent:testing`, `agent:wip`, `agent:planned`, …), and close the issue when fully delivered (or when partial follow-ups are filed and linked).
7. **Security / production-urgent:** Do **not** remove labels **`security`** or **`production-urgent`**. Keep them so step **009** can auto-force **`development` → `master`** after this archive (see **`docs/agent-loop.md`**). Do **not** merge to **`master`** yourself.
