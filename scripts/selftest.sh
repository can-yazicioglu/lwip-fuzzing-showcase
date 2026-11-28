#!/usr/bin/env bash
# Fault-injection self-test: check that the fuzzer finds a planted bug.
#
# Builds two standalone libFuzzer + AddressSanitizer targets from the same
# source, src/harness/selftest_dns.c (a self-contained copy of the shape of
# lwIP's DNS name parsing), and fuzzes each for a bounded time:
#
#   selftest_dns_faulty   has one deliberate off-by-one read. The fuzzer with
#                         ASan must report a heap-buffer-overflow, fast.
#   selftest_dns_clean    the same code without the bug. The fuzzer must find
#                         no crash in the same budget.
#
# This is the ground-truth check behind every "no crash found" from the real
# harness: if this did not catch an injected bug, the harness could not be
# trusted to catch a real one. The real lwIP source is untouched.
#
# Usage: scripts/selftest.sh [--time SECONDS] [--flavor NAME]
#   --time     budget for the faulty run, and for the clean run (default 30)
#   --flavor   which tree's build directory to build the targets in, since
#              they are flavor-independent (default master)
# Must not run as root.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

refuse_root || exit 1

budget=30
flavor=master
while [[ $# -gt 0 ]]; do
  case "$1" in
    --time) budget="${2:?--time needs a value}"; shift 2 ;;
    --flavor) flavor="${2:?--flavor needs a value}"; shift 2 ;;
    *) echo "usage: $0 [--time SECONDS] [--flavor upstream|master|nxp]" >&2; exit 2 ;;
  esac
done
if [[ ! "$budget" =~ ^[0-9]+$ || "$budget" -eq 0 ]]; then
  echo "--time must be a whole number of seconds above 0" >&2
  exit 2
fi

dir="$ROOT/build/$flavor"
work="$dir/selftest"
rm -rf "$work"
mkdir -p "$work/faulty-corpus" "$work/faulty-art" "$work/clean-corpus" "$work/clean-art"

echo "== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/$flavor"
if ! {
  CC=clang cmake -S "$ROOT" -B "$dir" -DLWIP_FLAVOR="$flavor" -DFUZZ_SELFTEST=ON &&
    cmake --build "$dir" -j "$(nproc)" --target selftest_dns_faulty selftest_dns_clean
} >"$work/build.log" 2>&1; then
  tail -n 30 "$work/build.log"
  echo "FAIL: the self-test targets did not build"
  exit 1
fi

# run_target <binary> <corpus> <artifacts> <log>: fuzz for the budget.
# ASan aborts the process on the first error, so a non-zero exit means a
# crash was found. -ignore_crashes is not used: here a crash is the result.
run_target() {
  "$1" -max_total_time="$budget" -max_len=64 -timeout=10 -rss_limit_mb=2048 \
    -artifact_prefix="$3/" "$2" >"$4" 2>&1
}

echo "== fuzzing the faulty target for up to ${budget}s (a crash is expected)"
start="$(date +%s)"
run_target "$dir/selftest_dns_faulty" "$work/faulty-corpus" "$work/faulty-art" "$work/faulty.log"
faulty_rc=$?
faulty_secs=$(($(date +%s) - start))

faulty_crashed=0
if [[ "$faulty_rc" -ne 0 ]] && grep -q 'ERROR: AddressSanitizer: heap-buffer-overflow' "$work/faulty.log"; then
  faulty_crashed=1
fi
if [[ "$faulty_crashed" -eq 1 ]]; then
  echo "   found the injected bug in ${faulty_secs}s:"
  grep -m1 -E 'ERROR: AddressSanitizer|READ of size|#[0-9]+ .*walk_dns_name' "$work/faulty.log" |
    sed "s|$ROOT/||" | sed 's/^/     /'
else
  echo "   FAIL: no heap-buffer-overflow in ${faulty_secs}s (exit $faulty_rc). Tail of the log:"
  tail -n 20 "$work/faulty.log" | sed 's/^/     /'
fi

echo "== fuzzing the clean target for ${budget}s (no crash is expected)"
run_target "$dir/selftest_dns_clean" "$work/clean-corpus" "$work/clean-art" "$work/clean.log"
clean_rc=$?

clean_quiet=0
clean_art="$(find "$work/clean-art" -type f | wc -l)"
if [[ "$clean_rc" -eq 0 && "$clean_art" -eq 0 ]] && ! grep -q 'ERROR: AddressSanitizer' "$work/clean.log"; then
  clean_quiet=1
  echo "   clean run finished with no crash ($(grep -c . "$work/clean.log") log lines, $clean_art artifacts)"
else
  echo "   FAIL: the clean target reported a problem (exit $clean_rc, $clean_art artifacts):"
  grep -m3 -E 'ERROR|SUMMARY' "$work/clean.log" | sed 's/^/     /'
fi

if [[ "$faulty_crashed" -eq 1 && "$clean_quiet" -eq 1 ]]; then
  echo "selftest: PASS (injected bug caught in ${faulty_secs}s, clean build silent for ${budget}s)"
  exit 0
fi
echo "selftest: FAIL"
exit 1
