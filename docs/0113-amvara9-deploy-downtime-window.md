# amvara9 deploy downtime: night window vs blue/green

**Status:** Night promote window **shipped** (2026-12-05); blue/green still deferred  
**Related:** [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md), [0004-deployment.md](0004-deployment.md), [0029-deployment-images-plan-next-month.md](0029-deployment-images-plan-next-month.md), [agent-loop.md](agent-loop.md)

---

## Can we limit downtime to night?

**Yes.** For Satisfecho today (mostly Spain restaurant hours), a **night promote window** is the cheapest way to keep downtime off the service floor. **Routine promote is gated to that window** in `scripts/promote-development-to-master.sh`.

### What causes downtime today

`scripts/deploy-amvara9.sh` already builds **front** and **back** while the live stack runs. Downtime starts only when the script stops the app tier (`front`, `haproxy`, `ws-bridge`, `back`), runs migrations, then brings services back up. **db** and **redis** stay up unless `DEPLOY_FULL_DOWN=1`.

So outage length is roughly: stop + migrate + `up` + health wait. Build time is not the outage (unless the host is starved of CPU/RAM during build).

Deploy still runs on every push to **`master`** (GitHub Actions). The usual path to **`master`** is loop step **009** (`scripts/promote-development-to-master.sh`) on **amvara3**.

### Shipped: night-only promote

Keep the current single-slot deploy. Move **when** code reaches **`master`** into a quiet window.

| Piece | Default |
|-------|---------|
| Promote clock | Step **009** / `promote-development-to-master.sh` only promotes in **02:00-05:00 Europe/Madrid** (end exclusive), and still needs the ≥24h cadence unless forced. |
| Env | `AGENT_PROMOTE_WINDOW=1` (set `0` to disable), `AGENT_PROMOTE_WINDOW_START`, `AGENT_PROMOTE_WINDOW_END`, `AGENT_PROMOTE_WINDOW_TZ`. Helpers: `scripts/lib/promote-window.sh`. Test: `./scripts/test-promote-window.sh`. |
| Manual / urgent | **`AGENT_PROMOTE_FORCE=1`** (human) bypasses cadence **and** the night window. Verified **`security`** / **`production-urgent`** auto-force skips the 24h cadence only; it **still waits for the night window**. |
| Demo reset | Demo reset cron at **04:00 UTC** can overlap the Madrid night band; if deploy is long, watch that night. |
| Host defaults | Comments in `scripts/systemd/pos-cursor-loop.default` (amvara3 `/etc/default/pos-cursor-loop`). |
| Policy | Do not merge **`development` → `master`** by hand during service hours unless urgent. |

This does **not** remove downtime. It **moves** it to hours when restaurants are closed.

**Optional later:** GitHub Actions gate so accidental daytime `master` pushes wait or warn (prefer controlling promote).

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
| **Night promote window** | **Shipped.** Low effort. Matches "nobody uses it at night." |
| **CI production build + image pull (part of 0029)** | High value even without blue/green: fewer failed builds on the server, shorter cutover. |
| **Full blue/green two-slot** | Worth it later if you need daytime ships often, multi-timezone tenants, or SLA that forbids multi-minute outages. Keep deferred until night window is not enough. |

**Do not** treat blue/green as a substitute for a night window. Night window is on. Add images/CI build next. Add two-slot only when product or SLA needs daytime zero-downtime.

---

## Escape hatches (keep)

- Security / production-urgent: ship in the **next night window** without waiting 24h (cadence bypass only).
- Hotfix / true daytime ship: `AGENT_PROMOTE_FORCE=1` or manual merge to **`master`** with eyes on traffic.
- Failed deploy: fix forward or roll **`master`** / images; db and redis usually still up.
- **Interrupted deploy after app-tier stop (#618):** `unless-stopped` does not restart containers after an explicit `stop`. `deploy-amvara9.sh` keeps haproxy up through migrate when possible, traps EXIT/signals for best-effort `up -d`, and Actions runs `scripts/recover-amvara9-app-tier.sh` if the deploy step fails. Manual: `FORCE_RECOVER=1 bash scripts/recover-amvara9-app-tier.sh`. Optional cron: `scripts/watchdog-amvara9-app-tier.sh` (see [0001](0001-ci-cd-amvara9.md)).

**Incident 2026-12-05:** Turning promote on while security auto-force still bypassed the night window caused an evening production deploy (`#490`). Fixed: only human `AGENT_PROMOTE_FORCE=1` bypasses the window.

**Incident 2026-12-14:** Deploy stopped app containers and removed haproxy, then the session ended before `up -d` - public edge stayed down until manual recovery (`#618`). Mitigated by deferred haproxy remove, EXIT trap recovery, Actions recovery step, and optional host watchdog.

---

## Decision (2026-12-05)

1. **Yes** - limit routine production downtime to a night window via promote timing (**implemented**).
2. **Blue/green** - sound direction; already sketched in **0029**; **not** the first lever.
3. Prefer: **night window (done) → CI/registry → two-slot** when needed.
