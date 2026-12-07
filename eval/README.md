# Evaluation: engines, harnesses and the IGMP mutator

This directory holds the controlled comparison behind the project's
journal paper. It runs repeated, equal-length fuzzing trials of several
configurations, measures the source coverage of every trial over time with
one independent coverage build per harness, and tests the differences with
the statistics that Klees et al. (CCS 2018) recommend. Everything below was
written down before the main run started, so the comparisons and the rules
for valid trials are fixed in advance.

The files:

| File | What it does |
|------|--------------|
| `Dockerfile` | the image every trial runs in: clang 18.1.3, AFL++ v5.03c, the pinned lwIP trees, all binaries |
| `build.sh` | builds every binary of every arm, then writes `build/eval/manifest.json` |
| `manifest.py` | the sha256 of each binary, what it was built with, and the tool versions |
| `matrix.py` | the arms and arm sets, defined once for all the scripts |
| `run.py` | the trial scheduler: one CPU per trial, randomised order, validity rules |
| `measure.py` | replays each trial's inputs through a coverage build, at fixed time points |
| `stats.py` | per-arm summaries and the planned tests, `--check` recomputes a record |
| `export.py` | a measured campaign's numbers as small files with checksums, for the write-up, no crash counts |
| `report.py` | execution rates, difference bounds, robustness checks and the seeds' coverage, from an export |
| `replay_check.py` | how the inputs of one trial of lwIP's harness ended in the coverage replay, counts only |
| `figures.py` | the coverage figures of a measured campaign (PDF and PNG), from an export, with their numbers |
| `verify_stats.py` | checks `stats.py` against SciPy and statsmodels |
| `check_replay_clock.py` | checks the replay clock of lwIP's coverage build against real pauses |
| `scan_replay_clock.py` | prints where the lines of lwIP's seeds change as the replay clock's jump grows |
| `uh/` | the compiler wrapper, two stubs and the replay clock for building lwIP's own harness |

## Questions

* **RQ1.** Does our harness with libFuzzer reach more of lwIP than lwIP's
  own fuzz harness with AFL++, each run the way it is meant to be run?
* **RQ2.** How much of the difference comes from the engine and how much
  from the harness? Our harness runs under both engines, and both harnesses
  run under AFL++.
* **RQ3.** Does the IGMP checksum mutator (`src/harness/mutator_igmp.c`)
  raise the coverage of `igmp.c`, and does it cost coverage elsewhere?

## Arms

An arm is one engine with one harness on one lwIP tree. The trees are the
three of `third_party/versions.env`: lwIP 2.2.1 (`upstream`), lwIP master at
a33328d0 (`master`) and NXP's MCUXpresso fork (`nxp`).

| Arm | Engine | Harness | Binary |
|-----|--------|---------|--------|
| `lf-TREE` | libFuzzer | ours | `fuzz_lwip` |
| `afl-TREE` | AFL++ | ours | `fuzz_lwip` through libAFLDriver, plus a CmpLog build |
| `uh-TREE` | AFL++ | lwIP's | one program of lwIP's `test/fuzz`, plus a CmpLog build |
| `igmp-master` | libFuzzer | ours | `fuzz_lwip_igmp`, the same with the IGMP mutator |

That gives the 10 arms of the main run. lwIP's `test/fuzz` has three
programs, `lwip_fuzz` (one packet per input), `lwip_fuzz2` (several packets)
and `lwip_fuzz3` (several packets with time between them). One of them
stands for lwIP's harness in the main run (`UH_BINARY` in `matrix.py`). The
rule for choosing it is fixed here: after the pilot, the program with the
highest median M2 line coverage over the common files after one hour on
master is chosen, and `lwip_fuzz2`, the one lwIP's own CI fuzzes, wins a
tie. The pilot's `uhsel-PROGRAM-master` arms exist only for this choice.
The pilot chose `lwip_fuzz3` (see "Pilot result" below).

## Builds

`build.sh` builds every binary of a tree from the same sources. All fuzzing
builds share one set of compiler flags, so only the harness and the engine
differ between arms:

```
-g -O1 -fno-omit-frame-pointer
-fsanitize=address,undefined -fno-sanitize=alignment -fno-sanitize-recover=all
-fsanitize-ignorelist=src/config/ubsan_ignorelist.txt
```

Alignment checks are off in every arm because lwIP's own fuzz build turns
them off for clang on x86-64 (`contrib/ports/Common.allports.mk`, whose
comment says clang's alignment check does not fit lwIP there), and all arms
must run the same checks. Our harness goes through
CMake's `FUZZ_OSS_FUZZ` mode with `-fsanitize=fuzzer`, which links libFuzzer
under clang and libAFLDriver under `afl-clang-fast`. lwIP's harness is
taken from the master tree (the version lwIP maintains, with AFL++
persistent mode), built with lwIP's own makefile against each tree's own
`src/` and `contrib/`, in a copy under `build/eval/TREE/`. A compiler
wrapper (`uh/cc-wrap.sh`) puts the shared flags last on every line, so they
win over the makefile's own. The NXP fork needs two stubs for SDK code it
pulls in (`uh/stubs/`), explained in `build.sh`. Each harness also gets a
source-coverage build without sanitizers for the measurement:
`build/TREE/cov_lwip` for ours and `build/eval/TREE/uh-cov/` for lwIP's.
lwIP's coverage build also links `uh/replay_clock.c`, the clock its replay
needs (see "lwIP's harness and the clock" below). Its fuzzing builds are
lwIP's own.

The AFL++ builds write the dictionary of comparison constants the compiler
finds (`AFL_LLVM_DICT2FILE`) next to the binary, as FuzzBench's AFL++
configuration does. `manifest.py` reads every binary's symbols and code to
record what it was actually built with (AddressSanitizer, aborting UBSan,
AFL++ instrumentation, CmpLog calls, libFuzzer, coverage mapping, the
replay clock), so the
manifest shows that each arm got the instrumentation it should, and records
the sha256 of each binary. The scheduler copies each binary into its trial
and records the copy's sha256, and `stats.py` checks that all trials of an
arm ran the same binaries and were measured with the same coverage build.

## Engine settings

Both engines run with the settings of FuzzBench (google/fuzzbench at
3234e151, `fuzzers/libfuzzer` and `fuzzers/aflplusplus`), the most widely
used neutral configuration, plus the limits this project uses everywhere.

libFuzzer (LLVM 18.1.3):

```
-print_final_stats=1 -close_fd_mask=3 -fork=1 -ignore_ooms=1 -ignore_timeouts=1
-ignore_crashes=1 -entropic=1 -keep_seed=1 -cross_over_uniform_dist=1
-entropic_scale_per_exec_time=1 -detect_leaks=0 -len_control=100 -timeout=10
-rss_limit_mb=2048 -max_len=8192 -max_total_time=BUDGET -seed=SEED
-dict=corpus/lwip.dict
```

Fork mode keeps the trial going after a crash, as in FuzzBench. AFL++ sets
its own sanitizer options for its targets (`set_sanitizer_defaults` in
`src/afl-common.c`). The libFuzzer arms get the same ones, except the signal
handling that each engine does its own way, so both engines run their
targets alike:
`ASAN_OPTIONS=abort_on_error=1:symbolize=0:detect_leaks=0:malloc_context_size=0:detect_stack_use_after_return=0:detect_odr_violation=0:check_initialization_order=0:allocator_may_return_null=1:halt_on_error=1`
and `UBSAN_OPTIONS=abort_on_error=1:symbolize=0:halt_on_error=1`.

AFL++ (v5.03c, commit dbaf1191, built in the image):

```
afl-fuzz -i SEEDS -o OUT -m none -t 10000+ -s SEED -V BUDGET [-G 8192] -c CMPLOG_BINARY -x DICT ... -- BINARY
AFL_NO_UI=1 AFL_FAST_CAL=1 AFL_NO_WARN_INSTABILITY=1 AFL_DISABLE_TRIM=1
AFL_CMPLOG_ONLY_NEW=1 AFL_IGNORE_UNKNOWN_ENVS=1 AFL_SKIP_CPUFREQ=1
AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES=1 AFL_NO_AFFINITY=1
```

`-t 10000+` is the same 10 s per input as libFuzzer's `-timeout=10`. `-G
8192` is our harness's longest input, the same as libFuzzer's `-max_len`.
lwIP's harness keeps AFL++'s own limit, which fits its input format. The
dictionaries are the compile-time one plus `corpus/lwip.dict` for our
harness, and the compile-time one for lwIP's. The seeds are each harness's
own: `corpus/seed` for ours and lwIP's `test/fuzz/inputs` for lwIP's, since
the two harnesses read different input formats. `AFL_NO_AFFINITY` stops
AFL++ from choosing a core itself, because the scheduler pins every trial.

Correction of 7 December 2026 to the reason given for the seeds, which was
written before the pilot chose `lwip_fuzz3`. Of lwIP's three programs,
`lwip_fuzz` and `lwip_fuzz2` read other formats than our harness, but
`lwip_fuzz3` reads the record layout that our harness reads and ignores the
five bits that ours uses for the chunk layout and the interface (see
`docs/harness.md`). So our seeds could have been given to lwIP's harness as
well. No arm swaps the seeds, so the comparison concerns each harness
together with its own seeds and dictionary, and it cannot say how much of a
difference is due to the harness code alone.

## Trials

The main run is 10 trials of 24 hours for each of the 10 arms, 100 trials
in all. Each trial runs alone on one CPU, pinned with `taskset`, the
fuzzer's child processes included. All trials of a run use CPUs of one kind
(on the laptop of the paper's runs, its 16 efficiency cores), so no trial
gets a faster core than another. With 16 CPUs the run takes 7 rounds, about
7 days.

The order is a randomised complete block design. Block b holds trial b of
every arm, in an order drawn from a fixed seed (`--order-seed 20261128`),
and blocks run one after another. Every arm's trials therefore spread evenly
over the days of the run, so a slow day, a warm afternoon or a background
job affects all arms alike. Every trial has its own fuzzer seed, derived
from the run's name, the arm and the trial number (`trial_seed` in
`run.py`), so a trial can be rerun with the same seed.

Before the main run come two short runs on the same machine. The smoke run
(`--set smoke`, 5 minutes per trial) starts every arm once and measures it,
to check that each one builds, fuzzes and can be measured. The pilot
(`--set pilot`, 1 hour per trial) runs each of our-harness arms once and
each of lwIP's three programs three times on master, which fills the 16
cores in one round, and its result chooses `UH_BINARY` by the rule above.
Neither run enters the paper's statistics.

## When a trial counts

The scheduler enforces these rules and records every decision in
`scheduler.log` and each trial's `meta.json`.

* A trial must fuzz for its whole budget without a pause. The scheduler
  checks the wall clock every 2 seconds. If it jumps by more than 180 s
  (the machine slept, or the container was frozen), every trial running at
  that moment is stopped, moved aside and run again from the start.
* A trial that ends more than 120 s before its budget (a tenth of a short
  budget) is run again, at most three times, and is then marked failed.
  Both engines run at least their whole budget, so an early end means the
  trial broke.
* A trial still running 900 s after its budget is stopped and kept, because
  the measurement only counts inputs found within the budget.
* No new trial starts while less than 20 GB of disk or 1500 MB of memory is
  free.
* A restarted scheduler stops any trial process a previous one left behind
  and runs that trial again, and finished trials are kept, so a run can be
  resumed after a reboot.
* Fuzzers and harness binaries never run as root.

## Measuring coverage

`measure.py` takes the inputs each trial kept, never its crash or hang
files, each with the time it was found, and replays them through the
harness's coverage build. AFL++ writes the time into the queue file's name.
For libFuzzer the time is the file's modification time minus the trial's
start. Inputs found after the budget are left out. Coverage is computed at
0, 15 and 30 minutes, and at 1, 2, 4, 6, 8, 12, 16, 20 and 24 hours, from
all inputs found up to that time. Three line counts are reported:

* **M1**, the lines executed by the harness's startup or by any input so far.
* **M2**, M1 minus every line the startup alone executes, which is what
  fuzzing added. M2 is the primary number. The two harnesses start up very
  differently (our startup runs about 4,200 lines of the common files,
  lwIP's about 1,500), and M2 keeps that difference out of the comparison.
  It is conservative towards our harness, whose larger startup set removes
  more lines.
* **M3**, the lines executed while the inputs ran, with the startup left
  out by resetting the counters after it. Only our harness can report it.

Lines are counted over the 34 lwIP files that have code in both harnesses'
builds (`COMMON_FILES` in `matrix.py`), and also over every lwIP file a
harness compiles. Our build compiles 39 lwIP files. `raw.c`, `sys.c` and
`ipv6/inet6.c` compile to no code in either build, `stats.c` has code only
in lwIP's (statistics are on there), and `ipv6/dhcp6.c` only in ours, so
these five are left out, and `measure.py` stops if a listed file has no
code in a build. A line counts when llvm-cov reports it covered inside a
function's own code. That excludes lines such as a `#define` that a
macro's expansion marks as run, and it is exactly the count of llvm-cov's
own summary. The code lines of a build are counted the same way, from the
lines llvm-cov lists at all, so a comment, a blank line or a line of a
preprocessor branch the build leaves out is not one. Every final count,
covered lines, covered branches and code lines, is computed twice, from the
LCOV export and from llvm-cov's summary, and the two must agree. Branch
counts are reported for M1 and M2 as well.

The two harnesses build lwIP with different options, so a line of a common
file can be code in one build and not in the other: a statistics counter
only lwIP's build keeps, or a feature only ours turns on. The joint lines
of a tree are the lines of the common files that are code in both coverage
builds. On master they are 15,850 lines, of 16,349 code lines in our build
and 15,936 in lwIP's (measured). M1 and M2 are also counted over the joint
lines, and every comparison between the two harnesses uses that count, so
neither harness gets credit for lines the other's build does not have.

Our harness replays a whole batch of inputs in one process, with the
snapshot restore between inputs (exact, `tools/check_determinism.py`).
lwIP's harness reads one input per process, so each of its inputs runs in a
process of its own, and the profile runtime merges the processes' counters
as they finish.

### lwIP's harness and the clock

lwIP's harness takes its time from the unix port's `sys_now()`, which reads
the real monotonic clock (`lwip_fuzz3` adds delays it reads from its
input). Under AFL++ the harness sets the stack up once, when the trial
starts: persistent mode restores a snapshot of that state for every input,
and the fork server starts after the setup. So every timer the setup armed
(lwIP's cyclic timers, the TCP client's connection, mDNS probing) is long
due when an input runs, and `lwip_fuzz2` and `lwip_fuzz3` run them at their
first `sys_check_timeouts()`. A replay in a new process reaches its input a
few milliseconds after the setup, when those timers are not due, unless the
machine happens to be slow just then. Measured in the cloud on lwIP's six
seeds, `lwip_fuzz2` covered 1,574 lines of the common files replayed
directly, 2,338 when the input arrived 1.5 s after the setup and 2,343
after 125 s, and one measurement of a smoke trial gave 603 lines more than
three repeats of it. The replay was neither stable nor what the fuzzer ran.

lwIP's coverage build therefore links `uh/replay_clock.c`, which holds the
monotonic clock still during the setup and moves it on by one hour when the
harness reads its input. The setup's timers are then due, as in a fuzzing
process from two minutes after its start on (DHCP's coarse timer, the
longest, runs every 60 s, and from twice that on every timer takes the same
path when it fires), and nothing depends on the machine's speed.
`check_replay_clock.py` compares it with real pauses on the seeds, for all
three programs. The replay clock gives exactly the lines of a real 125 s
pause, with its jump set to 1.5 s exactly those of a real 1.5 s pause, and
set to 0 exactly those of a direct replay, and a real pause no longer
changes anything. A real pause in the check starts once the harness has
opened its input, after its setup, because the input's writer is a process
of its own that opens the FIFO first. Neither pause lies near a point where
the lines change. The check shows that every jump from 1.1 s to 1.9 s
gives the lines of the 1.5 s jump and every jump from 121 s to 129 s those
of the one hour jump, and `scan_replay_clock.py`, in steps of 1 ms, found
the lines of `lwip_fuzz2` and `lwip_fuzz3` the same for every jump from
1,000 to 2,000 ms. The nearest changes are at 1 s for `lwip_fuzz2`, where
lwIP's 1 s timers first fire, at 2 s, after which they fire more than one
interval late, and at 120 s, after which DHCP's coarse timer does.
`lwip_fuzz` never runs its timers and `lwip_fuzz3` takes its time from its
input, so for their seeds the replay clock changes nothing. Our harness
keeps a virtual clock in its snapshot, so its replay was already exact.

### How the two engines keep time

Each engine's clock is used for its own inputs, and two details of the
engines bound how far those clocks can differ.

* AFL++ starts its clock, the one `-V` counts and the queue names use,
  after it has calibrated the seeds (`afl-fuzz.c` resets `start_time`
  there). The scheduler records the offset for every trial
  (`engine_start_offset_s` in `meta.json`, to the second). In the cloud
  smoke runs it was under one second.
* libFuzzer's fork mode fuzzes in a series of child jobs and writes a new
  input into the corpus only when the job that found it ends. Job i runs
  for at most min(300, i) seconds (`FuzzerFork.cpp` in LLVM 18.1.3), so a
  time stamp is late by at most one job, never more than 300 s, and less
  early in a trial while the jobs are still short. Inputs the last job
  finds before the budget but writes after it are left out.

Both effects can only lower libFuzzer's numbers against AFL++'s, by at most
about 300 s of fuzzing out of 86,400 s, and the paper reports them as a
threat to validity.

## Statistics

The primary number of every comparison is M2 at the end of the 24 hours,
over the joint lines when the two arms run different harnesses and over the
common files when they run the same one. The comparisons are fixed in
advance:

| Question | First arm | Second arm | Number |
|----------|-----------|------------|--------|
| RQ1 | `uh-TREE` | `lf-TREE` | M2, joint lines, for each tree |
| RQ2, engine | `afl-TREE` | `lf-TREE` | M2, common files, for each tree |
| RQ2, harness | `uh-TREE` | `afl-TREE` | M2, joint lines, for each tree |
| RQ3 | `lf-master` | `igmp-master` | M2 of `src/core/ipv4/igmp.c` |
| RQ3 | `lf-master` | `igmp-master` | M2, common files |

Each comparison is tested with the two-sided exact Mann-Whitney U test,
which enumerates every way of splitting the pooled values into groups of
the two sizes (184,756 splits for 10 and 10), with ties as midranks. The
p-value is the share of splits whose U lies at least as far from n1 n2 / 2
as the observed U. The effect size is Vargha and Delaney's A12, the
probability that a trial of the second arm beats one of the first, with
ties counting half. The 11 p-values are adjusted with Holm's step-down
method, and a difference is called significant when its adjusted p-value
is below 0.05. Each arm is described by its median, quartiles, minimum and
maximum, and a distribution-free 95 % interval for the median from order
statistics (for 10 trials the 2nd and 9th smallest values, 97.9 %
coverage). Coverage over time is drawn as the median with the interquartile
range. M1, M3 and the branch counts are reported as descriptive numbers,
without tests.

Two secondary numbers go with every comparison, the alternatives that
Klees et al. and Schloegel et al. name next to the Mann-Whitney U test: the
exact two-sided permutation test of the difference of the means (every
split again, Holm-adjusted over the same 11), and a 95 % percentile
bootstrap interval for the difference of the medians, from 10,000
resamples of each arm with a seed fixed by the comparison, so the interval
recomputes exactly. They show how robust a result is. The verdicts come
from the Mann-Whitney U test alone.

Ten trials per arm is the minimum Schloegel et al. recommend and a third of
the 30 Klees et al. ran, a limit set by the machine time (seven days on one
laptop). One core per trial follows Klees et al., and Schloegel et al. note
that it may not represent a fuzzer's use on a whole machine. The paper
states both as threats to validity.

`stats.py` is standard-library Python, so a reader can audit it in one
file. `verify_stats.py` checks it against SciPy 1.18.1 and statsmodels
0.15.0 on random data: the exact test against `scipy.stats.mannwhitneyu`
and an exhaustive `scipy.stats.permutation_test`, Holm against
`statsmodels.stats.multitest.multipletests`, the quartiles against numpy,
the median interval against `scipy.stats.quantile_test`, the permutation
test of the means against `scipy.stats.permutation_test` and the bootstrap
against `scipy.stats.bootstrap`. All 1,203 checks pass. The p-values are also computed a second way, by
`tools/compare_trials.py`, and `stats.py` records whether the two agree.
`stats.py --check FILE` recomputes every number of a written record from
the per-trial values it holds.

## Running it

Build the image from a clean checkout of the commit to be run, so the
commit identifies the sources, and check the replay clock in it:

```
docker build --build-arg SOURCE_COMMIT="$(git rev-parse HEAD)" -f eval/Dockerfile -t lwip-eval .
docker image inspect lwip-eval --format '{{.Id}}'
docker run --rm lwip-eval python3 eval/check_replay_clock.py
```

Then run the smoke run, the pilot and the main run, each with `out/`
mounted so the trials outlive the container. Each `start` resumes a run of
the same name.

```
docker run -d --name lwip-eval-smoke -v "$PWD/out:/src/lwip-fuzzing/out" lwip-eval \
  python3 eval/run.py start --name smoke --set smoke --seconds 300 --cpus 8-23
docker run -d --name lwip-eval-pilot -v "$PWD/out:/src/lwip-fuzzing/out" lwip-eval \
  python3 eval/run.py start --name pilot --set pilot --seconds 3600 --cpus 8-23
docker run -d --name lwip-eval-main --memory 12g --memory-swap 12g -v "$PWD/out:/src/lwip-fuzzing/out" lwip-eval \
  python3 eval/run.py start --name main --set main --cpus 8-23
```

The main run's container gets 12 GB of memory and no swap, so no trial is
ever swapped out and the run cannot take memory the rest of the machine
needs. The 16 trials of the pilot used 5.7 GB together.

Deviation found on 2026-12-05, during the main run: the swap limit did not
hold on the laptop. Docker recorded `MemorySwap` equal to `Memory`, but with
Docker's systemd cgroup driver (Docker 29.1.3, runc 1.4.0, cgroup v2) the
container's systemd scope unit had `MemorySwapMax=infinity`, and its
cgroup's `memory.swap.max` read `max`, so the container could use the host's
swap. It could do so by 2026-12-02 at the latest. Most likely one of
systemd's configuration reloads (27 during the run, by apt and snapd, the
first on 2026-11-30) wrote the unit's own value back into the cgroup. The
memory limit held. The container used at most 1.58 GiB of swap, and its
pressure stall totals put its waits on memory and IO, swap-ins included, at
about 17 s per 24-hour trial on average, so the effect on the trials is
negligible. To keep the limit through such reloads, read `memory.swap.max`
while the run goes, or also set the limit on the scope unit, for example
with `sudo systemctl set-property --runtime docker-<full container id>.scope
MemorySwapMax=0` (not tested here).

Follow a run with `eval/run.py status --name NAME`. Creating
`out/eval/NAME.STOP` stops new trials from starting. When a run is over,
measure it and compute the statistics. The measurement runs after the
fuzzing, so it cannot slow any trial down.

```
docker run --rm -v "$PWD/out:/src/lwip-fuzzing/out" lwip-eval \
  python3 eval/measure.py --name main --workers 8
docker run --rm -v "$PWD/out:/src/lwip-fuzzing/out" lwip-eval \
  python3 eval/stats.py --name main --json out/eval/main/stats.json --markdown out/eval/main/stats.md
```

## Changes before the pilot was measured

Two changes were made on 2026-11-28, after the smoke runs and before any
trial of the pilot or the main run was measured. The smoke measurements
showed both problems.

* The list of common files had 39 entries (the text said 38), and five of
  them have no code in one of the two builds. The list is now the 34 files
  with code in both, code lines are counted as llvm-cov counts them, and
  the comparisons between the harnesses count the joint lines.
* lwIP's coverage build got the replay clock described above.

The questions, the arms, the pilot's rule, the engine settings, the trial
rules and the tests are unchanged.

## Pilot result

The pilot ran on 2026-11-28 from 20:22 to 21:23 UTC, with the binaries of
the image built from e336e59, and was measured with the image of e38eaf2.
All 16 trials ended on time, with no pause, early end or rerun, and every
input of lwIP's harness replayed. M2 over the common files after one hour
on master:

| Program | Trials | Median |
|---------|--------|-------:|
| `lwip_fuzz` | 3,575, 3,571, 3,558 | 3,571 |
| `lwip_fuzz2` | 4,667, 4,442, 4,642 | 4,642 |
| `lwip_fuzz3` | 5,423, 4,530, 5,562 | 5,423 |

By the rule above, `lwip_fuzz3` stands for lwIP's harness in the main run
(`UH_BINARY`). The pilot's other arms ran one trial each, so their numbers
are not results.

## Changes before the main run

One change was made on 2026-11-28, after the pilot was measured and before
the main run started, to `check_replay_clock.py` only. In the image of
d2e5b9b on the laptop, its real 1.5 s pause gave 3 lines fewer than the
replay clock for `lwip_fuzz2` and `lwip_fuzz3`, in three runs out of three
(in the image of e38eaf2 it had passed on the same laptop). The 3 lines are
the branch of lwIP's cyclic timer that corrects a timer for a small delay
(`src/core/timeouts.c`, lines 258 to 260), which runs only when a timer
fires less than one interval late, so that pause had lasted more than 2 s.
The writer of the input was a thread of the check. It needs Python's
global lock to write, and while the pause ran another thread held that
lock for over a second, in `json.loads` on llvm-cov's export of a whole
build (93 MB, 1.2 s in the cloud). Held up that way in the cloud, a writer
thread gave exactly the laptop's numbers (2,490 and 2,079 lines), and a
writer process that opens the FIFO first did not. With the lock held that
way during a whole check, the old check failed and the new one passed. The
writer is now such a process, the check gained the two windows described
above, and `scan_replay_clock.py` was added. The measurement, the replay
clock and the builds are unchanged, so the pilot's numbers and its choice
stand.

## What stays private

The trials find crashes in trees with unfixed, privately reported bugs.
Crash and hang files stay in the trial directories on the machine that ran
them, and no script here reads them. `run.log` holds the engine's own
output and stays there too. The heartbeat, `meta.json`, `coverage.json` and
the statistics hold coverage and progress numbers only, never crash counts,
so they can be published.

## References

* G. Klees, A. Ruef, B. Cooper, S. Wei, M. Hicks. Evaluating Fuzz Testing.
  ACM CCS 2018.
* M. Schloegel et al. SoK: Prudent Evaluation Practices for Fuzzing. IEEE
  S&P 2024.
* A. Arcuri, L. Briand. A Practical Guide for Using Statistical Tests to
  Assess Randomized Algorithms in Software Engineering. ICSE 2011.
* A. Vargha, H. D. Delaney. A Critique and Improvement of the CL Common
  Language Effect Size Statistics of McGraw and Wong. Journal of
  Educational and Behavioral Statistics 25(2), 2000.
* S. Holm. A Simple Sequentially Rejective Multiple Test Procedure.
  Scandinavian Journal of Statistics 6(2), 1979.
* J. Metzman, L. Szekeres, L. Simon, R. Sprabery, A. Arya. FuzzBench: An
  Open Fuzzer Benchmarking Platform and Service. ESEC/FSE 2021.
* A. Fioraldi, D. Maier, H. Eißfeldt, M. Heuse. AFL++: Combining
  Incremental Steps of Fuzzing Research. USENIX WOOT 2020.
