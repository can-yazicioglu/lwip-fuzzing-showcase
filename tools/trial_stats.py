#!/usr/bin/env python3
"""Aggregate the repeated fuzzing trials of scripts/trials.sh.

A single fuzzing run is one sample from a random process, so comparing trees
or configurations needs several independent trials and a report of the
spread, not one number (Klees et al., "Evaluating Fuzz Testing", CCS 2018).
This reads the per-trial exact edge measurements that scripts/fuzz.sh wrote
(each tree's final_coverage.json, produced by corpus_coverage.py) and prints,
per tree, the number of trials and the median, mean, spread, minimum and
maximum of the edges reached, plus the per-trial values.

It also checks, from each run's public statistics (stats.json, read through
fuzzlog.public so nothing about crashes is read), that the trials of a tree
are comparable: the same time budget and job count, the same seed corpus, a
different libFuzzer seed per trial, no run stopped early, and no heartbeat
gap long enough to mean the run was paused. A tree whose trials fail any of
these is reported as not comparable.

    tools/trial_stats.py --name NAME [--recompute] [--json FILE]
        [--markdown FILE] [upstream|master|nxp ...]

--name NAME reads the trials of out/fuzz/NAME-t1, -t2 ... (the set
scripts/trials.sh made). --recompute measures each trial's corpus again from
scratch and checks it against the recorded numbers, so every number is
computed twice, which Gate 5 asks for. --json and --markdown write the
aggregate for the docs. The edge total is the replay of the seed corpus plus
the trial's corpus through the tree's fuzzer, so the boot is part of it, the
same way for every tree.

Must not run as root when --recompute executes a fuzzer, and everything it
runs stays inside the repository.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

from harnessrun import FLAVORS, ROOT

# scripts/fuzz.sh records a heartbeat about once a minute. A much longer gap
# means the run was paused (the machine slept, for example). libFuzzer's time
# budget counts wall-clock time, so a paused run fuzzed for less than its
# budget and is not comparable with the others.
MAX_HEARTBEAT_GAP_S = 150

# The checks that make the trials of one tree comparable (Gate 5).
FAIRNESS_CHECKS = ("equal_budgets", "same_seed_corpus", "distinct_libfuzzer_seeds",
                   "no_early_stop", "no_pause", "same_fuzzer")


def source_commit() -> str:
    """The repository's short commit, or SOURCE_COMMIT when git is not
    available (inside the container, which has no .git)."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return os.environ.get("SOURCE_COMMIT", "unknown")


def trial_dirs(name: str) -> list[Path]:
    """The trial directories out/fuzz/NAME-tI, in order, that exist."""
    base = ROOT / "out" / "fuzz"
    found = []
    i = 1
    while True:
        d = base / f"{name}-t{i}"
        if not d.is_dir():
            break
        found.append(d)
        i += 1
    return found


def load_measurement(path: Path) -> dict:
    data = json.loads(path.read_text())
    for key in ("edges", "edge_count_features", "edges_sha256", "binary_sha256", "compiler"):
        if key not in data:
            raise SystemExit(f"{path} has no {key}: is it a corpus_coverage measurement?")
    return data


def spread(values: list[int]) -> dict:
    """Median, mean, sample standard deviation, min and max of the values."""
    n = len(values)
    result = {
        "trials": n,
        "values": values,
        "min": min(values),
        "max": max(values),
        "median": statistics.median(values),
        "mean": round(statistics.fmean(values), 1),
    }
    result["stdev"] = round(statistics.stdev(values), 1) if n >= 2 else None
    return result


def run_stats(tree_dir: Path) -> dict:
    """The public statistics of one tree's run (the stats.json scripts/fuzz.sh
    wrote), or an empty dict when the run has none. Only the fields that may
    be committed are read, so nothing about crashes reaches the aggregate."""
    path = tree_dir / "stats.json"
    if not path.is_file():
        return {}
    from fuzzlog import public

    return public(json.loads(path.read_text()))


def fairness(runs: list[dict]) -> dict:
    """Check from the runs' own statistics that the trials of one tree are
    comparable: the same time budget and job count, the same seed corpus, a
    different libFuzzer seed for each trial, no run stopped early, no run
    paused, and the same fuzzer build (runs from before the build was
    recorded used fuzz_lwip). Equal budgets are then verified, not assumed."""
    complete = bool(runs) and all(runs)
    budgets = [r.get("budget_seconds") for r in runs]
    jobs = [r.get("jobs") for r in runs]
    seeds = [r.get("libfuzzer_seed") for r in runs]
    corpora = [json.dumps(r.get("input_dirs"), sort_keys=True) for r in runs]
    gaps = [r.get("longest_heartbeat_gap_seconds") or 0 for r in runs]
    execs = [r["total_executions"] for r in runs if isinstance(r.get("total_executions"), int)]
    fuzzers = sorted({r.get("fuzzer", "fuzz_lwip") for r in runs if r})
    result: dict = {
        "runs_with_statistics": sum(1 for r in runs if r),
        "budget_seconds": sorted({b for b in budgets if b is not None}),
        "jobs": sorted({j for j in jobs if j is not None}),
        "seed_corpus": [json.loads(c) for c in sorted(set(corpora))],
        "equal_budgets": complete and None not in budgets and len(set(budgets)) == 1
                         and None not in jobs and len(set(jobs)) == 1,
        "same_seed_corpus": complete and len(set(corpora)) == 1,
        "distinct_libfuzzer_seeds": complete and None not in seeds and len(set(seeds)) == len(seeds),
        "no_early_stop": complete and not any(r.get("stopped_early") for r in runs),
        "longest_heartbeat_gap_seconds": max(gaps, default=None),
        "no_pause": complete and max(gaps, default=0) <= MAX_HEARTBEAT_GAP_S,
        "fuzzers": fuzzers,
        "same_fuzzer": complete and len(fuzzers) == 1,
    }
    if execs:
        result["total_executions"] = spread(execs)
    result["fair"] = all(result[k] for k in FAIRNESS_CHECKS)
    return result


def recompute(flavor: str, trial: Path, recorded: dict) -> tuple[bool, int]:
    """Measure the trial's corpus again and check it against the record.
    Returns (matches, edges_now)."""
    import corpus_coverage

    binary = trial / flavor / "fuzz_lwip"
    inputs = [ROOT / "corpus" / "seed", trial / flavor / "corpus"]
    now, _ = corpus_coverage.measure(flavor, inputs, binary=binary)
    ok = (now["edges"] == recorded["edges"]
          and now["edges_sha256"] == recorded["edges_sha256"]
          and now["edge_count_features_sha256"] == recorded["edge_count_features_sha256"])
    return ok, now["edges"]


def aggregate(name: str, flavors: list[str], do_recompute: bool) -> dict:
    dirs = trial_dirs(name)
    if not dirs:
        raise SystemExit(f"no trial directories out/fuzz/{name}-t1 ... found")
    report: dict = {"name": name, "commit": source_commit(), "trial_count": len(dirs), "trees": {}}
    for flavor in flavors:
        edges: list[int] = []
        feats: list[int] = []
        compilers: set[str] = set()
        binaries: set[str] = set()
        rechecks: list[str] = []
        runs: list[dict] = []
        for trial in dirs:
            cov = trial / flavor / "final_coverage.json"
            if not cov.is_file():
                print(f"   warning: {flavor} has no measurement in {trial.name}, skipping it")
                continue
            m = load_measurement(cov)
            runs.append(run_stats(trial / flavor))
            edges.append(m["edges"])
            feats.append(m["edge_count_features"])
            compilers.add(m["compiler"])
            binaries.add(m["binary_sha256"])
            if do_recompute:
                ok, now = recompute(flavor, trial, m)
                rechecks.append(f"{trial.name}: {'ok' if ok else 'MISMATCH'} ({m['edges']} vs {now})")
                if not ok:
                    raise SystemExit(f"recompute mismatch for {flavor} in {trial.name}: "
                                     f"recorded {m['edges']} edges, measured {now}")
        if not edges:
            print(f"   warning: no trials for {flavor}")
            continue
        tree = {"edges": spread(edges), "edge_count_features": spread(feats)}
        tree["one_compiler"] = len(compilers) == 1
        tree["one_binary"] = len(binaries) == 1
        tree["compiler"] = sorted(compilers)
        tree["fairness"] = fairness(runs)
        if do_recompute:
            tree["recompute"] = rechecks
        report["trees"][flavor] = tree
    report["fair"] = bool(report["trees"]) and all(
        t["fairness"]["fair"] for t in report["trees"].values())
    return report


def to_markdown(report: dict) -> str:
    lines = [f"Repeated-trial coverage, {report['trial_count']} trial(s), base `{report['name']}`.",
             "",
             ("Edges reached per tree (seed corpus plus the trial's corpus, replayed "
              "through the tree's fuzzer, boot included). More trials narrow the spread."),
             "",
             "| Tree | Trials | Median edges | Mean | Std dev | Min | Max |",
             "|------|:------:|:------------:|:----:|:-------:|:---:|:---:|"]
    for flavor, tree in report["trees"].items():
        e = tree["edges"]
        sd = "n/a" if e["stdev"] is None else f"{e['stdev']}"
        lines.append(f"| {flavor} | {e['trials']} | {e['median']} | {e['mean']} | {sd} "
                     f"| {e['min']} | {e['max']} |")
    lines += ["",
              ("Each tree's edges are counted in its own binary, so compare the spread "
               "within a tree, not the totals across trees."),
              "",
              "Equal budgets, checked from every run's own statistics:",
              "",
              ("| Tree | Budget per trial | Jobs | Median executions | Same seed corpus "
               "| Distinct libFuzzer seeds | No early stop | Longest heartbeat gap |"),
              ("|------|:----------------:|:----:|:-----------------:|:----------------:"
               "|:------------------------:|:-------------:|:---------------------:|")]

    def yes(flag: bool) -> str:
        return "yes" if flag else "NO"

    for flavor, tree in report["trees"].items():
        f = tree["fairness"]
        budget = ", ".join(f"{b} s" for b in f["budget_seconds"]) or "n/a"
        jobs = ", ".join(str(j) for j in f["jobs"]) or "n/a"
        ex = f.get("total_executions")
        execs = f"{ex['median']:,.0f}" if ex else "n/a"
        g = f["longest_heartbeat_gap_seconds"]
        gap = "n/a" if g is None else f"{g} s"
        lines.append(f"| {flavor} | {budget} | {jobs} | {execs} | {yes(f['same_seed_corpus'])} "
                     f"| {yes(f['distinct_libfuzzer_seeds'])} | {yes(f['no_early_stop'])} | {gap} |")
    return "\n".join(lines) + "\n"


def print_human(report: dict) -> None:
    print(f"== trials {report['name']}: {report['trial_count']} trial(s), commit {report['commit']}, "
          f"{'all trees comparable' if report['fair'] else 'NOT all trees comparable'}")
    for flavor, tree in report["trees"].items():
        e = tree["edges"]
        sd = "n/a" if e["stdev"] is None else str(e["stdev"])
        print(f"   {flavor}: edges median {e['median']}, mean {e['mean']}, "
              f"stdev {sd}, range {e['min']}..{e['max']} over {e['trials']} trial(s) "
              f"{e['values']}")
        if not tree["one_binary"]:
            print(f"   {flavor}: WARNING trials used different binaries, numbers may not compare")
        f = tree["fairness"]
        failed = [k for k in FAIRNESS_CHECKS if not f[k]]
        verdict = "comparable" if f["fair"] else "NOT comparable, failed: " + ", ".join(failed)
        print(f"   {flavor}: budget {f['budget_seconds']} s, jobs {f['jobs']}, longest heartbeat gap "
              f"{f['longest_heartbeat_gap_seconds']} s, trials {verdict}")
        if "recompute" in tree:
            for line in tree["recompute"]:
                print(f"      recompute {line}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--name", required=True, help="trial set base name (out/fuzz/NAME-tI)")
    parser.add_argument("--recompute", action="store_true",
                        help="measure every trial again and check the recorded numbers")
    parser.add_argument("--json", type=Path, default=None, help="write the aggregate here")
    parser.add_argument("--markdown", type=Path, default=None, help="write a Markdown table here")
    parser.add_argument("flavors", nargs="*", default=[],
                        help="trees to include (default: all three)")
    # parse_intermixed_args accepts the trees after the options on Python 3.12
    # too (3.13 is lenient about positionals after options, 3.12 is not).
    args = parser.parse_intermixed_args()
    flavors = args.flavors or list(FLAVORS)
    bad = [f for f in flavors if f not in FLAVORS]
    if bad:
        parser.error(f"unknown tree(s): {', '.join(bad)}")
    report = aggregate(args.name, flavors, args.recompute)
    print_human(report)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n")
        print(f"   wrote {args.json}")
    if args.markdown:
        args.markdown.write_text(to_markdown(report))
        print(f"   wrote {args.markdown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
