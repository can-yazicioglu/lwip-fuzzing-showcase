#!/usr/bin/env bash
# Run repeated, independent fuzzing trials for the Phase 5 comparison.
#
# A fair comparison between trees needs equal budgets, the same seed corpus,
# and several independent trials, so the spread is reported and not a single
# lucky or unlucky run (Klees et al., "Evaluating Fuzz Testing", CCS 2018).
# This script runs N trials. Each trial fuzzes every requested tree for the
# same time from the seed corpus alone, with a fresh libFuzzer RNG seed, so
# the trials are independent while the seeds are identical.
#
# Usage: scripts/trials.sh [options] [upstream|master|nxp ...]
#
#   --trials N     number of trials (default 5, Gate 5 needs at least 3)
#   --time D       time per tree per trial (default 1h), as fuzz.sh takes it
#   --jobs N       parallel jobs per tree (default: the CPU count)
#   --name NAME    base name for the trial directories (default: trials-UTC)
#   --max-len N    longest input in bytes (passed to fuzz.sh)
#   --rss-limit-mb N  memory per job (passed to fuzz.sh)
#   --fuzzer NAME  the harness build (passed to fuzz.sh, default fuzz_lwip)
#
# Trial i of base NAME runs in out/fuzz/NAME-tI (one subdirectory per tree,
# each with its final_coverage.json). A finished trial is skipped on a rerun,
# so the script resumes after an interruption. A partly finished trial is
# redone. Create out/fuzz/NAME.STOP to stop cleanly between trials.
#
# When every trial is done it writes out/fuzz/NAME.trials.json and prints the
# aggregate with tools/trial_stats.py. Must not run as root.
set -euo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

refuse_root

trials=5
time_arg=1h
jobs="$(nproc)"
name=""
max_len=8192
rss_mb=2048
fuzzer=fuzz_lwip
flavors=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --trials) trials="${2:?--trials needs a value}"; shift 2 ;;
    --time) time_arg="${2:?--time needs a value}"; shift 2 ;;
    --jobs) jobs="${2:?--jobs needs a value}"; shift 2 ;;
    --name) name="${2:?--name needs a value}"; shift 2 ;;
    --max-len) max_len="${2:?--max-len needs a value}"; shift 2 ;;
    --rss-limit-mb) rss_mb="${2:?--rss-limit-mb needs a value}"; shift 2 ;;
    --fuzzer) fuzzer="${2:?--fuzzer needs a value}"; shift 2 ;;
    upstream | master | nxp) flavors+=("$1"); shift ;;
    *) echo "usage: $0 [--trials N] [--time D] [--jobs N] [--name NAME] [--fuzzer NAME] [trees...]" >&2; exit 2 ;;
  esac
done
if [[ ${#flavors[@]} -eq 0 ]]; then
  flavors=("${FLAVORS[@]}")
fi
if [[ ! "$trials" =~ ^[0-9]+$ || "$trials" -eq 0 ]]; then
  echo "--trials must be a whole number above 0, not '$trials'" >&2
  exit 2
fi
if [[ -z "$name" ]]; then
  name="trials-$(date -u '+%Y%m%dT%H%MZ')"
fi
if [[ ! "$name" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "--name may only use letters, digits, dot, dash and underscore" >&2
  exit 2
fi

FUZZ_DIR="$ROOT/out/fuzz"
STOP_FILE="$FUZZ_DIR/$name.STOP"
mkdir -p "$FUZZ_DIR"

log() { printf '%s %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }

# trial_complete <dir>: true when every requested tree has a final coverage
# measurement in the trial directory.
trial_complete() {
  local dir="$1" flavor
  [[ -d "$dir" ]] || return 1
  for flavor in "${flavors[@]}"; do
    [[ -s "$dir/$flavor/final_coverage.json" ]] || return 1
  done
  return 0
}

log "trials $name: $trials trial(s), trees ${flavors[*]}, $time_arg each, $jobs jobs, fuzzer $fuzzer"
log "source: commit $(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo "${SOURCE_COMMIT:-unknown}")"

for ((i = 1; i <= trials; i++)); do
  if [[ -e "$STOP_FILE" ]]; then
    log "stop file $name.STOP found, stopping before trial $i"
    break
  fi
  trial_name="$name-t$i"
  dir="$FUZZ_DIR/$trial_name"
  if trial_complete "$dir"; then
    log "trial $i ($trial_name): already complete, skipping"
    continue
  fi
  if [[ -e "$dir" ]]; then
    log "trial $i ($trial_name): found an unfinished directory, redoing it"
    rm -rf "$dir"
  fi
  log "trial $i ($trial_name): starting"
  "$ROOT/scripts/fuzz.sh" --seeds-only --foreground --time "$time_arg" --jobs "$jobs" \
    --max-len "$max_len" --rss-limit-mb "$rss_mb" --fuzzer "$fuzzer" --name "$trial_name" "${flavors[@]}"
  if ! trial_complete "$dir"; then
    log "trial $i ($trial_name): did not finish every tree, stopping. See out/fuzz/$trial_name"
    exit 1
  fi
  log "trial $i ($trial_name): done"
done

# Record which trials belong to this set, for the aggregator and the record.
done_dirs=()
for ((i = 1; i <= trials; i++)); do
  d="$FUZZ_DIR/$name-t$i"
  if trial_complete "$d"; then
    done_dirs+=("out/fuzz/$name-t$i")
  fi
done
"$PYTHON" - "$FUZZ_DIR/$name.trials.json" "$name" "$time_arg" "$jobs" "$fuzzer" "${flavors[*]}" "${done_dirs[@]}" <<'PY'
import json, sys
out, name, budget, jobs, fuzzer, trees, *dirs = sys.argv[1:]
json.dump({"name": name, "budget": budget, "jobs": int(jobs), "fuzzer": fuzzer,
           "trees": trees.split(), "trials": dirs, "trial_count": len(dirs)},
          open(out, "w"), indent=2)
print(f"wrote {out} with {len(dirs)} trial(s)")
PY

log "trials $name: all done, aggregating"
"$PYTHON" "$ROOT/tools/trial_stats.py" --name "$name" "${flavors[@]}" || true
