#!/usr/bin/env python3
"""Scan the jump of the replay clock and print where the covered lines change.

    eval/scan_replay_clock.py PROGRAMS START:STOP:STEP

PROGRAMS is a comma separated list of lwIP's programs (lwip_fuzz,
lwip_fuzz2, lwip_fuzz3), and the jumps are range(START, STOP, STEP) in
milliseconds. For each program it replays lwIP's seeds on master through
the coverage build (uh-cov) with the replay clock's jump set to each value
(EVAL_REPLAY_JUMP_MS, see eval/uh/replay_clock.c), as check_replay_clock.py
does. It prints the lines at the first jump, every jump where the covered
lines differ from those of the jump before it, with the lines gained and
lost, and the last jump. The clock counts whole milliseconds, so a scan in
steps of 1 ms finds every point of change in its range.

eval/README.md quotes its result for 1000:2101:1 and 115000:135001:100.
Must not run as root, run eval/build.sh first.
"""

from __future__ import annotations

import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
from check_replay_clock import TREE, replay
from matrix import ROOT, UH_PROGRAMS, all_arms

WORKERS = 4


def flat(lines: dict[str, set[int]]) -> set[tuple[str, int]]:
    return {(f, n) for f, ns in lines.items() for n in ns}


def show(changes: list[tuple[str, int]]) -> str:
    files: dict[str, list[int]] = {}
    for f, n in sorted(changes):
        files.setdefault(f, []).append(n)
    return ", ".join(f"{f} {' '.join(map(str, ns))}" for f, ns in files.items())


def scan(program: str, jumps: list[int], seeds: list[Path], scratch: Path) -> None:
    arm = all_arms()[f"uhsel-{program}-{TREE}"]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = pool.map(lambda j: flat(replay(arm, seeds, scratch, 0.0, j)), jumps)
        previous = None
        for jump, lines in zip(jumps, results):
            if previous is None:
                print(f"{program}: {len(lines)} lines at {jump} ms", flush=True)
            elif lines != previous:
                gained, lost = lines - previous, previous - lines
                print(f"{program}: {len(lines)} lines at {jump} ms, {len(gained)} gained"
                      f"{' (' + show(gained) + ')' if gained else ''}, {len(lost)} lost"
                      f"{' (' + show(lost) + ')' if lost else ''}", flush=True)
            previous = lines
    print(f"{program}: {len(previous)} lines at {jumps[-1]} ms, the last jump", flush=True)


def main() -> int:
    measure.refuse_root()
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    programs = sys.argv[1].split(",")
    unknown = [p for p in programs if p not in UH_PROGRAMS]
    if unknown:
        print(f"unknown program {', '.join(unknown)}, choose from {', '.join(UH_PROGRAMS)}", file=sys.stderr)
        return 2
    jumps = list(range(*map(int, sys.argv[2].split(":"))))
    if not jumps:
        print("no jumps in that range", file=sys.stderr)
        return 2
    seeds = sorted(p for p in (ROOT / all_arms()[f"uh-{TREE}"].seeds).rglob("*") if p.is_file())
    with tempfile.TemporaryDirectory(prefix="scan-replay-clock-") as scratch:
        for program in programs:
            scan(program, jumps, seeds, Path(scratch))
    return 0


if __name__ == "__main__":
    sys.exit(main())
