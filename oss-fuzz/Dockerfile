# The project's own builder image for the lwIP fuzzing harness.
#
# This image is self-contained on purpose. Instead of OSS-Fuzz's builder
# image it starts from a plain Ubuntu 24.04 and installs clang 18, the exact
# toolchain the project's numbers were measured with, so a run inside the
# container matches the numbers in docs/. It runs oss-fuzz/build.sh, which
# leaves the fuzzers in $OUT in OSS-Fuzz's layout. The image for OSS-Fuzz's
# own builder, which builds with whatever sanitizer it is asked for, is
# .clusterfuzzlite/Dockerfile.
#
# Build from the repository root (so the whole repo is the build context):
#   docker build -f oss-fuzz/Dockerfile -t lwip-fuzz .
#
# The image fetches the pinned lwIP trees and the pinned Python tools during
# the build, so the build host needs network access to github.com and
# pypi.org. The harness runs as the non-root
# user the image creates, following the project rule that fuzzers never run
# as root.
#
# Ubuntu 24.04 ships clang 18.1.3. The base image is pinned by digest for a
# reproducible build (digest resolved 2026-11-27, clang 18.1.3-1ubuntu1).
FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b

ENV DEBIAN_FRONTEND=noninteractive

# clang 18 plus the sanitizer and libFuzzer runtimes (libclang-rt-18-dev),
# cmake and make to build, git to fetch the pinned trees, and python3 with
# venv for the project's Python tools.
RUN apt-get update && apt-get install -y --no-install-recommends \
      clang-18 llvm-18 libclang-rt-18-dev \
      cmake make git ca-certificates python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && update-alternatives --install /usr/bin/clang clang /usr/bin/clang-18 100 \
    && update-alternatives --install /usr/bin/clang++ clang++ /usr/bin/clang++-18 100

# Fuzzers and harness binaries never run as root (project rule, enforced by
# refuse_root in the scripts). Build and run as this user. The Ubuntu base
# image already has a user at uid 1000 (the "ubuntu" user, present since
# 23.04), so remove it first. uid 1000 matches the usual host user, so a
# mounted out/ directory stays owned by the host user and writable.
RUN userdel --remove ubuntu 2>/dev/null || true \
    && useradd --create-home --uid 1000 fuzz

# OSS-Fuzz-style locations. Create the project directory owned by fuzz before
# WORKDIR, because WORKDIR would otherwise create it as root and the fuzz user
# could not write the build/ directory inside it.
ENV SRC=/src OUT=/out
RUN mkdir -p "$SRC/lwip-fuzzing" "$OUT" && chown -R fuzz:fuzz "$SRC" "$OUT"

USER fuzz
WORKDIR /src/lwip-fuzzing

# The Python tools at the versions pinned in tools/requirements.txt (among
# them matplotlib, which draws the coverage-over-time figure), in .venv the
# way scripts/setup_env.sh makes it, so the scripts pick it up through
# scripts/lib/common.sh. The pins are copied first so this layer stays
# cached until they change. pip freeze prints every resolved version into
# the build log.
COPY --chown=fuzz:fuzz tools/requirements.txt tools/requirements.txt
RUN python3 -m venv .venv \
    && .venv/bin/pip install --no-cache-dir --disable-pip-version-check -q \
         -r tools/requirements.txt \
    && .venv/bin/pip freeze --all
ENV PATH=/src/lwip-fuzzing/.venv/bin:$PATH

COPY --chown=fuzz:fuzz . /src/lwip-fuzzing

# Fetch the pinned lwIP trees and build the three harnesses into $OUT.
RUN oss-fuzz/build.sh

# Default to a shell so the image can be used to run campaigns:
#   docker run --rm -v "$PWD/out:/src/lwip-fuzzing/out" lwip-fuzz \
#     scripts/fuzz.sh --seeds-only --time 300 --jobs 6 --name trial --foreground
CMD ["bash"]
