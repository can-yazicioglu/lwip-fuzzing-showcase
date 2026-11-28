#!/usr/bin/env bash
# Build script in the OSS-Fuzz contract for the lwIP fuzzing harness.
#
# It runs in two settings.
#
# - Under OSS-Fuzz or ClusterFuzzLite (see .clusterfuzzlite/), which set CC,
#   CXX, CFLAGS, CXXFLAGS, SANITIZER, LIB_FUZZING_ENGINE and OUT. The fuzzers
#   are then built with exactly those, through CMake's FUZZ_OSS_FUZZ mode, so
#   whichever sanitizer the infrastructure asks for (address, undefined,
#   memory, or coverage for its reports) is the one built.
# - In the project's own image (oss-fuzz/Dockerfile) or on any machine with
#   clang 18, cmake and make, where LIB_FUZZING_ENGINE is not set. It then
#   builds with the project's own flags through scripts/build.sh: libFuzzer
#   with AddressSanitizer and UndefinedBehaviorSanitizer, the build that
#   every number in docs/ comes from.
#
# Either way it copies fuzz_lwip_<tree> and fuzz_lwip_igmp_<tree> for the
# three trees into $OUT, each with the seed corpus, the dictionary and a
# libFuzzer options file beside it, which is where OSS-Fuzz looks for them.
# fuzz_lwip_igmp is the same target with a custom mutator that repairs IGMP
# checksums. Without OUT set, the output goes to out/ in the repository.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$here"

: "${OUT:=$here/out}"
# Bound compile parallelism so the build does not exhaust memory on a laptop
# that is also running other applications. scripts/build.sh reads JOBS.
# Override by setting JOBS in the environment.
: "${JOBS:=6}"
export JOBS
mkdir -p "$OUT"

# The pinned lwIP sources are not vendored in the repository, so fetch them
# unless the image already did. This needs network access to github.com.
if [ ! -d third_party/lwip-upstream/.git ]; then
  scripts/fetch_third_party.sh
fi

trees=(upstream master nxp)
if [ -n "${LIB_FUZZING_ENGINE:-}" ]; then
  echo "building with the environment's compiler and flags (SANITIZER=${SANITIZER:-unset})"
  for tree in "${trees[@]}"; do
    # CMake keeps the flags of its first configure, so start each build
    # afresh, as the infrastructure would.
    rm -rf "build/oss-fuzz-$tree"
    cmake -S . -B "build/oss-fuzz-$tree" -DLWIP_FLAVOR="$tree" -DFUZZ_OSS_FUZZ=ON
    cmake --build "build/oss-fuzz-$tree" -j "$JOBS" --target fuzz_lwip fuzz_lwip_igmp
  done
  prefix=build/oss-fuzz-
else
  # The project's own build, so the container build and a normal build are
  # the same build (fuzz_lwip, repro_lwip and cov_lwip for each tree).
  scripts/build.sh "${trees[@]}"
  prefix=build/
fi

# Package the fuzzers the OSS-Fuzz way: one binary per fuzzer and tree, each
# with the shared seed corpus, the dictionary and the options fuzz.sh uses.
python3 - "$OUT" <<'PY'
import shutil, sys
from pathlib import Path
out = Path(sys.argv[1])
shutil.make_archive(str(out / "fuzz_lwip_seed_corpus"), "zip", "corpus/seed")
PY

for tree in "${trees[@]}"; do
  for fuzzer in fuzz_lwip fuzz_lwip_igmp; do
    name="${fuzzer}_$tree"
    cp "$prefix$tree/$fuzzer" "$OUT/$name"
    cp "$OUT/fuzz_lwip_seed_corpus.zip" "$OUT/${name}_seed_corpus.zip"
    cp corpus/lwip.dict "$OUT/$name.dict"
    printf '[libfuzzer]\nmax_len = 8192\nlen_control = 100\ntimeout = 10\n' >"$OUT/$name.options"
  done
done
rm -f "$OUT/fuzz_lwip_seed_corpus.zip"

echo "built fuzz_lwip and fuzz_lwip_igmp for ${trees[*]} into $OUT"
ls -1 "$OUT"
