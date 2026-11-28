# Image for the evaluation (eval/README.md): the project's toolchain, AFL++
# built from a pinned commit, the pinned lwIP trees and every binary that
# eval/build.sh makes, with build/eval/manifest.json recording their hashes.
#
# Build from the repository root (the whole repository is the context):
#   docker build -f eval/Dockerfile -t lwip-eval .
#
# Run a campaign with out/ mounted, so the trials outlive the container and
# a new container resumes them (eval/run.py):
#   docker run -d --name lwip-eval-main -v "$PWD/out:/src/lwip-fuzzing/out" \
#     lwip-eval python3 eval/run.py start --name main --set main --cpus 8-23
#
# The build fetches AFL++ and the lwIP trees from github.com and the Python
# tools from pypi.org. Everything runs as the non-root user fuzz (uid 1000),
# following the project rule that fuzzers never run as root.
#
# The base image is the one oss-fuzz/Dockerfile pins: Ubuntu 24.04 with
# clang 18.1.3, the compiler behind every number in docs/.
FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b

ENV DEBIAN_FRONTEND=noninteractive

# clang 18 with the sanitizer and libFuzzer runtimes, the LLVM headers and
# lld that AFL++'s compiler passes are built against, zlib for AFL++, cmake
# and make, git, and python3 with venv.
RUN apt-get update && apt-get install -y --no-install-recommends \
      clang-18 llvm-18 llvm-18-dev lld-18 libclang-rt-18-dev zlib1g-dev \
      cmake make git ca-certificates python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && update-alternatives --install /usr/bin/clang clang /usr/bin/clang-18 100 \
    && update-alternatives --install /usr/bin/clang++ clang++ /usr/bin/clang++-18 100

# AFL++ v5.03c, built from source with clang 18 and installed under
# /usr/local. The clone must be exactly the pinned commit. AFLPP_COMMIT goes
# into build/eval/manifest.json. The gcc plugin and Nyx mode are optional
# parts the evaluation does not use. AFL++'s install target builds "all"
# again, and the image has no cc, so it gets the same settings.
ARG AFLPP_TAG=v5.03c
ARG AFLPP_COMMIT=dbaf11913c1b2702dee5b4d3dcfffd52f1defe50
RUN git clone --quiet --depth 1 --branch "$AFLPP_TAG" https://github.com/AFLplusplus/AFLplusplus /opt/aflplusplus \
    && test "$(git -C /opt/aflplusplus rev-parse HEAD)" = "$AFLPP_COMMIT" \
    && make -C /opt/aflplusplus -j"$(nproc)" all NO_NYX=1 LLVM_CONFIG=llvm-config-18 CC=clang CXX=clang++ \
    && make -C /opt/aflplusplus install NO_NYX=1 LLVM_CONFIG=llvm-config-18 CC=clang CXX=clang++ \
    && afl-fuzz -h | head -n 1
ENV AFLPP_COMMIT=$AFLPP_COMMIT

# The fuzz user at uid 1000, so a mounted out/ stays owned by the usual host
# user. The Ubuntu image's own uid 1000 user ("ubuntu") is removed first.
RUN userdel --remove ubuntu 2>/dev/null || true \
    && useradd --create-home --uid 1000 fuzz \
    && mkdir -p /src/lwip-fuzzing && chown fuzz:fuzz /src/lwip-fuzzing

USER fuzz
WORKDIR /src/lwip-fuzzing

# The Python tools at the versions pinned in tools/requirements.txt, in
# .venv the way scripts/setup_env.sh makes it.
COPY --chown=fuzz:fuzz tools/requirements.txt tools/requirements.txt
RUN python3 -m venv .venv \
    && .venv/bin/pip install --no-cache-dir --disable-pip-version-check -q -r tools/requirements.txt \
    && .venv/bin/pip freeze --all
ENV PATH=/src/lwip-fuzzing/.venv/bin:$PATH

COPY --chown=fuzz:fuzz . /src/lwip-fuzzing

# The pinned lwIP trees, then every binary of the evaluation. The build
# commit goes into the manifest (SOURCE_COMMIT) because .git is not part of
# the build context.
ARG SOURCE_COMMIT=unknown
ENV SOURCE_COMMIT=$SOURCE_COMMIT
RUN scripts/fetch_third_party.sh && eval/build.sh

CMD ["bash"]
