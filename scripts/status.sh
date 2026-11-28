#!/usr/bin/env bash
# One-screen project status: phase, last passed gate, git state, running fuzz
# jobs, disk and memory. Run it at the start and end of every session.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

echo "== Phase"
grep -E '^\| *[0-9] \|' "$ROOT/PROGRESS.md" | grep -v 'not started' | tail -n 1
grep -E '^Last passed gate' "$ROOT/PROGRESS.md"

echo "== Last gate runs (from docs/VERIFICATION.md)"
grep -E '^## Gate ' "$VERIFICATION_LOG" | tail -n 5

echo "== Git"
git -C "$ROOT" status --short --branch | head -n 15
git -C "$ROOT" log -1 --format='last commit: %h %s (%cr)' 2>/dev/null || echo "no commits yet"

echo "== Fuzz jobs"
if pgrep -af 'fuzz_' >/dev/null; then
  pgrep -af 'fuzz_' | head -n 10
else
  echo "none running"
fi
if [[ -d "$ROOT/out/fuzz" ]]; then
  # Campaigns of scripts/fuzz.sh from the last day: the state and latest
  # status line of each tree.
  find "$ROOT/out/fuzz" -mindepth 3 -maxdepth 3 -name fuzz.log -mmin -1440 -print0 2>/dev/null |
    sort -z | while IFS= read -r -d '' f; do
      d="$(dirname "$f")"
      if [[ -s "$d/stats.json" ]]; then
        state=finished
      elif pgrep -f -- "$d/corpus" >/dev/null; then
        state=running
      else
        state="stopped, no summary"
      fi
      printf '%s (%s): %s\n' "${d#"$ROOT"/}" "$state" "$(grep -E '^#[0-9]+: cov:' "$f" | tail -n 1)"
    done | head -n 12
fi
if [[ -d "$ROOT/logs" ]]; then
  # Show the latest libFuzzer stats line of each recent log file.
  find "$ROOT/logs" -name '*.log' -mmin -1440 -print0 2>/dev/null |
    while IFS= read -r -d '' f; do
      printf '%s: %s\n' "${f#"$ROOT"/}" "$(grep -E '#[0-9]+' "$f" | tail -n 1)"
    done | head -n 10
fi

echo "== Disk and memory"
df -h "$ROOT" | tail -n 1
free -h | head -n 2
