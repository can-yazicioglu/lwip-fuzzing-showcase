#!/usr/bin/env python3
"""Check that every input gives identical coverage wherever it runs.

The harness restores a snapshot of the whole lwIP state after each input,
so an input must execute exactly the same code, the same number of times,
no matter which inputs ran before it and in which process. This tool runs
the coverage build (build/<flavor>/cov_lwip) with one profile per input on
the sequence

    x1 x2 ... xn xn ... x2 x1

twice, in two separate processes. Each input thus runs four times, twice
in each process: once after the input before it in the list and once after
the input after it (x1 runs first after the boot, and xn the second time
after itself), so it follows two different predecessors in all. All four
profiles of an input must hold the same value in every counter of every
function. Before that comparison counts, two sanity checks make sure it is
not passing vacuously: every input's profile must show frames reaching
ethernet_input, and the inputs must not all give the same profile.

Usage: tools/check_determinism.py --flavor NAME [--variant NAME] INPUT...
Exits with status 1 on any difference. Must not run as root.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from harnessrun import FLAVORS, ROOT, profile_counters, run_coverage

# A function every frame passes through, used for the sanity check.
ENTRY_FUNCTION = "ethernet_input"


def first_difference(a: dict, b: dict) -> str:
    for name in sorted(set(a) | set(b)):
        if a.get(name) != b.get(name):
            return f"{name}: {a.get(name)} != {b.get(name)}"
    return "none"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--flavor", required=True, choices=FLAVORS)
    parser.add_argument("--variant", default="cov_lwip",
                        help="coverage binary in build/<flavor>/ (default: cov_lwip)")
    parser.add_argument("--workdir", type=Path, default=None)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()

    if len(args.inputs) < 2 or len(set(args.inputs)) != len(args.inputs):
        print("need at least two inputs, each named once")
        return 2
    n = len(args.inputs)
    sequence = args.inputs + args.inputs[::-1]
    workdir = args.workdir or ROOT / "build" / args.flavor / "check_determinism"

    # profiles[input index] = list of counter dicts, one per run of it
    profiles: list[list[dict]] = [[] for _ in args.inputs]
    for process in ("a", "b"):
        rundir = workdir / f"process-{process}"
        rundir.mkdir(parents=True, exist_ok=True)
        for stale in rundir.glob("input-*.profraw"):
            stale.unlink()
        run_coverage(args.flavor, sequence, rundir, per_input=True, variant=args.variant)
        for pos, path in enumerate(sequence, start=1):
            index = pos - 1 if pos <= n else 2 * n - pos
            if path != args.inputs[index]:
                raise AssertionError("sequence bookkeeping is wrong")
            profiles[index].append(profile_counters(rundir / f"input-{pos}.profraw"))

    ok = True
    distinct = set()
    for index, path in enumerate(args.inputs):
        runs = profiles[index]
        entry = [name for name in runs[0] if name.split(":")[-1] == ENTRY_FUNCTION]
        frames = runs[0][entry[0]][1][0] if entry else 0
        same = all(run == runs[0] for run in runs[1:])
        distinct.add(repr(sorted(runs[0].items())))
        if frames == 0:
            status = f"FAIL: no frame reached {ENTRY_FUNCTION}, so the profile proves nothing"
            ok = False
        elif not same:
            diff = next(first_difference(runs[0], run) for run in runs[1:] if run != runs[0])
            status = f"FAIL: profiles differ, first at {diff}"
            ok = False
        else:
            status = f"identical in all {len(runs)} runs ({frames} frame(s) reached {ENTRY_FUNCTION})"
        print(f"{path.name}: {status}")
    if len(distinct) < 2:
        print("FAIL: all inputs gave the same profile, so the comparison proves nothing")
        ok = False
    else:
        print(f"{len(distinct)} distinct profiles for {len(args.inputs)} inputs")
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
