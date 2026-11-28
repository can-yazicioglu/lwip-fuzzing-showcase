#!/usr/bin/env bash
# Check that every link in the given Markdown files resolves.
# Usage: scripts/check_links.sh <file.md>...
# The work is done by tools/check_links.py, whose header explains what it
# checks and how. Exit status 2 means only that some hosts could not be
# reached from this machine.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

exec "$PYTHON" "$ROOT/tools/check_links.py" "$@"
