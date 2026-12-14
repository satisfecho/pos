# 016 security police - notes

**Label:** **`security-police`** (always also **`security`**).

## Why this exists

**015** already glances at security among bugs and dedupe. **016** is a dedicated weekly pass on auth, tenant isolation, payments, and public surfaces, aligned with **`SECURITY.md`**.

## Loop behaviour

- Weekly preflight: `scripts/security-police-preflight.sh`
- Skip while any open **`security-police`** issue exists
- Agent files issues; **001** turns them into **`FEAT-*`**
- No exploit PoCs in public issues
