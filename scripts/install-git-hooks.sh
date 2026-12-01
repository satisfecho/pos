#!/bin/sh
# Install Git hooks from scripts/git-hooks/ into .git/hooks/
# Also install a global pre-commit dispatcher when core.hooksPath is ~/.config/git/hooks
# (Cursor setups often use that path, which bypasses .git/hooks).
#
# Run from repo root: ./scripts/install-git-hooks.sh
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
hooks_src="${root}/scripts/git-hooks"
hooks_dst="${root}/.git/hooks"
[ -d "$hooks_src" ] || { echo "No scripts/git-hooks found."; exit 1; }
[ -d "$hooks_dst" ] || { echo "Not a git repo or no .git/hooks."; exit 1; }

for f in "$hooks_src"/*; do
  [ -f "$f" ] || continue
  name="$(basename "$f")"
  case "$name" in
    pre-commit-dispatch.sh) continue ;;
  esac
  cp "$f" "$hooks_dst/$name"
  chmod +x "$hooks_dst/$name"
  echo "Installed .git/hooks/$name"
done

# Ensure pre-commit is executable (Python shebang script)
if [ -f "$hooks_src/pre-commit" ]; then
  chmod +x "$hooks_src/pre-commit" "$hooks_dst/pre-commit"
fi

global_hooks="$(git config --global --get core.hooksPath 2>/dev/null || true)"
# Expand ~
case "$global_hooks" in
  ~/*) global_hooks="$HOME/${global_hooks#~/}" ;;
esac
if [ -n "$global_hooks" ]; then
  mkdir -p "$global_hooks"
  cp "$hooks_src/pre-commit-dispatch.sh" "$global_hooks/pre-commit"
  chmod +x "$global_hooks/pre-commit"
  echo "Installed global dispatcher: $global_hooks/pre-commit -> scripts/git-hooks/pre-commit"
  # Keep attribution strippers if missing
  for name in prepare-commit-msg commit-msg; do
    if [ -f "$hooks_src/$name" ] && [ ! -f "$global_hooks/$name" ]; then
      cp "$hooks_src/$name" "$global_hooks/$name"
      chmod +x "$global_hooks/$name"
      echo "Installed global $global_hooks/$name"
    fi
  done
else
  echo "Note: global core.hooksPath is unset; repo .git/hooks will run for this clone."
fi

echo "Done. Secret scan: scripts/git-hooks/pre-commit"
