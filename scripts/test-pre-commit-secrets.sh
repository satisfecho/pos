#!/usr/bin/env bash
# Smoke-test scripts/git-hooks/pre-commit without touching the main index.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
hook="$root/scripts/git-hooks/pre-commit"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/pos-precommit-XXXXXX")"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT

git -C "$tmp" init -q
git -C "$tmp" config user.email "precommit-test@amvara.de"
git -C "$tmp" config user.name "precommit-test"

# Pass: placeholder only
printf '%s\n' 'SMTP_PASSWORD=CHANGE_THIS_password' 'SECRET_KEY=CHANGE_THIS_to_a_long_random_string' >"$tmp/ok.env"
git -C "$tmp" add ok.env
if ! (cd "$tmp" && "$hook"); then
  echo "FAIL: placeholder assignment should pass" >&2
  exit 1
fi
git -C "$tmp" reset -q

# Pass: Python call assignment is not a literal secret
printf '%s\n' 'SECRET_KEY = resolve_secret_key()' >"$tmp/ok.py"
git -C "$tmp" add ok.py
if ! (cd "$tmp" && "$hook"); then
  echo "FAIL: Python call assignment should pass" >&2
  exit 1
fi
git -C "$tmp" reset -q

# Fail: real-looking password
printf '%s\n' 'SMTP_PASSWORD="ab12cd34ef56gh78"' >"$tmp/bad.env"
git -C "$tmp" add bad.env
if (cd "$tmp" && "$hook"); then
  echo "FAIL: real SMTP_PASSWORD should be blocked" >&2
  exit 1
fi
git -C "$tmp" reset -q

# Fail: blocked basename
printf '%s\n' 'x=1' >"$tmp/config.env"
git -C "$tmp" add -f config.env
if (cd "$tmp" && "$hook"); then
  echo "FAIL: config.env basename should be blocked" >&2
  exit 1
fi
git -C "$tmp" reset -q

# Fail: private key header (assembled so this script source avoids the raw pattern)
pem_hdr="-----BEGIN RSA PRIVATE ""KEY-----"
printf '%s\n' "$pem_hdr" 'MII...' >"$tmp/key.txt"
git -C "$tmp" add key.txt
if (cd "$tmp" && "$hook"); then
  echo "FAIL: private key header should be blocked" >&2
  exit 1
fi

echo "OK: pre-commit secret scan smoke passed"
