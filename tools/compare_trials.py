#!/usr/bin/env python3
"""Compare two sets of fuzzing trials of one tree, for example the plain
fuzzer against the structure-aware variant fuzz_lwip_igmp.

Each trial's corpus (the seed corpus plus the inputs the trial added) is
replayed through the same coverage build of the tree (build/TREE/cov_lwip),
with one profile per input so the boot is left out, and two numbers are
read: the lines of the whole lwIP tree that the inputs execute, and the
lines of each focus file. Every number is computed twice, from the llvm-cov
JSON export and from llvm-cov report, and the two must agree. Measuring
both arms with the same coverage build makes them directly comparable,
whichever fuzzer build produced the corpus.

The two arms must be comparable by their own statistics (Klees et al.,
"Evaluating Fuzz Testing", CCS 2018): at least 3 trials each, the same time
budget and job count, the same seed corpus, a different libFuzzer seed for
every trial, no run stopped early or paused, one fuzzer build per arm.
For each number the report gives the median and spread of each arm, the
two-sided Mann-Whitney U test (exact, by enumerating every way to split
the pooled values) and the Vargha-Delaney A12 effect size, the probability
that a treatment trial beats a baseline trial. An improvement is claimed
only when p < 0.05 and A12 > 0.5.

    tools/compare_trials.py --tree TREE --baseline NAME --treatment NAME
        [--focus PATH ...] [--json FILE] [--markdown FILE] [--workers N]
    tools/compare_trials.py --check FILE

NAME is a trial set of scripts/trials.sh (out/fuzz/NAME-t1, -t2 ...).
--focus takes a path inside the tree, such as src/core/ipv4/igmp.c.
--check recomputes every statistic of a committed record from its
per-trial values and checks the record's fairness and agreement flags, so
the numbers can be verified without the raw trials. Must not run as root.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

from check_coverage import export_json, json_totals, report_totals
from coverage_report import corpus_inputs, per_file_rows
from harnessrun import (
    FLAVORS,
    ROOT,
    harness_binary,
    llvm_tool,
    merge_profile,
    refuse_root,
    run_coverage,
)
from trial_stats import fairness, run_stats, source_commit, spread, trial_dirs

ALPHA = 0.05
MIN_TRIALS = 3


# ------------------------------------------------------------ statistics


def mann_whitney(baseline: list[float], treatment: list[float]) -> dict:
    """U of the treatment and the exact two-sided p-value: the share of all
    ways to split the pooled values into groups of these sizes whose U is at
    least as far from its mean as the observed one. Ties count half."""

    def u_stat(xs: list[float], ys: list[float]) -> float:
        return sum(1.0 if x > y else 0.5 if x == y else 0.0 for x in xs for y in ys)

    n_b, n_t = len(baseline), len(treatment)
    pooled = baseline + treatment
    observed = u_stat(treatment, baseline)
    centre = n_b * n_t / 2
    extreme = total = 0
    for picked in combinations(range(len(pooled)), n_t):
        chosen = set(picked)
        t = [pooled[i] for i in picked]
        b = [pooled[i] for i in range(len(pooled)) if i not in chosen]
        total += 1
        if abs(u_stat(t, b) - centre) >= abs(observed - centre) - 1e-9:
            extreme += 1
    return {"u_treatment": observed, "p_two_sided": round(extreme / total, 4), "splits": total}


def a12(baseline: list[float], treatment: list[float]) -> float:
    """Vargha-Delaney A12: P(treatment > baseline) + P(equal) / 2."""
    wins = sum(1.0 if t > b else 0.5 if t == b else 0.0 for t in treatment for b in baseline)
    return round(wins / (len(baseline) * len(treatment)), 3)


def compare(baseline: list[int], treatment: list[int]) -> dict:
    test = mann_whitney(baseline, treatment)
    effect = a12(baseline, treatment)
    if test["p_two_sided"] < ALPHA and effect > 0.5:
        verdict = "improvement"
    elif test["p_two_sided"] < ALPHA and effect < 0.5:
        verdict = "worse"
    else:
        verdict = "no significant difference"
    return {
        "baseline": spread(baseline),
        "treatment": spread(treatment),
        "median_difference": statistics.median(treatment) - statistics.median(baseline),
        "mann_whitney": test,
        "a12": effect,
        "verdict": verdict,
    }


# ------------------------------------------------------------ measurement


def report_file_lines(tree: str, profdata: Path, source: Path) -> tuple[int, int]:
    """(lines, covered lines) of one source file from the TOTAL row of
    llvm-cov report restricted to that file."""
    out = subprocess.run([llvm_tool("llvm-cov"), "report", f"-instr-profile={profdata}",
                          str(harness_binary(tree, "cov_lwip")), str(source)],
                         capture_output=True, text=True, check=True).stdout
    total = [line for line in out.splitlines() if line.startswith("TOTAL")]
    if len(total) != 1:
        raise SystemExit(f"llvm-cov report printed no TOTAL row for {source}")
    cols = total[0].split()[1:]
    return int(cols[6]), int(cols[6]) - int(cols[7])


def measure_trial(tree: str, trial: Path, focus: list[str], workdir: Path) -> dict:
    """The inputs-only coverage of one trial's corpus, each number two ways."""
    corpus = trial / tree / "corpus"
    inputs = corpus_inputs(ROOT / "corpus" / "seed") + (corpus_inputs(corpus) if any(corpus.iterdir()) else [])
    shutil.rmtree(workdir, ignore_errors=True)
    rundir = run_coverage(tree, inputs, workdir / "per_input", per_input=True)
    raws = [rundir / f"input-{i}.profraw" for i in range(1, len(inputs) + 1)]
    missing = [r for r in raws if not r.is_file()]
    if missing:
        raise SystemExit(f"{trial.name}: no per-input profile for {len(missing)} input(s)")
    profdata = merge_profile(*raws, out=workdir / "inputs_only.profdata")
    shutil.rmtree(rundir)  # the per-input profiles are large and merged now

    data = export_json(tree, profdata)
    j_lines, j_covered, _, _ = json_totals(data, tree)
    r_lines, r_covered, _, _ = report_totals(tree, profdata)
    rows = {name: (lines, covered) for name, lines, covered, _, _ in per_file_rows(data, tree)}
    result = {
        "trial": trial.name,
        "inputs": len(inputs),
        "lines_total": j_covered,
        "lines_total_of": j_lines,
        "agree": j_lines == r_lines and j_covered == r_covered,
        "report": {"lines_total": r_covered},
        "focus": {},
    }
    for path in focus:
        source = ROOT / "third_party" / f"lwip-{tree}" / path
        if path not in rows:
            raise SystemExit(f"{path} is not compiled into {tree}'s coverage build")
        f_lines, f_covered = rows[path]
        rf_lines, rf_covered = report_file_lines(tree, profdata, source)
        result["focus"][path] = {"lines": f_covered, "of": f_lines}
        result["report"][path] = rf_covered
        result["agree"] = result["agree"] and f_lines == rf_lines and f_covered == rf_covered
    if not result["agree"]:
        raise SystemExit(f"{trial.name}: the JSON export and llvm-cov report disagree: {result}")
    return result


def arm(name: str, tree: str, focus: list[str], workers: int) -> dict:
    trials = trial_dirs(name)
    complete = [t for t in trials if (t / tree / "final_coverage.json").is_file()]
    if len(complete) < MIN_TRIALS:
        raise SystemExit(f"{name}: {len(complete)} complete trial(s) of {tree}, need at least {MIN_TRIALS}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        measured = list(pool.map(
            lambda t: measure_trial(tree, t, focus, ROOT / "build" / tree / "compare_trials" / t.name),
            complete))
    runs = [run_stats(t / tree) for t in complete]
    return {"name": name, "fuzzers": sorted({r.get("fuzzer", "fuzz_lwip") for r in runs}),
            "trials": measured, "fairness": fairness(runs)}


def cross_arm(base: dict, treat: dict) -> dict:
    """The arms differ only in the fuzzer build: same budget, jobs and seeds."""
    fb, ft = base["fairness"], treat["fairness"]
    checks = {
        "baseline_fair": fb["fair"],
        "treatment_fair": ft["fair"],
        "same_budget_and_jobs": fb["budget_seconds"] == ft["budget_seconds"] and fb["jobs"] == ft["jobs"],
        "same_seed_corpus": fb["seed_corpus"] == ft["seed_corpus"],
        "different_fuzzers": base["fuzzers"] != treat["fuzzers"],
        "enough_trials": min(len(base["trials"]), len(treat["trials"])) >= MIN_TRIALS,
        "computed_twice": all(t["agree"] for t in base["trials"] + treat["trials"]),
    }
    checks["comparable"] = all(checks.values())
    return checks


def metrics(base: dict, treat: dict, focus: list[str]) -> dict:
    out = {"lines_total": compare([t["lines_total"] for t in base["trials"]],
                                  [t["lines_total"] for t in treat["trials"]])}
    for path in focus:
        out[path] = compare([t["focus"][path]["lines"] for t in base["trials"]],
                            [t["focus"][path]["lines"] for t in treat["trials"]])
    return out


# ------------------------------------------------------------ output


def to_markdown(record: dict) -> str:
    b, t = record["baseline"], record["treatment"]
    title = (f"### {record['tree']}: {b['name']} ({', '.join(b['fuzzers'])}) against "
             f"{t['name']} ({', '.join(t['fuzzers'])})")
    intro = (f"Source commit {record['source_commit']}. Each trial's corpus, the seed corpus plus "
             "what the trial added, was replayed through the tree's coverage build with the boot "
             "left out. Every number was read from the llvm-cov JSON export and again from "
             "llvm-cov report, and the two agree. "
             f"The arms ran {len(b['trials'])} and {len(t['trials'])} trials of "
             f"{', '.join(str(x) for x in b['fairness']['budget_seconds'])} s with "
             f"{', '.join(str(x) for x in b['fairness']['jobs'])} jobs from the same seed corpus.")
    header = ("| Lines covered in | Baseline median (range) | Treatment median (range) | Difference "
              "| Mann-Whitney p | A12 | Verdict |")
    lines = [title, "", intro, "", header, "| --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    for key, m in record["metrics"].items():
        label = "the whole lwIP tree" if key == "lines_total" else key
        mb, mt = m["baseline"], m["treatment"]
        lines.append(f"| {label} | {mb['median']:g} ({mb['min']} to {mb['max']}) | "
                     f"{mt['median']:g} ({mt['min']} to {mt['max']}) | {m['median_difference']:+g} | "
                     f"{m['mann_whitney']['p_two_sided']:.4f} | {m['a12']:.3f} | {m['verdict']} |")
    lines += ["", "Per-trial values, in trial order:", ""]
    for key, m in record["metrics"].items():
        label = "whole tree" if key == "lines_total" else key
        lines.append(f"- {label}: baseline {m['baseline']['values']}, treatment {m['treatment']['values']}")
    lines += ["", "An improvement is claimed only when p < 0.05 and A12 > 0.5. The checks that make "
              "the arms comparable: " + ", ".join(f"{k} {v}" for k, v in record["checks"].items()) + ".",
              ""]
    return "\n".join(lines)


def check_record(path: Path) -> int:
    """Recompute every statistic of a committed record from its per-trial
    values and check its flags."""
    record = json.loads(path.read_text())
    problems = []
    for key, m in record["metrics"].items():
        if key == "lines_total":
            base = [t["lines_total"] for t in record["baseline"]["trials"]]
            treat = [t["lines_total"] for t in record["treatment"]["trials"]]
        else:
            base = [t["focus"][key]["lines"] for t in record["baseline"]["trials"]]
            treat = [t["focus"][key]["lines"] for t in record["treatment"]["trials"]]
        again = compare(base, treat)
        if again != m:
            problems.append(f"{key}: the recorded statistics do not recompute")
        # The number of lines the metric counts out of, which every trial
        # measured in the same coverage build.
        trials = record["baseline"]["trials"] + record["treatment"]["trials"]
        totals = sorted({t["lines_total_of"] if key == "lines_total" else t["focus"][key]["of"] for t in trials})
        if len(totals) != 1:
            problems.append(f"{key}: the trials count out of different totals {totals}")
        b, t = again["baseline"], again["treatment"]
        print(f"{key}: of {', '.join(map(str, totals))} lines, medians {b['median']:g} and {t['median']:g}, "
              f"lowest to highest {b['min']} to {b['max']} and {t['min']} to {t['max']}, "
              f"p {again['mann_whitney']['p_two_sided']}, A12 {again['a12']}, {again['verdict']}")
    for arm_key in ("baseline", "treatment"):
        for t in record[arm_key]["trials"]:
            if not t["agree"] or t["report"]["lines_total"] != t["lines_total"] or any(
                    t["report"][p] != v["lines"] for p, v in t["focus"].items()):
                problems.append(f"{arm_key} {t['trial']}: the two ways of computing disagree")
    if not record["checks"].get("comparable"):
        problems.append(f"the arms are not comparable: {record['checks']}")
    for p in problems:
        print(f"PROBLEM {p}")
    print("record verified" if not problems else "record NOT verified")
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tree", choices=FLAVORS)
    parser.add_argument("--baseline")
    parser.add_argument("--treatment")
    parser.add_argument("--focus", action="append", default=[])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--check", type=Path)
    args = parser.parse_intermixed_args()
    if args.check:
        return check_record(args.check)
    if not (args.tree and args.baseline and args.treatment):
        parser.error("--tree, --baseline and --treatment are needed unless --check is given")
    refuse_root()
    focus = [re.sub(r"^/+", "", f) for f in args.focus]
    base = arm(args.baseline, args.tree, focus, args.workers)
    treat = arm(args.treatment, args.tree, focus, args.workers)
    record = {
        "tree": args.tree,
        "source_commit": source_commit(),
        "baseline": base,
        "treatment": treat,
        "checks": cross_arm(base, treat),
        "metrics": metrics(base, treat, focus),
    }
    text = to_markdown(record)
    print(text)
    if args.json:
        args.json.write_text(json.dumps(record, indent=2) + "\n")
    if args.markdown:
        args.markdown.write_text(text)
    return 0 if record["checks"]["comparable"] else 1


if __name__ == "__main__":
    sys.exit(main())
