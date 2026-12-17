# Branded QR codes (Satisfecho)

**Date:** 2026-12-15

## What guests see

Printable and on-screen guest QRs (table menu cards, landing demo, signup finish, guest-feedback card) use `app-branded-qr-code`:

1. **Centre logo** - Satisfecho mark (`/satisfecho-qr-logo.svg`) drawn into the QR canvas (`errorCorrectionLevel` **H**).
2. **Side label** - vertical small text **powered by satisfecho.de** (`COMMON.POWERED_BY_SATISFECHO`), tight to the right edge of the code.

The encoded payload stays the full menu / public URL. Human-readable table name and platform host on table cards are unchanged (#498).

## Implementation

- Component: `front/src/app/shared/branded-qr-code.component.ts`
- Logo asset: `front/public/satisfecho-qr-logo.svg` (white pad + orange hollow squares)
- Smoke: `front/scripts/test-tables-qr-labels.mjs` (`npm run test:tables-qr-labels`)
