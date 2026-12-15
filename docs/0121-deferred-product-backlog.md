# Deferred product backlog (issue index)

Opened **2026-12-13** so deferred and "not shipped" items in docs have GitHub issues. Agent **001** can queue `FEAT-` from these.

This is **not** a pentest list and **not** a promise of order. Prefer one FEAT per issue.

## Filed (open)

| Issue | Topic | Source docs |
|-------|--------|-------------|
| [#577](https://github.com/satisfecho/pos/issues/577) | Rewrite waiter floor docs + screenshots | `0116` |
| [#578](https://github.com/satisfecho/pos/issues/578) | Keep Kitchen/Bar; strip is not a KDS | `0116`, `0015` |
| [#579](https://github.com/satisfecho/pos/issues/579) | Host-stand multi-day calendar **shipped** on `/reservations?view=calendar`; SMS paging for waitlist notify remains backlog | `0116`, `0011` |
| [#580](https://github.com/satisfecho/pos/issues/580) | Keep tables setup off `/waiter` | `0116` |
| [#583](https://github.com/satisfecho/pos/issues/583) | Customer portal MFA | **Shipped** - `0002`, `0122` |
| [#584](https://github.com/satisfecho/pos/issues/584) | Customer self-serve tax invoices | **Shipped** - `0002`, `0017`, `0018` |
| [#585](https://github.com/satisfecho/pos/issues/585) | Auto-link public orders to customer | **Shipped** - `0002`, `0053` |
| [#586](https://github.com/satisfecho/pos/issues/586) | Orders Phase 4 remainder: post-payment mods + refund, auto ready→delivered, customer menu replace (batch/mark-delivered/unpaid staff replace shipped) | `0007`, `0008` (audit already #473) |
| [#587](https://github.com/satisfecho/pos/issues/587) | Uber Eats / aggregator delivery | `0032`, ROADMAP |
| [#588](https://github.com/satisfecho/pos/issues/588) | Warehouse transfers / WMS picking | Shipped in FEAT-588 (see `0061`); full barcode WMS still deferred |
| [#589](https://github.com/satisfecho/pos/issues/589) | Import historical orders CSV | Shipped on `development` (see `0062`); await tester/closer |
| [#590](https://github.com/satisfecho/pos/issues/590) | Offline: add item to open table | `0063` phase 2 |
| [#591](https://github.com/satisfecho/pos/issues/591) | Offline: cash-only tips | **Shipped** - `0063` phase 3 |
| [#592](https://github.com/satisfecho/pos/issues/592) | SMS win-back / segmentation (first slice: Twilio + win-back; see [0125](0125-sms-win-back-marketing.md)) | `0032` #54 leftover |
| [#593](https://github.com/satisfecho/pos/issues/593) | Delivery maps + auto courier match | `0053` (shipped: OSM staff/courier map + `delivery_auto_assign_enabled`) |
| [#594](https://github.com/satisfecho/pos/issues/594) | BYOD automated ACME TLS | **Shipped** - `0120`, `0026`, `certbot/README.md` |
| [#595](https://github.com/satisfecho/pos/issues/595) | BYOD templates / multi-page nav | **Shipped** - `0120`, `0028` |
| [#596](https://github.com/satisfecho/pos/issues/596) | Guest Stripe/Revolut payment webhooks | `SECURITY-REVIEW` |
| [#597](https://github.com/satisfecho/pos/issues/597) | Refresh token rotation | `SECURITY-REVIEW` |
| [#598](https://github.com/satisfecho/pos/issues/598) | WhatsApp templates + per-tenant provider | `0024` |

Waiter **#578** / **#580** are product **keep-split** notes (already documented). Do not delete `/kitchen`, `/bar`, or `/tables/canvas`.

## Not filed (on purpose)

| Item | Why |
|------|-----|
| True offline card capture; offline fiscal numbering; Terminal SDK | Rejected [#458](https://github.com/satisfecho/pos/issues/458) |
| OAuth / social login | Research only (`docs/0022`); not a sprint plan |
| SMS/OAuth customer verification | Research only (`docs/0013`) |
| Email provider bake-off | Research only (`docs/0005`) |
| Excel `.xlsx` import | Policy: CSV first (`docs/0062`) |
| Blue/green two-slot deploy | Night window is the current ship path (`docs/0113`, `docs/0029`) |
| Talk to POS LLM / mutations | Explicit non-goal of #344 (`docs/0076`) |
| MCP legacy HTTP+SSE | Streamable HTTP is the wired transport (`docs/0108`) |
| Apple per-merchant Pass Type ID | Legal/Apple terms; MVP out of scope (`docs/0066`) |
| Reports fiscal-year start | Optional polish (`docs/0016`) |
| TSE Kassenmeldepflicht UI | Needs tax-advisor / official specs (`docs/0072`) |
| Agent-loop Laya / mac-stats autoresearch | Process, not product |

## Related

- [`ROADMAP.md`](../ROADMAP.md)
- [`0032-github-issues-roadmap.md`](0032-github-issues-roadmap.md)
