#!/usr/bin/env python3
"""Run the evaluation's fuzzing trials, one CPU core per trial.

    eval/run.py start --name NAME --set main|smoke|pilot [--seconds S]
        [--cpus 8-23] [--order-seed N]
    eval/run.py status --name NAME

start plans the trials of an arm set (eval/matrix.py) and runs them, as
many at once as there are CPUs in --cpus, each pinned to one CPU with
taskset. The order is a randomised complete block design: block b holds
trial b of every arm in a random order drawn from --order-seed, so every
arm's trials spread evenly over the days of the run. The plan is written
to out/eval/NAME/plan.json, and a rerun of start with the same arguments
resumes it: finished trials are kept, an unfinished one is moved aside to
ARM/tI.invalid-EPOCH and run again from the start.

A trial is only valid if it fuzzed for its whole budget without a pause.
The scheduler checks the wall clock every POLL_S seconds. If it ever jumps
by more than PAUSE_S (the machine slept, or the container was frozen), every
trial running at that moment is stopped, moved aside and run again. A trial
that exits more than early_margin(budget) seconds before its budget (EARLY_S,
or a tenth of a short budget) is also run again, at most MAX_ATTEMPTS times. A trial still running PAST_BUDGET_S after its
budget is stopped and kept, because measure.py only counts inputs found
within the budget.

Each trial directory holds meta.json (the arm, CPU, RNG seed, command,
environment, binary hashes, start and end, and the fuzzing time the engine
itself reports), run.log (the engine's output, which stays on this machine)
and heartbeat.log (once a minute: progress numbers only, never crash
counts). Crash and hang files stay in the trial
directory and are never read by the evaluation scripts.

Create out/eval/NAME.STOP to stop starting new trials. Running ones finish.
Must not run as root.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import ROOT, TRIAL_SECONDS, Arm, all_arms, arm_set

POLL_S = 2
HEARTBEAT_S = 60
PAUSE_S = 180
EARLY_S = 120
PAST_BUDGET_S = 900
MAX_ATTEMPTS = 3
MIN_FREE_DISK_GB = 20
MIN_AVAILABLE_MEM_MB = 1500

# Sanitizer runtime options. AFL++ sets its own defaults for its targets
# (src/afl-common.c, set_sanitizer_defaults). The libFuzzer arms get the
# same options, except the signal handling each engine does its own way, so
# both engines run the targets alike: no leak detection, no allocation
# stacks, no stack-use-after-return or ODR checks, NULL for impossible
# allocations, no symbolizing, abort on the first error. FuzzBench's runner
# also sets symbolize=0 and abort_on_error=1 for every fuzzer
# (common/sanitizer.py).
LIBFUZZER_ASAN_OPTIONS = ("abort_on_error=1:symbolize=0:detect_leaks=0:malloc_context_size=0:"
                          "detect_stack_use_after_return=0:detect_odr_violation=0:check_initialization_order=0:"
                          "allocator_may_return_null=1:halt_on_error=1")
LIBFUZZER_UBSAN_OPTIONS = "abort_on_error=1:symbolize=0:halt_on_error=1"

# AFL++ settings of FuzzBench's aflplusplus fuzzer (fuzzers/aflplusplus/
# fuzzer.py, google/fuzzbench 3234e151), plus the ones a container and a
# pinned core need.
AFL_ENV = {
    "AFL_NO_UI": "1",
    "AFL_FAST_CAL": "1",
    "AFL_NO_WARN_INSTABILITY": "1",
    "AFL_DISABLE_TRIM": "1",
    "AFL_CMPLOG_ONLY_NEW": "1",
    "AFL_IGNORE_UNKNOWN_ENVS": "1",
    "AFL_SKIP_CPUFREQ": "1",
    "AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES": "1",
    "AFL_NO_AFFINITY": "1",
}

# libFuzzer flags of FuzzBench's libfuzzer fuzzer (fuzzers/libfuzzer/
# fuzzer.py, same commit), plus the project's own limits (scripts/fuzz.sh).
# -close_fd_mask=3 discards only the target's own stdout and stderr, as
# afl-fuzz does for its targets (src/afl-forkserver.c). libFuzzer's status
# lines and sanitizer reports go to a copy of stderr and stay in run.log
# (LLVM 18.1.3 FuzzerIO.cpp, DupAndCloseStderr).
LIBFUZZER_FLAGS = ["-print_final_stats=1", "-close_fd_mask=3", "-fork=1", "-ignore_ooms=1",
                   "-ignore_timeouts=1", "-ignore_crashes=1", "-entropic=1", "-keep_seed=1",
                   "-cross_over_uniform_dist=1", "-entropic_scale_per_exec_time=1", "-detect_leaks=0",
                   "-len_control=100", "-timeout=10", "-rss_limit_mb=2048"]
AFL_TIMEOUT = "10000+"  # the same 10 s per input as libFuzzer's -timeout=10, hangs skipped


def early_margin(seconds: int) -> int:
    """How long before its budget a trial may end and still count. Both
    engines run at least their whole budget, so this only absorbs the poll
    interval and clock rounding."""
    return min(EARLY_S, seconds // 10)


def refuse_root() -> None:
    if os.geteuid() == 0:
        raise SystemExit("refusing to run as root: fuzzers must run as a normal user")


def log(name: str, msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())} {msg}"
    print(line, flush=True)
    with (campaign_dir(name) / "scheduler.log").open("a") as f:
        f.write(line + "\n")


def campaign_dir(name: str) -> Path:
    return ROOT / "out" / "eval" / name


def parse_cpus(text: str) -> list[int]:
    cpus: list[int] = []
    for part in text.split(","):
        if "-" in part:
            lo, hi = part.split("-")
            cpus.extend(range(int(lo), int(hi) + 1))
        else:
            cpus.append(int(part))
    allowed = os.sched_getaffinity(0)
    bad = [c for c in cpus if c not in allowed]
    if bad or len(set(cpus)) != len(cpus):
        raise SystemExit(f"--cpus {text}: CPUs {bad or 'repeated'} are not usable here")
    return cpus


def trial_seed(name: str, arm: str, trial: int) -> int:
    """A distinct, reproducible RNG seed per trial, from 1 to 2**31 - 1."""
    digest = hashlib.sha256(f"{name}/{arm}/{trial}".encode()).hexdigest()
    return int(digest[:8], 16) % (2**31 - 1) + 1


def make_plan(name: str, set_name: str, seconds: int, order_seed: int) -> dict:
    counts = arm_set(set_name)
    order = []
    for block in range(1, max(n for _, n in counts) + 1):
        arms = [a for a, n in counts if n >= block]
        random.Random(f"{order_seed}/{block}").shuffle(arms)
        order += [{"arm": a, "trial": block, "seed": trial_seed(name, a, block)} for a in arms]
    return {"name": name, "set": set_name, "seconds": seconds, "order_seed": order_seed,
            "trials": order}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def trial_dir(name: str, arm: str, trial: int) -> Path:
    return campaign_dir(name) / arm / f"t{trial}"


def read_meta(d: Path) -> dict | None:
    try:
        return json.loads((d / "meta.json").read_text())
    except (OSError, ValueError):
        return None


def write_meta(d: Path, meta: dict) -> None:
    tmp = d / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, indent=2) + "\n")
    tmp.replace(d / "meta.json")


def base_env() -> dict[str, str]:
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"),
            "LANG": "C.UTF-8"}


def command(arm: Arm, d: Path, seconds: int, seed: int) -> tuple[list[str], dict[str, str]]:
    """The engine command and environment for one trial of an arm."""
    binary = d / "bin" / Path(arm.binary).name
    env = base_env()
    if arm.engine == "libfuzzer":
        cmd = [str(binary), *LIBFUZZER_FLAGS, f"-max_total_time={seconds}", f"-max_len={arm.max_len}",
               f"-seed={seed}", f"-artifact_prefix={d / 'artifacts'}/"]
        cmd += [f"-dict={ROOT / x}" for x in arm.dicts]
        cmd += [str(d / "corpus"), str(ROOT / arm.seeds)]
        env.update(TMPDIR=str(d / "tmp"), ASAN_OPTIONS=LIBFUZZER_ASAN_OPTIONS,
                   UBSAN_OPTIONS=LIBFUZZER_UBSAN_OPTIONS)
        return cmd, env
    cmd = ["afl-fuzz", "-i", str(ROOT / arm.seeds), "-o", str(d / "afl"), "-m", "none", "-t", AFL_TIMEOUT,
           "-s", str(seed), "-V", str(seconds)]
    if arm.max_len is not None:
        cmd += ["-G", str(arm.max_len)]
    if arm.cmplog:
        cmd += ["-c", str(d / "bin" / "cmplog" / Path(arm.cmplog).name)]
    for x in arm.dicts:
        path = ROOT / x
        # An empty dictionary makes afl-fuzz stop, so one is only passed when it
        # has tokens. meta.json records which ones were passed.
        if path.is_file() and path.stat().st_size > 0:
            cmd += ["-x", str(path)]
    cmd += ["--", str(binary)]
    env.update(AFL_ENV)
    env["AFL_TMPDIR"] = str(d / "tmp")
    return cmd, env


def libfuzzer_status(d: Path) -> str:
    """The newest status line of a libFuzzer run, without its crash counts."""
    try:
        with (d / "run.log").open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 16384))
            tail = f.read().decode(errors="replace")
    except OSError:
        return ""
    lines = [x for x in tail.splitlines() if re.match(r"#\d+: cov:", x)]
    if not lines:
        return ""
    keep = re.findall(r"(#\d+|cov: \d+|ft: \d+|corp: \d+|exec/s:? \d+|time: \d+s)", lines[-1])
    return " ".join(keep)


AFL_PUBLIC = ("run_time", "execs_done", "execs_per_sec", "corpus_count", "edges_found", "total_edges",
              "stability", "cycles_done")


def afl_status(d: Path) -> str:
    """Selected numbers from AFL++'s fuzzer_stats, without crash or hang counts."""
    try:
        text = (d / "afl" / "default" / "fuzzer_stats").read_text()
    except OSError:
        return ""
    values = {}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() in AFL_PUBLIC:
            values[key.strip()] = value.strip()
    return " ".join(f"{k}={values[k]}" for k in AFL_PUBLIC if k in values)


class Running:
    def __init__(self, entry: dict, arm: Arm, d: Path, cpu: int, proc: subprocess.Popen,
                 log_file, start: float, seconds: int) -> None:
        self.entry, self.arm, self.dir, self.cpu = entry, arm, d, cpu
        self.proc, self.log_file, self.start, self.seconds = proc, log_file, start, seconds
        self.next_beat = start + HEARTBEAT_S

    def heartbeat(self, now: float) -> None:
        status = libfuzzer_status(self.dir) if self.arm.engine == "libfuzzer" else afl_status(self.dir)
        with (self.dir / "heartbeat.log").open("a") as f:
            f.write(f"{int(now)} {status}\n")
        self.next_beat = now + HEARTBEAT_S


def stop_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def move_aside(d: Path) -> Path:
    target = d.with_name(f"{d.name}.invalid-{int(time.time())}")
    d.rename(target)
    return target


def launch(name: str, entry: dict, arm: Arm, cpu: int, seconds: int, attempt: int) -> Running:
    d = trial_dir(name, entry["arm"], entry["trial"])
    if d.exists():
        move_aside(d)
    for sub in ("tmp", "bin", "artifacts", "corpus") if arm.engine == "libfuzzer" else ("tmp", "bin/cmplog"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    hashes = {}
    # The trial runs private copies, so a rebuild cannot change a running trial.
    shutil.copy2(ROOT / arm.binary, d / "bin" / Path(arm.binary).name)
    hashes[arm.binary] = sha256(d / "bin" / Path(arm.binary).name)
    if arm.cmplog:
        shutil.copy2(ROOT / arm.cmplog, d / "bin" / "cmplog" / Path(arm.cmplog).name)
        hashes[arm.cmplog] = sha256(d / "bin" / "cmplog" / Path(arm.cmplog).name)
    cmd, env = command(arm, d, seconds, entry["seed"])
    full = ["taskset", "-c", str(cpu), *cmd]
    start = time.time()
    meta = {"campaign": name, "arm": dataclasses.asdict(arm), "trial": entry["trial"], "seed": entry["seed"],
            "cpu": cpu, "seconds": seconds, "attempt": attempt, "command": full, "env": env,
            "binary_sha256": hashes, "start_epoch": start, "status": "running"}
    write_meta(d, meta)
    log_file = (d / "run.log").open("wb")
    proc = subprocess.Popen(full, cwd=d, env=env, stdout=log_file, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    meta["pid"] = proc.pid
    write_meta(d, meta)
    log(name, f"start {entry['arm']} t{entry['trial']} on CPU {cpu} (attempt {attempt}, seed {entry['seed']})")
    return Running(entry, arm, d, cpu, proc, log_file, start, seconds)


LIBFUZZER_EXIT = re.compile(rb"INFO: exiting: -?\d+ time: (\d+)s")


def engine_times(r: Running) -> dict:
    """The fuzzing time the engine reports. AFL++ starts its clock (and -V)
    once the seeds are calibrated, so its start lies a little after the
    launch. libFuzzer's clock starts at the launch."""
    if r.arm.engine == "aflpp":
        values = {}
        try:
            for line in (r.dir / "afl" / "default" / "fuzzer_stats").read_text().splitlines():
                key, _, value = line.partition(":")
                values[key.strip()] = value.strip()
            return {"engine_seconds": int(values["run_time"]),
                    "engine_start_offset_s": round(int(values["start_time"]) - r.start, 1)}
        except (OSError, KeyError, ValueError):
            return {}
    try:
        with (r.dir / "run.log").open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 65536))
            found = LIBFUZZER_EXIT.findall(f.read())
    except OSError:
        return {}
    return {"engine_seconds": int(found[-1]), "engine_start_offset_s": 0.0} if found else {}


def finish(name: str, r: Running, status: str, now: float, note: str = "") -> None:
    r.log_file.close()
    meta = read_meta(r.dir) or {}
    meta.update(status=status, end_epoch=now, wall_seconds=round(now - r.start, 1),
                returncode=r.proc.returncode, note=note, **engine_times(r))
    write_meta(r.dir, meta)
    log(name, f"{status} {r.entry['arm']} t{r.entry['trial']} after {now - r.start:.0f} s {note}".rstrip())


def free_resources() -> tuple[float, float]:
    """(free disk GB under out/, available memory MB)."""
    disk = shutil.disk_usage(ROOT / "out").free / 1e9
    mem = float("inf")
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                mem = int(line.split()[1]) / 1024
    except OSError:
        pass
    return disk, mem


def kill_leftovers(name: str, plan: dict) -> None:
    """Stop trial processes a previous scheduler left behind. They cannot be
    watched any more, so their trials are redone."""
    for entry in plan["trials"]:
        meta = read_meta(trial_dir(name, entry["arm"], entry["trial"]))
        if not meta or meta.get("status") != "running" or "pid" not in meta:
            continue
        pid = meta["pid"]
        try:
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            continue
        if b"taskset" in cmdline or b"afl-fuzz" in cmdline or b"fuzz_lwip" in cmdline:
            try:
                os.killpg(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def write_status(name: str, plan: dict, running: list[Running], queue: list[dict], done: int,
                 cpus: list[int], now: float) -> None:
    disk, mem = free_resources()
    left = len(queue) + len(running)
    rounds_left = (len(queue) + len(cpus) - 1) // len(cpus) if queue else 0
    longest_running = max((now - r.start for r in running), default=0)
    eta = (plan["seconds"] - longest_running if running else 0) + rounds_left * plan["seconds"]
    status = {"name": name, "updated": now, "done": done, "left": left, "total": len(plan["trials"]),
              "eta_hours_upper_bound": round(max(eta, 0) / 3600, 1), "free_disk_gb": round(disk, 1),
              "available_mem_mb": round(mem), "running": [
                  {"arm": r.entry["arm"], "trial": r.entry["trial"], "cpu": r.cpu,
                   "elapsed_s": round(now - r.start)} for r in running]}
    (campaign_dir(name) / "status.json").write_text(json.dumps(status, indent=2) + "\n")


def cmd_start(args: argparse.Namespace) -> int:
    refuse_root()
    arms = all_arms()
    cpus = parse_cpus(args.cpus)
    seconds = args.seconds or TRIAL_SECONDS
    cdir = campaign_dir(args.name)
    cdir.mkdir(parents=True, exist_ok=True)
    plan_path = cdir / "plan.json"
    plan = make_plan(args.name, args.set, seconds, args.order_seed)
    if plan_path.exists():
        old = json.loads(plan_path.read_text())
        if old != plan:
            raise SystemExit(f"{plan_path} was made with other arguments, use another --name")
    else:
        for entry in plan["trials"]:
            arm = arms[entry["arm"]]
            for path in [arm.binary, arm.cmplog, arm.cov_binary, arm.seeds]:
                if path and not (ROOT / path).exists():
                    raise SystemExit(f"{path} is missing, run eval/build.sh first")
        plan_path.write_text(json.dumps(plan, indent=2) + "\n")
        manifest = ROOT / "build" / "eval" / "manifest.json"
        if manifest.is_file():
            shutil.copy2(manifest, cdir / "manifest.json")
    needed = {"taskset"} | {"afl-fuzz" for e in plan["trials"] if arms[e["arm"]].engine == "aflpp"}
    for tool in sorted(needed):
        if shutil.which(tool) is None:
            raise SystemExit(f"{tool} is not on PATH")
    stop_file = ROOT / "out" / "eval" / f"{args.name}.STOP"

    kill_leftovers(args.name, plan)
    queue, done = [], 0
    # Launches and early exits per trial. Only early exits count towards
    # MAX_ATTEMPTS, because a pause is not the trial's own doing.
    attempts: dict[tuple[str, int], int] = {}
    early: dict[tuple[str, int], int] = {}
    for entry in plan["trials"]:
        meta = read_meta(trial_dir(args.name, entry["arm"], entry["trial"]))
        if meta and meta.get("status") in ("done", "failed"):
            done += 1
        else:
            queue.append(entry)
            if meta:
                attempts[(entry["arm"], entry["trial"])] = meta.get("attempt", 1)
    log(args.name, f"campaign {args.name}: set {args.set}, {len(plan['trials'])} trials of {seconds} s, "
        f"{done} done, {len(queue)} to run on CPUs {args.cpus}")

    running: list[Running] = []
    free = list(cpus)
    last = time.time()
    while queue or running:
        now = time.time()
        if now - last > PAUSE_S:
            # The machine or the container was paused: no running trial got
            # its whole budget of fuzzing time.
            log(args.name, f"the clock jumped by {now - last:.0f} s, redoing {len(running)} running trial(s)")
            for r in running:
                stop_group(r.proc)
                finish(args.name, r, "paused", now, f"clock jump of {now - last:.0f} s")
                queue.insert(0, r.entry)
                free.append(r.cpu)
            running = []
        last = now

        for r in list(running):
            if r.proc.poll() is not None:
                elapsed = now - r.start
                key = (r.entry["arm"], r.entry["trial"])
                if elapsed >= r.seconds - early_margin(r.seconds):
                    finish(args.name, r, "done", now, f"exit status {r.proc.returncode}")
                    done += 1
                else:
                    early[key] = early.get(key, 0) + 1
                    if early[key] >= MAX_ATTEMPTS:
                        finish(args.name, r, "failed", now, f"exited early {early[key]} times")
                        done += 1
                    else:
                        finish(args.name, r, "early-exit", now, f"exit status {r.proc.returncode}")
                        queue.insert(0, r.entry)
                running.remove(r)
                free.append(r.cpu)
            elif now - r.start > r.seconds + PAST_BUDGET_S:
                stop_group(r.proc)
                finish(args.name, r, "done", now, "stopped after its budget")
                done += 1
                running.remove(r)
                free.append(r.cpu)
            elif now >= r.next_beat:
                r.heartbeat(now)

        disk, mem = free_resources()
        while queue and free and not stop_file.exists():
            if disk < MIN_FREE_DISK_GB or mem < MIN_AVAILABLE_MEM_MB:
                log(args.name, f"waiting: {disk:.0f} GB disk and {mem:.0f} MB memory free")
                break
            entry = queue.pop(0)
            key = (entry["arm"], entry["trial"])
            d = trial_dir(args.name, entry["arm"], entry["trial"])
            if d.exists():
                attempts[key] = attempts.get(key, 1) + 1
            cpu = free.pop(0)
            running.append(launch(args.name, entry, arms[entry["arm"]], cpu, seconds, attempts.get(key, 1)))
            mem -= 400  # what a new trial takes, roughly, until the next reading
        if stop_file.exists() and queue and not running:
            log(args.name, f"stop file found, {len(queue)} trial(s) not started")
            break
        write_status(args.name, plan, running, queue, done, cpus, now)
        time.sleep(POLL_S)
    write_status(args.name, plan, running, queue, done, cpus, time.time())
    log(args.name, f"campaign {args.name}: finished, {done} of {len(plan['trials'])} trials done")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    path = campaign_dir(args.name) / "status.json"
    if not path.exists():
        raise SystemExit(f"{path} does not exist yet")
    s = json.loads(path.read_text())
    age = time.time() - s["updated"]
    print(f"{s['name']}: {s['done']} of {s['total']} done, {s['left']} left, at most "
          f"{s['eta_hours_upper_bound']} h to go, updated {age:.0f} s ago, "
          f"{s['free_disk_gb']} GB disk and {s['available_mem_mb']} MB memory free")
    for r in s["running"]:
        print(f"  CPU {r['cpu']:>2}: {r['arm']} t{r['trial']} running for {r['elapsed_s'] / 3600:.2f} h")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start")
    p.add_argument("--name", required=True)
    p.add_argument("--set", required=True, choices=("main", "smoke", "pilot"))
    p.add_argument("--seconds", type=int, default=0, help=f"budget per trial (default {TRIAL_SECONDS})")
    p.add_argument("--cpus", default="8-23", help="CPUs to run trials on, one trial each (default 8-23)")
    p.add_argument("--order-seed", type=int, default=20261128)
    p = sub.add_parser("status")
    p.add_argument("--name", required=True)
    args = parser.parse_args()
    if args.cmd == "start" and not re.fullmatch(r"[A-Za-z0-9._-]+", args.name):
        raise SystemExit("--name may only use letters, digits, dot, dash and underscore")
    return cmd_start(args) if args.cmd == "start" else cmd_status(args)


if __name__ == "__main__":
    sys.exit(main())
