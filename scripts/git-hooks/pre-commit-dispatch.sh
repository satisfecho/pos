#!/bin/sh
# Global core.hooksPath dispatcher: run the active repo's scripts/git-hooks/pre-commit when present.
set -e
root="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
hook="$root/scripts/git-hooks/pre-commit"
if [ -x "$hook" ]; then
  exec "$hook" "$@"
fi
# Also support a copied hook under .git/hooks when hooksPath is not used
local_hook="$root/.git/hooks/pre-commit"
if [ -x "$local_hook" ] && [ "$local_hook" != "$0" ]; then
  exec "$local_hook" "$@"
fi
exit 0
