#!/usr/bin/env bash
# Run a bounded libFuzzer campaign on one or more lwIP trees.
#
# Usage: scripts/fuzz.sh [options] [upstream|master|nxp ...]
#
#   --time DURATION    fuzzing time per tree, in seconds or with an s, m or h
#                      suffix (default 1h, so 3h for all three trees)
#   --jobs N           parallel fuzzing processes (default: the CPU count,
#                      or fewer when the memory available cannot hold that
#                      many processes at their memory limit)
#   --name NAME        campaign name, used for its directory (default: the
#                      UTC start time, for example 20261127T0100Z)
#   --seed N           pin libFuzzer's random seed (default: libFuzzer picks
#                      one and logs it). In fork mode every child process
#                      inherits the same seed, so pin it only for a test.
#   --seeds-only       start from corpus/seed alone, even when a minimised
#                      corpus corpus/min/<tree> exists
#   --max-len N        longest input in bytes (default 8192)
#   --timeout S        seconds one input may run before it counts as a hang
#                      (default 10)
#   --rss-limit-mb N   memory limit of each fuzzing process (default 2048)
#   --fuzzer NAME      the harness build to fuzz with: fuzz_lwip (default), or
#                      fuzz_lwip_igmp, the same target with a custom mutator
#                      that repairs IGMP checksums (src/harness/mutator_igmp.c)
#   --foreground       run in this terminal instead of in the background
#
# With no tree named, all three trees are fuzzed one after another. Each tree
# gets the same budget and the whole machine, so their numbers compare.
#
# libFuzzer runs in fork mode (-fork=N): a parent process starts N child
# fuzzers on random subsets of the corpus and merges whatever new coverage
# they find into the first corpus directory. On the installed libFuzzer,
# fork mode ignores timeouts and out-of-memory inputs by default but not
# crashes (checked with fuzz_lwip -help=1), so -ignore_crashes=1 keeps the
# campaign going after a crash. Every crashing input is still saved in the
# tree's artifacts directory, for triage with the reproduce-twice rule.
#
# Everything is written inside the repository, under out/fuzz/NAME/ (which
# git ignores):
#   campaign.log            what this script did, with UTC timestamps
#   TREE/fuzz_lwip          the fuzzer binary the run used (the --fuzzer
#                           build), copied at the start so a rebuild during
#                           the run changes nothing
#   TREE/fuzz.log           the libFuzzer log
#   TREE/corpus/            the new inputs libFuzzer kept (seeds stay where
#                           they are)
#   TREE/artifacts/         crash, timeout and out-of-memory inputs
#   TREE/heartbeat.log      the time and latest status line, once a minute
#   TREE/final_coverage.json  the coverage of every input of the run, seeds
#                           and new inputs, replayed through the same binary
#                           by tools/corpus_coverage.py (fork mode's status
#                           line has no exact edge count)
#   TREE/stats.json         the run's statistics, from tools/fuzzlog.py
#
# A watchdog stops a tree early if the disk runs low, if its output grows
# past a fixed cap, or if a file named STOP appears in the campaign
# directory. To stop a background campaign: touch out/fuzz/NAME/STOP
set -euo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

# Limits that protect the machine. A tree stops early when one is crossed.
MIN_FREE_DISK_MB=2048 # free space left on the disk that holds out/
MAX_TREE_DIR_MB=4096  # everything one tree's run writes
MAX_LOG_MB=256        # the libFuzzer log alone
MAX_ARTIFACTS=50000   # crash, timeout and out-of-memory files (each a few hundred bytes)
POLL_S=10             # how often the watchdog looks
HEARTBEAT_S=60        # how often it records a heartbeat

usage() {
  sed -n '/^# Usage:/,/^#   --foreground/p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

# log <message>: one timestamped line on standard output.
log() {
  printf '%s %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"
}

# to_seconds <duration>: 90, 90s, 15m or 2h, printed as seconds.
to_seconds() {
  local d="$1"
  if [[ ! "$d" =~ ^([0-9]+)([smh]?)$ ]]; then
    echo "invalid duration: $d (use for example 600, 10m or 2h)" >&2
    return 1
  fi
  local n="${BASH_REMATCH[1]}"
  case "${BASH_REMATCH[2]}" in
    h) echo $((n * 3600)) ;;
    m) echo $((n * 60)) ;;
    *) echo "$n" ;;
  esac
}

# positive_int <name> <value>: fails unless value is a whole number above 0.
positive_int() {
  if [[ ! "$2" =~ ^[0-9]+$ || "$2" -eq 0 ]]; then
    echo "$1 must be a whole number above 0, not '$2'" >&2
    return 1
  fi
}

# ---------------------------------------------------------------- options

time_arg=1h
jobs="" # the default is set below, once the memory limit is known
name=""
seed=""
seeds_only=0
max_len=8192
timeout_s=10
rss_mb=2048
fuzzer=fuzz_lwip
foreground=0
child=0 # set only when this script starts itself in the background
flavors=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --time) time_arg="${2:?--time needs a value}"; shift 2 ;;
    --jobs) jobs="${2:?--jobs needs a value}"; shift 2 ;;
    --name) name="${2:?--name needs a value}"; shift 2 ;;
    --seed) seed="${2:?--seed needs a value}"; shift 2 ;;
    --seeds-only) seeds_only=1; shift ;;
    --max-len) max_len="${2:?--max-len needs a value}"; shift 2 ;;
    --timeout) timeout_s="${2:?--timeout needs a value}"; shift 2 ;;
    --rss-limit-mb) rss_mb="${2:?--rss-limit-mb needs a value}"; shift 2 ;;
    --fuzzer) fuzzer="${2:?--fuzzer needs a value}"; shift 2 ;;
    --foreground) foreground=1; shift ;;
    --background-child) foreground=1; child=1; shift ;;
    upstream | master | nxp) flavors+=("$1"); shift ;;
    *) usage ;;
  esac
done
if [[ ${#flavors[@]} -eq 0 ]]; then
  flavors=("${FLAVORS[@]}")
fi
secs="$(to_seconds "$time_arg")"
positive_int --time "$secs"
if [[ -n "$jobs" ]]; then
  positive_int --jobs "$jobs"
fi
positive_int --max-len "$max_len"
positive_int --timeout "$timeout_s"
positive_int --rss-limit-mb "$rss_mb"
if [[ -n "$seed" ]]; then
  positive_int --seed "$seed"
fi
if [[ -z "$name" ]]; then
  name="$(date -u '+%Y%m%dT%H%MZ')"
fi
if [[ ! "$name" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "--name may only use letters, digits, dot, dash and underscore" >&2
  exit 2
fi
if [[ ! "$fuzzer" =~ ^fuzz_lwip(_[a-z0-9]+)?$ ]]; then
  echo "--fuzzer must name a fuzzer build such as fuzz_lwip or fuzz_lwip_igmp, not '$fuzzer'" >&2
  exit 2
fi

CAMPAIGN_DIR="$ROOT/out/fuzz/$name"

# ---------------------------------------------------------------- checks

refuse_root

for flavor in "${flavors[@]}"; do
  if [[ ! -x "$ROOT/build/$flavor/$fuzzer" ]]; then
    echo "build/$flavor/$fuzzer is missing. Run scripts/build.sh $flavor first." >&2
    exit 1
  fi
done

# All children can use their full memory limit at once, so the machine must
# have that much available, or the out-of-memory killer would end the run.
avail_mb="$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)"
if [[ -z "$jobs" ]]; then
  # One job per CPU, but no more than the available memory can hold.
  jobs="$(nproc)"
  fit=$((avail_mb / rss_mb))
  if ((fit >= 1 && fit < jobs)); then
    echo "using $fit jobs, not $jobs: each may use $rss_mb MB and $avail_mb MB is available" >&2
    jobs="$fit"
  fi
fi
if ((jobs * rss_mb > avail_mb)); then
  echo "$jobs jobs x $rss_mb MB is more than the $avail_mb MB of memory available." >&2
  echo "Lower --jobs or --rss-limit-mb." >&2
  exit 1
fi

mkdir -p "$ROOT/out/fuzz"
free_mb="$(df -Pm "$ROOT/out/fuzz" | awk 'NR == 2 { print $4 }')"
if ((free_mb < 2 * MIN_FREE_DISK_MB)); then
  echo "only $free_mb MB free on the disk of out/fuzz, need at least $((2 * MIN_FREE_DISK_MB)) MB" >&2
  exit 1
fi

# A background child finds the directory its launcher made, empty apart
# from the campaign log. Anyone else needs a name that is still free.
if [[ "$child" -eq 0 && -e "$CAMPAIGN_DIR" ]]; then
  echo "campaign directory out/fuzz/$name exists already. Pick another --name." >&2
  exit 1
fi
mkdir -p "$CAMPAIGN_DIR"

# ---------------------------------------------------------------- background

# Without --foreground, start this same script in the background in its own
# session, so closing the terminal or the chat does not stop it, and return.
# Where systemd-inhibit works (a desktop session), it also keeps the machine
# from going to sleep while the campaign runs.
if [[ "$foreground" -eq 0 ]]; then
  args=(--background-child --name "$name" --time "$secs" --jobs "$jobs" --max-len "$max_len"
    --timeout "$timeout_s" --rss-limit-mb "$rss_mb" --fuzzer "$fuzzer")
  if [[ -n "$seed" ]]; then
    args+=(--seed "$seed")
  fi
  if [[ "$seeds_only" -eq 1 ]]; then
    args+=(--seeds-only)
  fi
  launcher=(nohup setsid)
  if command -v systemd-inhibit >/dev/null 2>&1 && systemd-inhibit --list >/dev/null 2>&1; then
    launcher+=(systemd-inhibit --what=sleep:idle --who=lwip-fuzzing --why="fuzzing campaign $name")
  else
    echo "note: systemd-inhibit is not usable here, so nothing stops this machine from sleeping."
  fi
  for supply in /sys/class/power_supply/*; do
    if [[ -r "$supply/type" && "$(cat "$supply/type")" == Mains && "$(cat "$supply/online" 2>/dev/null)" == 0 ]]; then
      echo "warning: this machine runs on battery. Plug it in before a long campaign."
    fi
  done
  "${launcher[@]}" "$0" "${args[@]}" "${flavors[@]}" >>"$CAMPAIGN_DIR/campaign.log" 2>&1 </dev/null &
  echo "campaign $name started in the background (PID $!), ${#flavors[@]} tree(s) x $secs s."
  echo "  progress:  scripts/status.sh, or tail -f out/fuzz/$name/campaign.log"
  echo "  stop:      touch out/fuzz/$name/STOP"
  exit 0
fi

# Foreground from here on. Everything printed goes to campaign.log, and to
# the terminal too unless this is the background child, whose output the
# launcher already sends to the log.
if [[ "$child" -eq 0 ]]; then
  exec > >(tee -a "$CAMPAIGN_DIR/campaign.log") 2>&1
fi

# ---------------------------------------------------------------- watchdog

# The process group of the fuzzer that is running, for the signal handler.
CURRENT_PID=""

# stop_group <pid>: interrupt a fuzzer and all its children, then wait.
# libFuzzer's fork-mode parent answers SIGINT by stopping its children and
# logging "INFO: exiting". Anything still running after 30 s is killed.
stop_group() {
  local pid="$1" i
  kill -INT -- "-$pid" 2>/dev/null || return 0
  for ((i = 0; i < 30; i++)); do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 1
  done
  kill -KILL -- "-$pid" 2>/dev/null || true
}

on_signal() {
  log "interrupted, stopping the campaign"
  if [[ -n "$CURRENT_PID" ]]; then
    stop_group "$CURRENT_PID"
  fi
  exit 130
}
trap on_signal INT TERM

# limit_crossed <tree dir>: prints why a tree must stop now, or nothing.
limit_crossed() {
  local dir="$1" free used log_mb artifacts
  if [[ -e "$CAMPAIGN_DIR/STOP" ]]; then
    echo "a STOP file was created"
    return
  fi
  free="$(df -Pm "$dir" | awk 'NR == 2 { print $4 }')"
  if ((free < MIN_FREE_DISK_MB)); then
    echo "only $free MB of disk left (minimum $MIN_FREE_DISK_MB MB)"
    return
  fi
  # Fork mode deletes its scratch files all the time, so du can race with it
  # and complain about a file that just went away. The total is still right.
  used="$(du -sm "$dir" 2>/dev/null | cut -f1)"
  if ((${used:-0} > MAX_TREE_DIR_MB)); then
    echo "the run's output reached $used MB (cap $MAX_TREE_DIR_MB MB)"
    return
  fi
  log_mb="$(($(stat -c %s "$dir/fuzz.log") / 1048576))"
  if ((log_mb > MAX_LOG_MB)); then
    echo "the log reached $log_mb MB (cap $MAX_LOG_MB MB)"
    return
  fi
  artifacts="$(find "$dir/artifacts" -type f | wc -l)"
  if ((artifacts > MAX_ARTIFACTS)); then
    echo "$artifacts artifact files (cap $MAX_ARTIFACTS)"
  fi
}

# heartbeat <tree dir>: appends the time and the latest status line, so a
# gap shows when the machine slept and the run made no progress.
heartbeat() {
  local line
  line="$(grep -E '^#[0-9]+: cov:' "$1/fuzz.log" | tail -n 1 || true)"
  printf '%s %s\n' "$(date +%s)" "$line" >>"$1/heartbeat.log"
}

# ---------------------------------------------------------------- one tree

# run_tree <flavor>: fuzzes one tree for the budget and writes stats.json.
run_tree() {
  local flavor="$1"
  local dir="$CAMPAIGN_DIR/$flavor"
  if [[ -e "$dir" ]]; then
    log "$flavor: already has a run directory, not fuzzing it again"
    return
  fi
  mkdir -p "$dir/corpus" "$dir/artifacts" "$dir/tmp"
  : >"$dir/heartbeat.log"

  # Seeds and any earlier minimised corpus are read, never written: new
  # inputs go to the first directory only.
  local inputs=("$ROOT/corpus/seed")
  if [[ "$seeds_only" -eq 0 && -d "$ROOT/corpus/min/$flavor" ]]; then
    inputs+=("$ROOT/corpus/min/$flavor")
  fi
  # -len_control=100 is libFuzzer's default, given explicitly because
  # libFuzzer turns length control off when the binary has a custom mutator
  # (fuzz_lwip_igmp) unless the flag is given. So every build grows its
  # inputs the same way and a comparison changes only the mutator.
  local args=(-fork="$jobs" -ignore_crashes=1 -max_total_time="$secs" -max_len="$max_len"
    -len_control=100 -timeout="$timeout_s" -rss_limit_mb="$rss_mb" -dict="$ROOT/corpus/lwip.dict"
    -artifact_prefix="$dir/artifacts/")
  if [[ -n "$seed" ]]; then
    args+=(-seed="$seed")
  fi

  # Fork mode starts every job from the binary's path, so fuzz a private
  # copy: rebuilding build/ while the campaign runs cannot change the code
  # under test halfway through.
  cp "$ROOT/build/$flavor/$fuzzer" "$dir/fuzz_lwip"
  log "$flavor: start, $secs s with $jobs jobs, inputs: ${inputs[*]#"$ROOT"/}"
  log "$flavor: binary build/$flavor/$fuzzer, sha256 $(sha256sum "$dir/fuzz_lwip" | cut -c1-64)"
  log "$flavor: fuzz_lwip ${args[*]} out/fuzz/$name/$flavor/corpus ${inputs[*]#"$ROOT"/}"
  local start end
  start="$(date +%s)"
  # setsid gives the fuzzer its own process group, which the watchdog can
  # stop as a whole. TMPDIR keeps fork mode's scratch files inside the
  # repository. print_stacktrace makes UBSan reports usable for triage.
  (
    cd "$dir"
    TMPDIR="$dir/tmp" UBSAN_OPTIONS=print_stacktrace=1 exec setsid "$dir/fuzz_lwip" \
      "${args[@]}" "$dir/corpus" "${inputs[@]}"
  ) >"$dir/fuzz.log" 2>&1 &
  CURRENT_PID=$!

  local next_beat=$((start + HEARTBEAT_S)) reason="" now
  while kill -0 "$CURRENT_PID" 2>/dev/null; do
    sleep "$POLL_S"
    now="$(date +%s)"
    if ((now >= next_beat)); then
      heartbeat "$dir"
      next_beat=$((now + HEARTBEAT_S))
    fi
    reason="$(limit_crossed "$dir")"
    if [[ -n "$reason" ]]; then
      log "$flavor: stopping early: $reason"
      stop_group "$CURRENT_PID"
      break
    fi
  done
  local rc=0
  wait "$CURRENT_PID" || rc=$?
  CURRENT_PID=""
  end="$(date +%s)"
  heartbeat "$dir"
  rm -rf "$dir/tmp"
  log "$flavor: libFuzzer exited with status $rc after $((end - start)) s"

  log "$flavor: measuring the final coverage by replaying every input of the run"
  if ! "$PYTHON" "$ROOT/tools/corpus_coverage.py" measure --flavor "$flavor" --binary "$dir/fuzz_lwip" \
    "${inputs[@]}" "$dir/corpus" >"$dir/final_coverage.json" 2>"$dir/final_coverage.err"; then
    log "$flavor: the replay failed, see out/fuzz/$name/$flavor/final_coverage.err"
  fi

  # The positional inputs come before the options, so argparse accepts them on
  # Python 3.12 too (3.13 tolerates positionals after options, 3.12 does not).
  local summary_args=(summary "$dir" "${inputs[@]}" --wall-seconds "$((end - start))" --budget "$secs"
    --jobs "$jobs" --final-coverage "$dir/final_coverage.json" --fuzzer "$fuzzer")
  if [[ -n "$reason" ]]; then
    summary_args+=(--stopped-early "$reason")
  fi
  "$PYTHON" "$ROOT/tools/fuzzlog.py" "${summary_args[@]}" >"$dir/stats.json"
  "$PYTHON" "$ROOT/tools/fuzzlog.py" show "$dir/stats.json" | sed "s/^/$flavor: /"
}

log "campaign $name: trees ${flavors[*]}, $secs s each, $jobs jobs, max_len $max_len, timeout $timeout_s s, rss limit $rss_mb MB, fuzzer $fuzzer"
log "host $(uname -srm), $(nproc) CPUs, $avail_mb MB memory available, $free_mb MB disk free"
dirty=""
if [[ -n "$(git -C "$ROOT" status --porcelain --untracked-files=no 2>/dev/null)" ]]; then
  dirty=" with uncommitted changes"
fi
log "source: commit $(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo "${SOURCE_COMMIT:-unknown}")$dirty"
declare -A handled=()
for flavor in "${flavors[@]}"; do
  if [[ -n "${handled[$flavor]:-}" ]]; then
    continue
  fi
  handled[$flavor]=1
  if [[ -e "$CAMPAIGN_DIR/STOP" ]]; then
    log "$flavor: skipped, the campaign was stopped"
    continue
  fi
  run_tree "$flavor"
done
log "campaign $name: done"
