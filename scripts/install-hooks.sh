#!/usr/bin/env bash
# Install the git hooks of this repository.
# pre-commit: fast checks on staged files.
# commit-msg: the style rule on the commit message.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOKS="$(git -C "$ROOT" rev-parse --git-path hooks)"
mkdir -p "$ROOT/$HOOKS" 2>/dev/null || mkdir -p "$HOOKS"
case "$HOOKS" in /*) ;; *) HOOKS="$ROOT/$HOOKS" ;; esac

ln -sf "$ROOT/scripts/hooks/pre-commit" "$HOOKS/pre-commit"
ln -sf "$ROOT/scripts/hooks/commit-msg" "$HOOKS/commit-msg"
echo "installed pre-commit and commit-msg hooks into $HOOKS"
