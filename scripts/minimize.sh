#!/usr/bin/env bash
# Minimise a campaign's corpus with libFuzzer -merge=1 into corpus/min/<tree>,
# and prove the minimisation loses no coverage.
#
# Usage: scripts/minimize.sh --campaign NAME [upstream|master|nxp ...]
#   --campaign NAME   the campaign under out/fuzz/NAME whose corpus to minimise
#
# For each tree, tools/corpus_coverage.py minimize takes the seeds, the
# current corpus/min/<tree> (a campaign starts from it, and its inputs are
# not copied into the campaign's own corpus) and the campaign's new inputs as
# the full input set. Then it:
#   1. merges the full set with fuzz_lwip -merge=1 into a scratch directory,
#      with a control file that lists the edges and features of every input,
#   2. merges the result once more, which measures the minimised corpus the
#      same way,
#   3. requires the edges and the edge-count features of the two to be
#      identical sets. libFuzzer's stack-depth feature varies with the
#      random alignment of the stack, so it is reported but not compared
#      (the tool's docstring has the measurements),
#   4. only then replaces corpus/min/<tree>, and writes both measurements to
#      docs/fuzz-stats/NAME/minimize-<tree>.json, which Gate 4 re-checks.
#
# corpus/min/ and docs/fuzz-stats/ are committed. The campaign corpus under
# out/ is not. Must not run as root.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

refuse_root || exit 1

campaign=""
flavors=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --campaign) campaign="${2:?--campaign needs a name}"; shift 2 ;;
    upstream | master | nxp) flavors+=("$1"); shift ;;
    *) echo "usage: $0 --campaign NAME [upstream|master|nxp ...]" >&2; exit 2 ;;
  esac
done
if [[ -z "$campaign" ]]; then
  echo "need --campaign NAME (a directory under out/fuzz)" >&2
  exit 2
fi
if [[ ${#flavors[@]} -eq 0 ]]; then
  flavors=("${FLAVORS[@]}")
fi

rc=0
for flavor in "${flavors[@]}"; do
  if [[ ! -x "$ROOT/build/$flavor/fuzz_lwip" ]]; then
    echo "$flavor: build/$flavor/fuzz_lwip is missing, run scripts/build.sh $flavor" >&2
    rc=1
    continue
  fi
  if ! "$PYTHON" "$ROOT/tools/corpus_coverage.py" minimize --flavor "$flavor" --campaign "$campaign" \
    --record "$ROOT/docs/fuzz-stats/$campaign/minimize-$flavor.json"; then
    rc=1
  fi
done

if [[ "$rc" -eq 0 ]]; then
  echo "minimize: PASS"
else
  echo "minimize: FAIL"
fi
exit "$rc"
