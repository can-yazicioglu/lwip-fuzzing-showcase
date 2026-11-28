#!/usr/bin/env python3
"""Aggregate the evaluation's coverage measurements and run the planned
statistical comparisons.

    eval/stats.py --name NAME [--json FILE] [--markdown FILE]
    eval/stats.py --check FILE

It reads every ARM/tI/coverage.json of campaign NAME (eval/measure.py) and
reports, per arm, the number of trials and the median, quartiles, minimum
and maximum of each coverage number at the end of the budget and at every
time point. The 95 % interval of a median is the distribution-free one from
order statistics (for 10 trials, the 2nd and 9th smallest values).

The comparisons were fixed before any trial ran (eval/README.md). Each is
two arms and one number, tested with the two-sided exact Mann-Whitney U test
and described by the Vargha-Delaney A12 effect size, P(second arm > first
arm) + P(tie) / 2, following Klees et al. (CCS 2018) and Arcuri and Briand
(ICSE 2011). The exact test enumerates every way of splitting the pooled
values into groups of the two sizes, with ties as midranks, and its p-value
is the share of splits whose U lies at least as far from n1 * n2 / 2 as the
observed U. Without ties, or with groups of equal size, this equals the
doubled one-sided p-value SciPy reports. The p-values of the family are
adjusted with Holm's step-down method, and a difference is called
significant when the adjusted p-value is below 0.05. The p-values are
computed two ways, by this file's rank-sum enumeration and by
tools/compare_trials.py's, and must agree.

Two secondary numbers go with each comparison, as Schloegel et al. (IEEE
S&P 2024) suggest next to the Mann-Whitney U test: the exact two-sided
permutation test of the difference of the means (every split again,
Holm-adjusted over the same family), and a 95 % percentile bootstrap
interval for the difference of the medians, from BOOTSTRAP_RESAMPLES
resamples of each arm with a seed fixed by the comparison. They describe
how robust a result is. The verdict comes from the Mann-Whitney U test
alone, as planned.

--check recomputes every statistic of a written JSON record from the
per-trial values it holds, so the record can be verified without the raw
trials. The record holds coverage numbers only, never crash counts.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from matrix import MAIN, ROOT

ALPHA = 0.05
BOOTSTRAP_RESAMPLES = 10000

# The planned comparisons: (family label, first arm, second arm, metric). A12
# is the probability that a trial of the second arm beats one of the first.
# Metric names are keys of a point in coverage.json, or FILE:KEY for one file
# of per_file_final. A comparison between the two harnesses counts the joint
# lines (code in both harnesses' builds, measure.py), a comparison within one
# harness all lines of the common files, since both arms then share one
# coverage build.
PLANNED = (
    [("RQ1 our harness vs lwIP's harness", f"uh-{t}", f"lf-{t}", "m2_lines_joint") for t in
     ("upstream", "master", "nxp")]
    + [("RQ2 engine: AFL++ vs libFuzzer on our harness", f"afl-{t}", f"lf-{t}", "m2_lines_common") for t in
       ("upstream", "master", "nxp")]
    + [("RQ2 harness under AFL++: lwIP's vs ours", f"uh-{t}", f"afl-{t}", "m2_lines_joint") for t in
       ("upstream", "master", "nxp")]
    + [("RQ3 IGMP mutator", "lf-master", "igmp-master", "src/core/ipv4/igmp.c:m2"),
       ("RQ3 IGMP mutator", "lf-master", "igmp-master", "m2_lines_common")]
)


# ------------------------------------------------------------- statistics


def midranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def mann_whitney_exact(first: list[float], second: list[float]) -> dict:
    """U of the second sample and the exact two-sided permutation p-value:
    the share of all splits of the pooled values whose U is at least as far
    from n1 * n2 / 2 as the observed U."""
    n1, n2 = len(first), len(second)
    ranks = midranks(first + second)
    offset = n2 * (n2 + 1) / 2
    observed = sum(ranks[n1:]) - offset
    centre = n1 * n2 / 2
    extreme = total = 0
    for picked in combinations(range(n1 + n2), n2):
        total += 1
        if abs(sum(ranks[i] for i in picked) - offset - centre) >= abs(observed - centre) - 1e-9:
            extreme += 1
    return {"u_second": observed, "p_two_sided": extreme / total, "splits": total}


def permutation_means_exact(first: list[float], second: list[float]) -> float:
    """Exact two-sided permutation p-value of the difference of the means:
    the share of all splits of the pooled values whose difference is at
    least as large in size as the observed one."""
    n1, n2 = len(first), len(second)
    pooled = first + second
    total_sum = sum(pooled)

    def diff(sum_second: float) -> float:
        return sum_second / n2 - (total_sum - sum_second) / n1

    observed = abs(diff(sum(second)))
    extreme = total = 0
    for picked in combinations(range(n1 + n2), n2):
        total += 1
        if abs(diff(sum(pooled[i] for i in picked))) >= observed - 1e-9:
            extreme += 1
    return extreme / total


def bootstrap_median_differences(first: list[float], second: list[float], seed: str,
                                 resamples: int = BOOTSTRAP_RESAMPLES) -> list[float]:
    """The sorted bootstrap distribution of median(second) - median(first),
    each arm resampled with replacement on its own."""
    rng = random.Random(seed)
    return sorted(statistics.median(rng.choices(second, k=len(second)))
                  - statistics.median(rng.choices(first, k=len(first))) for _ in range(resamples))


def bootstrap_median_difference(first: list[float], second: list[float], seed: str,
                                resamples: int = BOOTSTRAP_RESAMPLES) -> dict:
    """95 % percentile bootstrap interval of median(second) - median(first)."""
    diffs = bootstrap_median_differences(first, second, seed, resamples)
    return {"low": quantile(diffs, 0.025), "high": quantile(diffs, 0.975), "resamples": resamples, "seed": seed}


def a12(first: list[float], second: list[float]) -> float:
    wins = sum(1.0 if s > f else 0.5 if s == f else 0.0 for s in second for f in first)
    return wins / (len(first) * len(second))


def holm(pvalues: list[float]) -> list[float]:
    """Holm's step-down adjusted p-values, in the input order."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def quantile(sorted_values: list[float], q: float) -> float:
    """Linear interpolation between order statistics (the default of most
    statistics packages, type 7)."""
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def median_ci(sorted_values: list[float]) -> tuple[float, float, float] | None:
    """Distribution-free interval for the median from order statistics: the
    narrowest symmetric pair (k-th smallest, k-th largest) whose coverage is
    still at least 95 %, and that coverage."""
    n = len(sorted_values)
    best = None
    for k in range(1, n // 2 + 1):
        coverage = 1 - 2 * sum(math.comb(n, i) for i in range(k)) / 2**n
        if coverage >= 0.95:
            best = (sorted_values[k - 1], sorted_values[n - k], round(coverage, 4))
    return best


def describe(values: list[float]) -> dict:
    s = sorted(values)
    out = {"n": len(s), "median": statistics.median(s), "q1": quantile(s, 0.25), "q3": quantile(s, 0.75),
           "min": s[0], "max": s[-1], "mean": round(statistics.fmean(s), 2),
           "sd": round(statistics.stdev(s), 2) if len(s) > 1 else 0.0, "values": values}
    ci = median_ci(s)
    if ci:
        out["median_ci95"] = {"low": ci[0], "high": ci[1], "coverage": ci[2]}
    return out


# ---------------------------------------------------------------- loading


def load(name: str) -> dict[str, list[dict]]:
    base = ROOT / "out" / "eval" / name
    found: dict[str, list[dict]] = {}
    for path in sorted(base.glob("*/t*/coverage.json")):
        if not path.parent.name[1:].isdigit():
            continue
        record = json.loads(path.read_text())
        found.setdefault(record["arm"], []).append(record)
    for records in found.values():
        records.sort(key=lambda r: r["trial"])
    return found


def metric_value(record: dict, metric: str) -> float:
    if ":" in metric:
        path, key = metric.rsplit(":", 1)
        return record["per_file_final"][path][key]
    return record["points"][-1][metric]


FINAL_METRICS = ("m1_lines_common", "m2_lines_common", "m3_lines_common", "m1_lines_joint", "m2_lines_joint",
                 "m1_lines_all", "m2_lines_all", "m1_branches_common", "m2_branches_common")


def summarise(records: dict[str, list[dict]]) -> dict:
    arms = {}
    for arm, rs in sorted(records.items()):
        final = {m: describe([r["points"][-1][m] for r in rs]) for m in FINAL_METRICS if m in rs[0]["points"][-1]}
        series = []
        for i, point in enumerate(rs[0]["points"]):
            row = {"t": point["t"]}
            for m in ("m1_lines_common", "m2_lines_common", "m3_lines_common", "m2_lines_joint"):
                if m in point:
                    row[m] = describe([r["points"][i][m] for r in rs])
            series.append(row)
        arms[arm] = {"trials": [r["trial"] for r in rs], "budget": rs[0]["budget"], "final": final,
                     "series": series, "inputs_kept": describe([r["inputs_kept"] for r in rs]),
                     "startup_lines_common": sorted({r["startup_lines_common"] for r in rs}),
                     "code_lines_common": sorted({r.get("code_lines_common") for r in rs}, key=str),
                     "joint_lines": sorted({r.get("joint_lines") for r in rs}, key=str),
                     "all_two_way_agree": all(r["two_way_agree"] for r in rs),
                     "one_build": len({json.dumps([r.get("fuzz_binary_sha256"), r.get("cov_binary_sha256")],
                                                  sort_keys=True) for r in rs}) == 1,
                     "all_inputs_replayed": all(r["all_inputs_replayed"] for r in rs)}
    return arms


def comparisons(records: dict[str, list[dict]]) -> list[dict]:
    from compare_trials import mann_whitney as second_way

    rows = []
    for family, first, second, metric in PLANNED:
        if first not in records or second not in records:
            continue
        a = [metric_value(r, metric) for r in records[first]]
        b = [metric_value(r, metric) for r in records[second]]
        test = mann_whitney_exact(a, b)
        other = second_way(a, b)
        rows.append({"family": family, "first": first, "second": second, "metric": metric,
                     "first_values": a, "second_values": b,
                     "first_median": statistics.median(a), "second_median": statistics.median(b),
                     "median_difference": statistics.median(b) - statistics.median(a),
                     "median_difference_ci95": bootstrap_median_difference(a, b, f"{first}/{second}/{metric}"),
                     "u_second": test["u_second"], "p": test["p_two_sided"],
                     "p_second_way": other["p_two_sided"],
                     "p_agree": abs(round(test["p_two_sided"], 4) - other["p_two_sided"]) < 1e-9,
                     "p_means": permutation_means_exact(a, b),
                     "a12": round(a12(a, b), 3)})
    for row, adjusted in zip(rows, holm([r["p_means"] for r in rows])):
        row["p_means_holm"] = adjusted
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
        if adjusted < ALPHA:
            row["verdict"] = "second higher" if row["a12"] > 0.5 else "first higher"
        else:
            row["verdict"] = "no significant difference"
    return rows


# ---------------------------------------------------------------- reports


def fmt(x: float) -> str:
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.1f}"


def to_markdown(record: dict) -> str:
    intro = (f"Coverage of campaign `{record['name']}` (eval/stats.py). Lines are counted over the "
             f"{record['common_files']} lwIP files with code in both harnesses' builds, and the joint lines are "
             "those of them that are code in both builds of the tree. M1 is the startup plus every input, "
             "M2 is M1 minus what the startup alone executes, M3 is what the inputs executed (our harness only).")
    header = ("| Arm | Trials | M2 median [Q1, Q3] | M2 range | M2 joint median | M1 median | M3 median "
              "| Inputs kept (median) |")
    rule = ("|-----|:------:|:------------------:|:--------:|:---------------:|:---------:|:---------:"
            "|:-------------------:|")
    out = [intro, "", header, rule]
    for arm, a in record["arms"].items():
        f = a["final"]
        m3 = fmt(f["m3_lines_common"]["median"]) if "m3_lines_common" in f else "n/a"
        m2 = f["m2_lines_common"]
        joint = fmt(f["m2_lines_joint"]["median"]) if "m2_lines_joint" in f else "n/a"
        out.append(f"| {arm} | {len(a['trials'])} | {fmt(m2['median'])} [{fmt(m2['q1'])}, {fmt(m2['q3'])}] | "
                   f"{fmt(m2['min'])} to {fmt(m2['max'])} | {joint} | {fmt(f['m1_lines_common']['median'])} | "
                   f"{m3} | {fmt(a['inputs_kept']['median'])} |")
    if record["comparisons"]:
        lead = ("Planned comparisons, two-sided exact Mann-Whitney U, Holm-adjusted over the family, "
                "A12 = P(second arm higher).")
        out += ["", lead, "",
                "| Question | First | Second | Number | Medians | p | p (Holm) | A12 | Verdict |",
                "|----------|-------|--------|--------|:-------:|:-:|:--------:|:---:|---------|"]
        for c in record["comparisons"]:
            out.append(f"| {c['family']} | {c['first']} | {c['second']} | {c['metric']} | "
                       f"{fmt(c['first_median'])} vs {fmt(c['second_median'])} | {c['p']:.4g} | "
                       f"{c['p_holm']:.4g} | {c['a12']:.3f} | {c['verdict']} |")
        second_lead = ("Secondary numbers: the exact permutation test of the difference of the means (Holm-adjusted "
                       "over the same family) and a 95 % bootstrap interval of the median difference (second minus "
                       "first).")
        out += ["", second_lead, "", "| First | Second | Number | Median difference [95 % bootstrap] | p (means) | p (means, Holm) |",
                "|-------|--------|--------|:----------------------------------:|:---------:|:---------------:|"]
        for c in record["comparisons"]:
            ci = c["median_difference_ci95"]
            out.append(f"| {c['first']} | {c['second']} | {c['metric']} | {fmt(c['median_difference'])} "
                       f"[{fmt(ci['low'])}, {fmt(ci['high'])}] | {c['p_means']:.4g} | {c['p_means_holm']:.4g} |")
    return "\n".join(out) + "\n"


def build(name: str) -> dict:
    records = load(name)
    if not records:
        raise SystemExit(f"no coverage.json under out/eval/{name}, run eval/measure.py first")
    from matrix import COMMON_FILES

    return {"name": name, "common_files": len(COMMON_FILES), "main_arms": list(MAIN),
            "arms": summarise(records), "comparisons": comparisons(records)}


def check(path: Path) -> int:
    """Recompute every summary and test of a record from its values."""
    record = json.loads(path.read_text())
    problems = []
    for arm, a in record["arms"].items():
        for metric, d in a["final"].items():
            again = describe(d["values"])
            for key in ("median", "q1", "q3", "min", "max"):
                if again[key] != d[key]:
                    problems.append(f"{arm} {metric} {key}: {d[key]} recomputes to {again[key]}")
    rows = record["comparisons"]
    adjusted = holm([mann_whitney_exact(c["first_values"], c["second_values"])["p_two_sided"] for c in rows])
    adjusted_means = holm([permutation_means_exact(c["first_values"], c["second_values"]) for c in rows])
    for c, p_adj, p_means_adj in zip(rows, adjusted, adjusted_means):
        test = mann_whitney_exact(c["first_values"], c["second_values"])
        if abs(test["p_two_sided"] - c["p"]) > 1e-12 or abs(p_adj - c["p_holm"]) > 1e-12:
            problems.append(f"{c['first']} vs {c['second']} {c['metric']}: p does not recompute")
        p_means = permutation_means_exact(c["first_values"], c["second_values"])
        if abs(p_means - c["p_means"]) > 1e-12 or abs(p_means_adj - c["p_means_holm"]) > 1e-12:
            problems.append(f"{c['first']} vs {c['second']} {c['metric']}: the permutation test does not recompute")
        ci = c["median_difference_ci95"]
        if bootstrap_median_difference(c["first_values"], c["second_values"], ci["seed"], ci["resamples"]) != ci:
            problems.append(f"{c['first']} vs {c['second']} {c['metric']}: the bootstrap interval does not recompute")
        if round(a12(c["first_values"], c["second_values"]), 3) != c["a12"]:
            problems.append(f"{c['first']} vs {c['second']} {c['metric']}: A12 does not recompute")
        if not c["p_agree"]:
            problems.append(f"{c['first']} vs {c['second']} {c['metric']}: the two p-value computations differ")
    for p in problems:
        print(p)
    print(f"{path}: {'every number recomputes' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        return check(args.check)
    if not args.name:
        parser.error("--name or --check is needed")
    record = build(args.name)
    text = to_markdown(record)
    print(text)
    if args.json:
        args.json.write_text(json.dumps(record, indent=1) + "\n")
    if args.markdown:
        args.markdown.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
