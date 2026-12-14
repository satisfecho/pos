# 018 Daily design reviewer

Rotates one UI surface per day from `config/design-review-surfaces.json` (day-of-year index).

## Why

Weekly console (**014**) and enhancement (**008**) do not catch oversized sticky CTAs or overlap (e.g. delivery View cart, #620).

## Flow

1. Preflight picks today's surface + due flag (~24h).
2. Skip if any open **`design-review`** issue.
3. Cursor runs `front/scripts/test-design-review-surface.mjs` and files up to 2 issues.

## Surfaces (default)

Landing, public menu, delivery, book, platform overview, feature digest, waiter floor.

Add/remove entries in the JSON config; no code change required for rotation math.
