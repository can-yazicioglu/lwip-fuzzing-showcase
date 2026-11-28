#!/usr/bin/env bash
# Re-run every gate that has passed at least once, from Gate 0 up to the
# highest passed gate, so regressions are caught immediately.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

# The highest N for which docs/VERIFICATION.md holds a "## Gate N PASS" entry.
last="$(grep -oP '^## Gate \K[0-9]+(?= PASS)' "$VERIFICATION_LOG" | sort -n | tail -n 1)"
if [[ -z "$last" ]]; then
  echo "No gate has passed yet. Nothing to verify."
  exit 0
fi

failed=0
for ((n = 0; n <= last; n++)); do
  "$ROOT/scripts/gate.sh" "$n" || failed=1
done
if [[ "$failed" -ne 0 ]]; then
  echo "verify_all: FAIL"
  exit 1
fi
echo "verify_all: PASS (gates 0 to $last)"
