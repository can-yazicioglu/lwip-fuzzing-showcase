#!/usr/bin/env bash
# Run every check of one phase gate.
# Usage: scripts/gate.sh <N>
# Prints PASS or FAIL per check, appends a dated entry to docs/VERIFICATION.md
# and exits non-zero if any check failed.
set -uo pipefail

# shellcheck source=SCRIPTDIR/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"
# shellcheck source=SCRIPTDIR/../third_party/versions.env
source "$ROOT/third_party/versions.env"

GITHUB_REPO="can-yazicioglu/lwip-fuzzing"

# ---------------------------------------------------------------- helpers

# pinned_head_matches <dir> <commit>
pinned_head_matches() {
  local head
  head="$(git -C "$ROOT/third_party/$1" rev-parse HEAD)" || return 1
  echo "third_party/$1 HEAD=$head expected=$2"
  [[ "$head" == "$2" ]]
}

# scope_has_sources
# scope.md must exist and must contain at least the three key source links.
scope_has_sources() {
  local f="$ROOT/docs/scope.md"
  [[ -s "$f" ]] || { echo "missing $f"; return 1; }
  grep -c 'github.com/google/oss-fuzz' "$f" &&
    grep -c 'github.com/lwip-tcpip/lwip' "$f" &&
    grep -c 'github.com/nxp-mcuxpresso/lwip' "$f"
}

# ignored <path>
ignored() {
  git -C "$ROOT" check-ignore -v "$1"
}

# remote_has_head
# The skeleton commit (the root commit) must be on origin/main.
remote_has_head() {
  git -C "$ROOT" fetch --quiet origin main || return 1
  local root_commit
  root_commit="$(git -C "$ROOT" rev-list --max-parents=0 HEAD | tail -n 1)"
  echo "root commit $root_commit, origin/main $(git -C "$ROOT" rev-parse origin/main)"
  git -C "$ROOT" merge-base --is-ancestor "$root_commit" origin/main
}

# repo_not_public_before_release
# Asks the GitHub API about the repository. With credentials (as on the build
# machine) the answer is 200 and the JSON field "private" says whether it is
# private. Without credentials a private repository answers 404. The
# repository may be public only after the release audit, so a public answer
# passes only once the log holds a passing entry of Gate 7. Can makes it
# public himself after that, so that later runs of this gate, his own and
# other people's, still pass.
repo_not_public_before_release() {
  local body code rc=1
  body="$(mktemp)"
  code="$(curl -s -o "$body" -w '%{http_code}' --max-time 30 "https://api.github.com/repos/$GITHUB_REPO")"
  echo "GET api.github.com/repos/$GITHUB_REPO -> $code"
  if [[ "$code" == 404 ]]; then
    echo "not visible without credentials, so the repository is private"
    rm -f "$body"
    return 0
  fi
  grep -E '"(full_name|private|visibility)"' "$body"
  if [[ "$code" == 200 ]] && grep -qE '"private": *true' "$body"; then
    rc=0
  elif [[ "$code" == 200 ]] && grep -qE '"private": *false' "$body"; then
    if grep -qE '^## Gate 7 PASS ' "$VERIFICATION_LOG"; then
      echo "public, and the release audit (Gate 7) passed before that"
      rc=0
    else
      echo "public although the release audit (Gate 7) has not passed"
    fi
  fi
  rm -f "$body"
  return "$rc"
}

# hello_fuzzer_runs
# Builds the toolchain smoke target with libFuzzer and ASan, runs it for
# 10 seconds and requires a clean exit, a "Done" line and rising coverage.
hello_fuzzer_runs() {
  refuse_root || return 1
  local dir="$ROOT/build/toolchain" log
  mkdir -p "$dir"
  log="$dir/hello_fuzzer.log"
  clang -g -O1 -Wall -Wextra -Werror -fsanitize=fuzzer,address \
    -o "$dir/hello_fuzzer" "$ROOT/tests/toolchain/hello_fuzzer.c" || return 1
  (cd "$dir" && ./hello_fuzzer -max_total_time=10 -seed=1) >"$log" 2>&1
  local rc=$?
  grep -E 'INITED|DONE|^Done' "$log"
  [[ "$rc" -eq 0 ]] || { echo "exit status $rc"; return 1; }
  grep -q '^Done [0-9]* runs' "$log" || return 1
  local c0 c1
  c0="$(grep -oP 'INITED cov: \K[0-9]+' "$log")"
  c1="$(grep -oP 'DONE +cov: \K[0-9]+' "$log")"
  echo "coverage INITED=$c0 DONE=$c1"
  [[ -n "$c0" && -n "$c1" && "$c1" -gt "$c0" ]]
}

# ---------------------------------------------------------------- gate 2

# Functions that prove frames get past Ethernet into every protocol under
# test. Gate 2 asks for the IPv4, TCP, UDP and DNS input functions. The rest
# show that ARP, ICMP, IPv6 and Neighbor Discovery are reached too, and
# dns_correct_response and tcp_receive that answers and data are accepted.
GATE2_FUNCTIONS=(
  src/netif/ethernet.c:ethernet_input
  src/core/ipv4/etharp.c:etharp_input
  src/core/ipv4/ip4.c:ip4_input
  src/core/ipv4/icmp.c:icmp_input
  src/core/tcp_in.c:tcp_input
  src/core/tcp_in.c:tcp_receive
  src/core/udp.c:udp_input
  src/core/dns.c:dns_recv
  src/core/dns.c:dns_correct_response
  src/core/ipv6/ip6.c:ip6_input
  src/core/ipv6/icmp6.c:icmp6_input
  src/core/ipv6/nd6.c:nd6_input
)

# Average speed of one fuzzing process the 60 s run must reach, taken from
# the exec/s that fork mode reports for each finished job. The first runs
# reached about 10000, so this only fails on a real slowdown.
GATE2_MIN_EXEC_PER_SEC=1000

# clean_build_no_warnings
# Builds every tree from empty build directories, with the test-only
# variants, and requires zero warnings in this repository's own code (which
# is compiled with -Werror anyway) and every expected binary.
clean_build_no_warnings() {
  refuse_root || return 1
  "$ROOT/scripts/build.sh" --clean --selftest || return 1
  local flavor log total own variant rc=0
  for flavor in "${FLAVORS[@]}"; do
    log="$ROOT/build/$flavor/build.log"
    total="$(grep -c 'warning:' "$log")"
    own="$(grep 'warning:' "$log" | grep -c -F "$ROOT/src/")"
    echo "$flavor: $total warning line(s) in total, $own in this repository's code"
    [[ "$own" -eq 0 ]] || rc=1
    for variant in fuzz_lwip repro_lwip cov_lwip selftest_norestore_cov; do
      [[ -x "$ROOT/build/$flavor/$variant" ]] || { echo "missing build/$flavor/$variant"; rc=1; }
    done
  done
  return "$rc"
}

# seeds_start_cleanly
# Every tree's fuzzer replays the seed corpus and exits normally.
seeds_start_cleanly() {
  refuse_root || return 1
  local flavor log rc=0
  for flavor in "${FLAVORS[@]}"; do
    log="$ROOT/build/$flavor/gate2-startup.log"
    if "$ROOT/build/$flavor/fuzz_lwip" -runs=0 -seed=1 "$ROOT/corpus/seed" >"$log" 2>&1 &&
      grep -q '^Done' "$log"; then
      echo "$flavor: $(grep -E 'INITED' "$log")"
    else
      echo "$flavor: failed, see $log"
      rc=1
    fi
  done
  return "$rc"
}

# msan_replays_clean
# Phase 2 asks for a MemorySanitizer build only where it is feasible. Here it
# is: lwIP and the harness are plain C, so every line of them is
# instrumented, and their calls into libc go through MSan's interceptors.
# For every tree this builds msan_lwip in its own directory and replays the
# seeds and the committed minimised corpus through it, which must end
# normally with no report. On a report it prints only where the private log
# is, since a report would be crash data.
msan_replays_clean() {
  refuse_root || return 1
  local flavor dir log inputs n rc=0
  for flavor in "${FLAVORS[@]}"; do
    dir="$ROOT/build/msan-$flavor"
    mkdir -p "$dir"
    if ! { CC=clang cmake -S "$ROOT" -B "$dir" -DLWIP_FLAVOR="$flavor" -DFUZZ_ENABLE_MSAN=ON &&
      cmake --build "$dir" -j "${JOBS:-$(nproc)}" --target msan_lwip; } >"$dir/build.log" 2>&1; then
      echo "$flavor: the MemorySanitizer build failed, see ${dir#"$ROOT"/}/build.log"
      rc=1
      continue
    fi
    inputs=("$ROOT/corpus/seed")
    if [[ -d "$ROOT/corpus/min/$flavor" ]]; then
      inputs+=("$ROOT/corpus/min/$flavor")
    fi
    n="$(find "${inputs[@]}" -type f | wc -l)"
    log="$dir/replay.log"
    if "$dir/msan_lwip" -runs=0 -seed=1 "${inputs[@]}" >"$log" 2>&1 && grep -q '^Done' "$log" &&
      ! grep -q 'MemorySanitizer' "$log"; then
      echo "$flavor: msan_lwip built with $(grep -c 'warning:' "$dir/build.log") warning line(s)" \
        "and replayed $n inputs (${inputs[*]#"$ROOT"/}) with no report"
    else
      echo "$flavor: the replay did not end cleanly, see ${log#"$ROOT"/} (not committed)"
      rc=1
    fi
  done
  return "$rc"
}

# fuzz_60s <flavor>
# Fuzzes for 60 seconds from the seed corpus and requires the run to reach
# its time budget, coverage to keep rising, and a healthy speed. It uses
# fork mode with -ignore_crashes, so that a crash does not end a check of
# the harness's health. Any crash goes to the run's artifacts directory for
# private triage. The check prints nothing from the fuzzer's own log and no
# crash count, because its output is committed to the verification log and
# crash data stays private until the issues are fixed.
fuzz_60s() {
  refuse_root || return 1
  local flavor="$1"
  local dir="$ROOT/build/$flavor/gate2-fuzz"
  rm -rf "$dir"
  mkdir -p "$dir/corpus" "$dir/artifacts"
  if ! "$ROOT/build/$flavor/fuzz_lwip" -fork=2 -ignore_crashes=1 -seed=1 -max_total_time=60 \
    -max_len=8192 -timeout=10 -rss_limit_mb=2048 -artifact_prefix="$dir/artifacts/" \
    "$dir/corpus" "$ROOT/corpus/seed" >"$dir/fuzz.log" 2>&1; then
    echo "the fork run did not end normally, see ${dir#"$ROOT"/}/fuzz.log (not committed)"
    return 1
  fi
  "$PYTHON" "$ROOT/tools/fuzzlog.py" check --min-exec-per-sec "$GATE2_MIN_EXEC_PER_SEC" "$dir/fuzz.log"
}

# seeds_reach_deep_code
# The coverage build shows hits in every function of GATE2_FUNCTIONS, on
# every tree, counted from the JSON export and from the raw profile.
seeds_reach_deep_code() {
  local flavor req=() f rc=0
  for f in "${GATE2_FUNCTIONS[@]}"; do
    req+=(--require "$f")
  done
  for flavor in "${FLAVORS[@]}"; do
    "$PYTHON" "$ROOT/tools/check_coverage.py" --flavor "$flavor" "${req[@]}" "$ROOT"/corpus/seed/*.bin || rc=1
  done
  return "$rc"
}

# determinism_holds
determinism_holds() {
  local flavor rc=0
  for flavor in "${FLAVORS[@]}"; do
    echo "== $flavor"
    "$PYTHON" "$ROOT/tools/check_determinism.py" --flavor "$flavor" "$ROOT"/corpus/seed/*.bin || rc=1
  done
  return "$rc"
}

# determinism_check_rejects_broken_harness
# The same check on the test-only build that skips the snapshot restore
# must fail, and fail because profiles differ, not for another reason.
determinism_check_rejects_broken_harness() {
  local out rc
  out="$("$PYTHON" "$ROOT/tools/check_determinism.py" --flavor master \
    --variant selftest_norestore_cov "$ROOT"/corpus/seed/*.bin 2>&1)"
  rc=$?
  echo "$out"
  echo "exit status $rc (expected 1)"
  [[ "$rc" -eq 1 ]] && grep -q 'FAIL: profiles differ' <<<"$out"
}

# ---------------------------------------------------------------- gate 3

# Protocol handlers the seed corpus must reach. Gate 2's set, plus the group
# membership, fragment reassembly, address configuration and service discovery
# parsers that the Phase 3 protocol seeds were written to exercise. Every path
# is relative to the lwIP tree and exists in all three trees.
GATE3_FUNCTIONS=(
  "${GATE2_FUNCTIONS[@]}"
  src/core/ipv4/igmp.c:igmp_input
  src/core/ipv6/mld6.c:mld6_input
  src/core/ipv4/ip4_frag.c:ip4_reass
  src/core/ipv6/ip6_frag.c:ip6_reass
  src/core/ipv4/dhcp.c:dhcp_recv
  src/core/ipv6/dhcp6.c:dhcp6_recv
  src/apps/mdns/mdns.c:mdns_recv
)

# seeds_parse_as_intended
# Every seed read back re-dissects with scapy into exactly the frame, layers
# and summary the manifest recorded, and the records tile the file. This runs
# offline and needs no build.
seeds_parse_as_intended() {
  "$PYTHON" "$ROOT/tools/check_seeds.py"
}

# seeds_reach_all_handlers
# The coverage build over the seed corpus alone shows hits in every targeted
# protocol handler, on every tree, counted two independent ways. The boot is
# excluded (--exclude-boot), so a handler only counts as reached when an
# input reached it, not when the boot before the first input happened to.
seeds_reach_all_handlers() {
  local flavor req=() f rc=0
  for f in "${GATE3_FUNCTIONS[@]}"; do
    req+=(--require "$f")
  done
  for flavor in "${FLAVORS[@]}"; do
    echo "== $flavor"
    "$PYTHON" "$ROOT/tools/check_coverage.py" --flavor "$flavor" --exclude-boot "${req[@]}" \
      "$ROOT"/corpus/seed/*.bin || rc=1
  done
  return "$rc"
}

# dictionary_loads
# libFuzzer parses corpus/lwip.dict on every tree with no malformed entry.
# -runs=0 does the parse and the boot snapshot, then runs no input.
dictionary_loads() {
  refuse_root || return 1
  local flavor out brc entries malformed rc=0
  for flavor in "${FLAVORS[@]}"; do
    out="$("$ROOT/build/$flavor/fuzz_lwip" -dict="$ROOT/corpus/lwip.dict" -runs=0 -seed=1 2>&1)"
    brc=$?
    entries="$(grep -oP 'Dictionary: \K[0-9]+' <<<"$out")"
    malformed="$(grep -ciE 'malformed|error in line|ParseDictionary' <<<"$out")"
    echo "$flavor: exit $brc, ${entries:-0} dictionary entries, $malformed malformed line(s)"
    [[ "$brc" -eq 0 && -n "$entries" && "$entries" -gt 0 && "$malformed" -eq 0 ]] || rc=1
  done
  return "$rc"
}

# ---------------------------------------------------------------- gate 4

# The committed record of the Phase 4 campaign holds aggregate numbers only,
# never crash inputs, counts or sites (those would hint at an unfixed bug).
# docs/fuzz-stats/phase4/<tree>.json is one tree's public statistics, and
# minimize-<tree>.json records the minimisation.
FUZZ_STATS_DIR="docs/fuzz-stats/phase4"
# The private triage record (crash signatures, reproducers, root causes) lives
# under .agent/, which is git-ignored, so it is never committed.
TRIAGE_RECORD=".agent/private-findings/triage-phase4.json"
TRIAGE_VERIFY_DETAILS=".agent/private-findings/triage-verify-last.txt"

# campaign_stats_logged
# Every tree's committed stats file holds the numbers Gate 4 asks for, each
# above zero: total executions, a speed, the final coverage (edges and
# edge-count features, measured by replaying the corpus) and the corpus size.
campaign_stats_logged() {
  local flavor f rc=0
  for flavor in "${FLAVORS[@]}"; do
    f="$ROOT/$FUZZ_STATS_DIR/$flavor.json"
    if [[ ! -s "$f" ]]; then
      echo "$flavor: missing $FUZZ_STATS_DIR/$flavor.json"
      rc=1
      continue
    fi
    "$PYTHON" - "$f" "$flavor" <<'PY' || rc=1
import json, sys
f, flavor = sys.argv[1], sys.argv[2]
d = json.load(open(f))
replay = d.get("final_coverage_replay") or {}
flat = {**d, "edges": replay.get("edges"), "edge_count_features": replay.get("edge_count_features")}
need = ["total_executions", "exec_per_sec_total_libfuzzer_clock",
        "edges", "edge_count_features", "corpus_new_files"]
missing = [k for k in need if not isinstance(flat.get(k), int) or flat[k] <= 0]
print(f"{flavor}: {flat['total_executions']:,} execs, "
      f"{flat['exec_per_sec_total_libfuzzer_clock']:,} exec/s (all jobs, libFuzzer clock), "
      f"{replay.get('edges')} edges, {replay.get('edge_count_features')} edge-count features, "
      f"{flat['corpus_new_files']} new corpus files")
if missing:
    print(f"{flavor}: missing or non-positive fields: {missing}")
    sys.exit(1)
if "crash" in json.dumps(d).lower():
    print(f"{flavor}: the committed stats mention crashes, which must stay private")
    sys.exit(1)
PY
  done
  return "$rc"
}

# min_corpus_preserves_coverage
# For each tree, tools/corpus_coverage.py verify re-checks the committed
# minimised corpus against its committed record: the merge that built it kept
# every edge and edge-count feature of the full input set, the corpus is
# smaller than that set, and measuring corpus/min/<tree> now gives exactly the
# recorded edge and edge-count feature sets (seeds add nothing). This needs no
# ephemeral campaign corpus, so it re-runs in a fresh clone.
min_corpus_preserves_coverage() {
  refuse_root || return 1
  local flavor rc=0
  for flavor in "${FLAVORS[@]}"; do
    local record="$ROOT/$FUZZ_STATS_DIR/minimize-$flavor.json"
    if [[ ! -s "$record" ]]; then
      echo "$flavor: missing $FUZZ_STATS_DIR/minimize-$flavor.json (run scripts/minimize.sh)"
      rc=1
      continue
    fi
    "$PYTHON" "$ROOT/tools/corpus_coverage.py" verify --flavor "$flavor" --record "$record" || rc=1
  done
  return "$rc"
}

# crashes_reproduce_twice
# Every crash the campaign found must pass the reproduce-twice rule. The
# evidence is private (crash inputs and sites are never committed), so the
# full check runs from the git-ignored triage record where it is present (this
# machine, and a clone with the private backup). In a bare clone from GitHub
# the record and the crash artifacts are both absent by design, and nothing
# about crashes is committed, so there is nothing to re-check and the gate says
# so instead of failing.
crashes_reproduce_twice() {
  refuse_root || return 1
  if [[ ! -s "$ROOT/$TRIAGE_RECORD" ]]; then
    echo "no private triage record at $TRIAGE_RECORD, and no crash data is committed:"
    echo "the reproduce-twice evidence is private (.agent/ is git-ignored) and is checked"
    echo "where that record is present, not in a bare clone."
    return 0
  fi
  # The counts and signatures go to a private file next to the record. The
  # check's own output, which is committed, says only whether it passed.
  "$PYTHON" "$ROOT/tools/triage.py" verify --record "$ROOT/$TRIAGE_RECORD" \
    --details "$ROOT/$TRIAGE_VERIFY_DETAILS"
}

# coverage_report_is_sensible
# Regenerate the coverage report over the minimised corpus and confirm the
# HTML for at least one file shows both covered and uncovered lines, as Gate 4
# requires. Also leaves docs/coverage.md current.
coverage_report_is_sensible() {
  refuse_root || return 1
  "$ROOT/scripts/coverage.sh" || return 1
  local f rc=1
  # llvm-cov marks executed lines with class 'covered-line' and never-run
  # lines with class 'uncovered-line'. One file with both proves the report
  # distinguishes them.
  f="$(find "$ROOT/out/coverage/master/html" -name 'dns.c.html' -print -quit 2>/dev/null)"
  if [[ -n "$f" ]]; then
    local cov unc
    # llvm-cov writes the whole file on one line, so count occurrences with
    # grep -o, not matching lines with grep -c.
    cov="$(grep -o "class='covered-line'" "$f" | wc -l)"
    unc="$(grep -o "class='uncovered-line'" "$f" | wc -l)"
    echo "dns.c HTML (${f#"$ROOT"/}): $cov covered line(s), $unc uncovered line(s)"
    [[ "$cov" -gt 0 && "$unc" -gt 0 ]] && rc=0
  fi
  [[ "$rc" -eq 0 ]] || echo "no HTML file with both covered and uncovered lines was found"
  return "$rc"
}

# selftest_passes
# The fault-injection self-test: the fuzzer with ASan catches a deliberate
# off-by-one in a copy of a DNS parsing routine, fast, and finds nothing in
# the clean copy.
selftest_passes() {
  "$ROOT/scripts/selftest.sh" --time 30
}

# ---------------------------------------------------------------- Phase 5

# The committed Phase 5 record holds aggregate coverage only, never crash
# data. trials.json is tools/trial_stats.py --json for the trial set, and
# docker-build.txt records a from-scratch image build (no crash data).
PHASE5_STATS_DIR="docs/fuzz-stats/phase5"
PHASE5_TRIALS="$PHASE5_STATS_DIR/trials.json"
PHASE5_DOCKER_RECORD="$PHASE5_STATS_DIR/docker-build.txt"
PHASE5_MUTATOR="$PHASE5_STATS_DIR/mutator.json"
PHASE5_DIFF="$PHASE5_STATS_DIR/differential.json"
PHASE5_CI_RECORD="$PHASE5_STATS_DIR/ci-test-branch.json"
PHASE5_SERIES="$PHASE5_STATS_DIR/coverage-series.json"
PHASE5_FIGURES=(docs/coverage-over-time.png docs/coverage-over-time-dark.png)

# trials_logged_with_spread
# The committed trial summary has at least three trials, and for every tree a
# median and a spread of the edges reached, and carries no crash data. Its
# fairness record, computed from every run's own statistics, shows equal
# budgets and identical seed corpora: one budget and job count for every
# trial of every tree, the same seed corpus, a distinct libFuzzer seed per
# trial, no early stop and no paused run.
trials_logged_with_spread() {
  if [[ ! -s "$ROOT/$PHASE5_TRIALS" ]]; then
    echo "no committed trial summary at $PHASE5_TRIALS. Run scripts/trials.sh,"
    echo "then tools/trial_stats.py --recompute --json $PHASE5_TRIALS."
    return 1
  fi
  "$PYTHON" - "$ROOT/$PHASE5_TRIALS" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
if "crash" in json.dumps(d).lower():
    print("the committed trial summary mentions crashes, which must stay private")
    sys.exit(1)
trees = d.get("trees", {})
if not trees:
    print("the trial summary has no trees")
    sys.exit(1)
rc = 0
for flavor, t in trees.items():
    e = t.get("edges", {})
    n = e.get("trials", 0)
    ok = (n >= 3 and isinstance(e.get("median"), (int, float)) and e.get("stdev") is not None
          and isinstance(e.get("min"), int) and isinstance(e.get("max"), int))
    print(f"{flavor}: {n} trial(s), median {e.get('median')} edges, "
          f"range {e.get('min')}..{e.get('max')}, stdev {e.get('stdev')}")
    if not ok:
        print(f"{flavor}: needs at least 3 trials with a median and a spread")
        rc = 1
    f = t.get("fairness")
    if not f:
        print(f"{flavor}: no fairness record, rerun tools/trial_stats.py")
        rc = 1
        continue
    checks = ("equal_budgets", "same_seed_corpus", "distinct_libfuzzer_seeds",
              "no_early_stop", "no_pause")
    failed = [k for k in checks if f.get(k) is not True]
    print(f"{flavor}: budget {f.get('budget_seconds')} s, jobs {f.get('jobs')}, "
          f"median executions {f.get('total_executions', {}).get('median')}, "
          f"longest heartbeat gap {f.get('longest_heartbeat_gap_seconds')} s")
    if failed:
        print(f"{flavor}: trials not comparable, failed: {', '.join(failed)}")
        rc = 1
budgets = {(tuple(t.get("fairness", {}).get("budget_seconds", [])),
            tuple(t.get("fairness", {}).get("jobs", []))) for t in trees.values()}
if len(budgets) != 1:
    print(f"the trees ran with different budgets or job counts: {sorted(budgets)}")
    rc = 1
print(f"trial set {d.get('name')}, {d.get('trial_count')} trial(s)")
sys.exit(rc)
PY
}

# trial_numbers_recompute
# The per-trial numbers are computed a second time (Gate 5). When the raw
# trial directories are present (out/fuzz is git-ignored) they are measured
# again live. Otherwise the committed summary must record that recompute with
# every trial confirmed.
trial_numbers_recompute() {
  if [[ ! -s "$ROOT/$PHASE5_TRIALS" ]]; then
    echo "no committed trial summary at $PHASE5_TRIALS"
    return 1
  fi
  local name
  name="$("$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' \
    "$ROOT/$PHASE5_TRIALS")"
  if [[ -d "$ROOT/out/fuzz/$name-t1" ]]; then
    refuse_root || return 1
    echo "raw trials present, measuring again live"
    "$PYTHON" "$ROOT/tools/trial_stats.py" --name "$name" --recompute >/dev/null || return 1
    echo "live recompute matched the recorded numbers"
    return 0
  fi
  "$PYTHON" - "$ROOT/$PHASE5_TRIALS" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
rc = 0
for flavor, t in d.get("trees", {}).items():
    rec = t.get("recompute")
    if not rec:
        print(f"{flavor}: the summary has no recompute record (make it with --recompute)")
        rc = 1
        continue
    bad = [line for line in rec if "MISMATCH" in line or "ok" not in line]
    print(f"{flavor}: {len(rec)} trial(s) recomputed, {len(bad)} mismatch(es)")
    if bad:
        rc = 1
sys.exit(rc)
PY
}

# ci_built_the_image
# The CI workflow's build-and-test job runs docker build --no-cache on every
# push. Its newest successful run on main whose commit is in the history of
# HEAD must be at a commit from which only documentation (docs/ and Markdown
# files, which no build step reads) has changed in the working tree, so that
# it built what this tree would build.
ci_built_the_image() {
  local runs id sha job changed
  runs="$(cd "$ROOT" && gh run list --workflow ci.yml --branch main --limit 40 \
    --json databaseId,headSha,status --jq '.[] | select(.status == "completed") | "\(.databaseId) \(.headSha)"' \
    2>/dev/null)" || {
    echo "gh cannot list the CI runs here"
    return 1
  }
  while read -r id sha; do
    [[ -n "$id" ]] || continue
    git -C "$ROOT" merge-base --is-ancestor "$sha" HEAD 2>/dev/null || continue
    job="$(cd "$ROOT" && gh run view "$id" --json jobs \
      --jq '.jobs[] | select(.name == "build-and-test") | .conclusion' 2>/dev/null)"
    [[ "$job" == success ]] || continue
    changed="$(git -C "$ROOT" diff --name-only "$sha" -- . ':(exclude)docs' ':(exclude)*.md')"
    if [[ -n "$changed" ]]; then
      echo "the newest successful image build in CI, run $id at ${sha:0:7}, predates changes to: $(tr '\n' ' ' <<<"$changed")"
      return 1
    fi
    echo "CI run $id at ${sha:0:7} built the image with docker build --no-cache, and only documentation changed since"
    return 0
  done <<<"$runs"
  echo "no CI run on main in the history of HEAD built the image successfully"
  return 1
}

# docker_build_from_scratch
# A from-scratch image build. When a docker daemon is reachable it runs the
# real --no-cache build. Otherwise it shows the committed record of a
# from-scratch build on a laptop, which proves the build at the record's
# commit, and requires CI to have built the image from the current build
# inputs (ci_built_the_image). GATE5_SKIP_DOCKER=1 skips the live build while
# developing the other checks.
docker_build_from_scratch() {
  if command -v docker >/dev/null 2>&1 && ! docker info >/dev/null 2>&1; then
    echo "the docker command is installed but no docker daemon answers here"
  fi
  if docker info >/dev/null 2>&1 && [[ "${GATE5_SKIP_DOCKER:-}" != 1 ]]; then
    echo "building the image from scratch (docker build --no-cache)"
    docker build --no-cache -f "$ROOT/oss-fuzz/Dockerfile" -t lwip-fuzz-gate "$ROOT" || return 1
    echo "docker build --no-cache succeeded"
    return 0
  fi
  if [[ ! -s "$ROOT/$PHASE5_DOCKER_RECORD" ]]; then
    echo "docker is not available and there is no build record at $PHASE5_DOCKER_RECORD"
    return 1
  fi
  echo "docker not run here, using the committed build record:"
  sed 's/^/  /' "$ROOT/$PHASE5_DOCKER_RECORD"
  ci_built_the_image
}

# same_pixels A.png B.png
# Whether two images have the same size and the same value in every pixel.
same_pixels() {
  "$PYTHON" - "$1" "$2" <<'PY'
import sys
from PIL import Image
a, b = (Image.open(path).convert("RGBA") for path in sys.argv[1:3])
sys.exit(0 if a.size == b.size and a.tobytes() == b.tobytes() else 1)
PY
}

# figures_redraw
# The coverage-over-time figures come from heartbeat logs, which are not
# committed. tools/plot_coverage.py saved the points it read from them in a
# committed series file, and the figures in the repository must be pixel for
# pixel what that file draws, in the light and the dark theme. Pixels rather
# than bytes, because the PNG encoder comes from Pillow, whose version is not
# pinned and may compress the same image differently. The tool prints the
# median each panel ends on, so the numbers the figure labels are in this log
# too. The series of every tree must have as many trials as the trial
# summary.
figures_redraw() {
  if [[ ! -s "$ROOT/$PHASE5_SERIES" ]]; then
    echo "no committed series at $PHASE5_SERIES"
    return 1
  fi
  "$PYTHON" - "$ROOT/$PHASE5_SERIES" "$ROOT/$PHASE5_TRIALS" <<'PY' || return 1
import json, sys
series = json.load(open(sys.argv[1]))["trees"]
trials = json.load(open(sys.argv[2]))["trees"]
bad = [f for f in trials if len(series.get(f, [])) != trials[f]["edges"]["trials"]]
for f in bad:
    print(f"{f}: {len(series.get(f, []))} runs in the series, {trials[f]['edges']['trials']} in the trial summary")
sys.exit(1 if bad else 0)
PY
  local tmp theme figure rc=0
  tmp="$(mktemp -d)"
  for figure in "${PHASE5_FIGURES[@]}"; do
    theme=light
    [[ "$figure" == *-dark.png ]] && theme=dark
    if ! "$PYTHON" "$ROOT/tools/plot_coverage.py" --from-series "$ROOT/$PHASE5_SERIES" \
        --theme "$theme" --out "$tmp/$theme.png" | sed "s|$tmp/|<temporary>/|"; then
      rc=1
    elif same_pixels "$tmp/$theme.png" "$ROOT/$figure"; then
      echo "$figure is pixel for pixel what the series draws in the $theme theme"
    else
      echo "$figure differs from what the series draws in the $theme theme"
      rc=1
    fi
  done
  rm -rf "$tmp"
  return "$rc"
}

# differential_report_computed_twice
# The committed differential coverage of NXP's own changes read every number
# two ways (llvm-cov's LCOV export against llvm-cov show for the lines and
# against the JSON export for the functions) and found them equal, measured
# every tree in at least 3 trials as well as over the merged corpus, and
# carries no crash data. Its totals and per-trial statistics are recomputed
# here from its own per-file and per-trial values.
differential_report_computed_twice() {
  if [[ ! -s "$ROOT/$PHASE5_DIFF" ]]; then
    echo "no committed differential coverage report at $PHASE5_DIFF"
    return 1
  fi
  "$PYTHON" "$ROOT/tools/diff_coverage.py" --check "$ROOT/$PHASE5_DIFF"
}

# mutator_matches_lwip
# The structure-aware option, fuzz_lwip_igmp, repairs IGMP checksums after
# seven mutations in eight. tools/check_mutator.py checks the repair against
# lwIP's own checksum test in all 16 pbuf chain layouts (lwIP is the oracle)
# and runs a sanitizer stress test of the repair on its own.
mutator_matches_lwip() {
  refuse_root || return 1
  "$PYTHON" "$ROOT/tools/check_mutator.py" --tree master
}

# mutator_comparison_recomputes
# The committed comparison of the plain fuzzer with fuzz_lwip_igmp has at
# least 3 trials per arm with equal budgets and identical seeds (its checks
# say so), carries no crash data, and its numbers are computed twice: every
# statistic is recomputed from the per-trial values, and when the raw trials
# are present every per-trial value is measured again from the corpora.
mutator_comparison_recomputes() {
  if [[ ! -s "$ROOT/$PHASE5_MUTATOR" ]]; then
    echo "no committed mutator comparison at $PHASE5_MUTATOR"
    return 1
  fi
  if grep -qi crash "$ROOT/$PHASE5_MUTATOR"; then
    echo "the mutator comparison mentions crashes, which must stay private"
    return 1
  fi
  "$PYTHON" "$ROOT/tools/compare_trials.py" --check "$ROOT/$PHASE5_MUTATOR" || return 1
  local args
  args="$("$PYTHON" - "$ROOT/$PHASE5_MUTATOR" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
focus = [k for k in d["metrics"] if k != "lines_total"]
print(" ".join([d["tree"], d["baseline"]["name"], d["treatment"]["name"], *focus]))
PY
)" || return 1
  local tree baseline treatment rest focus=()
  read -r tree baseline treatment rest <<<"$args"
  read -r -a focus <<<"${rest:-}"
  if [[ ! -d "$ROOT/out/fuzz/$baseline-t1" || ! -d "$ROOT/out/fuzz/$treatment-t1" ]]; then
    echo "raw trials not present here, the committed per-trial values were checked above"
    return 0
  fi
  refuse_root || return 1
  echo "raw trials present, measuring every trial again"
  local again="$ROOT/build/scratch/mutator-recompute.json" fargs=()
  mkdir -p "$ROOT/build/scratch"
  for f in "${focus[@]}"; do
    fargs+=(--focus "$f")
  done
  "$PYTHON" "$ROOT/tools/compare_trials.py" --tree "$tree" --baseline "$baseline" \
    --treatment "$treatment" "${fargs[@]}" --json "$again" >/dev/null || return 1
  "$PYTHON" - "$ROOT/$PHASE5_MUTATOR" "$again" <<'PY'
import json, sys
old, new = (json.load(open(p)) for p in sys.argv[1:3])
rc = 0
for arm in ("baseline", "treatment"):
    a = [(t["trial"], t["lines_total"], {k: v["lines"] for k, v in t["focus"].items()}) for t in old[arm]["trials"]]
    b = [(t["trial"], t["lines_total"], {k: v["lines"] for k, v in t["focus"].items()}) for t in new[arm]["trials"]]
    same = a == b
    print(f"{arm}: {len(b)} trial(s) measured again, {'identical' if same else 'DIFFERENT'}")
    rc |= 0 if same else 1
sys.exit(rc)
PY
}

# ci_passed_on_test_branch
# The CI workflow passed on a test branch before it was merged (Gate 5),
# its scheduled fuzz job included. The committed record names the run. The
# check confirms that the run was on a branch other than main and that every
# job succeeded, then that the tested commit is in the history of HEAD and
# that the workflow has not changed since, so a changed workflow needs a new
# test-branch run and record. Where gh can reach GitHub it also fetches the
# run again and compares it with the record.
ci_passed_on_test_branch() {
  local record="$ROOT/$PHASE5_CI_RECORD" summary sha id expected live
  if [[ ! -s "$record" ]]; then
    echo "no committed record of the test-branch CI run at $PHASE5_CI_RECORD"
    return 1
  fi
  summary="$("$PYTHON" - "$record" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
jobs = {j["name"]: j["conclusion"] for j in r["jobs"]}
ok = (r["conclusion"] == "success" and r["headBranch"] != "main" and jobs
      and all(c == "success" for c in jobs.values()) and "scheduled-fuzz" in jobs)
print(r["headSha"] if ok else "-", r["id"],
      " ".join([r["conclusion"], r["headBranch"], r["headSha"]]
               + [f"{n}={c}" for n, c in sorted(jobs.items())]))
PY
)" || return 1
  read -r sha id expected <<<"$summary"
  echo "recorded run $id: $expected"
  if [[ "$sha" == - ]]; then
    echo "the recorded run did not pass on a test branch with every job, scheduled-fuzz included"
    return 1
  fi
  if ! git -C "$ROOT" merge-base --is-ancestor "$sha" HEAD; then
    echo "the tested commit $sha is not in the history of HEAD"
    return 1
  fi
  if ! git -C "$ROOT" diff --quiet "$sha" HEAD -- .github/workflows/ci.yml; then
    echo "the workflow changed after the tested commit $sha, so it needs a new test-branch run"
    return 1
  fi
  echo "the tested commit ${sha:0:7} is in the history of HEAD and the workflow is unchanged since"
  if command -v gh >/dev/null 2>&1 &&
    live="$(cd "$ROOT" && gh run view "$id" --json conclusion,headBranch,headSha,jobs \
      --jq '[.conclusion, .headBranch, .headSha] + ([.jobs[] | .name + "=" + .conclusion] | sort) | join(" ")' 2>/dev/null)"; then
    if [[ "$live" != "$expected" ]]; then
      echo "GitHub now reports run $id as: $live"
      return 1
    fi
    echo "fetched run $id from GitHub again, and it matches the record"
  else
    echo "gh cannot reach GitHub here, so the run was not fetched again"
  fi
}

# ci_workflow_has_schedule
# The CI workflow exists and has a scheduled job that fuzzes, so fuzzing
# continues without anyone starting it. Whether the workflow passed on a test
# branch is checked by ci_passed_on_test_branch.
ci_workflow_has_schedule() {
  local dir="$ROOT/.github/workflows" rc=0
  if [[ ! -d "$dir" ]] || ! ls "$dir"/*.y*ml >/dev/null 2>&1; then
    echo "no workflow files under .github/workflows"
    return 1
  fi
  grep -rqE '^[[:space:]]*schedule:' "$dir" || { echo "no scheduled job in any workflow"; rc=1; }
  grep -rqiE 'selftest|fuzz' "$dir" || { echo "no workflow runs the selftest or a fuzz job"; rc=1; }
  if [[ "$rc" -eq 0 ]]; then
    echo "workflows with a scheduled fuzz job:" "$(find "$dir" -name '*.y*ml' -printf '%f ')"
  fi
  return "$rc"
}

# ---------------------------------------------------------------- Phase 6

# The documents whose numbers must all be in docs/VERIFICATION.md.
PHASE6_DOCUMENTS=(README.md docs/writeup.md docs/talk.md)
# The workflow that checks links from GitHub's runners (see links_resolve).
PHASE6_LINK_WORKFLOW="links.yml"

# style_clean_everywhere
# The style grep of the project, on every Markdown file, the verification
# log included: no en dash, no em dash, no semicolon.
style_clean_everywhere() {
  local files=()
  mapfile -t files < <(prose_files)
  style_check "${files[@]}" || return 1
  echo "${#files[@]} Markdown files, no en dash, em dash or semicolon in any of them"
}

# links_resolve
# Every link in every Markdown file resolves (tools/check_links.py). A host
# this machine cannot reach at all is looked up in the newest successful run
# of the link workflow on main, which checks every link from GitHub's
# runners, and that run must have seen the link.
links_resolve() {
  local files=()
  mapfile -t files < <(prose_files)
  "$PYTHON" "$ROOT/tools/check_links.py" --ci-workflow "$PHASE6_LINK_WORKFLOW" "${files[@]}"
}

# numbers_in_the_log
# Every number in the README, the write-up and the talk is in the newest
# PASS entry of some gate in docs/VERIFICATION.md (tools/check_numbers.py).
numbers_in_the_log() {
  local docs=() d
  for d in "${PHASE6_DOCUMENTS[@]}"; do
    docs+=("$ROOT/$d")
  done
  "$PYTHON" "$ROOT/tools/check_numbers.py" "${docs[@]}"
}

# repo_check <name>
# One of the repository checks of tools/check_repo.py.
repo_check() {
  "$PYTHON" "$ROOT/tools/check_repo.py" "$1"
}

# ---------------------------------------------------------------- gates

gate_0() {
  check "scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork" scope_has_sources
  check "every link in scope.md resolves" "$ROOT/scripts/check_links.sh" "$ROOT/docs/scope.md"
  check "upstream lwIP is at the pinned commit" pinned_head_matches lwip-upstream "$LWIP_UPSTREAM_COMMIT"
  check "upstream lwIP master is at the pinned commit" pinned_head_matches lwip-master "$LWIP_MASTER_COMMIT"
  check "NXP lwIP is at the pinned commit" pinned_head_matches lwip-nxp "$LWIP_NXP_COMMIT"
  check ".agent/ is git-ignored" ignored .agent/
  check "CLAUDE.md is git-ignored" ignored CLAUDE.md
  check "skeleton is pushed to origin/main" remote_has_head
  check "GitHub repo is not public before the release audit has passed" repo_not_public_before_release
}

gate_1() {
  check "every required tool prints its version (docs/environment.md)" "$ROOT/scripts/env_report.sh"
  check "hello-world libFuzzer target builds and runs 10 s cleanly" hello_fuzzer_runs
}

gate_2() {
  check "clean build of all trees, zero warnings in own code" clean_build_no_warnings
  check "every option that lwipopts.h sets exists in the pinned trees" "$ROOT/scripts/check_lwipopts.sh"
  check "every tree's fuzzer replays the seeds and exits normally" seeds_start_cleanly
  check "the MemorySanitizer build replays the seeds and the minimised corpus with no report" msan_replays_clean
  check "60 s fuzz run on master: no startup crash, coverage rising, healthy speed" fuzz_60s master
  check "seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)" seeds_reach_deep_code
  check "every seed gives identical coverage in every position and process" determinism_holds
  check "determinism check rejects a build that skips the restore" determinism_check_rejects_broken_harness
}

gate_3() {
  check "every seed parses as the intended packet when read back with scapy" seeds_parse_as_intended
  check "seeds reach every targeted protocol handler on every tree (coverage build)" seeds_reach_all_handlers
  check "the libFuzzer dictionary loads without warnings on every tree" dictionary_loads
}

gate_4() {
  check "the campaign's fuzz statistics are logged for every tree" campaign_stats_logged
  check "the minimised corpus loses no coverage and is minimal on every tree" min_corpus_preserves_coverage
  check "every crash the campaign found reproduces twice on a fresh build" crashes_reproduce_twice
  check "the coverage report regenerates and the HTML shows covered and uncovered lines" coverage_report_is_sensible
  check "the fault-injection self-test catches the injected bug and clears the clean build" selftest_passes
}

gate_5() {
  check "at least 3 trials per tree, with the spread logged and no crash data" trials_logged_with_spread
  check "the per-trial coverage recomputes to the same numbers" trial_numbers_recompute
  check "the coverage figures are exactly what the committed series of the trials draws" figures_redraw
  check "the IGMP checksum repair of the custom mutator matches lwIP's own test" mutator_matches_lwip
  check "the mutator comparison has 3+ fair trials per arm and its numbers recompute" mutator_comparison_recomputes
  check "the differential coverage of NXP's changes is computed twice, over at least 3 trials" \
    differential_report_computed_twice
  check "docker build --no-cache builds the harness from scratch" docker_build_from_scratch
  check "the CI workflow has a scheduled fuzz job" ci_workflow_has_schedule
  check "the CI workflow, scheduled job included, passed on a test branch before the merge" \
    ci_passed_on_test_branch
}

gate_6() {
  check "the style grep finds no dash and no semicolon in any Markdown file" style_clean_everywhere
  check "every link in every Markdown file resolves" links_resolve
  check "git log -p holds no token, password or private key" repo_check secrets
  check "no file in any branch is larger than 5 MB" repo_check sizes
  check "the MIT licence and the third-party licence notices are present" repo_check licences
  check "every number in the README, the write-up and the talk is in VERIFICATION.md" numbers_in_the_log
  check "the repository has the layout Phase 6 asks for" repo_check layout
  check "the README, the write-up and the talk have every part Phase 6 asks for" repo_check documents
  check "no committed document or data file carries crash data" repo_check crash-data
}

# ---------------------------------------------------------------- Phase 7

# The final audit runs in a fresh clone of origin/main, so that it shows what
# someone who clones the repository gets, not what this working copy happens
# to hold. The clone lives under build/, which git ignores, and is made again
# on every run. The output of each step goes to a file in the clone's out/
# folder, which is never committed. Only lines without crash data reach the
# log: the fuzz script's own output, which names libFuzzer's exit status, is
# not shown, and of each gate run in the clone only its result line is.
PHASE7_CLONE="build/release-clone"
PHASE7_LOGS="$PHASE7_CLONE/out/release-logs"

# release_clone_matches_head
# A fresh clone of origin/main must be this very commit, so that the commit
# line of the entry names what the other checks tested. The working copy may
# differ from it only in docs/VERIFICATION.md, which this gate writes.
release_clone_matches_head() {
  refuse_root || return 1
  local url head clone_head dirty
  url="$(git -C "$ROOT" remote get-url origin)" || return 1
  head="$(git -C "$ROOT" rev-parse HEAD)"
  dirty="$(git -C "$ROOT" status --porcelain -- . ':(exclude)docs/VERIFICATION.md')"
  if [[ -n "$dirty" ]]; then
    echo "the working copy has changes that are not committed, commit and push them first:"
    echo "$dirty"
    return 1
  fi
  rm -rf "${ROOT:?}/$PHASE7_CLONE"
  mkdir -p "$(dirname "$ROOT/$PHASE7_CLONE")"
  git clone -q --branch main "$url" "$ROOT/$PHASE7_CLONE" || return 1
  mkdir -p "$ROOT/$PHASE7_LOGS"
  clone_head="$(git -C "$ROOT/$PHASE7_CLONE" rev-parse HEAD)"
  if [[ "$clone_head" != "$head" ]]; then
    echo "origin/main is at ${clone_head:0:7} and this working copy at ${head:0:7}, push first"
    return 1
  fi
  echo "cloned $url, branch main, at ${clone_head:0:7}, the commit of this working copy"
}

# release_history_has_no_attribution
# No commit on any branch of the fresh clone, which holds every branch of the
# GitHub repository, carries a Co-Authored-By, Claude-Session or generated-by
# line. Can writes any statement on AI use himself.
release_history_has_no_attribution() {
  local clone="$ROOT/$PHASE7_CLONE" found commits
  if [[ ! -d "$clone/.git" ]]; then
    echo "there is no fresh clone, see the first check of this gate"
    return 1
  fi
  commits="$(git -C "$clone" rev-list --all | wc -l)"
  found="$(git -C "$clone" log --all -i -E --grep='^(co-authored-by|claude-session):' \
    --grep='generated with \[?claude' --format='%h %s (%D)')"
  if [[ -n "$found" ]]; then
    echo "commits with an attribution line, on these branches of GitHub:"
    echo "$found"
    return 1
  fi
  echo "$commits commits on $(git -C "$clone" branch -r | grep -vc ' -> ') branch(es) of GitHub, none with an attribution line"
}

# in_release_clone <log name> <command...>
# Runs a command at the root of the fresh clone with its output in a log
# file there. Fails when the clone is missing.
in_release_clone() {
  local name="$1"
  shift
  if [[ ! -d "$ROOT/$PHASE7_CLONE/.git" ]]; then
    echo "there is no fresh clone, see the first check of this gate"
    return 1
  fi
  (cd "$ROOT/$PHASE7_CLONE" && "$@") >"$ROOT/$PHASE7_LOGS/$name.log" 2>&1
}

# release_build
# The README's steps without Docker: fetch the pinned trees, then build the
# fuzzer, the IGMP variant, the reproducer and the coverage build of each.
release_build() {
  refuse_root || return 1
  local rc=0 flavor f
  in_release_clone fetch scripts/fetch_third_party.sh || {
    tail -n 5 "$ROOT/$PHASE7_LOGS/fetch.log"
    return 1
  }
  in_release_clone build scripts/build.sh || rc=1
  tail -n 5 "$ROOT/$PHASE7_LOGS/build.log"
  for flavor in "${FLAVORS[@]}"; do
    for f in fuzz_lwip fuzz_lwip_igmp repro_lwip cov_lwip; do
      if [[ ! -x "$ROOT/$PHASE7_CLONE/build/$flavor/$f" ]]; then
        echo "missing build/$flavor/$f in the fresh clone"
        rc=1
      fi
    done
  done
  [[ "$rc" -eq 0 ]] && echo "all ${#FLAVORS[@]} trees built: fuzz_lwip, fuzz_lwip_igmp, repro_lwip and cov_lwip of each"
  return "$rc"
}

# release_selftest
# The fault-injection self-test, run from the fresh clone.
release_selftest() {
  refuse_root || return 1
  local rc=0
  in_release_clone selftest scripts/selftest.sh || rc=1
  tail -n 3 "$ROOT/$PHASE7_LOGS/selftest.log"
  return "$rc"
}

# release_smoke_fuzz
# A 60-second run of the fuzz script on master from the seeds, as the README
# shows it, judged by the same health check as Gate 2's fuzz run.
release_smoke_fuzz() {
  refuse_root || return 1
  if ! in_release_clone smoke scripts/fuzz.sh --seeds-only --time 60 --jobs 2 \
      --name release-smoke --foreground master; then
    echo "scripts/fuzz.sh did not finish normally, see $PHASE7_LOGS/smoke.log (not committed)"
    return 1
  fi
  "$PYTHON" "$ROOT/$PHASE7_CLONE/tools/fuzzlog.py" check --min-exec-per-sec "$GATE2_MIN_EXEC_PER_SEC" \
    "$ROOT/$PHASE7_CLONE/out/fuzz/release-smoke/master/fuzz.log"
}

# release_coverage
# The llvm-cov reports of every tree, regenerated from the fresh clone.
release_coverage() {
  refuse_root || return 1
  local rc=0
  in_release_clone coverage scripts/coverage.sh || rc=1
  grep -E 'lines [0-9]+/[0-9]+' "$ROOT/$PHASE7_LOGS/coverage.log" | tail -n 6
  return "$rc"
}

# release_gates
# Gates 0 to 6 run in the fresh clone, one after another, as verify_all.sh
# would run them there. Gate 7 itself is left out, so that it never clones
# into its own clone.
release_gates() {
  refuse_root || return 1
  local n rc=0
  for ((n = 0; n <= 6; n++)); do
    in_release_clone "gate-$n" scripts/gate.sh "$n" || rc=1
    grep -E '^=== Gate [0-9]+: (PASS|FAIL) ===$' "$ROOT/$PHASE7_LOGS/gate-$n.log" || {
      echo "Gate $n printed no result"
      rc=1
    }
  done
  return "$rc"
}

# ci_passed_on_head
# The CI workflow ran on this very commit and its lint and build-and-test
# jobs passed.
ci_passed_on_head() {
  local head id jobs
  head="$(git -C "$ROOT" rev-parse HEAD)"
  id="$(cd "$ROOT" && gh run list --workflow ci.yml --commit "$head" --limit 10 \
    --json databaseId,status --jq '[.[] | select(.status == "completed")][0].databaseId // empty' \
    2>/dev/null)" || {
    echo "gh cannot list the CI runs here"
    return 1
  }
  if [[ -z "$id" ]]; then
    echo "no completed CI run at ${head:0:7} yet, rerun this gate when CI has finished"
    return 1
  fi
  jobs="$(cd "$ROOT" && gh run view "$id" --json jobs --jq '.jobs[] | "\(.name)=\(.conclusion)"' 2>/dev/null)"
  echo "CI run $id at ${head:0:7}: $(tr '\n' ' ' <<<"$jobs")"
  grep -qx 'lint=success' <<<"$jobs" && grep -qx 'build-and-test=success' <<<"$jobs"
}

# oss_fuzz_build_passed
# The OSS-Fuzz build workflow built every sanitizer build in OSS-Fuzz's own
# builder image and every one passed OSS-Fuzz's own build checks. Its newest
# completed run on main in the history of HEAD must have passed, at a commit
# from which none of the paths the workflow watches has changed, so that it
# checked what this tree builds.
PHASE7_OSS_FUZZ_WORKFLOW="oss-fuzz.yml"
oss_fuzz_build_passed() {
  local wf="$ROOT/.github/workflows/$PHASE7_OSS_FUZZ_WORKFLOW" runs id sha conclusion changed
  local -a watched=()
  if [[ ! -f "$wf" ]]; then
    echo "there is no workflow $PHASE7_OSS_FUZZ_WORKFLOW"
    return 1
  fi
  mapfile -t watched < <(sed -n "/^    paths:/,/^  [a-z]/s/^ *- '\(.*\)'\$/:(glob)\1/p" "$wf")
  if [[ "${#watched[@]}" -eq 0 ]]; then
    echo "$PHASE7_OSS_FUZZ_WORKFLOW lists no paths under on.push.paths"
    return 1
  fi
  runs="$(cd "$ROOT" && gh run list --workflow "$PHASE7_OSS_FUZZ_WORKFLOW" --branch main --limit 20 \
    --json databaseId,headSha,status,conclusion \
    --jq '.[] | select(.status == "completed") | "\(.databaseId) \(.headSha) \(.conclusion)"' \
    2>/dev/null)" || {
    echo "gh cannot list the runs of $PHASE7_OSS_FUZZ_WORKFLOW here"
    return 1
  }
  while read -r id sha conclusion; do
    [[ -n "$id" ]] || continue
    git -C "$ROOT" merge-base --is-ancestor "$sha" HEAD 2>/dev/null || continue
    if [[ "$conclusion" != success ]]; then
      echo "the newest completed run in the history of HEAD, $id at ${sha:0:7}, ended with: $conclusion"
      return 1
    fi
    changed="$(git -C "$ROOT" diff --name-only "$sha" -- "${watched[@]}")"
    if [[ -n "$changed" ]]; then
      echo "the newest run, $id at ${sha:0:7}, predates changes to: $(tr '\n' ' ' <<<"$changed")"
      return 1
    fi
    echo "run $id at ${sha:0:7} passed, and none of the ${#watched[@]} watched paths changed since:"
    (cd "$ROOT" && gh run view "$id" --json jobs --jq '.jobs[] | "  \(.name): \(.conclusion)"' 2>/dev/null)
    return 0
  done <<<"$runs"
  echo "no completed run of $PHASE7_OSS_FUZZ_WORKFLOW on main is in the history of HEAD"
  return 1
}

gate_7() {
  check "a fresh clone of origin/main is this commit" release_clone_matches_head
  check "no commit on any branch of GitHub carries an attribution line" release_history_has_no_attribution
  check "the fresh clone fetches the pinned trees and builds every tree" release_build
  check "the fault-injection self-test passes in the fresh clone" release_selftest
  check "a 60 s smoke fuzz of master from the fresh clone runs normally" release_smoke_fuzz
  check "the coverage reports of every tree regenerate in the fresh clone" release_coverage
  check "Gates 0 to 6 pass in the fresh clone" release_gates
  check "CI passed on this commit" ci_passed_on_head
  check "OSS-Fuzz's builder image builds every sanitizer build, and OSS-Fuzz's build checks pass" \
    oss_fuzz_build_passed
}

# ---------------------------------------------------------------- main

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <gate number>" >&2
  exit 2
fi
if ! declare -F "gate_$1" >/dev/null; then
  echo "unknown gate: $1" >&2
  exit 2
fi

gate_begin "$1"
"gate_$1"
gate_end
