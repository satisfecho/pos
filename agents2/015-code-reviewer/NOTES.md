# 015 senior code reviewer - notes

**Tracking:** GitHub **#544**. Label: **`code-review`**.

## Prompt sources (skimmed, not copied wholesale)

Common patterns that keep reviews useful:

- **Diff / recent-change scope** - review what moved; avoid whole-repo sermons.
- **Taxonomy, not vibe** - security, correctness, duplication only; ban style nits.
- **Failure scenario required** - “breaks when…” or drop the finding.
- **Confidence / cap** - few high-signal items beat long comment lists.
- **Empty is OK** - clean week is a valid outcome.

References consulted when drafting `015-code-reviewer.md`: public “senior code reviewer” agent sketches and AI review write-ups that stress evidence, severity, and dedupe fingerprints.

## Loop behaviour

- Weekly preflight: `scripts/code-reviewer-preflight.sh`
- Skip while any open **`code-review`** issue exists (same idea as **014** / `console-error`)
- Agent files issues; **001** turns them into **`FEAT-*`**
