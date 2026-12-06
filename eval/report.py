#!/usr/bin/env python3
"""Descriptive numbers and robustness checks that go with a measured
campaign's planned tests, read from the files eval/export.py writes.

    eval/report.py DIR [--leave-out ARM:TRIAL,... --leave-out-why TEXT] [--markdown FILE]
    eval/report.py DIR --jobs FILE

DIR holds a campaign's trials.csv, series.csv and stats.json (for the main
run of the paper, docs/fuzz-stats/eval-main). The report gives:

* Engine cost. Per arm, the executions per second of each trial (the
  engine's own execution count over its own time) as median and range, and
  the inputs found after the budget, which the measurement leaves out.
* Difference bounds. Per planned comparison, the pre-registered bootstrap
  interval of the median difference and the bound that the two
  distribution-free median intervals give. With [x_lo, x_hi] the interval
  of the first arm and [y_lo, y_hi] that of the second, each covering its
  median with probability at least 1 - 22/1024 for 10 trials,
  median(second) - median(first) lies between y_lo - x_hi and y_hi - x_lo
  with probability at least 95.7 % (union bound). So for a comparison that
  is not significant, a shortfall of the second arm's median of more than
  x_hi - y_lo is excluded. The intervals are not adjusted for the number of
  comparisons, the verdicts are.
* Robustness checks, added after the results were seen and so not part of
  the plan. A trial whose inputs did not all replay to the end has a
  coverage that is only a lower bound, so every planned test it enters is
  run again with its value above every value of both arms. The trials named
  by --leave-out are dropped and every planned test is run again. The
  verdicts come from the planned tests alone.
* Seeds and time. Each arm's median at time 0, which is what its seeds
  cover, and at the end, and for each significant comparison the first
  measured time at which the higher arm's median reaches the lower arm's
  median at the end.

The engine cost, the difference bounds and the job numbers below were added
to the plan on 2026-12-06 at 00:40 UTC, when 96 of the 100 trials had ended
and the last four were running, and before any main-run measurement. The
robustness checks and the time to reach came after the measurement.

--jobs FILE prints only a summary of the fork job numbers of the libFuzzer
trials (the libfuzzer.csv of export.py). A job ends early when an input
stops it, so these numbers stay out of the report and out of git until the
disclosure window closes, like crash counts.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats import ALPHA, a12, fmt, holm, mann_whitney_exact

TREE_ORDER = {"upstream": 0, "master": 1, "nxp": 2}
KIND_ORDER = {"lf": 0, "afl": 1, "uh": 2, "igmp": 3}
TREE_NAME = {"upstream": "lwIP 2.2.1", "master": "lwIP master", "nxp": "NXP fork"}
ENGINE = {"lf": "libFuzzer", "afl": "AFL++", "uh": "AFL++", "igmp": "libFuzzer"}
HARNESS = {"lf": "ours", "afl": "ours", "uh": "lwIP's", "igmp": "ours with the IGMP mutator"}


def arm_key(arm: str) -> tuple[int, int]:
    kind, tree = arm.split("-", 1)
    return TREE_ORDER[tree], KIND_ORDER[kind]


def read(d: Path) -> tuple[dict, dict, dict]:
    with open(d / "trials.csv", newline="") as f:
        trials = {(r["arm"], int(r["trial"])): r for r in csv.DictReader(f)}
    series: dict[tuple[str, str], dict[int, dict[int, int]]] = {}
    with open(d / "series.csv", newline="") as f:
        for r in csv.DictReader(f):
            points = {int(k[1:]): int(v) for k, v in r.items() if k[0] == "t" and k[1:].isdigit()}
            series.setdefault((r["arm"], r["metric"]), {})[int(r["trial"])] = points
    record = json.loads((d / "stats.json").read_text())
    return trials, series, record


def order_interval(values: list[float]) -> tuple[float, float, float]:
    """The pre-registered distribution-free interval of the median (the
    narrowest symmetric pair of order statistics with coverage of at least
    95 %), with its exact coverage."""
    s, n = sorted(values), len(values)
    best = None
    for k in range(1, n // 2 + 1):
        coverage = 1 - 2 * sum(math.comb(n, i) for i in range(k)) / 2**n
        if coverage >= 0.95:
            best = (s[k - 1], s[n - k], coverage)
    if best is None:
        raise SystemExit(f"{n} values are too few for a 95 % interval of the median")
    return best


def pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.1f} %"


def when(seconds: int) -> str:
    if seconds == 0:
        return "0 (seeds)"
    if seconds < 3600:
        return f"{seconds // 60} min"
    return f"{seconds / 3600:g} h"


def verdict(p_holm: float, a: float) -> str:
    if p_holm < ALPHA:
        return "second higher" if a > 0.5 else "first higher"
    return "no significant difference"


def label(c: dict) -> str:
    return f"{c['first']} vs {c['second']}, {c['metric']}"


# ------------------------------------------------------------ sections


def engine_section(trials: dict, record: dict) -> list[str]:
    lead = ("Executions per second of each trial, the engine's own execution count (libFuzzer's runs in its "
            "last fork status line, AFL++'s execs_done) over the engine's own time, as median and range over "
            "the trials. Inputs after the budget: inputs a trial wrote with a time stamp after its budget, "
            "which the measurement leaves out (libFuzzer's last fork job can end after the budget).")
    out = ["## Engine cost", "", lead, "",
           "| Arm | Engine | Harness | Tree | Executions per second, median [range] | Inputs after the budget |",
           "|-----|--------|---------|------|:-------------------------------------:|:-----------------------:|"]
    for arm in sorted(record["arms"], key=arm_key):
        kind, tree = arm.split("-", 1)
        rs = [trials[(arm, t)] for t in record["arms"][arm]["trials"]]
        rates = sorted(int(r["execs"]) / int(r["engine_seconds"]) for r in rs)
        after = sorted(int(r["inputs_after_budget"]) for r in rs)
        late = "0 in every trial" if not any(after) else f"{sum(after)} in all, {after[0]} to {after[-1]} per trial"
        out.append(f"| {arm} | {ENGINE[kind]} | {HARNESS[kind]} | {TREE_NAME[tree]} | "
                   f"{statistics.median(rates):,.0f} [{rates[0]:,.0f}, {rates[-1]:,.0f}] | {late} |")
    return out


def bounds_section(record: dict) -> list[str]:
    lead = ("Second minus first, in lines. The bootstrap interval is the pre-registered secondary number. The "
            "bound comes from the two distribution-free median intervals (2nd to 9th of 10 trials) and holds "
            "with the probability given (union bound). Neither is adjusted for the 11 comparisons.")
    out = ["## Difference bounds", "", lead, "",
           ("| Comparison | Medians (first, second) | Median difference | 95 % bootstrap | Bound | Probability "
            "| Verdict |"),
           ("|------------|:-----------------------:|:-----------------:|:--------------:|:-----:|:-----------:"
            "|---------|")]
    notes = []
    for c in record["comparisons"]:
        xl, xh, cx = order_interval(c["first_values"])
        yl, yh, cy = order_interval(c["second_values"])
        joint = 1 - (1 - cx) - (1 - cy)
        ci = c["median_difference_ci95"]
        out.append(f"| {label(c)} | {fmt(c['first_median'])}, {fmt(c['second_median'])} | "
                   f"{fmt(c['median_difference'])} | [{fmt(ci['low'])}, {fmt(ci['high'])}] | "
                   f"[{fmt(yl - xh)}, {fmt(yh - xl)}] | {100 * joint:.1f} % | {c['verdict']} |")
        if c["verdict"] == "no significant difference":
            notes.append(
                f"{c['second']} against {c['first']} on {c['metric']} is not significant (p = {c['p']:.4g}, Holm "
                f"{c['p_holm']:.4g}, A12 = {c['a12']:.3f}). The median difference is {fmt(c['median_difference'])} "
                f"lines, with a 95 % bootstrap interval of {fmt(ci['low'])} to {fmt(ci['high'])}. With "
                f"probability at least {100 * joint:.1f} %, the median of {c['second']} is at most "
                f"{fmt(xh - yl)} lines ({pct(xh - yl, c['first_median'])} of the median of {c['first']}) below "
                f"that of {c['first']}, and at most {fmt(yh - xl)} lines above it. Larger losses are excluded, "
                f"smaller ones are not.")
    if notes:
        out += ["", "Comparisons that are not significant:", ""] + [f"* {n}" for n in notes]
    return out


def retest(record: dict, change) -> list[dict]:
    """Every planned test again, with the values change(c) gives (None
    keeps a comparison as planned), Holm over the whole family again."""
    rows, ps = [], []
    for c in record["comparisons"]:
        new = change(c)
        if new is None:
            rows.append({"c": c, "changed": False, "p": c["p"], "a12": c["a12"]})
        else:
            first, second = new
            test = mann_whitney_exact(first, second)
            rows.append({"c": c, "changed": True, "p": test["p_two_sided"], "a12": round(a12(first, second), 3),
                         "n": (len(first), len(second))})
        ps.append(rows[-1]["p"])
    for row, adjusted in zip(rows, holm(ps)):
        row["p_holm"] = adjusted
        row["verdict"] = verdict(adjusted, row["a12"])
    return rows


def retest_table(rows: list[dict]) -> list[str]:
    out = ["| Comparison | Planned p (Holm), A12 | Again p (Holm), A12 | Trials | Verdict | Same verdict |",
           "|------------|:---------------------:|:-------------------:|:------:|---------|:------------:|"]
    for r in rows:
        c = r["c"]
        n = f"{r['n'][0]} and {r['n'][1]}" if r["changed"] else "as planned"
        out.append(f"| {label(c)} | {c['p_holm']:.3g}, {c['a12']:.3f} | {r['p_holm']:.3g}, {r['a12']:.3f} | {n} | "
                   f"{r['verdict']} | {'yes' if r['verdict'] == c['verdict'] else 'NO'} |")
    return out


def robustness_section(trials: dict, record: dict, leave_out: list[tuple[str, int]], why: str) -> list[str]:
    out = ["## Robustness checks (added after the results, not part of the plan)", ""]
    partial = sorted(k for k, r in trials.items() if r["all_inputs_replayed"] != "True")
    if partial:
        names = ", ".join(f"{a} t{t}" for a, t in partial)
        out += [(f"Trials whose inputs did not all replay to the end: {names}. An input that does not run to the "
                 "end in the coverage build adds none or only part of its lines, so such a trial's coverage is a "
                 "lower bound. Each planned test with such a trial is run again with its value above every value "
                 "of both arms, the worst case for a verdict that the other arm is higher."), ""]

        def lift(c: dict):
            hit = [(a, t) for a, t in partial if a in (c["first"], c["second"])]
            if not hit:
                return None
            top = max(c["first_values"] + c["second_values"]) + 1
            first, second = list(c["first_values"]), list(c["second_values"])
            for a, t in hit:
                i = record["arms"][a]["trials"].index(t)
                (first if a == c["first"] else second)[i] = top
            return first, second

        out += retest_table([r for r in retest(record, lift) if r["changed"]]) + [""]
    else:
        out += ["Every input of every trial replayed to the end.", ""]
    if leave_out:
        names = ", ".join(f"{a} t{t}" for a, t in leave_out)
        out += [f"Left out: {names}" + (f", {why}" if why else "") + (". Their executions per second against the "
                                                                       "median of the other trials of their arm:"),
                ""]
        for arm, t in leave_out:
            rate = int(trials[(arm, t)]["execs"]) / int(trials[(arm, t)]["engine_seconds"])
            rest = statistics.median(int(trials[(arm, u)]["execs"]) / int(trials[(arm, u)]["engine_seconds"])
                                     for u in record["arms"][arm]["trials"] if (arm, u) not in leave_out)
            out.append(f"* {arm} t{t}: {rate:,.0f} against {rest:,.0f}, {rate / rest:.2f} times")
        out += ["", "Every planned test again without them:", ""]

        def drop(c: dict):
            if not any(a in (c["first"], c["second"]) for a, _ in leave_out):
                return None
            keep = []
            for arm, values in ((c["first"], c["first_values"]), (c["second"], c["second_values"])):
                ts = record["arms"][arm]["trials"]
                keep.append([v for t, v in zip(ts, values) if (arm, t) not in leave_out])
            return keep[0], keep[1]

        out += retest_table(retest(record, drop)) + [""]
    return out


def seeds_section(series: dict, record: dict) -> list[str]:
    out = ["## Seeds and time", "",
           "Medians over the trials at time 0 (the seeds' own coverage, M2) and at the end of the budget.", "",
           "| Arm | M2 common at 0 | M2 common at the end | M2 joint at 0 | M2 joint at the end |",
           "|-----|:--------------:|:--------------------:|:-------------:|:-------------------:|"]

    def med(arm: str, metric: str, t: int) -> float:
        return statistics.median(v[t] for v in series[(arm, metric)].values())

    end = record["arms"][record["main_arms"][0]]["budget"]
    for arm in sorted(record["arms"], key=arm_key):
        out.append(f"| {arm} | {fmt(med(arm, 'm2_lines_common', 0))} | {fmt(med(arm, 'm2_lines_common', end))} | "
                   f"{fmt(med(arm, 'm2_lines_joint', 0))} | {fmt(med(arm, 'm2_lines_joint', end))} |")
    out += ["", ("For each significant comparison, the first measured time at which the median of the higher arm "
                 "reaches the median of the lower arm at the end:"), "",
            "| Comparison | Higher arm | Lower arm's median at the end | Reached by the higher arm at |",
            "|------------|------------|:-----------------------------:|:----------------------------:|"]
    for c in record["comparisons"]:
        if c["verdict"] == "no significant difference" or ":" in c["metric"]:
            continue
        hi, lo = (c["second"], c["first"]) if c["verdict"] == "second higher" else (c["first"], c["second"])
        target = med(lo, c["metric"], end)
        times = sorted(next(iter(series[(hi, c["metric"])].values())))
        reached = next((t for t in times if med(hi, c["metric"], t) >= target), None)
        out.append(f"| {label(c)} | {hi} | {fmt(target)} | {when(reached) if reached is not None else 'not reached'} |")
    return out


def jobs_summary(path: Path) -> str:
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    by: dict[str, list[int]] = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(int(r["last_job"]))
    out = [("Fork jobs per libFuzzer trial (internal, not for git, the showcase or the paper until the disclosure "
            "window closes)."), "", "| Arm | Trials | Jobs, median [range] |", "|-----|:------:|:--------------------:|"]
    for arm in sorted(by, key=arm_key):
        v = sorted(by[arm])
        out.append(f"| {arm} | {len(v)} | {fmt(statistics.median(v))} [{fmt(v[0])}, {fmt(v[-1])}] |")
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dir", type=Path)
    parser.add_argument("--leave-out", default="", help="ARM:TRIAL,... to drop in a robustness check")
    parser.add_argument("--leave-out-why", default="", help="why those trials are left out, for the report")
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--jobs", type=Path, help="print only the summary of this libfuzzer.csv")
    args = parser.parse_args()
    if args.jobs:
        sys.stdout.write(jobs_summary(args.jobs))
        return 0
    trials, series, record = read(args.dir)
    leave_out = []
    for item in filter(None, args.leave_out.split(",")):
        arm, _, t = item.partition(":")
        if (arm, int(t)) not in trials:
            parser.error(f"no trial {item}")
        leave_out.append((arm, int(t)))
    head = [f"# Descriptive numbers and robustness checks, campaign `{record['name']}`", "",
            ("Written by eval/report.py from trials.csv, series.csv and stats.json. The planned tests and their "
             "verdicts are in stats.md."), ""]
    body = (engine_section(trials, record) + [""] + bounds_section(record) + [""]
            + robustness_section(trials, record, leave_out, args.leave_out_why) + seeds_section(series, record))
    text = "\n".join(head + body) + "\n"
    if args.markdown:
        args.markdown.write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
