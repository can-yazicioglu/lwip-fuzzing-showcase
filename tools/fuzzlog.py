#!/usr/bin/env python3
"""Read libFuzzer logs, single process and fork mode.

A single-process run (the fuzzer started without -fork) prints a status
line for every new input and at every power of two executions ("pulse"):

    #65536  pulse  cov: 1549 ft: 4420 corp: 440/91Kb lim: 378 exec/s: 16384 rss: 324Mb

and, with -print_final_stats=1, "stat::" lines, ending with "Done N runs".

Fork mode (-fork=N -ignore_crashes=1), which keeps fuzzing past a crash,
prints one merged line per job instead:

    #683591: cov: 2593 ft: 4591 corp: 430 exec/s: 12497 oom/timeout/crash: 0/0/0 time: 31s job: 9

and ends with "INFO: exiting". In these lines "#N" counts the executions of
every job so far, but "exec/s" is the speed of the one job that just
finished, a single process. With several jobs in parallel the campaign as a
whole runs faster, so its speed is N divided by the elapsed time. The cov
column is not an edge count either: it starts from the seed corpus's
feature count and then grows by the edges later jobs add (measured in
tools/corpus_coverage.py), so only its growth within one run means
something. A campaign's final coverage is therefore measured by replaying
its corpus with tools/corpus_coverage.py. Three commands use this log:

    tools/fuzzlog.py check LOG [--min-exec-per-sec N]

is gate 2's health check of a fork-mode log. It passes when the run reached
its time budget, coverage at the end is above the coverage at the halfway
mark, and the speed over the whole run is at least N executions a second.
Crashes do not fail the check, because the gate runs with -ignore_crashes so
that a crash, if there is one, does not end a check of the harness's
health. Its output goes into the committed verification log, so it prints
no crash count, and nothing that counts or times fork-mode jobs one by one,
which would hint at how often jobs stopped early (see PUBLIC_FIELDS).

    tools/fuzzlog.py summary RUN_DIR --wall-seconds S --budget S --jobs N
        [--final-coverage JSON] INPUT_DIR...

reads one tree's run of scripts/fuzz.sh (its fuzz.log, corpus, artifacts and
heartbeat.log) and prints its statistics as JSON. Where a number can be
measured twice it is: the speed from libFuzzer's own status line and from
the script's wall clock, the crashes from the log and from the artifact
files, and the corpus from the status line and from the files on disk. The
final coverage comes from the replay that --final-coverage names.

    tools/fuzzlog.py show STATS_JSON

prints such a summary for a person.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

# Single-process status line.
STATUS = re.compile(r"^#(\d+)\s+(\w+)\s+cov: (\d+) ft: (\d+) corp: (\d+)/\S+"
                    r"(?: lim: \d+)? exec/s: (\d+) rss: (\d+)Mb")
STAT = re.compile(r"^stat::(\w+):\s+(\d+)")
DONE = re.compile(r"^Done (\d+) runs in (\d+) second")
# Fork-mode merged line.
FORK = re.compile(r"^#(\d+): cov: (\d+) ft: (\d+) corp: (\d+) exec/s: (\d+) "
                  r"oom/timeout/crash: (\d+)/(\d+)/(\d+) time: (\d+)s job: (\d+)")
FORK_END = re.compile(r"^INFO: exiting: \d+ time: (\d+)s")
# Fork-mode start: the parent's random seed and how many seed inputs it read.
SEED = re.compile(r"^INFO: Seed: (\d+)")
FORK_START = re.compile(r"^INFO: -fork=(\d+): (\d+) seed inputs")
EXIT_CODE = re.compile(r"^INFO: exiting: (\d+) time:")

# Artifact file name prefixes libFuzzer uses, in the order they are reported.
ARTIFACT_KINDS = ("crash", "timeout", "oom", "leak", "slow-unit")


@dataclass
class Point:
    execs: int
    cov: int
    exec_per_sec: int
    time_s: int | None = None       # fork mode only
    crashes: int | None = None      # fork mode only


def parse(path: Path) -> dict:
    """Everything the checks and plots need from one log."""
    text = path.read_text(errors="replace")
    single: list[Point] = []
    fork: list[Point] = []
    stats: dict[str, int] = {}
    done = None
    fork_end = None
    for line in text.splitlines():
        if m := STATUS.match(line):
            single.append(Point(int(m[1]), int(m[3]), int(m[6])))
        elif m := FORK.match(line):
            fork.append(Point(int(m[1]), int(m[2]), int(m[5]), int(m[9]), int(m[8])))
        elif m := STAT.match(line):
            stats[m[1]] = int(m[2])
        elif m := DONE.match(line):
            done = (int(m[1]), int(m[2]))
        elif m := FORK_END.match(line):
            fork_end = int(m[1])
    return {"single": single, "fork": fork, "stats": stats, "done": done, "fork_end": fork_end}


def _coverage_grew(points: list[Point]) -> tuple[bool, str]:
    total = points[-1].execs
    first_half = [p for p in points if p.execs <= total // 2]
    mid = first_half[-1].cov if first_half else points[0].cov
    final = points[-1].cov
    return final > mid, (f"libFuzzer's cov column {points[0].cov} at the start, {mid} by the halfway mark, "
                         f"{final} at the end")


def check(path: Path, min_exec_per_sec: int) -> bool:
    data = parse(path)
    ok = True
    if data["fork"]:
        points = data["fork"]
        if data["fork_end"] is None:
            print("no 'INFO: exiting' line: the fork run did not finish")
            return False
        grew, msg = _coverage_grew(points)
        # The speed of the whole run, not of one job: the number of jobs and
        # the speed of each would hint at how often jobs stopped early. Crash,
        # timeout and out-of-memory counts are not printed either, because
        # this output is committed and crash data stays private.
        speed = points[-1].execs // max(data["fork_end"], 1)
        print(f"fork mode, ran {data['fork_end']} s, {msg}")
        print(f"{speed} exec/s over the whole run (minimum {min_exec_per_sec})")
        ok = ok and grew and speed >= min_exec_per_sec
        if not grew:
            print("coverage did not grow past the halfway mark")
        if speed < min_exec_per_sec:
            print("speed below the minimum")
    elif data["single"]:
        points = data["single"]
        if data["done"] is None:
            print("no 'Done N runs' line: the run did not end normally")
            return False
        grew, msg = _coverage_grew(points)
        print(f"single process, runs {data['done'][0]} in {data['done'][1]} s, {msg}")
        speed = data["stats"].get("average_exec_per_sec")
        if speed is None:
            print("no stat::average_exec_per_sec line (run with -print_final_stats=1)")
            ok = False
        else:
            print(f"average {speed} exec/s (minimum {min_exec_per_sec}), "
                  f"peak rss {data['stats'].get('peak_rss_mb')} MB")
            ok = ok and speed >= min_exec_per_sec
        ok = ok and grew
        if not grew:
            print("coverage did not rise in the second half of the run")
    else:
        print("no status lines in the log")
        return False
    return ok


def _files(directory: Path) -> list[Path]:
    return [f for f in directory.iterdir() if f.is_file()] if directory.is_dir() else []


def _heartbeats(path: Path) -> list[tuple[int, int | None]]:
    """(unix time, executions in the latest status line or None) per heartbeat."""
    beats = []
    if path.is_file():
        for line in path.read_text().splitlines():
            stamp, _, status = line.partition(" ")
            m = FORK.match(status)
            beats.append((int(stamp), int(m[1]) if m else None))
    return beats


def summary(run_dir: Path, inputs: list[Path], wall_seconds: int, budget: int, jobs: int,
            stopped_early: str | None, final_coverage: Path | None = None,
            fuzzer: str = "fuzz_lwip") -> dict:
    """Statistics of one tree's run of scripts/fuzz.sh, as a JSON-ready dict."""
    lines = (run_dir / "fuzz.log").read_text(errors="replace").splitlines()
    seed = next((int(m[1]) for line in lines if (m := SEED.match(line))), None)
    start = next((m for line in lines if (m := FORK_START.match(line))), None)
    exit_code = next((int(m[1]) for line in reversed(lines) if (m := EXIT_CODE.match(line))), None)
    fork_end = next((int(m[1]) for line in reversed(lines) if (m := FORK_END.match(line))), None)
    # The last merged status line. Fork mode prints one each time a job
    # finishes, so jobs still running at the end are merged after it.
    last = next((m for line in reversed(lines) if (m := FORK.match(line))), None)
    status_lines = sum(1 for line in lines if FORK.match(line))

    corpus = _files(run_dir / "corpus")
    artifacts = _files(run_dir / "artifacts")
    by_kind = {kind: sum(1 for f in artifacts if f.name.startswith(kind + "-")) for kind in ARTIFACT_KINDS}
    by_kind["other"] = len(artifacts) - sum(by_kind.values())

    beats = _heartbeats(run_dir / "heartbeat.log")
    gaps = [b[0] - a[0] for a, b in pairwise(beats)]
    timed = [b for b in beats if b[1] is not None]
    beat_rate = None
    if len(timed) >= 2 and timed[-1][0] > timed[0][0]:
        beat_rate = round((timed[-1][1] - timed[0][1]) / (timed[-1][0] - timed[0][0]))

    execs = int(last[1]) if last else 0
    # A job that ends within its first second reports 0 exec/s (libFuzzer
    # divides by whole seconds), so those carry no speed and are left out.
    job_speeds = sorted(s for line in lines if (m := FORK.match(line)) and (s := int(m[5])) > 0)
    replay = None
    if final_coverage is not None and final_coverage.is_file() and final_coverage.stat().st_size:
        measured = json.loads(final_coverage.read_text())
        replay = {key: measured[key] for key in (
            "files", "edges", "edge_count_features", "stack_depth_features", "libfuzzer_features",
            "edge_counters", "edges_sha256", "edge_count_features_sha256", "binary_sha256", "compiler")}
    return {
        "run_dir": str(run_dir),
        # Which build of the harness ran: fuzz_lwip, or a variant such as
        # fuzz_lwip_igmp (the same target plus a custom mutator).
        "fuzzer": fuzzer,
        "budget_seconds": budget,
        "jobs": jobs,
        # Whether the watchdog stopped the run, and why. The reason stays
        # private, because the size of the log or the number of artifact
        # files at which it stopped grows with the number of crashes.
        "stopped_early": "yes, by the watchdog of scripts/fuzz.sh" if stopped_early else None,
        "stopped_early_reason": stopped_early,
        "libfuzzer_seed": seed,
        "libfuzzer_exit_code": exit_code,
        "inputs_read_at_start": int(start[2]) if start else None,
        "input_dirs": {str(d): len(_files(d)) for d in inputs},
        "fuzzing_seconds_libfuzzer": fork_end,
        "wall_seconds_script": wall_seconds,
        "status_lines": status_lines,
        "total_executions": execs,
        # The campaign's speed, all jobs together, by two clocks.
        "exec_per_sec_total_libfuzzer_clock": round(execs / fork_end) if fork_end else 0,
        "exec_per_sec_total_wall_clock": round(execs / wall_seconds) if wall_seconds else 0,
        "exec_per_sec_total_between_heartbeats": beat_rate,
        # The speed of one process: the median of the finished jobs' own speeds.
        "exec_per_sec_one_process_median": job_speeds[len(job_speeds) // 2] if job_speeds else 0,
        # The final coverage, measured by replaying every input of the run
        # (tools/corpus_coverage.py). libFuzzer's last status line follows
        # it, but its cov column is not an edge count in fork mode.
        "final_coverage_replay": replay,
        "last_status_cov_libfuzzer": int(last[2]) if last else 0,
        "last_status_ft_libfuzzer": int(last[3]) if last else 0,
        "corpus_libfuzzer_last_status": int(last[4]) if last else 0,
        "corpus_new_files": len(corpus),
        "corpus_new_bytes": sum(f.stat().st_size for f in corpus),
        "counted_by_libfuzzer": {
            "crash": int(last[8]) if last else 0,
            "timeout": int(last[7]) if last else 0,
            "oom": int(last[6]) if last else 0,
        },
        "artifact_files": by_kind,
        "heartbeats": len(beats),
        "longest_heartbeat_gap_seconds": max(gaps) if gaps else None,
    }


def show(stats: dict) -> None:
    """A few lines of the summary for a person."""
    s = stats
    reason = s.get("stopped_early_reason") or s["stopped_early"]
    early = f", stopped early: {reason}" if s["stopped_early"] else ""
    print(f"{s.get('fuzzer', 'fuzz_lwip')}: fuzzed {s['fuzzing_seconds_libfuzzer']} s by libFuzzer's clock, "
          f"{s['wall_seconds_script']} s "
          f"by the script's (budget {s['budget_seconds']} s, {s['jobs']} jobs, libFuzzer seed "
          f"{s['libfuzzer_seed']}, exit status {s['libfuzzer_exit_code']}{early})")
    print(f"executions: {s['total_executions']:,}. All jobs together: "
          f"{s['exec_per_sec_total_libfuzzer_clock']:,} exec/s by libFuzzer's clock, "
          f"{s['exec_per_sec_total_wall_clock']:,} by the script's, "
          f"{s['exec_per_sec_total_between_heartbeats']} between heartbeats. "
          f"One process: median {s['exec_per_sec_one_process_median']:,} exec/s")
    r = s["final_coverage_replay"]
    if r:
        print(f"final coverage, replaying all {r['files']:,} inputs: {r['edges']:,} edges, "
              f"{r['edge_count_features']:,} edge-count features, {r['stack_depth_features']} "
              f"stack-depth features")
    else:
        print("final coverage: no replay measurement")
    print(f"libFuzzer's last status line: cov {s['last_status_cov_libfuzzer']:,} "
          f"(not an edge count in fork mode), ft {s['last_status_ft_libfuzzer']:,}")
    print(f"corpus: {s['corpus_new_files']:,} new inputs ({s['corpus_new_bytes']:,} bytes) on disk, "
          f"{s['inputs_read_at_start']} inputs read at the start, "
          f"{s['corpus_libfuzzer_last_status']:,} in libFuzzer's last status line "
          f"(of {s['status_lines']})")
    c = s["counted_by_libfuzzer"]
    a = s["artifact_files"]
    print(f"libFuzzer counted {c['crash']} crash(es), {c['timeout']} timeout(s), {c['oom']} oom(s). "
          f"Artifact files: {a['crash']} crash, {a['timeout']} timeout, {a['oom']} oom, "
          f"{a['leak']} leak, {a['slow-unit']} slow, {a['other']} other")
    print(f"heartbeats: {s['heartbeats']}, longest gap {s['longest_heartbeat_gap_seconds']} s")


# The fields of a summary that may be committed. A crash count, an artifact
# count or the libFuzzer exit status (77 or 1 when crashes were found) would
# reveal that a tree crashed and roughly how often, which is exactly what the
# disclosure rule keeps private, so none of those is listed here. Nor is
# anything that counts fork-mode jobs or times them one by one. libFuzzer
# starts a new job whenever one stops early on a crash, a timeout or an
# out-of-memory error, so the number of status lines, or the speed of one job
# next to the speed of all of them, would hint at how often a tree crashed.
# For the same reason only the fact that the watchdog stopped a run is
# public, not the cap it reached.
PUBLIC_FIELDS = (
    "fuzzer", "budget_seconds", "jobs", "stopped_early", "libfuzzer_seed",
    "inputs_read_at_start", "fuzzing_seconds_libfuzzer", "wall_seconds_script",
    "total_executions", "exec_per_sec_total_libfuzzer_clock",
    "exec_per_sec_total_wall_clock", "exec_per_sec_total_between_heartbeats",
    "final_coverage_replay", "last_status_cov_libfuzzer", "last_status_ft_libfuzzer",
    "corpus_new_files", "corpus_new_bytes", "corpus_libfuzzer_last_status",
    "heartbeats", "longest_heartbeat_gap_seconds",
)
# The fields that must never reach a committed file or a CI log.
PRIVATE_FIELDS = (
    "counted_by_libfuzzer", "artifact_files", "libfuzzer_exit_code",
    "status_lines", "exec_per_sec_one_process_median", "stopped_early_reason",
)


def public(stats: dict) -> dict:
    """A summary with only the fields that may be committed (no crash, timeout,
    out-of-memory or exit-status information). input_dirs is reduced to the
    base name of each corpus and its file count, dropping absolute paths."""
    out = {k: stats[k] for k in PUBLIC_FIELDS if k in stats}
    out["input_dirs"] = {Path(p).name: n for p, n in stats.get("input_dirs", {}).items()}
    leaked = [k for k in PRIVATE_FIELDS if k in out]
    if leaked or "crash" in json.dumps(out).lower():
        raise SystemExit(f"public stats would leak crash information: {leaked}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="gate 2 health check of one run")
    c.add_argument("log", type=Path)
    c.add_argument("--min-exec-per-sec", type=int, default=1000)
    s = sub.add_parser("summary", help="statistics of one tree's run of scripts/fuzz.sh, as JSON")
    s.add_argument("run_dir", type=Path)
    s.add_argument("inputs", type=Path, nargs="*", help="the read-only input corpora of the run")
    s.add_argument("--wall-seconds", type=int, required=True)
    s.add_argument("--budget", type=int, required=True)
    s.add_argument("--jobs", type=int, required=True)
    s.add_argument("--stopped-early", default=None)
    s.add_argument("--final-coverage", type=Path, default=None,
                   help="JSON from tools/corpus_coverage.py measure over all inputs of the run")
    s.add_argument("--fuzzer", default="fuzz_lwip", help="the harness build that ran")
    w = sub.add_parser("show", help="print a summary written by the summary command")
    w.add_argument("stats", type=Path)
    p = sub.add_parser("public", help="the committable subset of a summary (no crash information)")
    p.add_argument("stats", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        ok = check(args.log, args.min_exec_per_sec)
        print("PASS" if ok else "FAIL")
        return 0 if ok else 1
    if args.command == "summary":
        stats = summary(args.run_dir, args.inputs, args.wall_seconds, args.budget, args.jobs,
                        args.stopped_early, args.final_coverage, args.fuzzer)
        print(json.dumps(stats, indent=2))
        return 0
    if args.command == "show":
        show(json.loads(args.stats.read_text()))
        return 0
    if args.command == "public":
        print(json.dumps(public(json.loads(args.stats.read_text())), indent=2))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
