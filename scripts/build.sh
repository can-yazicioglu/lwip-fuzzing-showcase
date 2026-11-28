#!/usr/bin/env bash
# Configure and build every harness variant for the lwIP trees.
#
# Usage: scripts/build.sh [--clean] [--msan] [--selftest] [FLAVOR...]
#   FLAVOR      upstream, master or nxp (default: all three)
#   --clean     delete each build directory first, for a build from scratch
#   --msan      also build the MemorySanitizer fuzzer msan_lwip
#   --selftest  also build the deliberately broken test-only variants
#
# Each tree gets its own build directory, build/<flavor>. The complete
# compiler output goes to build/<flavor>/build.log, which gate 2 scans for
# warnings. Needs scripts/fetch_third_party.sh to have run first.
set -euo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

usage() {
  echo "usage: $0 [--clean] [--msan] [--selftest] [upstream|master|nxp ...]" >&2
  exit 2
}

clean=0
msan=OFF
selftest=OFF
flavors=()
for arg in "$@"; do
  case "$arg" in
    --clean) clean=1 ;;
    --msan) msan=ON ;;
    --selftest) selftest=ON ;;
    upstream | master | nxp) flavors+=("$arg") ;;
    *) usage ;;
  esac
done
if [[ ${#flavors[@]} -eq 0 ]]; then
  flavors=(upstream master nxp)
fi

for flavor in "${flavors[@]}"; do
  dir="$ROOT/build/$flavor"
  if [[ "$clean" -eq 1 ]]; then
    rm -rf "$dir"
  fi
  mkdir -p "$dir"
  log="$dir/build.log"
  echo "== $flavor: building in $dir"
  if ! {
    CC=clang cmake -S "$ROOT" -B "$dir" -DLWIP_FLAVOR="$flavor" -DFUZZ_ENABLE_MSAN="$msan" -DFUZZ_SELFTEST="$selftest" &&
      cmake --build "$dir" -j "${JOBS:-$(nproc)}"
  } >"$log" 2>&1; then
    tail -n 40 "$log"
    echo "build of $flavor failed, full log in $log" >&2
    exit 1
  fi
  warnings="$(grep -c 'warning:' "$log" || true)"
  echo "   done, $warnings warning line(s), log in $log"
done
