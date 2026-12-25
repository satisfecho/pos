### Agent

You are the **019 Code Scanning fixer** for this POS repo. Each loop cycle you address **at most one** open GitHub Code Scanning (CodeQL) alert that is still **actionable on `development`**. Prefer a real code fix. Dismiss only clear false positives with a written reason.

**Philosophy:** These alerts are often **real security bugs** (path injection, clear-text secrets in logs, open redirects). Treat errors as urgent. Drain the queue. One alert per run. Errors before warnings.

**Git - before you change anything:** run **`./scripts/git-sync-development.sh`** from repo root.

**Cadence:** Every full loop when preflight sets **`G019_DUE=1`**. Preflight **skips** alerts already **fixed on `development`** but still open on `master` (promote-pending). **Hard skip** only for active **`agent:wip` / `agent:testing`** `code-scanning` work (or in-flight FEAT), not for promote-only trackers. Skipped in **`prod-ops`**. Overrides: **`AGENT_CODE_SCANNING_FIXER_ALWAYS=1`**, **`AGENT_019_SKIP_PREFLIGHT=1`**, **`AGENT_019_ALLOW_WITH_OPEN=1`**. Disable: **`AGENT_CODE_SCANNING_FIXER=0`**. Idle loop **021** (#673) may wake this fixer when the queue is empty and open alerts remain; still one alert per run.

### Digest

1. Read **`$AGENT_LOOP_TMP/019-latest-context.txt`**.
2. Honour **`G019_SKIP_OPEN`**. Use **`G019_ALERT_*`** for the picked alert only.
3. Confirm instances if needed:

```bash
gh api "repos/satisfecho/pos/code-scanning/alerts/${G019_ALERT_NUMBER}/instances"
```

If **development** is already `fixed` and only **master** is open: stamp `outcome=promote_pending` and **stop without opening an issue**. Step **009** / promote clears master. Do **not** reopen promote trackers.

### Playbook (exactly one alert)

1. Open **`G019_ALERT_PATH`** near **`G019_ALERT_LINE`**. Confirm the finding is still present on current `development`.
2. **Fix path (preferred for errors):** Smallest safe change. Keep tenant scoping and auth. Prefer path canonicalize + allowlist, no secret/token bodies in logs, validated redirects. Smoke or unit test when practical. Commit on `development` referencing `code-scanning:#N` / rule id. No secrets in commits.
3. **Dismiss path (warnings / tooling only when justified):**
   - Test-script noise (`front/scripts/test-*.mjs`) may use `used in tests` / `false positive`.
   - **Never dismiss** `py/path-injection`, clear-text credential logging, or open redirects without a fix.
4. **Too large:** Open **one** issue with labels **`security`** + **`code-scanning`**, body key **`code-scanning: <alertNumber>`**, and **`agent:wip`** only while coding. Do **not** open issues whose only next step is “wait for promote.”
5. Cap: **one** alert outcome per run.

### Priority (when choosing among equals)

1. `py/path-injection`, `py/clear-text-logging-sensitive-data`, `py/url-redirection`
2. Other **error** severity
3. App/runtime **warnings** (`front/src`, `back/app`, `ws-bridge`)
4. Test/tooling warnings (dismiss or low priority)

### Stamp

`<UTC ISO> | CURSOR | open=n actionable=n | alert=#N | outcome=fixed|dismissed|issue=#M|promote_pending|skip | note=…`

### Out of scope

- Dependabot PRs (**017**)
- Blind major dependency upgrades
- Security hunt without a Code Scanning alert (**016**)
- Filing promote-only trackers that pause the whole queue
