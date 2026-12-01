# Fiscal certified middleware - provider ADR (#342)

## Purpose

Phase 1 decision record for **which certified middleware** Satisfecho integrates for:

- Spain **VeriFactu** (`fiscal_mode: live`)
- Germany **TSE / KassenSichV** (`tse_mode: live`)

Builds on Phase 0 ADRs in **`docs/0065-verifactu-production.md`** (prefer buy middleware) and **`docs/0072-tse-fiscal-compliance.md`** (prefer cloud TSE). This doc **picks vendors**, documents the adapter contract, live-enable guards, and credential renewal.

Related: GitHub **#342**.

## Decision summary

| Regime | Chosen primary | Runner-up | Rationale |
|--------|----------------|-----------|-----------|
| **VeriFactu (ES)** | **Fiskaly SIGN ES** | Verifacti | Same vendor family as SIGN DE; AEAT social collaborator path; REST + TEST/LIVE split; TicketBAI coverage later if needed |
| **TSE (DE)** | **Fiskaly SIGN DE** | Epson / Swissbit cloud TSE | BSI-certified cloud TSS; documented ACTIVE→FINISHED tx; fits multi-tenant SaaS |

**Generic HTTP adapter** (`FISCAL_MIDDLEWARE_PROVIDER=generic` / `TSE_PROVIDER=generic`) remains supported for alternate certified gateways (e.g. Efsta, Verifacti, other TSS clouds) that implement our thin `/fiscal/submit` and `/tse/sign` contracts.

**`mock` provider** is for pytest and non-production live vertical slices only. It is **blocked in production** even if unlock flags are set.

## VeriFactu options compared

| Option | API shape | Certification / coverage | Cost / effort | Notes |
|--------|-----------|--------------------------|---------------|-------|
| **Fiskaly SIGN ES** | REST auth + `PUT /clients/{id}/invoices/{id}` (`content` envelope); TEST `test.es.sign.fiskaly.com` / LIVE `live.es.sign.fiskaly.com` | AEAT social collaborator; Verifactu + TicketBAI territories | Per-org / per-invoice commercial; ~1-2 weeks adapter + taxpayer onboarding | **Chosen** |
| **Verifacti** | JSON submit → QR + AEAT remisión via their representation cert | Verifactu-focused; TicketBAI optional | Often simpler cert story for SMEs; separate vendor from TSE | Strong alternative if SIGN ES commercial terms fail |
| **Efsta / other SIF middleware** | Vendor-specific | Varies | Extra integration | Keep via `generic` adapter |
| **In-house AEAT SOAP** | Official packs | Own `declaración responsable` | Months + perpetual maintenance | Rejected (Phase 0) |

### VeriFactu wiring (POS)

- POS keeps series/numbering, internal hash chain, immutability, anulación, ValidarQR URL shape.
- Live submit goes through `app/fiscal_providers.py` → Fiskaly SIGN ES (or generic/mock).
- Live **requires** middleware acceptance (`middleware_accepted` / `provider_accepted` / `mock_accepted`); failures return **502**.
- Env: `FISCAL_MIDDLEWARE_PROVIDER`; TEST pair `FISCAL_MIDDLEWARE_TEST_API_KEY` / `_SECRET` + `FISCAL_FISKALY_TEST_CLIENT_ID`; LIVE pair `FISCAL_MIDDLEWARE_LIVE_API_KEY` / `_SECRET` + `FISCAL_FISKALY_LIVE_CLIENT_ID`; optional `FISCAL_MIDDLEWARE_BASE_URL`, `FISCAL_LIVE_UNLOCK`. Legacy shared `FISCAL_MIDDLEWARE_API_KEY` / `_SECRET` / `FISCAL_FISKALY_CLIENT_ID` remain as fallback.
- Per-tenant Fiskaly **client UUID** may be stored in the existing fiscal credential field (`fiscal_aeat_api_secret`) or the matching platform TEST/LIVE client id.

## TSE options compared

| Option | API shape | Certification | Cost / effort | Notes |
|--------|-----------|---------------|---------------|-------|
| **Fiskaly SIGN DE** | Auth + `PUT /tss/{tss}/tx/{tx}` ACTIVE then FINISHED with `standard_v1` receipt | BSI TR-03153 cloud TSS | Per-tx fees; TSS/client provisioning | **Chosen** |
| **Epson / Swissbit cloud** | Vendor cloud APIs | Certified modules | Hardware/cloud mix; different ops model | Alternative via `generic` |
| **Local USB TSE** | Device on till | Classic certified path | Poor fit for cloud multi-tenant | Rejected for SaaS primary (Phase 0) |

### TSE wiring (POS)

- Auto-sign on paid / storno on unmark-paid unchanged; live uses `app/tse_providers.py`.
- Live **requires** provider-accepted signature fields; no stub-only live success.
- Env: `TSE_PROVIDER`, `TSE_PROVIDER_API_KEY`, `TSE_PROVIDER_API_SECRET`, `TSE_FISKALY_TSS_ID`, optional `TSE_PROVIDER_BASE_URL`, `TSE_LIVE_UNLOCK`.
- Per-tenant Fiskaly **client UUID** in `tse_client_id`.

## Live-enable guards

| Gate | VeriFactu | TSE |
|------|-----------|-----|
| Unlock flag | `FISCAL_LIVE_UNLOCK=true` | `TSE_LIVE_UNLOCK=true` |
| Credentials | Provider-specific (see `live_credentials_ready`) | Same |
| Mock in prod | **Forbidden** | **Forbidden** |
| Settings UI | `fiscal_mode: live` → 400 if gated | `tse_mode: live` → 400 if gated |
| Issue/sign | 502 if middleware rejects | 502 if provider rejects |

## Credential / cert renewal cadence

| Item | Cadence | Owner |
|------|---------|--------|
| Fiskaly org API key/secret | Rotate on staff change or ≤ **90 days** | Platform ops |
| Fiskaly SIGN ES taxpayer / social collaboration | On merchant onboard; renew when Fiskaly/AEAT notify | Merchant + ops |
| Fiskaly SIGN DE TSS admin PIN/PUK | Store in deploy secrets; rotate per Fiskaly policy | Platform ops |
| Middleware TLS / base URL | Review when Fiskaly publishes env changes | Platform ops |
| Satisfecho `*_LIVE_UNLOCK` | Keep **false** on prod until sandbox sign-off | Platform ops |

**Never commit** API keys, secrets, PUK/PIN, or AEAT certs. Use `config.env` / deploy secrets only.

## Ops blockers (honest status)

- Real AEAT remisión and BSI-certified signatures require **Fiskaly (or alternate) commercial accounts**, TEST→LIVE enablement, and per-merchant taxpayer/TSS onboarding. Those credentials are **not** in this repo.
- Until production credentials are verified, keep unlock flags **false** and marketing copy as **preparation / test** (no “certified live” claims).
- Vertical slice for CI: `FISCAL_MIDDLEWARE_PROVIDER=mock` + `FISCAL_LIVE_UNLOCK=true` (and TSE equivalents) in **non-production** pytest.

### First ops step (Amvara)

Progress (2026-11-30): Fiskaly HUB **sandbox / TEST** org for Amvara Consulting S.L. is open. Track the rest on Redmine **#8539**.

1. Open Fiskaly Quick Start: [workspace.fiskaly.com/getting-started/quickstart](https://workspace.fiskaly.com/getting-started/quickstart).
2. ~~Register at [hub.fiskaly.com](https://hub.fiskaly.com) under **Amvara Consulting S.L.**~~ Done (sandbox).
3. Create an API Key + Secret in the HUB (secret shown once; deploy secrets only).
4. Stay on **sandbox / TEST** (default for new orgs). Done for now.
5. On Quick Start, choose **Spain (SIGN ES)** (Taxpayer, Signer, Invoice / Verifactu). The hands-on walkthrough on that page is **SIGN DE** - do not use it for VeriFactu.
6. **Managed org required:** SIGN ES API keys must belong to a HUB **Organization UNIT** (managed merchant org), not the top-level Group. Keys from the main org auth OK but taxpayer/invoice calls return `not a managed organization`.
7. Under that managed org: create taxpayer (`SPAIN_OTHER` for VeriFactu) → signer → client. Put the **client UUID** in `FISCAL_FISKALY_TEST_CLIENT_ID` (not the organization UUID).
8. Wire TEST key/secret into local/deploy secrets; run one TEST remisión via the POS adapter. Keep `FISCAL_LIVE_UNLOCK=false` until sign-off.

Auth note: SIGN ES `/auth` returns `access_token.bearer` (object). The POS adapter extracts the JWT bearer string.

Signer note: for auto-allocated VeriFactu certificates, `PUT /signers/{id}` body must be literal `{}` (not `{"content": {}}`). See Fiskaly support “certificate allocated when creating the Signer”.

Localhost smoke (2026-11-30): managed Unit key + taxpayer + signer + client → tenant 1 `VF-4` → `submission_status=provider_accepted`.

**Pause point (2026-11-30):** TEST path on localhost is proven. Do **not** set `FISCAL_LIVE_UNLOCK` or claim production AEAT filing yet. Remaining work is ops/legal (LIVE enablement, declaración responsable, amvara9 unlock, per-merchant Units, contract/DPA subprocessors) on Redmine **#8539**.

### Fiskaly hosting (public facts)

- Fiskaly runs **EU cloud** services (Trust Center: [fiskaly.com/information-security](https://www.fiskaly.com/information-security)); ISO 27001 includes fiskaly Iberia.
- POS calls `test.es.sign.fiskaly.com` / `live.es.sign.fiskaly.com`; signing/remisión is not on amvara3/amvara9.
- Customer **contract/DPA** should list Fiskaly as subprocessor when Live is offered. Public product copy: short “EU-hosted certified middleware” only — exact DC cities need counsel/vendor confirmation.

### Multi-restaurant model (POS provider)

Fiskaly expects **one main Group** (Amvara / Satisfecho as POS provider) and **one managed Organization UNIT per merchant/taxpayer** (usually per restaurant NIF).

| Layer | Who | What |
|-------|-----|------|
| Group (main org) | Platform | Billing + **Management API** to create Units and Unit API keys |
| Organization UNIT | Each restaurant | Own SIGN ES API key/secret, taxpayer, signer, client(s) |
| SIGN ES invoice API | Per Unit key | Issue/cancel invoices for that taxpayer only |

So: you **do** need a Fiskaly Unit (and credentials) per restaurant taxpayer. You do **not** have to click that by hand every time. Use the Group Management API (`createOrganization` with `managed_by_organization_id`, then `createApiKey` on the Unit) and store per-tenant credentials in Satisfecho (tenant fiscal fields / secrets). Platform `FISCAL_MIDDLEWARE_TEST_*` is for one smoke merchant (e.g. tenant 1); production scale is per-tenant Units.

Full checklist: Redmine **#8539**. Client driver (Anahita): Redmine **#8536**. Platform unlock: GitHub **#468**.

## Platform unlock runbook (#468)

Human decisions (2026-11-29 on GitHub **#468**):

| Topic | Decision |
|-------|----------|
| **Priority order** | (1) VeriFactu ES / SIGN ES live, (2) Wallet Apple/Google pass certs (`docs/0066`), (3) TSE DE live |
| **First tenants** | Start with **tenant id 1** (demo); enable others via Settings / ops allowlist. **Do not** auto-enable all tenants. |
| **Vendor accounts** | **Satisfecho / platform** holds Fiskaly (and Wallet issuer) accounts and platform secrets. Per-tenant credentials only where the product already supports them (e.g. SIGN ES client UUID in `fiscal_aeat_api_secret`). Never commit secrets. |

### amvara9 credential install (ops only; no secrets in git)

Do this **after** Redmine **#8539** vendor/legal registration is ready. Order matches the priority table.

1. **VeriFactu ES:** Put Fiskaly SIGN ES **TEST** key/secret (+ optional `FISCAL_FISKALY_TEST_CLIENT_ID`) in deploy secrets / `config.env`. After LIVE enablement in HUB, add the **LIVE** pair. Set `FISCAL_MIDDLEWARE_PROVIDER=fiskaly_sign_es`. Keep `FISCAL_LIVE_UNLOCK=false` until sandbox sign-off, then set `true` and restart `back`.
2. **Wallet:** Install Apple PassKit PEMs + Google issuer JSON paths per `docs/0066`. Restart `back`. Confirm Settings → Loyalty shows Wallet ready (or staff program `wallet.detail` / availability flags).
3. **TSE DE:** Put SIGN DE credentials + `TSE_FISKALY_TSS_ID`, set `TSE_PROVIDER=fiskaly_sign_de`, unlock with `TSE_LIVE_UNLOCK=true` only after TEST sign-off.

### Per-tenant enablement (app)

- Owners/admins choose `fiscal_mode` / `tse_mode` (off / test / live) and Loyalty `wallet_passes_enabled` in **Settings**. Live options return **400** until platform unlock + credentials are ready.
- `GET/PUT /tenant/settings` exposes non-secret readiness flags for Settings UX: `fiscal_live_unlock`, `fiscal_middleware_credentials_ready`, `fiscal_live_platform_ready`, and the TSE equivalents (`tse_live_unlock`, `tse_provider_credentials_ready`, `tse_live_platform_ready`).
- Recommended first Live restaurant: **tenant 1**. Leave other tenants on Off/Test until intentionally enabled.

## Marketing / product copy

`/features` and Settings already describe preparation and locked live. Review after this ship: still **do not** claim AEAT/BSI certification by Satisfecho alone. When production Fiskaly LIVE is verified, update copy and ROADMAP row together.

## Testing

- Pytest: `back/tests/test_fiscal_invoice_api.py`, `back/tests/test_tse_api.py` (live + mock vertical slice).
- Manual: configure mock or Fiskaly TEST keys; unlock; set tenant live; issue invoice / pay order; confirm submission_status accepted and receipt fields present.
