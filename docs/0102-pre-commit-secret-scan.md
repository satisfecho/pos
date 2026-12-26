# Pre-commit secret scan

Date: 2026-11-30

## Goal

Block commits that stage passwords, API keys, private keys, or secret env files (`config.env`, `.env`, `.secrets`).

## Install

From the repo root (once per machine / after clone):

```bash
./scripts/install-git-hooks.sh
```

This copies hooks into `.git/hooks/` and, when `core.hooksPath` is `~/.config/git/hooks` (common with Cursor), installs a **global dispatcher** that runs `scripts/git-hooks/pre-commit` for this repo.

## What is blocked

- Staging files named `config.env`, `.env`, `.secrets`, or common private key filenames
- Assignment lines for `*_PASSWORD`, `*_SECRET`, `SECRET_KEY`, `SMTP_PASSWORD`, `REVOLUT_MERCHANT_SECRET`, Stripe/Twilio/GitHub tokens, and similar, when the value is not a clear placeholder
- Raw patterns: PEM private keys, `sk_live_` / `sk_test_` (long), `AKIA…`, `ghp_…`

Placeholders such as `CHANGE_THIS…`, `your-…`, `<…>`, empty values, and short demo values like `pos` are allowed.

The scan matches **env-style** `KEY=value` only (not Python `name: str = Field(...)`). Python call expressions such as `SECRET_KEY = resolve_secret_key()` are treated as code, not literal secrets. Soft paths (`*.example`, `docs/`, `tests/`) allow short non-placeholder values.

## Markdown long dashes (#540)

After the secret scan passes, the same hook runs:

```bash
python3 scripts/check-markdown-no-long-dashes.py --staged
```

Staged `.md` / `.mdc` files must not contain em/en/figure dashes or Unicode minus (U+2014 / U+2013 / U+2012 / U+2212). Archives under `agents2/tasks/done/` and `node_modules` are ignored. Full-tree check (not only staged):

```bash
python3 scripts/check-markdown-no-long-dashes.py
```

## Test

```bash
./scripts/test-pre-commit-secrets.sh
python3 scripts/check-markdown-no-long-dashes.py
```

## Notes

- Hooks do not rewrite history. Rotate any secret that was already pushed.
- Do not use `--no-verify` to skip this scan for routine work.
