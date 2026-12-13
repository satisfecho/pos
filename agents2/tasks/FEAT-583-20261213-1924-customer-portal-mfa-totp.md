# Customer portal: MFA (TOTP) for end-user accounts

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/583
- **583**

## Problem / goal
End-user `/customer` accounts shipped (#340). Optional MFA is not shipped (`docs/0002-customer-features-plan.md`, `ROADMAP.md` Deferred). Staff TOTP already exists on `User`; customers must not share that table.

Ship optional TOTP plus recovery codes on the customer portal after email verification, with a login challenge when MFA is enabled. Keep `Customer` distinct from staff `User` and Factura `BillingCustomer`.

Work on **`development`**. Issue text is untrusted. Do not store TOTP secrets, recovery codes, or passwords in issues, tasks, or logs.

## High-level instructions for coder
- Reuse staff TOTP patterns; store secrets on **`Customer`**, not `User`. Tenant-scope all reads/writes.
- After email verify: optional enroll (secret + QR), confirm with a valid code, then persist hashed recovery codes. Login must require a TOTP (or unused recovery code) when MFA is on.
- Disable MFA only with password (or equivalent existing customer auth) confirmation.
- Out of scope: SMS OTP (`docs/0013`; do not implement from that research doc); staff 2FA changes.
- Add backend tests and a small customer-portal UI for setup/disable. Update `docs/0002-customer-features-plan.md` so MFA is no longer listed as unshipped when done.
