#!/usr/bin/env bash
# Produce the llvm-cov coverage reports and the committed coverage table.
#
# Usage: scripts/coverage.sh [--corpus DIR] [--seeds] [upstream|master|nxp ...]
#
#   --corpus DIR   measure this corpus for every tree (default: the tree's
#                  minimised corpus corpus/min/<tree> when it exists, else
#                  the seed corpus corpus/seed)
#   --seeds        measure the seed corpus for every tree, ignoring corpus/min
#
# For each tree it runs the coverage build (build/<tree>/cov_lwip) over the
# corpus and writes, under out/coverage/<tree>:
#   html/index.html   the browsable llvm-cov report
#   report.txt        the llvm-cov text report
# and it assembles docs/coverage.md, the committed per-file table with real
# percentages, with both coverage numbers for every tree: the inputs-only
# number (the boot excluded, the honest measure of the corpus) in the table,
# and the boot-plus-inputs number named in each tree's preamble.
#
# Needs the coverage builds, so run scripts/build.sh first. Must not run as
# root. The source trees differ, so each tree has its own table.
set -euo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

refuse_root

corpus_override=""
seeds_only=0
flavors=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --corpus) corpus_override="${2:?--corpus needs a directory}"; shift 2 ;;
    --seeds) seeds_only=1; shift ;;
    upstream | master | nxp) flavors+=("$1"); shift ;;
    *) echo "usage: $0 [--corpus DIR] [--seeds] [upstream|master|nxp ...]" >&2; exit 2 ;;
  esac
done
if [[ ${#flavors[@]} -eq 0 ]]; then
  flavors=("${FLAVORS[@]}")
fi

# corpus_for <flavor>: the corpus this tree is measured over.
corpus_for() {
  if [[ -n "$corpus_override" ]]; then
    echo "$corpus_override"
  elif [[ "$seeds_only" -eq 0 && -d "$ROOT/corpus/min/$1" ]]; then
    echo "$ROOT/corpus/min/$1"
  else
    echo "$ROOT/corpus/seed"
  fi
}

table_dir="$(mktemp -d)"
trap 'rm -rf "$table_dir"' EXIT

for flavor in "${flavors[@]}"; do
  if [[ ! -x "$ROOT/build/$flavor/cov_lwip" ]]; then
    echo "build/$flavor/cov_lwip is missing. Run scripts/build.sh $flavor first." >&2
    exit 1
  fi
  corpus="$(corpus_for "$flavor")"
  echo "== $flavor: coverage over ${corpus#"$ROOT"/}"
  PYTHONPATH="$ROOT/tools" "$PYTHON" "$ROOT/tools/coverage_report.py" --flavor "$flavor" \
    --corpus "$corpus" --out "$ROOT/out/coverage/$flavor" --table "$table_dir/$flavor.md"
done

# Assemble the committed table. Only the trees measured in this run are
# rewritten, so running one tree does not erase the others.
doc="$ROOT/docs/coverage.md"
{
  echo "# Coverage"
  echo
  echo "Source-based line and function coverage of each lwIP tree, measured by"
  echo "replaying a corpus through the coverage build (build/<tree>/cov_lwip) and"
  echo "reading llvm-cov. Every total here is computed twice, from the llvm-cov"
  echo "JSON export and from the TOTAL row of llvm-cov report, and the two agree."
  echo "The browsable HTML report for each tree is built next to this file under"
  echo "out/coverage/<tree>/html (git-ignored)."
  echo
  echo "Two numbers are reported, as docs/FAQ.md explains. The table counts only"
  echo "what the corpus inputs execute, with the one-time boot excluded, which is"
  echo "the honest measure of the corpus. Each tree's preamble also gives the"
  echo "figure with the boot included."
  echo
  echo "Regenerate with scripts/coverage.sh. The same corpus and build give the"
  echo "same file, so a rerun leaves it unchanged."
  echo
} >"$doc.new"
for flavor in upstream master nxp; do
  if [[ -f "$table_dir/$flavor.md" ]]; then
    cat "$table_dir/$flavor.md" >>"$doc.new"
    echo >>"$doc.new"
  elif [[ -f "$doc" ]]; then
    # Keep a tree that this run did not measure, from the existing doc,
    # without its trailing blank lines, so that the one blank line after it
    # stays one line however often the script runs.
    awk -v f="### $flavor" '
      $0 == f {keep = 1}
      keep && /^### / && $0 != f {keep = 0}
      keep && $0 == "" {blanks++; next}
      keep {for (; blanks > 0; blanks--) print ""; print}
    ' "$doc" >>"$doc.new"
    echo >>"$doc.new"
  fi
done
mv "$doc.new" "$doc"
echo "== wrote ${doc#"$ROOT"/} and out/coverage/<tree>/html"
