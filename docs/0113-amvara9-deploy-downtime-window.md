# amvara9 deploy downtime: night window vs blue/green

**Status:** Ops decision note (2026-12-05)  
**Related:** [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md), [0004-deployment.md](0004-deployment.md), [0029-deployment-images-plan-next-month.md](0029-deployment-images-plan-next-month.md), [agent-loop.md](agent-loop.md)

---

## Can we limit downtime to night?

**Yes.** For Satisfecho today (mostly Spain restaurant hours), a **night promote window** is the cheapest way to keep downtime off the service floor.

### What causes downtime today

`scripts/deploy-amvara9.sh` already builds **front** and **back** while the live stack runs. Downtime starts only when the script stops the app tier (`front`, `haproxy`, `ws-bridge`, `back`), runs migrations, then brings services back up. **db** and **redis** stay up unless `DEPLOY_FULL_DOWN=1`.

So outage length is roughly: stop + migrate + `up` + health wait. Build time is not the outage (unless the host is starved of CPU/RAM during build).

Deploy still runs on every push to **`master`** (GitHub Actions). The usual path to **`master`** is loop step **009** (`scripts/promote-development-to-master.sh`) on **amvara3**.

### Recommended first step: night-only promote

Keep the current single-slot deploy. Move **when** code reaches **`master`** into a quiet window.

| Piece | Idea |
|-------|------|
| Promote clock | Run step **009** only in a night window (example: **02:00-05:00 Europe/Madrid**), not whenever the 24h cadence fires during lunch/dinner. |
| Manual / urgent | Keep **`AGENT_PROMOTE_FORCE=1`** and auto-force for verified **`security`** / **`production-urgent`** (accept rare daytime outage for those). |
| Demo reset | Existing demo reset cron at **04:00 UTC** already sits in the quiet band; avoid overlapping a long deploy with that cron if both run the same night. |
| Policy | Do not merge **`development` → `master`** by hand during service hours unless urgent. |

This does **not** remove downtime. It **moves** it to hours when restaurants are closed.

**Implementation sketch (not shipped yet):**

1. Add something like `AGENT_PROMOTE_WINDOW_START` / `AGENT_PROMOTE_WINDOW_END` (local TZ or UTC) in `promote-development-to-master.sh`.
2. Outside the window: exit skip (same as cadence skip) unless force / security auto-force.
3. Document the window on amvara3 (`/etc/default/pos-cursor-loop` or ops runbook).
4. Optional later: GitHub Actions gate so accidental daytime `master` pushes wait or warn (harder; prefer controlling promote).

---

## Blue/green (two-slot) - thoughts

Redmine / planning talk of blue-green matches the deferred plan in [0029](0029-deployment-images-plan-next-month.md): two app slots (dirs or compose project names), health-check the idle slot, switch HAProxy, then stop the old slot.

### What is good about it

- Near-zero downtime for **app** restart when the new images are already healthy.
- Safer if a deploy fails: old slot keeps serving until switch.
- Fits well with **registry images** (build in CI, pull on server) so the idle slot comes up fast and the host does less compile work under load.

### What it does not solve alone

- **Shared PostgreSQL.** Schema migrations still need care. Breaking migrations can take the old slot down even if you never switch traffic. True safe deploys need expand/contract (additive migrate → deploy → remove old columns later).
- **Cost on one VPS.** Two full app stacks need RAM/CPU headroom during the cutover.
- **Ops complexity.** HAProxy backend map, slot state, rollback story, uploads volume sharing, cert paths, marketing static sync.
- **WebSocket / long requests.** Brief reconnects may still happen at switch.

### Verdict for Satisfecho now

| Approach | Fit |
|----------|-----|
| **Night promote window** | Best next step. Low effort. Matches "nobody uses it at night." |
| **CI production build + image pull (part of 0029)** | High value even without blue/green: fewer failed builds on the server, shorter cutover. |
| **Full blue/green two-slot** | Worth it later if you need daytime ships often, multi-timezone tenants, or SLA that forbids multi-minute outages. Keep deferred until night window is not enough. |

**Do not** treat blue/green as a substitute for a night window. Use the night window first. Add images/CI build next. Add two-slot only when product or SLA needs daytime zero-downtime.

---

## Escape hatches (keep)

- Security / production-urgent: allow promote + deploy outside the night window.
- Hotfix: `AGENT_PROMOTE_FORCE=1` or manual merge to **`master`** with eyes on traffic.
- Failed deploy: fix forward or roll **`master`** / images; db and redis usually still up.

---

## Decision (2026-12-05)

1. **Yes** - limit routine production downtime to a night window via promote timing.
2. **Blue/green** - sound direction; already sketched in **0029**; **not** the first lever.
3. Prefer: **night window → CI/registry → two-slot** when needed.
