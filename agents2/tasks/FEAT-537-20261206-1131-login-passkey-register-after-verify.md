# Login: after identity verify, jump into passkey registration when none exists

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/537
- **537**

## Problem / goal
On `/login`, **Sign in with passkey** is offered when WebAuthn is supported, but if the account has **no registered passkey** the ceremony fails or goes nowhere useful. After the user proves identity (email + correct password, or successful sign-in), take them **into registering a passkey** (or a clear guided path) instead of leaving them stuck.

Complements moving passkey management to account settings (#536). Related: #517, `docs/0115-passkeys-webauthn.md`.

## High-level instructions for coder
- Work on **`development`**. Sync before edits.
- Reuse existing `webauthn.util` / register-options endpoints; do not invent a second ceremony stack.
- Flow A: passkey button with no credential → do not loop on a dead WebAuthn error; prompt password if needed; on successful password login open register-passkey (same as Add passkey), with clear success/cancel.
- Flow B (optional soft prompt): after password login, if credential list is empty and browser supports WebAuthn, offer dismissible one-time setup; do not block app entry.
- Guardrails: never register without an authenticated session (or documented verified signup); Cancel / NotAllowedError → stay logged in (B) or return to login with clear message (A); passkey-only accounts keep existing rules; no secrets in logs.
- i18n for new copy; update `docs/0115-passkeys-webauthn.md`; smoke or manual checklist on a WebAuthn-capable browser.
- Coordinate UI with #536 (account-security passkey home) if that lands first; otherwise register via existing add-passkey path.
- Acceptance mirrors issue #537 checkboxes.
