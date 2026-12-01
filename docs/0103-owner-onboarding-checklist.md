# Owner onboarding checklist (#463)

Staff **owner/admin** users see a setup checklist so Satisfecho is ready for guests with less guessing.

## Where it appears

- **Staff home** (`/dashboard`): card when the checklist is not dismissed and at least one **critical** item is incomplete.
- **Settings → Setup** (`/settings#setup`): full list anytime; re-open after dismiss.

## Critical items (always shown)

| Id | Done when |
|----|-----------|
| `smtp` | Tenant or platform SMTP credentials allow sending (`smtp_credentials_configured`) |
| `products` | Tenant has ≥1 product |
| `payments` | Tenant Stripe keys **or** Revolut merchant secret **or** `cash_only_payments_ack` |

Platform-global Stripe/Revolut alone does **not** mark payments done (owner must configure tenant keys or ack cash-only).

## Optional items

| Id | Done when |
|----|-----------|
| `google_review` | `public_google_review_url` set |
| `public_slug` | `public_slug` set |

## Dismiss

Per **user** (`user.onboarding_checklist_dismissed_at`). Not tenant-wide. Undismiss from Settings → Setup.

## API

- `GET /tenant/onboarding-checklist` - owner/admin
- `POST /users/me/onboarding-checklist/dismiss`
- `POST /users/me/onboarding-checklist/undismiss`
- Tenant setting `cash_only_payments_ack` via `PUT /tenant/settings` (also on Payments and Setup UI)

## Out of scope

Forced wizard blocking Orders; LiveKit / fiscal cert provisioning; marketing landing rewrite.
