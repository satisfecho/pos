# POS2 Documentation

This folder contains deployment guides, feature documentation, implementation plans, and reference notes. The main [README.md](../README.md) and [ROADMAP.md](../ROADMAP.md) in the repo root link to specific docs below.

**Style:** Use plain ASCII hyphens (`-`) in Markdown - no em/en dashes. See [`.cursor/rules/markdown-no-long-dashes.mdc`](../.cursor/rules/markdown-no-long-dashes.mdc). Check: `python3 scripts/check-markdown-no-long-dashes.py` (also runs `--staged` from the pre-commit hook).

---

## Quick links

| Need to… | See |
|----------|-----|
| Set up Revolut (sandbox, redirects, certificates) | [REVOLUT.md](REVOLUT.md) |
| Run Puppeteer/UI tests | [testing.md](testing.md) |
| Multi-agent task loop + GitHub Issues handoff | [agent-loop.md](agent-loop.md) |
| Deploy to a server | [0004-deployment.md](0004-deployment.md) |
| Set up CI/CD (amvara9) | [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md) |
| POS **development** host (amvara3, agent loop, sslip.io) | [pos-dev-amvara3.md](pos-dev-amvara3.md) |
| Configure Gmail for email | [0056-gmail-setup.md](0056-gmail-setup.md) |
| Troubleshoot missing reservation confirmation email | [0030-reservation-confirmation-email-troubleshooting.md](0030-reservation-confirmation-email-troubleshooting.md) |
| Understand reservations / waiting list (staff + public) | [0011-table-reservation-user-guide.md](0011-table-reservation-user-guide.md) |
| LiveKit voice/chat reservation agent (Settings toggle) | [0093-livekit-reservation-agents.md](0093-livekit-reservation-agents.md) |
| Tax-inclusive vs exclusive menu price labels | [0094-price-display-mode.md](0094-price-display-mode.md) |
| Restaurant custom domain / BYOD (Host → public menu) | [0120-byod-custom-domain.md](0120-byod-custom-domain.md) |
| Guest / staff Satisfecho Delivery (checkout, courier, track) | [0053-satisfecho-delivery-order-channel.md](0053-satisfecho-delivery-order-channel.md) |
| Enable or understand SaaS signup paywall (keep off until runbook) | [0052-saas-signup-paywall.md](0052-saas-signup-paywall.md) |
| Owner signup email verify + inactive tenant cleanup (#442) | [0088-owner-signup-email-verify-inactive-tenants.md](0088-owner-signup-email-verify-inactive-tenants.md) |
| Platform operator oversight (`/platform`) | [0059-platform-operator-portal.md](0059-platform-operator-portal.md), insights [0092](0092-platform-operator-insights.md), feature digest [0093](0093-platform-feature-digest.md), support WhatsApp [0106](0106-platform-support-whatsapp-contacts.md), activation emails [0123](0123-platform-activation-notifications.md), signup congrats [0133](0133-signup-congratulations-email.md) |
| Manage multi-location restaurant groups | [0054-restaurant-groups.md](0054-restaurant-groups.md) |
| Rate limits (production) | [0020-rate-limiting-production.md](0020-rate-limiting-production.md) |
| Tenant MCP / agent API keys (#494, #538, #706) | [0108-tenant-mcp.md](0108-tenant-mcp.md); public page `/en/features/mcp-agents` |
| Capture screenshots | [screenshots/how-to-capture-screenshots-automatically.md](screenshots/how-to-capture-screenshots-automatically.md) |
| Screenshot inventory | [screenshots/README.md](screenshots/README.md) |
| Record short promo videos (Puppeteer + copyleft bed) | [0075-promo-videos.md](0075-promo-videos.md) |
| Report a vulnerability (coordinated disclosure) | [../SECURITY.md](../SECURITY.md) |
| Deferred product backlog (open GitHub issues) | [0121-deferred-product-backlog.md](0121-deferred-product-backlog.md) |
| Customer portal MFA (TOTP, #583) | [0122-customer-portal-mfa.md](0122-customer-portal-mfa.md) |
| Security program (policy, police 016, CI scanners) | [0114-security-program.md](0114-security-program.md) |
| Security review notes (structured pass, not a pentest) | [SECURITY-REVIEW.md](SECURITY-REVIEW.md) |
| Agent loop vs untrusted GitHub input | [0077-agent-untrusted-github-input.md](0077-agent-untrusted-github-input.md) |
| Open customer counter / coffee-shop order display | [0078-customer-facing-display.md](0078-customer-facing-display.md) |
| Send tenant newsletter from Settings | [0079-newsletter.md](0079-newsletter.md) |
| SMS marketing win-back (Twilio, consent) | [0125-sms-win-back-marketing.md](0125-sms-win-back-marketing.md) |
| News brief: Satisfecho vs Odoo (word count, angles) | [0126-news-satisfecho-vs-odoo-brief.md](0126-news-satisfecho-vs-odoo-brief.md) |
| Accept guest crypto / stablecoin pay via Stripe | [0080-stripe-crypto-stablecoin-payments.md](0080-stripe-crypto-stablecoin-payments.md) |
| Browse public marketing features list (`/features`, no login) | [../README.md](../README.md) Access Points / Features - route `http://localhost:4202/features`; per-feature detail pages at `/features/{slug}` (e.g. `/features/reservations`) |
| Browse public About us (`/about`, no login; Amvara Consulting S.L.) | [../README.md](../README.md) Access Points - route `http://localhost:4202/about`; smoke: `npm run test:about --prefix front` |

---

## Deployment & operations

| Doc | Description |
|-----|-------------|
| [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md) | CI/CD: deploy to amvara9 on push to master (GitHub Actions, SSH key, secrets); daily demo data reset cron for tenant 1; hourly unpaid public Satisfecho Delivery cleanup cron (all tenants). |
| [pos-dev-amvara3.md](pos-dev-amvara3.md) | **POS development machine:** amvara3 checkout, compose overlay, `127.0.0.1:14202`, public `pos-dev.*.sslip.io`, agent loop. Production stays on amvara9. |
| [0073-google-analytics.md](0073-google-analytics.md) | GA4 gtag: measurement ID via gitignored `.secrets`, injected at front container start (never commit the ID). |
| [0004-deployment.md](0004-deployment.md) | Deployment guide: configuration (API_URL, WS_URL, CORS), deploy steps (git pull, compose, migrations, seeds, optional demo reset). See also [0027](0027-amvara9-menu-images-troubleshooting.md) for uploads 404. |
| [0057-deploy-css-fix-amvara9.md](0057-deploy-css-fix-amvara9.md) | **Shipped:** stale front build on deploy - `deploy-amvara9.sh` `--no-cache` front + `index.html` no-cache headers; historical incident notes. |
| [0026-haproxy-ssl-amvara9.md](0026-haproxy-ssl-amvara9.md) | HAProxy SSL on amvara9: durable cert path (certbot/haproxy-certs), reload without overwriting certs. See also [0027](0027-amvara9-menu-images-troubleshooting.md) for uploads 404. |
| [0027-amvara9-menu-images-troubleshooting.md](0027-amvara9-menu-images-troubleshooting.md) | amvara9 public menu/catalog image 404s on `/api/uploads/…` - **ops guide; upload routes shipped**; JSON `Image not found` → missing file / orphan DB ref (not StaticFiles redeploy). |
| [0029-deployment-images-plan-next-month.md](0029-deployment-images-plan-next-month.md) | **Deferred / not scheduled:** Future deploy-via-images plan (CI → registry → pull, two-slot). Current production path remains [0001](0001-ci-cd-amvara9.md) / [0004](0004-deployment.md). |
| [0113-amvara9-deploy-downtime-window.md](0113-amvara9-deploy-downtime-window.md) | Night promote window **shipped** (02:00-05:00 Europe/Madrid); blue/green still deferred. |
| [0114-seo-phase2-issues.md](0114-seo-phase2-issues.md) | SEO Phase 2 epic #512 and children #513-#516 (prod gate, localized meta, indexability, exhaustive tests). |
| [0115-passkeys-webauthn.md](0115-passkeys-webauthn.md) | Passkeys / WebAuthn keyless signup-login MVP (#517); not reservation client fingerprint. |
| [0116-waiter-floor-design.md](0116-waiter-floor-design.md) | Waiter floor (`/waiter`): live plan + side rail (table detail, reservations, waitlist, kitchen cues). Screenshots in `docs/screenshots/`. Epic #519. |
| [0119-waiter-service-run.md](0119-waiter-service-run.md) | Configurable waiter service-run checklist (VIP/allergies, Done audit); #555. |

---

## Email & SMTP

| Doc | Description |
|-----|-------------|
| [0005-email-sending-options.md](0005-email-sending-options.md) | **Research only** - provider comparison (km0digital, Proton, SendGrid, Resend, Gmail); not a shipping checklist. Ops: [0098](0098-smtp-fallback-and-env.md), [0056](0056-gmail-setup.md), [0030](0030-reservation-confirmation-email-troubleshooting.md). |
| [0056-gmail-setup.md](0056-gmail-setup.md) | Gmail setup: create account, 2FA, App Password, POS Settings → Email (SMTP). |
| [0098-smtp-fallback-and-env.md](0098-smtp-fallback-and-env.md) | Global SMTP primary + optional `SMTP_FALLBACK_*`; symlink `.env` → `config.env`; km0digital 587 vs 465. |
| [0099-prod-log-review-gap-password-reset.md](0099-prod-log-review-gap-password-reset.md) | Why password-reset confirm 500 was latent; 001 local log reviewer skips filing prod ASGI incidents. |
| [0102-pre-commit-secret-scan.md](0102-pre-commit-secret-scan.md) | Pre-commit hook blocks staged passwords / API keys / `config.env`; install via `scripts/install-git-hooks.sh`. |
| [0103-secret-leak-autoshelve-config-env-bak.md](0103-secret-leak-autoshelve-config-env-bak.md) | Autoshelve leaked `config.env.bak`; do not follow GitGuardian amend/force-push advice; purge via rotation + support. |
| [0079-newsletter.md](0079-newsletter.md) | Newsletter campaigns (#435): Settings → Newsletter over the same tenant SMTP path; audience from billing/reservations. |
| [0095-daily-owner-digest.md](0095-daily-owner-digest.md) | Daily owner operational digest (#464): Settings → Email; default off; tenant SMTP. |
| [0080-stripe-crypto-stablecoin-payments.md](0080-stripe-crypto-stablecoin-payments.md) | Guest Pay with crypto (#439): Stripe stablecoin / Crypto PaymentIntent; Settings toggle; menu + delivery. |
| [0030-reservation-confirmation-email-troubleshooting.md](0030-reservation-confirmation-email-troubleshooting.md) | **Ops:** booking has email but no confirmation - diagnose script, log strings, tenant vs global SMTP. |

---

## Feature guides (user-facing)

| Doc | Description |
|-----|-------------|
| [0011-table-reservation-user-guide.md](0011-table-reservation-user-guide.md) | Table reservations: staff flows, public booking at `/book/:tenantId`, view/cancel at `/reservation?token=...`; public waiting list at `/waitlist/:tenantId` and staff Waiting list tab. Guest feedback trends/CSV: [0064](0064-guest-feedback-analytics.md). |
| [0093-livekit-reservation-agents.md](0093-livekit-reservation-agents.md) | LiveKit Agents voice/chat for reservations (#456/#457/#466): tenant Settings toggle (default off), optional env allowlist, session mint, worker, guest join `/reservation-agent-pilot.html`, CTA on `/book`. |
| [0094-price-display-mode.md](0094-price-display-mode.md) | Tenant `price_display_mode` (#455): inclusive (default) vs exclusive menu unit labels; payable totals stay server-authoritative. |
| [0111-staff-home-mode.md](0111-staff-home-mode.md) | Tenant `staff_home_mode` (#510): dashboard (default) vs tables floor canvas after login / POS brand; sidebar Home stays dashboard. |
| [0112-course-pacing-hold-fire.md](0112-course-pacing-hold-fire.md) | KDS course pacing (#511): opt-in hold/fire for multi-course tickets; product `course` 1-9; default off. |
| [0014-provider-portal.md](0014-provider-portal.md) | Provider (supplier) portal at `/provider` - not the courier portal (`/courier`; see [0053](0053-satisfecho-delivery-order-channel.md)). |
| [0015-kitchen-display.md](0015-kitchen-display.md) | Kitchen display: full-screen at `/kitchen` (and `/bar`); as many prep stations as needed, each product on one station so that display shows only what it must prepare; auto-refresh, WebSocket, optional sound; Satisfecho Delivery cards use table label “Satisfecho Delivery” (not shown once `out_for_delivery`); highlighted order/item comments (#284); optional course pacing hold/fire (#511). |
| [0078-customer-facing-display.md](0078-customer-facing-display.md) | Customer-facing order display (#434): public `/display/{table_token}` second screen for counter/coffee-shop; staff opens from `/staff/orders` (Customer display). Smoke: `npm run test:customer-display --prefix front` ([testing.md](testing.md)). |
| [0079-newsletter.md](0079-newsletter.md) | Tenant newsletter (#435): Settings → Newsletter; audience from billing customers and/or reservations; consent gate; SMTP send + open/click tracking. Smoke: `npm run test:newsletter-settings --prefix front` ([testing.md](testing.md)). |
| [0125-sms-win-back-marketing.md](0125-sms-win-back-marketing.md) | SMS marketing win-back (#592): Twilio SMS, book-page consent, unsubscribe, inactivity trigger; Settings default off. |
| [0126-news-satisfecho-vs-odoo-brief.md](0126-news-satisfecho-vs-odoo-brief.md) | Editorial brief for `/news`: Satisfecho vs Odoo when-to-choose, word counts, related article ideas (not a published post). |
| [0127-catalog-seed-images-offline.md](0127-catalog-seed-images-offline.md) | Wine/beer/pizza seed images: offline-first, miss cache, `SEED_CATALOG_IMAGES`, optional `seed-assets/catalog-images`. |
| [0128-demo-product-images.md](0128-demo-product-images.md) | Tenant 1 demo photos (Commons pack) and full tenant export/restore (`export_demo_tenant_products` / `seed_demo_tenant_from_pack`). |
| [0129-bulk-price-adjust.md](0129-bulk-price-adjust.md) | Staff `/products` bulk percent price raise/lower with `.95` / `.99` rounding (`bulk-price-adjust`). |
| [0130-branded-qr-codes.md](0130-branded-qr-codes.md) | Guest QRs: Satisfecho centre logo + vertical **powered by satisfecho.de** (`app-branded-qr-code`). |
| [0131-open-prs-status.md](0131-open-prs-status.md) | Why open GitHub PRs stall: Dependabot majors blocked for auto-merge; human `ja` PR needs review. |
| [0132-signup-attribution.md](0132-signup-attribution.md) | Owner signup UTM/referrer first-touch capture and `/platform` signup-sources dashboard. |
| [0016-reports.md](0016-reports.md) | Reports (Sales & Revenue): date range, summary (incl. overbooking slots when &gt; 0), by product/category/table/waiter, CSV/Excel export. Roles: owner, admin, accountant (`report:read`). |
| [0017-billing-customers-factura.md](0017-billing-customers-factura.md) | Billing customers (Factura): register company details, search, print invoice with “Bill to”. See also VeriFactu [0018](0018-verifactu-fiscal-invoicing.md). Club loyalty builds on customer identity: [0066](0066-club-loyalty.md). |
| [0018-verifactu-fiscal-invoicing.md](0018-verifactu-fiscal-invoicing.md) | VeriFactu-oriented fiscal invoicing: tenant `fiscal_mode` (off/test/live), hash chain, ValidarQR URL, sandbox submit, immutability + anulación; **no invented production AEAT SOAP**. See also [0065](0065-verifactu-production.md). |
| [0028-tenant-public-branding.md](0028-tenant-public-branding.md) | Tenant public branding (shipped): background colour and header image for book, menu, reservation-view, waitlist, and guest feedback. |
| [0059-platform-operator-portal.md](0059-platform-operator-portal.md) | Platform operator portal: SaaS metrics and tenant oversight. |
| [0092-platform-operator-insights.md](0092-platform-operator-insights.md) | Platform operator insights: Top 10 active clients, sort notes, no Angular Material. |
| [0093-platform-feature-digest.md](0093-platform-feature-digest.md) | Platform monthly feature digest to verified owners (#453): SMTP settings, consent, unsubscribe. |
| [0123-platform-activation-notifications.md](0123-platform-activation-notifications.md) | Platform opt-in activation + daily usage emails for operators (#600). |
| [0095-daily-owner-digest.md](0095-daily-owner-digest.md) | Per-tenant daily owner digest email (#464): sales + unpaid + low stock; Settings → Email; default off. |
| [0097-strict-must-pay-to-close.md](0097-strict-must-pay-to-close.md) | Optional strict must-pay-to-close (#465): block unpaid close/finish/soft-delete by channel; owner/admin password override. |
| [0096-order-change-audit.md](0096-order-change-audit.md) | Order cash-control audit (#473): mark/unmark paid, payments, item cancel/edit; Orders + Reports UI. |
| [0105-tenant-activity-audit.md](0105-tenant-activity-audit.md) | Security & floor activity for owners; request-id access logs + client error reports for devops. |
| [0106-platform-support-whatsapp-contacts.md](0106-platform-support-whatsapp-contacts.md) | Multiple named platform WhatsApp contacts on staff Need help?. |
| [0107-sqlalchemy-pool-idle-in-transaction.md](0107-sqlalchemy-pool-idle-in-transaction.md) | QueuePool / idle-in-transaction API 503 (#490): explicit pool env knobs + session lifecycle. |
| [0101-enforce-staff-2fa.md](0101-enforce-staff-2fa.md) | Tenant enforce staff 2FA (#481): Settings → Security toggle; enrollment gate; reset vs disable. |
| [0103-owner-onboarding-checklist.md](0103-owner-onboarding-checklist.md) | Owner/admin setup checklist (#463): staff home + Settings → Setup; SMTP, products, payments / cash-only ack; per-user dismiss. |
| [0104-floor-surcharge.md](0104-floor-surcharge.md) | Per-floor terrace/floor surcharge % (#482): default off; live on unpaid table orders; snapshotted at mark-paid; staff Tables UI + order/fiscal surfaces. |
| [0051-table-groups-mvp.md](0051-table-groups-mvp.md) | Floor-plan table join/unjoin (**shipped** reference): combined seats and reservation pool for joined tables - not restaurant multi-location groups ([0054](0054-restaurant-groups.md)). |
| [0052-saas-signup-paywall.md](0052-saas-signup-paywall.md) | Hard paywall for restaurant signups: trial/subscribe before staff app (issue #296). Includes guided `/register`/`/signup` wizard steps and 402-exempt priming paths. Keep off until ready; production enablement checklist in the doc (see also amvara9 § SaaS paywall in 0001). |
| [0088-owner-signup-email-verify-inactive-tenants.md](0088-owner-signup-email-verify-inactive-tenants.md) | Owner signup 6-digit email verify, platform notify, and inactive tenant soft/hard delete (#442). |
| [0053-satisfecho-delivery-order-channel.md](0053-satisfecho-delivery-order-channel.md) | Satisfecho Delivery: staff Delivery tab / courier API, public checkout `/delivery/{tenantId}`, fee/postal/radius coverage, guest track `/delivery/{tenantId}/track`, unpaid public TTL cleanup (issue #297 / #306). |
| [0054-restaurant-groups.md](0054-restaurant-groups.md) | Restaurant groups: multi-location join codes; optional shared billing customers/products (issue #283). |
| [0055-public-seo.md](0055-public-seo.md) | Public SEO / discoverability for satisfecho.de: titles/meta/OG, JSON-LD, robots.txt, sitemap.xml, llms.txt, category intent pages (#700), directory checklist (issues #307, #501). |
| [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md) | Operator runbook: GSC / Bing sitemap submit, optional IndexNow helper, Brave crawler notes (#507). No secrets in repo. |
| Public `/features` page | Marketing capabilities grid for prospects (no login). Each card links to a detail page at `/features/{slug}`. Linked from landing nav; shares `app-landing-site-footer`. Indexed in root [README.md](../README.md) Features / Access Points; smoke: `npm run test:features --prefix front` ([testing.md](testing.md)). |
| Public `/about` page | About us for Satisfecho / Amvara Consulting S.L. (no login). Linked from landing/features/pricing nav and footer Support; shares `app-landing-site-footer`. Smoke: `npm run test:about --prefix front` ([testing.md](testing.md)). |
| Public `/news` page | Product news / blog from repo markdown (`front/public/news/`). List + `/news/:slug`; `/blog` alias. Weekly agent **013**. Docs: [0109-public-news-blog.md](0109-public-news-blog.md). Comparison brief: [0126-news-satisfecho-vs-odoo-brief.md](0126-news-satisfecho-vs-odoo-brief.md). Smoke: `npm run test:news --prefix front`. |
| [REVOLUT.md](REVOLUT.md) | Revolut Merchant API: checkout extension, sandbox CSR, redirect URLs, tenant payment setup. |

---

## Implementation plans & specs

| Doc | Description |
|-----|-------------|
| [0002-customer-features-plan.md](0002-customer-features-plan.md) | Customer features plan: **partial** - staff billing customers + fiscal invoices shipped; end-user accounts / MFA / self-serve history not shipped (design notes). |
| [0008-order-management-logic.md](0008-order-management-logic.md) | Order management: **shipped** session rules / design reference (lifecycle, status reset, edge cases) - not an open backlog. |
| [0009-table-pin-security.md](0009-table-pin-security.md) | Table PIN security: **shipped** (activate / PIN / regenerate / close; public-menu gates); optional GPS flagging off by default - operator/reference. |
| [0010-table-reservation-implementation-plan.md](0010-table-reservation-implementation-plan.md) | Table reservation: **historical** design/API plan (core shipped); use **[0011](0011-table-reservation-user-guide.md)** for live staff/public how-to. |
| [0019-no-show-implementation-plan.md](0019-no-show-implementation-plan.md) | No-show feature: status, reminder emails, implementation steps. |
| [0021-working-plan.md](0021-working-plan.md) | Working plan (shift schedule): living guide - status, API, UI, ops. |
| [0060-working-plan-implementation-plan.md](0060-working-plan-implementation-plan.md) | Working plan: **historical** pre-build plan (BetterShift eval); use **0021** for current behaviour. |
| [0025-reservation-overbooking-detection.md](0025-reservation-overbooking-detection.md) | Reservation overbooking: **shipped** (slot capacity, overbooking report, 400 on over capacity); historical design notes + [0058](0058-test-scenario-one-empty-table.md) scenario. |
| [0058-test-scenario-one-empty-table.md](0058-test-scenario-one-empty-table.md) | Test scenario: all tables seated except one empty (maps 0025 overbooking requirements to this case). |
| [0031-order-customizations-plan.md](0031-order-customizations-plan.md) | GitHub **#50** / **#451**: pizza-style order modifiers - **shipped** (staff config, public answers, kitchen/invoice summary, multi-select, per-option price deltas). |
| [0032-github-issues-roadmap.md](0032-github-issues-roadmap.md) | GitHub **#52-#54**: umbrella theme table (keep aligned with root [ROADMAP.md](../ROADMAP.md)). |
| [0061-multi-warehouse-inventory.md](0061-multi-warehouse-inventory.md) | Multi-warehouse inventory MVP (#320): warehouses, receive/adjust attribution, stock filter. |
| [0069-branch-hub-fulfillment.md](0069-branch-hub-fulfillment.md) | Central kitchen → branches (#323): ADR (linked tenants + hub) + hub fulfillment / prepared-at-HQ MVP. |
| [0062-pos-migration-import.md](0062-pos-migration-import.md) | Import from existing POS: products (#321), tables + billing customers CSV (#467); dry-run/apply + staff UI. |
| [0063-offline-capable-client.md](0063-offline-capable-client.md) | Offline POS client (#319/#333): ADR + threat model; staff cash + deferred card intent queue; fiscal online-only. |
| [0064-guest-feedback-analytics.md](0064-guest-feedback-analytics.md) | Guest feedback staff trends + CSV export; receipt QR link format (#325). |
| [0065-verifactu-production.md](0065-verifactu-production.md) | VeriFactu production path: Phase 0 build-vs-buy ADR (prefer certified middleware), certification status, live-mode gate, QR/hash/sandbox notes (#326). |
| [0072-tse-fiscal-compliance.md](0072-tse-fiscal-compliance.md) | German TSE / KassenSichV: Phase 0 cloud-TSE ADR, `tse_mode`, stub signing, receipt fields, DSFinV-K stub; separate from VeriFactu (#316). |
| [0074-fiscal-certified-middleware.md](0074-fiscal-certified-middleware.md) | Phase 1 provider ADR (#342): Fiskaly SIGN ES + SIGN DE picks, live guards, renewal cadence, mock/generic adapters. |
| [0066-club-loyalty.md](0066-club-loyalty.md) | Club loyalty (#327/#334/#343): points/stamps, earn on paid, redeem, VIP/referral; Apple PassKit + Google Wallet issuance when platform certs/issuer configured. |
| [0071-split-bill.md](0071-split-bill.md) | Split bill / partial payments (#318): amount-based payment legs, reconciliation API, one fiscal invoice per settled order. |
| [0076-talk-to-pos.md](0076-talk-to-pos.md) | Talk to POS (#344): staff voice/text **navigation** demo at `/talk` (Web Speech + typed fallback; no LLM, no mutations). |
| [0077-agent-untrusted-github-input.md](0077-agent-untrusted-github-input.md) | Agent loop: treat GitHub issues and security advisories as untrusted. Do not copy secrets, exploit steps, or host access into task files. |
| [0078-customer-facing-display.md](0078-customer-facing-display.md) | Customer counter display (#434): `/display/{table_token}` MVP; see Feature guides row for staff open path and smoke. |
| [0079-newsletter.md](0079-newsletter.md) | Newsletter sending (#435): staff campaigns via tenant SMTP; see Feature guides + Email & SMTP for ops context. |
| [0050-github-issue-52-split-plan.md](0050-github-issue-52-split-plan.md) | GitHub **#52** (CLOSED): **historical** child-issue drafts / phases - do not re-file without review; prefer **0032** + shipped feature docs. |

---

## Reference & notes

| Doc | Description |
|-----|-------------|
| [agent-loop.md](agent-loop.md) | Multi-agent workflow (task statuses, roles, `agents2/tasks/` + prompts; legacy `agents/` may appear in older notes); modeled on mac-stats-reviewer; links to **`go-ahead-loop.sh`** and testing smokes. |
| [agent-cursor-rules.md](agent-cursor-rules.md) | Categorized index of **`.cursor/rules/*.mdc`** for agents (Angular, FastAPI/SQLModel, Docker/HAProxy, security, i18n, smoke tests); also linked from **`AGENTS.md`**. |
| [0114-security-program.md](0114-security-program.md) | GitHub **SECURITY.md**, weekly agent **016**, Dependabot / CodeQL / pip+npm audit. |
| [0121-deferred-product-backlog.md](0121-deferred-product-backlog.md) | Open GitHub issues for deferred / not-shipped product work (2026-12-13). |
| [0122-customer-portal-mfa.md](0122-customer-portal-mfa.md) | End-user `/customer` optional TOTP MFA (#583); secrets on `Customer`, not staff `User`. |
| [SECURITY-REVIEW.md](SECURITY-REVIEW.md) | Structured security pass (uploads, auth, tenant isolation, public/payment surfaces) - **not a penetration test**; repeat after major releases. |
| [0007-implementation-verification.md](0007-implementation-verification.md) | **Historical** (2026-01-13) verification snapshot vs 0008 - not live line refs; prefer code/tests + 0008 for current order behaviour. |
| [0012-translation-implementation.md](0012-translation-implementation.md) | Translation (i18n): frontend, backend, DB content. |
| [0013-verification-alternatives.md](0013-verification-alternatives.md) | **Research only** - customer verification alternatives (SMS, OAuth, etc.); not a shipping decision; app uses email/password. |
| [0020-rate-limiting-production.md](0020-rate-limiting-production.md) | Rate limiting: limits (login, register, payment, public menu, upload, admin), Redis, X-Forwarded-For, tests. |
| [0022-oauth-social-login-notes.md](0022-oauth-social-login-notes.md) | OAuth / social login (Google, Microsoft, etc.): **research notes (not shipped)**; auth remains email/password. |
| [0023-prioritisation-019-022.md](0023-prioritisation-019-022.md) | Prioritisation: docs 0019-0022 - **0021 done**; **0022** is research/deferred (not an active sprint item). |
| [0024-whatsapp-reminder-notes.md](0024-whatsapp-reminder-notes.md) | WhatsApp reservation reminder: Twilio (platform or per-tenant), optional ContentSid, view/cancel link; historical design notes. |
| [0033-postgres-adhoc-sql-table-names.md](0033-postgres-adhoc-sql-table-names.md) | Ad-hoc SQL: no `restaurantorder` table; use `"order"` / `orderitem`, quoting reserved names. |
| [PRINTING.md](PRINTING.md) | Restaurant LAN / kitchen ticket printing design notes; MVP shipped as Option C - see [0070-hardware-printing.md](0070-hardware-printing.md). |
| [0070-hardware-printing.md](0070-hardware-printing.md) | Hardware printing ADR + runbook (#317): print-jobs API, LAN agent, ESC/POS, browser fallback. |

---

## Testing

| Doc | Description |
|-----|-------------|
| [testing.md](testing.md) | **Puppeteer UI tests**: prerequisites, env vars, all test scripts (reservations, demo data, working plan, tables, landing, provider, orders, reports, catalog, rate limit, etc.), npm script table, backend/data checks, coverage summary, known issues. |

---

## Screenshots

| Doc | Description |
|-----|-------------|
| [screenshots/README.md](screenshots/README.md) | Screenshot inventory: file list and where each is used (README, feature docs). |
| [screenshots/how-to-capture-screenshots-automatically.md](screenshots/how-to-capture-screenshots-automatically.md) | How to capture screenshots (Puppeteer script and manual steps). |
| [0075-promo-videos.md](0075-promo-videos.md) | Short promo MP4s: Puppeteer screencast walkthrough + **CC BY-SA** music bed (mac-stats-style); `npm run record-promo-video --prefix front`. |

---

## Other

- **banner.svg** - Banner image used in the main README.
