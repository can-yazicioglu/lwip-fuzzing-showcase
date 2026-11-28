#!/usr/bin/env bash
# Verify that every option set in src/config/lwipopts.h really exists in
# the pinned lwIP sources, so that a misspelt option cannot silently fall
# back to its default.
#
# An option exists if a header under src/include of the tree tests it with
# "#if !defined NAME", "#ifndef NAME" or "defined(NAME)", or, for the few
# options that have no default (TCP_RCV_SCALE, MEM_CUSTOM_MALLOC, ...), if
# the tree's own sources under src/ use the name. A misspelt name matches
# neither rule.
# Options inside the "#if defined(FUZZ_LWIP_NXP)" block are checked against
# the NXP fork only. All others must exist in all three trees: upstream
# 2.2.1, upstream master and the NXP fork. Gate 2 runs this script.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OPTS="$ROOT/src/config/lwipopts.h"

# Names that lwipopts.h defines for the harness itself, not lwIP options.
SKIP='^(FUZZ_LWIPOPTS_H)$'

# option_exists <tree> <name>
option_exists() {
  grep -rqE "(#if !defined[ (]*$2\b|#ifndef $2\b|defined[ (]*$2\b)" "$ROOT/third_party/$1/src/include" ||
    grep -rqw "$2" "$ROOT/third_party/$1/src"
}

bad=0
in_nxp=0
checked=0
while IFS= read -r line; do
  if [[ "$line" =~ ^#if\ defined\(FUZZ_LWIP_NXP\) ]]; then in_nxp=1; continue; fi
  if [[ "$in_nxp" -eq 1 && "$line" =~ ^#endif ]]; then in_nxp=0; continue; fi
  [[ "$line" =~ ^#define\ ([A-Z0-9_]+) ]] || continue
  name="${BASH_REMATCH[1]}"
  [[ "$name" =~ $SKIP ]] && continue
  if [[ "$in_nxp" -eq 1 ]]; then trees=(lwip-nxp); else trees=(lwip-upstream lwip-master lwip-nxp); fi
  checked=$((checked + 1))
  for t in "${trees[@]}"; do
    if option_exists "$t" "$name"; then
      echo "ok   $t $name"
    else
      echo "MISSING $t $name"
      bad=1
    fi
  done
done <"$OPTS"
if [[ "$bad" -eq 0 ]]; then
  echo "all $checked options that lwipopts.h sets exist in the trees they are checked against"
fi
exit "$bad"
