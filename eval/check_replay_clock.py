#!/usr/bin/env python3
"""Check the replay clock of lwIP's coverage build against real pauses.

    eval/check_replay_clock.py

lwIP's harness reads the real monotonic clock, and eval/uh/replay_clock.c
replaces it in the coverage build (uh-cov) that eval/measure.py replays the
inputs through (the C file says why). This script shows that the replacement
does what it claims, on master and lwIP's own seeds (the seeds of the uh
arms), for each of lwIP's three programs.

It links a copy of each uh-cov program without replay_clock.c, from the
same object files, so that copy reads the real clock as lwIP's harness
does. Then it replays every seed through both and compares the covered line
sets over all lwIP files:

  real clock, no pause          = replay clock with EVAL_REPLAY_JUMP_MS=0
  real clock, 1.5 s pause       = replay clock with EVAL_REPLAY_JUMP_MS=1500
  real clock, PAUSE_S s pause   = replay clock as measured (1 h jump)
  replay clock with a pause     = replay clock without one

A pause is real time between the harness's setup and its input: the input
comes through a FIFO whose writer waits that long. PAUSE_S is twice DHCP's
60 s coarse timer, the longest timer of the setup, so from there on the
real clock puts the harness in the state the 1 h jump gives it, the state
AFL++ runs it in for all but the first two minutes of a trial.

It takes about two and a half minutes (the pauses run in parallel). Exit
status 0 when all four equalities hold for all three programs. Must not
run as root, run eval/build.sh first.
"""

from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
from matrix import COMMON_FILES, ROOT, UH_PROGRAMS, all_arms

TREE = "master"
PAUSE_S = 125.0
SHORT_PAUSE_S = 1.5
OBJECTS = {"lwip_fuzz": "fuzz.o", "lwip_fuzz2": "fuzz2.o", "lwip_fuzz3": "fuzz3.o"}
# The replays wait in parallel, but llvm-cov runs one at a time: its export
# of a whole build takes a lot of memory.
ANALYSIS = threading.Lock()


def link_real_clock(program: str) -> str:
    """A copy of uh-cov/PROGRAM linked without replay_clock.c, as a path
    relative to the repository root."""
    objdir = ROOT / "build" / "eval" / TREE / "uh-cov" / "test" / "fuzz"
    out = ROOT / "build" / "eval" / TREE / "uh-cov-realclock" / program
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["clang", "-O1", "-g", "-fprofile-instr-generate", "-fcoverage-mapping",
                    "-Wl,-T,lwip_state.ld", "-o", str(out), OBJECTS[program], "fuzz_common.o", "fuzz_mem.o",
                    "liblwipapps.a", "liblwipcommon.a", "-lm", "-lutil", "-pthread", "-lrt"],
                   cwd=objdir, check=True, capture_output=True)
    return str(out.relative_to(ROOT))


def wrapped(path: str) -> bool:
    names = subprocess.run([measure.llvm("llvm-nm"), str(ROOT / path)], capture_output=True, text=True,
                           check=True).stdout
    return "__wrap_clock_gettime" in names and "__wrap_fread" in names


def replay_one(binary: str, seed: Path, work: Path, pause: float, jump: int | None) -> int:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
           "LLVM_PROFILE_FILE": str(work / f"{seed.stem}.profraw")}
    if jump is not None:
        env["EVAL_REPLAY_JUMP_MS"] = str(jump)
    arg = str(seed)
    if pause:
        fifo = work / f"{seed.stem}.fifo"
        os.mkfifo(fifo)
        data = seed.read_bytes()

        def writer() -> None:
            time.sleep(pause)
            with open(fifo, "wb") as w:
                w.write(data)

        threading.Thread(target=writer, daemon=True).start()
        arg = str(fifo)
    proc = subprocess.run([str(ROOT / binary), arg], env=env, cwd=work, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=PAUSE_S + 120, check=False)
    return proc.returncode


def replay(arm: measure.Arm, seeds: list[Path], scratch: Path, pause: float = 0.0,
           jump: int | None = None) -> dict[str, set[int]]:
    """Covered lines per lwIP file of all seeds, each in a process of its own."""
    work = Path(tempfile.mkdtemp(prefix="clock-", dir=scratch))
    with ThreadPoolExecutor(max_workers=len(seeds)) as pool:
        codes = list(pool.map(lambda s: replay_one(arm.cov_binary, s, work, pause, jump), seeds))
    if any(codes):
        raise RuntimeError(f"{arm.cov_binary} failed on a seed (exit codes {codes})")
    with ANALYSIS:
        profile = measure.merge(sorted(work.glob("*.profraw")), work / "all.profdata")
        lines, _ = measure.lcov_sets(arm, profile)
    return {f: v for f, v in lines.items() if v}


def differing(a: dict[str, set[int]], b: dict[str, set[int]]) -> int:
    return sum(len(a.get(f, set()) ^ b.get(f, set())) for f in set(a) | set(b))


def check(seeds: list[Path], scratch: Path) -> tuple[bool, list[str]]:
    ok = True
    report: list[str] = []
    arms = {p: all_arms()[f"uhsel-{p}-{TREE}"] for p in UH_PROGRAMS}
    real = {p: dataclasses.replace(a, cov_binary=link_real_clock(p)) for p, a in arms.items()}
    for p in UH_PROGRAMS:
        a, r = wrapped(arms[p].cov_binary), wrapped(real[p].cov_binary)
        ok = ok and a and not r
        report.append(f"{arms[p].cov_binary} has the replay clock: {a}, {real[p].cov_binary}: {r}")
    short_ms = int(SHORT_PAUSE_S * 1000)
    names = ["real clock, no pause", f"real clock, {SHORT_PAUSE_S:g} s pause", f"real clock, {PAUSE_S:g} s pause",
             "replay clock, jump 0", f"replay clock, jump {short_ms} ms", "replay clock, as measured",
             f"replay clock, as measured, {SHORT_PAUSE_S:g} s pause"]
    sets: dict[tuple[str, str], dict[str, set[int]]] = {}
    # The real clock without a pause goes first and alone: there the
    # shortest timers (100 ms) fire if the machine is slow, so it must be
    # quiet. The other runs are not that close to a timer and run together.
    for p in UH_PROGRAMS:
        sets[(p, names[0])] = replay(real[p], seeds, scratch)
    later = {}
    for p in UH_PROGRAMS:
        later[(p, names[1])] = (real[p], SHORT_PAUSE_S, None)
        later[(p, names[2])] = (real[p], PAUSE_S, None)
        later[(p, names[3])] = (arms[p], 0.0, 0)
        later[(p, names[4])] = (arms[p], 0.0, short_ms)
        later[(p, names[5])] = (arms[p], 0.0, None)
        later[(p, names[6])] = (arms[p], SHORT_PAUSE_S, None)
    with ThreadPoolExecutor(max_workers=len(later)) as pool:
        futures = {key: pool.submit(replay, arm, seeds, scratch, pause, jump)
                   for key, (arm, pause, jump) in later.items()}
        sets.update({key: f.result() for key, f in futures.items()})
    for p in UH_PROGRAMS:
        report.append(f"{p}:")
        for name in names:
            s = sets[(p, name)]
            report.append(f"  {name:42s} {measure.count(s):5d} lines, {measure.count(s, COMMON_FILES):5d} in "
                          "the common files")
        for a, b in ((names[0], names[3]), (names[1], names[4]), (names[2], names[5]), (names[5], names[6])):
            diff = differing(sets[(p, a)], sets[(p, b)])
            ok = ok and diff == 0
            report.append(f"  {a} vs {b}: {'the same lines' if diff == 0 else f'{diff} lines differ'}")
    return ok, report


def main() -> int:
    measure.refuse_root()
    seeds = sorted(p for p in (ROOT / all_arms()[f"uh-{TREE}"].seeds).rglob("*") if p.is_file())
    scratch = Path(tempfile.mkdtemp(prefix="check-replay-clock-"))
    print(f"{len(seeds)} seeds, pauses of {SHORT_PAUSE_S:g} s and {PAUSE_S:g} s", flush=True)
    ok, report = check(seeds, scratch)
    print("\n".join(report))
    print("all equalities hold" if ok else "CHECK FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
