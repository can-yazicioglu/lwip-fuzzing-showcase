#!/usr/bin/env python3
"""Measure the source coverage of the evaluation's trials over time.

    eval/measure.py --name NAME [--arms ARM ...] [--workers N] [--redo]

For every finished trial of campaign NAME (eval/run.py) it takes the inputs
the trial kept (libFuzzer's corpus plus the seeds, AFL++'s queue, never the
crash or hang files), each with the time it was found, and replays them
through a source-coverage build at a series of time points (POINTS, cut at
the trial's budget). It writes ARM/tI/coverage.json with three line counts
per point, over the 34 lwIP files with code in both harnesses' builds
(matrix.py, COMMON_FILES), and the same over every lwIP file the harness
compiles:

  M1  lines executed by the harness's startup or by any input so far
  M2  M1 minus the lines the startup alone executes: what fuzzing added
  M3  lines executed while the inputs ran (our harness only, the boot left
      out the way Phase 3 measures it, by resetting the counters after it)

plus branch counts for M1 and M2, the per-file numbers at the end of the
budget, and the final M1 line set, for set comparisons between arms.

The two harnesses build lwIP with different configurations, so a line of a
common file can be code in one build and not in the other (a statistics
macro, a feature one configuration leaves out). M1 and M2 are therefore
also counted over the joint lines of the tree: the lines of the common
files that are code in both our coverage build and lwIP's (for lwIP's
harness, the program the arm runs, otherwise UH_BINARY). Comparisons
between the harnesses use these joint counts.

When an input was found: AFL++ writes it into the queue file's name
(time:MS since the start). libFuzzer does not, so the file's modification
time is used, minus the trial's start from meta.json. Inputs found after the
budget are left out, so both engines get exactly the same wall-clock budget.

Our harness (cov_lwip) runs a whole batch of inputs in one process, with the
snapshot restore between inputs (exact, tools/check_determinism.py), and
LWIP_FUZZ_PROFILE_AFTER_BOOT gives the inputs-only profile. lwIP's harness
reads one input per process, so each input runs in a process of its own and
the profile runtime merges them as they finish (LLVM_PROFILE_FILE with %m).
Its coverage build reads a fixed clock (eval/uh/replay_clock.c), so the
timers its setup armed are due when the input runs, as under AFL++, however
fast the machine is (eval/check_replay_clock.py checks it).

Every line count is computed twice at the end of the budget, from the LCOV
export and from llvm-cov's own per-file summary, and the two must agree.
Must not run as root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import COMMON_FILES, ROOT, Arm, all_arms

POINTS = (0, 900, 1800, 3600, 7200, 14400, 21600, 28800, 43200, 57600, 72000, 86400)
UH_INPUT_TIMEOUT_S = 10
OURS_RUN_TIMEOUT_S = 6 * 3600


def refuse_root() -> None:
    if os.geteuid() == 0:
        raise SystemExit("refusing to run as root: harness binaries must run as a normal user")


@cache
def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


@cache
def llvm(name: str) -> str:
    for candidate in (f"{name}-18", name):
        found = shutil.which(candidate)
        if found:
            return found
    raise SystemExit(f"{name} not found")


def time_points(budget: int) -> list[int]:
    return [p for p in POINTS if p < budget] + [budget]


# ------------------------------------------------------------------ inputs


def files_in(directory: Path) -> list[Path]:
    """Regular files under a directory, recursively, in a stable order,
    leaving out hidden files and directories (AFL++ keeps state in .state)."""
    found = []
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_file():
            found.append(path)
    return found


AFL_TIME = re.compile(r"(?:^|,)time:(\d+)(?:,|$)")


def trial_inputs(arm: Arm, d: Path, meta: dict) -> list[tuple[float, Path]]:
    """(seconds after the trial's start, file) for every input the trial kept."""
    if arm.engine == "libfuzzer":
        start = meta["start_epoch"]
        found = [(0.0, p) for p in files_in(ROOT / arm.seeds)]
        found += [(max(0.0, p.stat().st_mtime - start), p) for p in files_in(d / "corpus")]
        return found
    queue = d / "afl" / "default" / "queue"
    found = []
    for p in files_in(queue):
        if p.parent != queue:
            continue
        m = AFL_TIME.search(p.name)
        if m is None:
            raise SystemExit(f"{p}: no time: field in an AFL++ queue file name")
        found.append((int(m.group(1)) / 1000.0, p))
    return found


def trial_execs(arm: Arm, d: Path) -> int | None:
    """Executions the engine reports at the end: AFL++'s execs_done, or the
    count of libFuzzer's last status line."""
    if arm.engine == "aflpp":
        try:
            for line in (d / "afl" / "default" / "fuzzer_stats").read_text().splitlines():
                key, _, value = line.partition(":")
                if key.strip() == "execs_done":
                    return int(value.strip())
        except OSError:
            return None
        return None
    try:
        with (d / "run.log").open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 65536))
            tail = f.read().decode(errors="replace")
    except OSError:
        return None
    counts = re.findall(r"^#(\d+): cov:", tail, flags=re.MULTILINE)
    return int(counts[-1]) if counts else None


# ---------------------------------------------------------------- replays


def run_ours(arm: Arm, inputs: list[Path], out: Path, work: Path) -> Path | None:
    """Inputs-only profile of a batch through our coverage build, or None for
    an empty batch."""
    if not inputs:
        return None
    listing = work / f"{out.stem}.list"
    listing.write_text("".join(f"{p}\n" for p in inputs))
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LLVM_PROFILE_FILE": str(work / "unused.profraw"),
           "LWIP_FUZZ_PROFILE_AFTER_BOOT": str(out), "LWIP_FUZZ_INPUT_LIST": str(listing)}
    proc = subprocess.run([str(ROOT / arm.cov_binary)], env=env, cwd=work, capture_output=True, text=True,
                          timeout=OURS_RUN_TIMEOUT_S, check=False)
    if proc.returncode != 0 or not out.is_file():
        raise RuntimeError(f"{arm.cov_binary} failed on a batch of {len(inputs)} inputs "
                           f"(status {proc.returncode}): {proc.stderr[-500:]}")
    return out


def run_uh(arm: Arm, inputs: list[Path], pool: Path) -> tuple[Path | None, int]:
    """Merged profile of a batch through lwIP's coverage build, one process
    per input, and the number of inputs that did not run to the end."""
    if not inputs:
        return None, 0
    pool.mkdir(parents=True, exist_ok=True)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LLVM_PROFILE_FILE": str(pool / "%m.profraw")}
    failed = 0
    for p in inputs:
        try:
            proc = subprocess.run([str(ROOT / arm.cov_binary), str(p)], env=env, cwd=pool,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=UH_INPUT_TIMEOUT_S, check=False)
            failed += proc.returncode != 0
        except subprocess.TimeoutExpired:
            failed += 1
    raws = sorted(pool.glob("*.profraw"))
    if len(raws) != 1:
        raise RuntimeError(f"expected one merged profile in {pool}, found {len(raws)}")
    return raws[0], failed


def merge(raws: list[Path], out: Path) -> Path:
    subprocess.run([llvm("llvm-profdata"), "merge", "-sparse", "-o", str(out), *map(str, raws)], check=True)
    return out


# ---------------------------------------------------------- line extraction


def source_root(arm: Arm) -> Path:
    """The directory the coverage build's source paths start from."""
    if arm.harness == "ours":
        return ROOT / "third_party" / f"lwip-{arm.tree}"
    return ROOT / "build" / "eval" / arm.tree / "uh-cov"


_SPANS: dict[str, dict[str, set[int]]] = {}
_CODE: dict[str, dict[str, set[int]]] = {}


def function_lines(arm: Arm, profdata: Path) -> dict[str, set[int]]:
    """Per lwIP file, the lines inside the code regions of its own functions.

    llvm-cov's per-file view (show, LCOV) also marks a #define line as run
    when an expanded macro runs, while its summary (report, export
    -summary-only) counts lines function by function and leaves those out.
    The evaluation counts lines the way the summary does: a covered line of
    the LCOV export counts only if it lies in a code region of a function
    defined in that file. The regions are fixed by the binary, so this is
    computed once per coverage build."""
    key = arm.cov_binary
    if key not in _SPANS:
        out = subprocess.run([llvm("llvm-cov"), "export", "-format=text", f"-instr-profile={profdata}",
                              str(ROOT / arm.cov_binary)], capture_output=True, text=True, check=True).stdout
        root = source_root(arm).resolve()
        spans: dict[str, set[int]] = {}
        for fn in json.loads(out)["data"][0]["functions"]:
            try:
                rel = Path(fn["filenames"][0]).resolve().relative_to(root).as_posix()
            except ValueError:
                continue
            for region in fn["regions"]:
                line_start, _, line_end, _, _, file_id, _, kind = region[:8]
                if file_id == 0 and kind == 0:  # a code region in the function's own file
                    spans.setdefault(rel, set()).update(range(line_start, line_end + 1))
        _SPANS[key] = spans
    return _SPANS[key]


def lcov_sets(arm: Arm, profdata: Path) -> tuple[dict[str, set[int]], dict[str, set[tuple]]]:
    """Per lwIP file (src/...): the covered lines (counted as llvm-cov's
    summary counts them, see function_lines) and the taken branches.

    It also keeps the build's code lines in _CODE: the lines the LCOV export
    lists at all (llvm-cov's executable lines, run or not) that lie in a
    function's code region. They depend on the binary only, not on the
    profile. Inside a function body, a comment, a blank line and a line of a
    preprocessor branch the build leaves out are not code lines."""
    spans = function_lines(arm, profdata)
    code: dict[str, set[int]] = {}
    out = subprocess.run([llvm("llvm-cov"), "export", "-format=lcov", f"-instr-profile={profdata}",
                          str(ROOT / arm.cov_binary)], capture_output=True, text=True, check=True).stdout
    root = source_root(arm)
    lines: dict[str, set[int]] = {}
    branches: dict[str, set[tuple]] = {}
    current = None
    for row in out.splitlines():
        if row.startswith("SF:"):
            path = Path(row[3:])
            try:
                rel = path.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                rel = None
            current = rel if rel and rel.startswith("src/") else None
            if current is not None:
                lines.setdefault(current, set())
                branches.setdefault(current, set())
                code.setdefault(current, set())
        elif current is None:
            continue
        elif row.startswith("DA:"):
            line, count = row[3:].split(",")[:2]
            if int(line) in spans.get(current, ()):
                code[current].add(int(line))
                if int(count) > 0:
                    lines[current].add(int(line))
        elif row.startswith("BRDA:"):
            line, block, branch, taken = row[5:].split(",")
            if taken not in ("-", "0"):
                branches[current].add((int(line), block, branch))
    _CODE.setdefault(arm.cov_binary, code)
    return lines, branches


def summary_counts(arm: Arm, profdata: Path) -> dict[str, tuple[int, int, int]]:
    """(covered lines, covered branches, code lines) per lwIP file from
    llvm-cov's own summary, the second way of computing the numbers."""
    out = subprocess.run([llvm("llvm-cov"), "export", "-summary-only", f"-instr-profile={profdata}",
                          str(ROOT / arm.cov_binary)], capture_output=True, text=True, check=True).stdout
    root = source_root(arm).resolve()
    result = {}
    for f in json.loads(out)["data"][0]["files"]:
        try:
            rel = Path(f["filename"]).resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel.startswith("src/"):
            result[rel] = (f["summary"]["lines"]["covered"], f["summary"]["branches"]["covered"],
                           f["summary"]["lines"]["count"])
    return result


def count(sets: dict[str, set], files: tuple[str, ...] | None = None) -> int:
    return sum(len(v) for k, v in sets.items() if files is None or k in files)


def union(a: dict[str, set], b: dict[str, set]) -> dict[str, set]:
    return {k: a.get(k, set()) | b.get(k, set()) for k in set(a) | set(b)}


def minus(a: dict[str, set], b: dict[str, set]) -> dict[str, set]:
    return {k: v - b.get(k, set()) for k, v in a.items()}


# -------------------------------------------------------------- baselines


def baseline(arm: Arm, work: Path) -> tuple[dict, dict]:
    """The lines and branches the harness's startup alone executes."""
    work.mkdir(parents=True, exist_ok=True)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LLVM_PROFILE_FILE": str(work / "startup.profraw")}
    if arm.harness == "ours":
        cmd = [str(ROOT / arm.cov_binary)]
    else:
        # lwIP's harness needs an input file. An empty one runs the startup
        # only for the multi-packet programs. lwip_fuzz (single packet) still
        # passes one empty frame to the stack, so its startup set also holds
        # the lines that drop it.
        empty = work / "empty.bin"
        empty.write_bytes(b"")
        cmd = [str(ROOT / arm.cov_binary), str(empty)]
    subprocess.run(cmd, env=env, cwd=work, capture_output=True, check=True, timeout=600)
    prof = merge([work / "startup.profraw"], work / "startup.profdata")
    return lcov_sets(arm, prof)


# -------------------------------------------------------------- one trial


def code_lines(arm: Arm, work: Path) -> dict[str, set[int]]:
    """The code lines per lwIP file of an arm's coverage build (lcov_sets),
    found from a startup profile the first time a build is asked for."""
    if arm.cov_binary not in _CODE:
        baseline(arm, work)
    return _CODE[arm.cov_binary]


def joint_lines(arm: Arm, work: Path) -> dict[str, set[int]]:
    """Per common file, the lines that are code in both harnesses' coverage
    builds of the arm's tree."""
    arms = all_arms()
    ours = arms[f"lf-{arm.tree}"]
    upstream = arm if arm.harness == "upstream" else arms[f"uh-{arm.tree}"]
    a = code_lines(ours, work / "joint-ours")
    b = code_lines(upstream, work / "joint-upstream")
    return {f: a.get(f, set()) & b.get(f, set()) for f in COMMON_FILES}


def restrict(sets: dict[str, set], keep: dict[str, set]) -> dict[str, set]:
    return {k: v & keep[k] for k, v in sets.items() if k in keep}


def measure_trial(arm: Arm, d: Path, scratch: Path) -> dict:
    meta = json.loads((d / "meta.json").read_text())
    budget = int(meta["seconds"])
    points = time_points(budget)
    found = trial_inputs(arm, d, meta)
    kept = sorted(((t, p) for t, p in found if t <= budget), key=lambda x: (x[0], str(x[1])))
    work = Path(tempfile.mkdtemp(prefix=f"{arm.name}-{d.name}-", dir=scratch))
    try:
        start_lines, start_branches = baseline(arm, work / "startup")
        own = _CODE[arm.cov_binary]
        empty = [f for f in COMMON_FILES if not own.get(f)]
        if empty:
            raise RuntimeError(f"{arm.cov_binary} has no code in {', '.join(empty)}, fix COMMON_FILES")
        joint = joint_lines(arm, work)
        bucket_profiles: list[Path] = []
        failures = 0
        rows = []
        previous = -1.0
        final_sets = None
        for i, point in enumerate(points):
            batch = [p for t, p in kept if previous < t <= point]
            previous = point
            if arm.harness == "ours":
                prof = run_ours(arm, batch, work / f"bucket{i}.profraw", work)
            else:
                prof, failed = run_uh(arm, batch, work / f"pool{i}")
                failures += failed
            if prof is not None:
                bucket_profiles.append(prof)
            n_inputs = sum(1 for t, _ in kept if t <= point)
            if bucket_profiles:
                cumulative = merge(bucket_profiles, work / f"cumulative{i}.profdata")
                lines, branches = lcov_sets(arm, cumulative)
            else:
                cumulative, lines, branches = None, {}, {}
            if arm.harness == "ours":
                m3_lines = lines
                m1_lines = union(start_lines, lines)
                m1_branches = union(start_branches, branches)
            else:
                m3_lines = None
                m1_lines, m1_branches = lines or start_lines, branches or start_branches
            m2_lines = minus(m1_lines, start_lines)
            m2_branches = minus(m1_branches, start_branches)
            row = {"t": point, "inputs": n_inputs,
                   "m1_lines_common": count(m1_lines, COMMON_FILES), "m2_lines_common": count(m2_lines, COMMON_FILES),
                   "m1_lines_joint": count(restrict(m1_lines, joint)),
                   "m2_lines_joint": count(restrict(m2_lines, joint)),
                   "m1_lines_all": count(m1_lines), "m2_lines_all": count(m2_lines),
                   "m1_branches_common": count(m1_branches, COMMON_FILES),
                   "m2_branches_common": count(m2_branches, COMMON_FILES)}
            if m3_lines is not None:
                row["m3_lines_common"] = count(m3_lines, COMMON_FILES)
                row["m3_lines_all"] = count(m3_lines)
            rows.append(row)
            if i == len(points) - 1:
                final_sets = (m1_lines, m2_lines, m3_lines, cumulative, lines, branches)

        m1_lines, m2_lines, m3_lines, cumulative, raw_lines, raw_branches = final_sets
        # The second computation: llvm-cov's own per-file summary of the
        # profile the final numbers came from must give the same covered
        # line, covered branch and code line counts as the sets taken from
        # the LCOV export.
        agree = cumulative is not None
        if cumulative is not None:
            summary = summary_counts(arm, cumulative)
            for f in set(raw_lines) | set(summary) | set(own):
                mine = (len(raw_lines.get(f, set())), len(raw_branches.get(f, set())), len(own.get(f, set())))
                if mine != summary.get(f, (0, 0, 0)):
                    agree = False
        per_file = {f: {"code": len(own.get(f, set())), "joint": len(joint[f]), "m1": len(m1_lines.get(f, set())),
                        "m2": len(m2_lines.get(f, set()))} for f in COMMON_FILES}
        if m3_lines is not None:
            for f in COMMON_FILES:
                per_file[f]["m3"] = len(m3_lines.get(f, set()))
        return {
            "campaign": meta["campaign"], "arm": arm.name, "trial": meta["trial"], "harness": arm.harness,
            "engine": arm.engine, "tree": arm.tree, "budget": budget, "execs": trial_execs(arm, d),
            "inputs_kept": len(kept),
            "inputs_after_budget": len(found) - len(kept), "all_inputs_replayed": failures == 0,
            "startup_lines_common": count(start_lines, COMMON_FILES), "startup_lines_all": count(start_lines),
            "startup_lines_joint": count(restrict(start_lines, joint)),
            "code_lines_common": count(own, COMMON_FILES), "joint_lines": count(joint),
            "points": rows, "per_file_final": per_file, "two_way_agree": agree,
            "fuzz_binary_sha256": meta.get("binary_sha256", {}),
            "cov_binary_sha256": file_sha256(ROOT / arm.cov_binary),
            "final_m1_line_set": {f: sorted(v) for f, v in sorted(m1_lines.items()) if v},
            "measured": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


# -------------------------------------------------------------------- main


def done_trials(name: str, arms: dict[str, Arm], wanted: list[str] | None) -> list[tuple[Arm, Path]]:
    base = ROOT / "out" / "eval" / name
    found = []
    for arm_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        if arm_dir.name not in arms or (wanted and arm_dir.name not in wanted):
            continue
        for d in sorted(arm_dir.glob("t*")):
            if not re.fullmatch(r"t\d+", d.name):
                continue
            try:
                meta = json.loads((d / "meta.json").read_text())
            except (OSError, ValueError):
                continue
            if meta.get("status") == "done":
                found.append((arms[arm_dir.name], d))
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--arms", nargs="*")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--redo", action="store_true", help="measure trials that already have coverage.json")
    args = parser.parse_args()
    refuse_root()
    arms = all_arms()
    todo = [(a, d) for a, d in done_trials(args.name, arms, args.arms)
            if args.redo or not (d / "coverage.json").is_file()]
    scratch = ROOT / "out" / "eval" / args.name / ".measure-tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    print(f"measuring {len(todo)} trial(s) with {args.workers} worker(s)", flush=True)

    def one(item: tuple[Arm, Path]) -> str:
        arm, d = item
        started = time.time()
        result = measure_trial(arm, d, scratch)
        tmp = d / "coverage.json.tmp"
        tmp.write_text(json.dumps(result, indent=1) + "\n")
        tmp.replace(d / "coverage.json")
        last = result["points"][-1]
        flag = "" if result["two_way_agree"] else "  TWO-WAY CHECK FAILED"
        return (f"{arm.name} {d.name}: {result['inputs_kept']} inputs, M1 {last['m1_lines_common']} "
                f"M2 {last['m2_lines_common']} lines (common files), M2 {last['m2_lines_joint']} of "
                f"{result['joint_lines']} joint lines, {time.time() - started:.0f} s{flag}")

    failed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(one, item): item for item in todo}
        for future, (arm, d) in futures.items():
            try:
                print(future.result(), flush=True)
            except Exception as exc:  # noqa: BLE001 - report every failed trial, then fail
                failed += 1
                print(f"{arm.name} {d.name}: measurement failed: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
