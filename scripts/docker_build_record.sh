#!/usr/bin/env bash
# Build the Docker image from scratch and write a provenance record of the
# build, the evidence for Gate 5 ("docker build --no-cache succeeds from
# scratch") on a machine without docker.
#
# Usage: scripts/docker_build_record.sh [RECORD]
#
#   RECORD   where to write the record
#            (default docs/fuzz-stats/phase5/docker-build.txt)
#
# The full build log goes to out/docker-build.log, which is git-ignored. The
# record holds the date, the commit, the command and its duration, the image
# id and size, the base image, the compiler and Python tool versions inside
# the image, the pinned lwIP commits it built and the fuzzers it produced.
# Apart from the docker version it says nothing about the host. Needs docker
# and a user allowed to run it. Must not run as root.
#
# It works with BuildKit and with the legacy builder, which has no
# --progress flag. The log goes to a file, so BuildKit writes plain text
# there without being asked.
set -euo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

refuse_root

record="${1:-$ROOT/docs/fuzz-stats/phase5/docker-build.txt}"
log="$ROOT/out/docker-build.log"
mkdir -p "$(dirname "$record")" "$ROOT/out"

commit="$(git -C "$ROOT" rev-parse --short HEAD)"
if [[ -n "$(git -C "$ROOT" status --porcelain --untracked-files=no)" ]]; then
  commit="$commit, with uncommitted changes"
fi

echo "building the image from scratch, log in out/docker-build.log"
start="$(date -u +%s)"
if ! docker build --no-cache -f "$ROOT/oss-fuzz/Dockerfile" -t lwip-fuzz "$ROOT" >"$log" 2>&1; then
  echo "docker build --no-cache failed, see out/docker-build.log" >&2
  exit 1
fi
end="$(date -u +%s)"
secs=$((end - start))

# What the image holds, asked from inside it.
inside="$(docker run --rm -i lwip-fuzz bash -s <<'EOS'
echo "clang:         $(clang --version | head -1)"
echo "python tools:  $(python - <<'PY'
import sys
from importlib.metadata import version
print("Python", sys.version.split()[0], "matplotlib", version("matplotlib"),
      "scapy", version("scapy"), "ruff", version("ruff"))
PY
)"
printf 'lwIP trees:   '
for t in upstream master nxp; do
  printf ' %s %s' "$t" "$(git -C "third_party/lwip-$t" rev-parse --short=8 HEAD)"
done
echo
echo "fuzzers:       $(ls /out | grep -v '\.zip$\|\.dict$\|\.options$' | paste -sd ' ')"
EOS
)"

{
  echo "From-scratch Docker build record (Gate 5)"
  echo
  echo "date:          $(date -u -d "@$start" '+%Y-%m-%d %H:%M UTC')"
  echo "commit:        $commit"
  echo "command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz ."
  echo "result:        succeeded in $((secs / 60)) min $((secs % 60)) s"
  echo "docker:        $(docker version --format '{{.Server.Version}}')"
  echo "image id:      $(docker image inspect lwip-fuzz --format '{{.Id}}')"
  echo "image size:    $(($(docker image inspect lwip-fuzz --format '{{.Size}}') / 1000000)) MB"
  echo "base image:    $(awk '/^FROM /{print $2; exit}' "$ROOT/oss-fuzz/Dockerfile")"
  echo "$inside"
} >"$record"
cat "$record"
