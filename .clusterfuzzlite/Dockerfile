# ClusterFuzzLite and OSS-Fuzz build image for the lwIP fuzzing harness.
#
# It starts from OSS-Fuzz's own builder image, which brings OSS-Fuzz's
# compiler and, for each build, sets CC, CXX, CFLAGS, CXXFLAGS, SANITIZER,
# LIB_FUZZING_ENGINE and OUT. Its compile step then runs build.sh, which
# hands over to oss-fuzz/build.sh. The project's own image, with the pinned
# clang 18 behind every number in docs/, is oss-fuzz/Dockerfile.
#
# Build from the repository root, then compile with one sanitizer, the way
# OSS-Fuzz's helper does, for example AddressSanitizer:
#   docker build -f .clusterfuzzlite/Dockerfile -t lwip-fuzz-cfl .
#   docker run --rm --privileged -e SANITIZER=address -e FUZZING_ENGINE=libfuzzer \
#     -e ARCHITECTURE=x86_64 -e FUZZING_LANGUAGE=c -v "$PWD/out/cfl:/out" lwip-fuzz-cfl compile
#
# The compile step sets the kernel's vm.mmap_rnd_bits with sysctl, which
# needs --privileged and changes that setting of the host until it reboots.
# .github/workflows/oss-fuzz.yml runs these steps, and OSS-Fuzz's own build
# checks after them, on a throwaway GitHub runner.
FROM gcr.io/oss-fuzz-base/base-builder

# The repository, then the pinned lwIP trees, fetched while the image is
# built so that the compile step needs no network.
COPY . $SRC/lwip-fuzzing
WORKDIR $SRC/lwip-fuzzing
RUN scripts/fetch_third_party.sh
COPY .clusterfuzzlite/build.sh $SRC/
