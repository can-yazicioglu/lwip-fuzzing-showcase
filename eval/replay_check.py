#!/usr/bin/env python3
"""Find out why some inputs of one trial of lwIP's harness did not replay to
the end in its coverage build, as eval/measure.py replays them.

    eval/replay_check.py CAMPAIGN ARM TRIAL [--limit S] [--remeasure S]

measure.py replays each kept input of a trial of lwIP's harness in a
process of its own, with a limit of UH_INPUT_TIMEOUT_S seconds, and marks
the trial (all_inputs_replayed false) when any process exits with a status
other than 0 or reaches the limit. Such an input adds none of its lines, or
only part of them, so the trial's coverage is a lower bound.

This script replays the same inputs in the same way and prints how many
there are and how each ended: exit status 0, another exit status, a signal
or the time limit. For every input that did not end with status 0 it prints
its place in the list, its time stamp and how long it ran. It never reads
or prints an input, never opens crash or hang files and writes nothing into
the trial's directory.

--limit S replays only those inputs again with a limit of S seconds.
--remeasure S measures the whole trial again as measure.py does, with a
limit of S seconds per input, and prints its final coverage numbers next to
those of its coverage.json, again without writing anything there.

Run it as measure.py runs: in the evaluation image, as a user other than
root.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
from matrix import ROOT, all_arms


def replay(arm, inputs: list[tuple[float, Path]], limit: float, work: Path) -> list[dict]:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LLVM_PROFILE_FILE": str(work / "%m.profraw")}
    out = []
    for place, (stamp, p) in enumerate(inputs, 1):
        started = time.monotonic()
        try:
            proc = subprocess.run([str(ROOT / arm.cov_binary), str(p)], env=env, cwd=work,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=limit, check=False)
            code = proc.returncode
            how = ("status 0" if code == 0 else f"exit status {code}" if code > 0
                   else f"signal {signal.Signals(-code).name}")
        except subprocess.TimeoutExpired:
            how = f"time limit of {limit:g} s"
        out.append({"place": place, "stamp": stamp, "how": how, "seconds": time.monotonic() - started})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("campaign")
    parser.add_argument("arm")
    parser.add_argument("trial", type=int)
    parser.add_argument("--limit", type=float, help="replay the inputs that failed again with this limit")
    parser.add_argument("--remeasure", type=float, help="measure the trial again with this limit per input")
    args = parser.parse_args()
    measure.refuse_root()
    arm = all_arms()[args.arm]
    if arm.harness != "upstream":
        parser.error("only trials of lwIP's harness are replayed one input at a time")
    d = ROOT / "out" / "eval" / args.campaign / args.arm / f"t{args.trial}"
    meta = json.loads((d / "meta.json").read_text())
    budget = int(meta["seconds"])
    kept = sorted(((t, p) for t, p in measure.trial_inputs(arm, d, meta) if t <= budget),
                  key=lambda x: (x[0], str(x[1])))
    print(f"{args.arm} t{args.trial}: {len(kept)} inputs kept, limit {measure.UH_INPUT_TIMEOUT_S} s per input")
    with tempfile.TemporaryDirectory(prefix="replay-check-") as tmp:
        results = replay(arm, kept, measure.UH_INPUT_TIMEOUT_S, Path(tmp))
    tally: dict[str, int] = {}
    for r in results:
        tally[r["how"]] = tally.get(r["how"], 0) + 1
    for how, n in sorted(tally.items(), key=lambda x: -x[1]):
        print(f"  {how}: {n}")
    failed = [r for r in results if r["how"] != "status 0"]
    for r in failed:
        print(f"  input {r['place']} of {len(kept)}, time stamp {r['stamp']:.1f} s: {r['how']} after "
              f"{r['seconds']:.1f} s")
    if args.limit and failed:
        again = [kept[r["place"] - 1] for r in failed]
        with tempfile.TemporaryDirectory(prefix="replay-check-") as tmp:
            for r, a in zip(failed, replay(arm, again, args.limit, Path(tmp))):
                print(f"  again with {args.limit:g} s: input {r['place']}: {a['how']} after {a['seconds']:.1f} s")
    if args.remeasure:
        measure.UH_INPUT_TIMEOUT_S = args.remeasure
        with tempfile.TemporaryDirectory(prefix="replay-check-") as tmp:
            again = measure.measure_trial(arm, d, Path(tmp))
        before = json.loads((d / "coverage.json").read_text())
        for name, rec in (("coverage.json", before), (f"again, {args.remeasure:g} s per input", again)):
            last = rec["points"][-1]
            print(f"  {name}: all inputs replayed {rec['all_inputs_replayed']}, two-way check "
                  f"{rec['two_way_agree']}, M1 common {last['m1_lines_common']}, M2 common "
                  f"{last['m2_lines_common']}, M2 joint {last['m2_lines_joint']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
