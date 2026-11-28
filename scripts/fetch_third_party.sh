#!/usr/bin/env bash
# Fetch the pinned lwIP sources into third_party/ and check out the exact
# commits recorded in third_party/versions.env.
# The clones are treated as untrusted input: we only build their C sources,
# we never run scripts that ship inside them.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=SCRIPTDIR/../third_party/versions.env
source "$ROOT/third_party/versions.env"

# fetch_one <dir> <url> <commit>
# Clones the repo if needed, then forces the working tree to the pinned commit.
fetch_one() {
  local dir="$ROOT/third_party/$1" url="$2" commit="$3"
  if [[ ! -d "$dir/.git" ]]; then
    git clone --quiet "$url" "$dir"
  fi
  # Fetch the commit explicitly in case the local clone predates it.
  if ! git -C "$dir" cat-file -e "${commit}^{commit}" 2>/dev/null; then
    git -C "$dir" fetch --quiet origin "$commit"
  fi
  git -C "$dir" -c advice.detachedHead=false checkout --quiet --force "$commit"
  local head
  head="$(git -C "$dir" rev-parse HEAD)"
  if [[ "$head" != "$commit" ]]; then
    echo "ERROR: $1 is at $head, expected $commit" >&2
    exit 1
  fi
  echo "$1 pinned at $head"
}

fetch_one lwip-upstream "$LWIP_UPSTREAM_URL" "$LWIP_UPSTREAM_COMMIT"
fetch_one lwip-master "$LWIP_MASTER_URL" "$LWIP_MASTER_COMMIT"
fetch_one lwip-nxp "$LWIP_NXP_URL" "$LWIP_NXP_COMMIT"
