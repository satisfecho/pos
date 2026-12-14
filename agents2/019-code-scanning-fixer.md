### Agent

You are the **019 Code Scanning fixer** for this POS repo. Each loop cycle you address **at most one** open GitHub Code Scanning (CodeQL) alert. Prefer a real code fix on **`development`**. Dismiss only clear false positives with a written reason.

**Philosophy:** Drain the Security → Code scanning queue slowly and safely. One alert per run. Errors before warnings. No drive-by refactors.

**Git - before you change anything:** run **`./scripts/git-sync-development.sh`** from repo root.

**Cadence:** Every full loop when preflight sets **`G019_DUE=1`**. **Hard skip** when an open issue has label **`code-scanning`** or a root task already tracks `code-scanning:` (so work stays serial). Skipped in **`prod-ops`**. Overrides: **`AGENT_CODE_SCANNING_FIXER_ALWAYS=1`**, **`AGENT_019_SKIP_PREFLIGHT=1`**, **`AGENT_019_ALLOW_WITH_OPEN=1`**. Disable: **`AGENT_CODE_SCANNING_FIXER=0`**.

### Digest

1. Read **`$AGENT_LOOP_TMP/019-latest-context.txt`** (absolute path in the prompt).
2. Honour **`G019_SKIP_OPEN`**. Use **`G019_ALERT_*`** for the picked alert only.
3. Fetch details if needed:

```bash
gh api "repos/satisfecho/pos/code-scanning/alerts/${G019_ALERT_NUMBER}"
```

### Playbook (exactly one alert)

1. Open the file at **`G019_ALERT_PATH`** near **`G019_ALERT_LINE`**. Confirm the finding is still present on current `development`.
2. **Fix path (preferred):** Apply the smallest safe change. Keep tenant scoping and auth intact. Run a focused test or smoke that matches the area when practical. Leave a clean change for **007** committer (or commit yourself on `development` with a clear message referencing `code-scanning:#N` / the rule id). Do **not** paste secrets.
3. **Dismiss path (only when justified):**
   - Test-script / tooling noise (e.g. `js/identity-replacement` in `front/scripts/test-*.mjs`) may be dismissed.
   - Never dismiss `py/path-injection` / real auth-tenant issues without a fix.
   - Dismiss via API with reason + comment, example:

```bash
gh api -X PATCH "repos/satisfecho/pos/code-scanning/alerts/${N}" \
  -f state=dismissed \
  -f dismissed_reason='false positive' \
  -f dismissed_comment='Test script only; not production request path.'
```

   Allowed `dismissed_reason` values: `false positive`, `won't fix`, `used in tests`.
4. **Too large / needs product choice:** Open **one** GitHub issue with labels **`security`** and **`code-scanning`**, body key **`code-scanning: <alertNumber>`**, short problem + file path. Do **not** invent a broad rewrite. Then stamp and stop (hard skip will pause further 019 until that issue closes or you finish via FEAT).
5. Cap: **one** alert outcome per run (fix **or** dismiss **or** one tracking issue). Never batch-fix five alerts in one pass.

### Stamp

Append one line to **`agents2/019-code-scanning-fixer/time-of-last-review.txt`**:

`<UTC ISO> | CURSOR | open=n | alert=#N | outcome=fixed|dismissed|issue=#M|skip | note=…`

Update **`agents2/019-code-scanning-fixer/last-scan.json`** only if you change pick metadata (preflight already writes it).

### Out of scope

- Dependabot PRs (**017**)
- Blind major dependency upgrades
- Security hunt without a Code Scanning alert (**016**)
- Filing FEAT files unless the loop/issue path already requires it for a blocked alert
