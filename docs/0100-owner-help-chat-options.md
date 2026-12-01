# Owner / staff help chat options

Product question (2026-11-30): offer an in-app chat that Satisfecho owners and staff use for instant answers as the product grows.

## Do not wire the IDE `cursor-agent` loop

The **`agents2/pos-cursor-loop.sh` / `cursor-agent`** process is an internal coding worker. It has repo write access, GitHub access, and deploy-adjacent tools. It is **not** a multi-tenant helpdesk.

Problems if owners chat to it directly:

- Security: prompt injection, tool use, secrets, cross-tenant data
- Availability: one host agent is not an SLA for every restaurant
- Cost and latency: full coding agent turns are heavy for FAQ answers
- Product fit: owners need Satisfecho how-to answers, not code edits

## Possible approaches

| Option | Fit | Notes |
|--------|-----|--------|
| **A. Docs / FAQ RAG bot** | Best default | Chat UI in Settings or Help. Backend answers from `docs/`, user manual, and short policy text. No repo write tools. Tenant-scoped auth. |
| **B. Cursor SDK / Cloud Agents** | Possible later | `@cursor/sdk` can run Cursor agents from your backend (local or Cursor-hosted cloud). Use a **docs-only** or no-repo cloud agent with strict tools. Needs `CURSOR_API_KEY`, billing, rate limits, and a support system prompt. Do **not** point it at the live coding agent. See [Cursor TypeScript SDK](https://cursor.com/docs/sdk/typescript). |
| **C. LiveKit agent (existing)** | Different job | Reservation voice/chat (#456/#466) books tables for guests. Reuse the chat shell only if you want voice later; keep help content separate. |
| **D. Human handoff** | Needed for ops | Bot answers FAQs; escalate to email / WhatsApp / ticket when unsure. |

## Recommended path

1. Ship an **in-app Help chat** for owner/admin (optional staff later).
2. Answer from **published docs + manual** (RAG or curated Q&A), not from a coding agent with shell access.
3. If you want Cursor-quality models later, call **Cursor SDK cloud/no-repo** (or another LLM API) behind the same Help UI with tool allowlists.
4. Keep **`cursor-agent`** for internal development only.

## Out of scope for a first slice

- Letting tenants run arbitrary tools against the POS DB or host
- Sharing one global coding agent session across restaurants
- Replacing the user manual with an ungrounded free-form bot
