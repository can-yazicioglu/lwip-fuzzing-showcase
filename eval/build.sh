#!/usr/bin/env bash
# Build every binary of the evaluation (eval/README.md) for the lwIP trees.
#
# Usage: eval/build.sh [--clean] [upstream|master|nxp ...]
#
# All fuzzing builds share one set of compiler flags, so only the harness and
# the fuzzing engine differ between the arms:
#
#   -g -O1 -fno-omit-frame-pointer
#   -fsanitize=address,undefined -fno-sanitize=alignment -fno-sanitize-recover=all
#   plus the project's UBSan ignorelist (src/config/ubsan_ignorelist.txt)
#
# Alignment checks are off in every arm because lwIP's own fuzz build turns
# them off on x86-64 (contrib/ports/Common.allports.mk), and the arms must
# use the same sanitizer settings.
#
# Per tree it builds, under build/eval/TREE/:
#   lf/fuzz_lwip, lf/fuzz_lwip_igmp  our harness with libFuzzer
#   afl/fuzz_lwip                    our harness with AFL++ (libAFLDriver)
#   afl-cmplog/fuzz_lwip             the same with CmpLog instrumentation
#   uh-afl/lwip_fuzz{,2,3}           lwIP's own harness (test/fuzz) with AFL++
#   uh-cmplog/lwip_fuzz{,2,3}        the same with CmpLog instrumentation
#   uh-cov/lwip_fuzz{,2,3}           the same as a source-coverage build
# and build/TREE/cov_lwip, our coverage build, through scripts/build.sh.
#
# The coverage build of lwIP's harness also links eval/uh/replay_clock.c,
# which holds lwIP's clock still during the harness's setup and moves it on
# once the input is read, so a replay runs each input with the setup's
# timers due, as AFL++ runs it, and does not depend on the machine's speed
# (the file says why). The fuzzing builds of lwIP's harness are left as
# lwIP ships them.
#
# lwIP's own harness is taken from the pinned master tree (the version lwIP
# maintains, with AFL++ persistent mode) and built against each tree's own
# src/ and contrib/, in a copy under build/eval/TREE/, so third_party/ stays
# untouched. Its makefiles are lwIP's own, used as shipped. The NXP fork
# needs three changes, all made here: NXP's lwiperf.c needs the MCUXpresso
# SDK, so it is left out and eval/uh/stubs/lwiperf_stub.c is linked instead,
# eval/uh/stubs/ provides an empty fsl_common.h, and -Wno-error is appended
# (NXP's sources trip lwIP's -Werror warning set). -Wno-error is appended for
# every tree, so the three builds stay alike.
#
# AFL++ must be on PATH (afl-clang-fast, afl-clang-fast++), or named by
# AFL_CC and AFL_CXX. The AFL++ builds also write the compile-time
# dictionary (AFL_LLVM_DICT2FILE) to autodict.dict beside the binaries, as
# FuzzBench's AFL++ configuration does. At the end build/eval/manifest.json
# records the sha256 of every binary and the tool versions.
set -euo pipefail

# shellcheck source=SCRIPTDIR/../scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib/common.sh"

usage() {
  echo "usage: $0 [--clean] [upstream|master|nxp ...]" >&2
  exit 2
}

clean=0
trees=()
for arg in "$@"; do
  case "$arg" in
    --clean) clean=1 ;;
    upstream | master | nxp) trees+=("$arg") ;;
    *) usage ;;
  esac
done
if [[ ${#trees[@]} -eq 0 ]]; then
  trees=("${FLAVORS[@]}")
fi

: "${JOBS:=$(nproc)}"
: "${AFL_CC:=afl-clang-fast}"
: "${AFL_CXX:=afl-clang-fast++}"
command -v "$AFL_CC" >/dev/null || { echo "AFL++ compiler $AFL_CC not found" >&2; exit 1; }
command -v clang >/dev/null || { echo "clang not found" >&2; exit 1; }

EVAL="$ROOT/build/eval"
IGNORELIST="$ROOT/src/config/ubsan_ignorelist.txt"
COMMON_FLAGS="-g -O1 -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize=alignment -fno-sanitize-recover=all"
UH_BINARIES=(lwip_fuzz lwip_fuzz2 lwip_fuzz3)
export AFL_QUIET=1

log() { printf '== %s\n' "$*"; }

# build_ours <tree> <dir> <cc> <cxx> <extra cflags> <targets...>
# Our harness through CMake's FUZZ_OSS_FUZZ mode, which takes the compiler
# and flags from the environment and the engine from LIB_FUZZING_ENGINE.
# -fsanitize=fuzzer links libFuzzer under clang and libAFLDriver under
# afl-clang-fast.
build_ours() {
  local tree="$1" dir="$2" cc="$3" cxx="$4" extra="$5"
  shift 5
  rm -rf "$dir"
  mkdir -p "$dir"
  if ! {
    CC="$cc" CXX="$cxx" CFLAGS="$COMMON_FLAGS $extra" CXXFLAGS="$COMMON_FLAGS $extra" \
      LIB_FUZZING_ENGINE="-fsanitize=fuzzer" \
      cmake -S "$ROOT" -B "$dir" -DLWIP_FLAVOR="$tree" -DFUZZ_OSS_FUZZ=ON &&
      cmake --build "$dir" -j "$JOBS" --target "$@"
  } >"$dir/build.log" 2>&1; then
    tail -n 30 "$dir/build.log"
    echo "build of $dir failed, full log in $dir/build.log" >&2
    exit 1
  fi
}

# uh_source <tree> <dir>: a copy of the tree's src/ and contrib/ with
# master's test/fuzz, the layout lwIP's makefiles expect.
uh_source() {
  local tree="$1" dir="$2"
  rm -rf "$dir"
  mkdir -p "$dir/test"
  cp -r "$ROOT/third_party/lwip-$tree/src" "$ROOT/third_party/lwip-$tree/contrib" "$dir/"
  cp -r "$ROOT/third_party/lwip-master/test/fuzz" "$dir/test/fuzz"
}

# build_uh <tree> <dir> <real cc> <tail flags> [replay-clock]
# lwIP's own harness with lwIP's own makefile, the compiler wrapped so the
# tail flags come last on every compile and link line. With replay-clock it
# links eval/uh/replay_clock.c (built without coverage instrumentation).
build_uh() {
  local tree="$1" dir="$2" real_cc="$3" tail="$4" clock="${5:-}"
  local defines="-O1 -g -fno-omit-frame-pointer"
  local ldflags="-lm -lutil -pthread -lrt"
  local extra=()
  uh_source "$tree" "$dir"
  if [[ "$clock" == replay-clock ]]; then
    clang -O1 -g -c "$ROOT/eval/uh/replay_clock.c" -o "$dir/replay_clock.o"
    ldflags="$ldflags $dir/replay_clock.o -Wl,--wrap=clock_gettime -Wl,--wrap=fread"
  fi
  if [[ "$tree" == nxp ]]; then
    defines="$defines -I$ROOT/eval/uh/stubs"
    clang -O1 -g -c "$ROOT/eval/uh/stubs/lwiperf_stub.c" -o "$dir/lwiperf_stub.o"
    ldflags="$ldflags $dir/lwiperf_stub.o"
    extra+=(LWIPERFFILES=)
  fi
  if ! EVAL_CC="$real_cc" EVAL_CC_TAIL="$tail" EVAL_CC_DEP_TAIL="-Wno-error" make -C "$dir/test/fuzz" -j "$JOBS" \
    CC="$ROOT/eval/uh/cc-wrap.sh" D="$defines" LDFLAGS="$ldflags" "${extra[@]}" \
    "${UH_BINARIES[@]}" >"$dir/build.log" 2>&1; then
    tail -n 30 "$dir/build.log"
    echo "build of $dir failed, full log in $dir/build.log" >&2
    exit 1
  fi
  local b
  for b in "${UH_BINARIES[@]}"; do
    cp "$dir/test/fuzz/$b" "$dir/$b"
  done
}

# The tail flags of lwIP's harness builds: the common flags again (they must
# win over the makefile's own sanitizer flags), the ignorelist, and
# -Wno-error. The coverage build drops every sanitizer instead.
UH_FUZZ_TAIL="$COMMON_FLAGS -fsanitize-ignorelist=$IGNORELIST -Wno-error"
UH_COV_TAIL="-O1 -g -fno-sanitize=all -fprofile-instr-generate -fcoverage-mapping -Wno-error"

for tree in "${trees[@]}"; do
  [[ -f "$ROOT/third_party/lwip-$tree/src/core/init.c" ]] || {
    echo "third_party/lwip-$tree is missing, run scripts/fetch_third_party.sh" >&2
    exit 1
  }
  dir="$EVAL/$tree"
  if [[ "$clean" -eq 1 ]]; then
    rm -rf "$dir" "$ROOT/build/$tree"
  fi
  mkdir -p "$dir"

  log "$tree: coverage build (scripts/build.sh)"
  JOBS="$JOBS" "$ROOT/scripts/build.sh" "$tree" >/dev/null

  log "$tree: our harness with libFuzzer"
  build_ours "$tree" "$dir/lf" clang clang++ "-fsanitize=fuzzer-no-link" fuzz_lwip fuzz_lwip_igmp

  log "$tree: our harness with AFL++"
  AFL_LLVM_DICT2FILE="$dir/afl/autodict.dict" AFL_LLVM_DICT2FILE_NO_MAIN=1 \
    build_ours "$tree" "$dir/afl" "$AFL_CC" "$AFL_CXX" "" fuzz_lwip
  AFL_LLVM_CMPLOG=1 build_ours "$tree" "$dir/afl-cmplog" "$AFL_CC" "$AFL_CXX" "" fuzz_lwip

  log "$tree: lwIP's own harness with AFL++"
  AFL_LLVM_DICT2FILE="$dir/uh-afl/autodict.dict" AFL_LLVM_DICT2FILE_NO_MAIN=1 \
    build_uh "$tree" "$dir/uh-afl" "$(command -v "$AFL_CC")" "$UH_FUZZ_TAIL"
  AFL_LLVM_CMPLOG=1 build_uh "$tree" "$dir/uh-cmplog" "$(command -v "$AFL_CC")" "$UH_FUZZ_TAIL"
  log "$tree: lwIP's own harness, coverage build"
  build_uh "$tree" "$dir/uh-cov" "$(command -v clang)" "$UH_COV_TAIL" replay-clock
done

log "writing build/eval/manifest.json"
"$PYTHON" "$ROOT/eval/manifest.py" --out "$EVAL/manifest.json" "${trees[@]}"
