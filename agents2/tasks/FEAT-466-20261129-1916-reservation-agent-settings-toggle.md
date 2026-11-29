# Productize reservation voice/chat agent (#466)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/466
- **466**

## Status
- **FEAT** - ready for feature coder
- **Human decisions posted:** 2026-11-29 on #466 (Decision comment). Prefer **tenant Settings** whenever a behavior can vary by restaurant.

## Problem / goal
Productize reservation voice/chat agent. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/466 end to end.
- Follow the **Decision (human)** comment on the issue (answers + configurability).
- If something can vary by restaurant, make it a **tenant Setting** (safe default). Do not hard-code policy.
- Work on **`development`**. Update docs + CHANGELOG. Add tests/smoke as fits the slice.
- Do not commit secrets. Do not use `@example.com` as a mail recipient in tests.
