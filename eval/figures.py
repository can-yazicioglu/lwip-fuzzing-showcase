#!/usr/bin/env python3
"""Draw the evaluation's figures from the files eval/export.py writes.

    eval/figures.py DIR OUTDIR

DIR holds a campaign's series.csv and trials.csv (for the main run of the
paper, docs/fuzz-stats/eval-main). OUTDIR gets each figure as PDF (for
print, fonts embedded) and PNG (for screens):

* coverage-over-time: per tree, the median and the interquartile range over
  the trials of M2 over the joint lines, at every measured time point, for
  our harness with libFuzzer and with AFL++ and for lwIP's harness with
  AFL++. The time axis is linear up to 15 minutes and logarithmic after.
* trials-at-end: every trial's M2 over the joint lines at the end of the
  budget, with each arm's median (black tick) and its distribution-free
  95 % interval (2nd to 9th of 10 trials, the coloured bar).

It also writes figure-data.csv with every number the two figures draw.
Each configuration keeps one colour in every figure (blue, orange and aqua,
a palette checked for colour-vision deficiency) and one marker, so the
figures also read in grey print. The output holds no time stamps and
nothing random, so the same library versions write the same bytes on every
run. Needs matplotlib (tools/requirements.txt).
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

import matplotlib
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats import quantile

TREES = (("upstream", "lwIP 2.2.1"), ("master", "lwIP master"), ("nxp", "NXP fork"))
KINDS = (("lf", "Our harness, libFuzzer", "#257de0", "o"),
         ("afl", "Our harness, AFL++", "#f47230", "s"),
         ("uh", "lwIP's harness, AFL++", "#00b894", "^"))
METRIC = "m2_lines_joint"
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WIDTH = 7.2  # inches, the full text width of a two-column journal page

matplotlib.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.5, "axes.titlesize": 8.5, "axes.labelsize": 7.5,
    "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 0, "pdf.fonttype": 42, "svg.hashsalt": "lwip-eval",
    "legend.fontsize": 7.5,
})
THOUSANDS = FuncFormatter(lambda v, _: f"{v:,.0f}")


def read(d: Path) -> tuple[dict, dict]:
    with open(d / "trials.csv", newline="") as f:
        trials = {(r["arm"], int(r["trial"])): r for r in csv.DictReader(f)}
    series: dict[str, dict[int, dict[int, int]]] = {}
    with open(d / "series.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["metric"] == METRIC:
                points = {int(k[1:]): int(v) for k, v in r.items() if k[0] == "t" and k[1:].isdigit()}
                series.setdefault(r["arm"], {})[int(r["trial"])] = points
    return trials, series


def style(ax) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig: Figure, out: Path, name: str) -> None:
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None, "Producer": None})
    fig.savefig(out / f"{name}.png", dpi=300, metadata={"Software": None})


def over_time(series: dict, out: Path, rows: list) -> None:
    fig = Figure(figsize=(WIDTH, 2.55))
    axes = fig.subplots(1, 3, sharey=True)
    ends = {}
    for ax, (tree, name) in zip(axes, TREES):
        for kind, label, color, marker in KINDS:
            arm = f"{kind}-{tree}"
            runs = list(series[arm].values())
            times = sorted(runs[0])
            hours = [t / 3600 for t in times]
            med, q1, q3 = [], [], []
            for t in times:
                values = sorted(r[t] for r in runs)
                med.append(statistics.median(values))
                q1.append(quantile(values, 0.25))
                q3.append(quantile(values, 0.75))
                rows.append(["coverage-over-time", arm, METRIC, t, med[-1], q1[-1], q3[-1], "", ""])
            ends[(kind, tree)] = med[-1]
            ax.fill_between(hours, q1, q3, color=color, alpha=0.10, linewidth=0, zorder=1)
            ax.plot(hours, med, color=color, linewidth=1.5, marker=marker, markersize=4.2, markeredgecolor="white",
                    markeredgewidth=0.8, solid_capstyle="round", solid_joinstyle="round", zorder=3, clip_on=False)
        ax.set_xscale("symlog", linthresh=0.25, linscale=0.55)
        ax.set_xlim(0, 24)
        ax.xaxis.set_major_locator(FixedLocator([0, 0.25, 1, 4, 24]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(FuncFormatter(
            lambda v, _: {0: "0", 0.25: "15 min", 1: "1 h", 4: "4 h", 24: "24 h"}.get(round(v, 2), "")))
        ax.set_title(name, loc="left", color=INK, pad=4)
        style(ax)
    axes[0].set_ylim(0, 8000)
    axes[0].yaxis.set_major_formatter(THOUSANDS)
    axes[0].set_ylabel("Lines covered beyond the startup\n(M2, joint lines, median and IQR)")
    fig.supxlabel("Time since the trial's start (linear to 15 min, logarithmic after)", fontsize=7.5,
                  color=INK_2, y=0.035)
    # The legend lists the configurations in the order their lines end, top to bottom.
    order = sorted(KINDS, key=lambda k: -sum(ends[(k[0], tree)] for tree, _ in TREES))
    handles = [Line2D([], [], color=c, marker=m, markersize=4.2, markeredgecolor="white", markeredgewidth=0.8,
                      linewidth=1.5) for _, _, c, m in order]
    fig.legend(handles, [k[1] for k in order], loc="upper center", ncol=3, frameon=False,
               bbox_to_anchor=(0.5, 1.0), handlelength=2.2, columnspacing=1.8)
    fig.subplots_adjust(left=0.105, right=0.975, top=0.80, bottom=0.2, wspace=0.12)
    save(fig, out, "coverage-over-time")


def spread(values: list[int], gap: float, step: float, levels: int) -> list[float]:
    """Vertical offsets for a row of dots, filled in from the centre: each
    dot takes the first level where no dot closer than gap (in data units)
    sits, or else the level whose nearest dot is farthest away. At most
    levels steps either side, so the row stays in its band. The same on
    every run."""
    candidates = [0.0] + [s * k * step for k in range(1, levels + 1) for s in (1, -1)]
    placed: list[tuple[float, float]] = []

    def nearest(v: float, dy: float) -> float:
        return min((((v - pv) / gap) ** 2 + ((dy - py) / step) ** 2 for pv, py in placed), default=9.0)

    offsets = []
    for v in values:
        distance = {dy: nearest(v, dy) for dy in candidates}
        free = [dy for dy in candidates if distance[dy] >= 1.0]
        dy = free[0] if free else max(candidates, key=distance.__getitem__)
        placed.append((v, dy))
        offsets.append(dy)
    return offsets


def at_end(trials: dict, out: Path, rows: list) -> None:
    fig = Figure(figsize=(WIDTH, 1.85))
    axes = fig.subplots(1, 3, sharex=True, sharey=True)
    lo_x, hi_x = 4400, 7900
    for ax, (tree, name) in zip(axes, TREES):
        for row, (kind, _label, color, marker) in enumerate(KINDS):
            arm = f"{kind}-{tree}"
            values = sorted(int(trials[(arm, t)]["m2_joint"]) for (a, t) in trials if a == arm)
            y = len(KINDS) - 1 - row
            med, lo, hi = statistics.median(values), values[1], values[-2]
            rows.append(["trials-at-end", arm, METRIC, 86400, med, "", "", lo, hi])
            ax.plot([lo, hi], [y, y], color=color, linewidth=5, alpha=0.25, solid_capstyle="round", zorder=1)
            gap = (hi_x - lo_x) * 0.026
            dys = spread(values, gap, 0.105, 3)
            ax.scatter(values, [y + d for d in dys], s=13, marker=marker, color=color, edgecolors="white",
                       linewidths=0.6, zorder=3)
            ax.plot([med, med], [y - 0.36, y + 0.36], color=INK, linewidth=1.1, solid_capstyle="butt", zorder=4)
        ax.set_title(name, loc="left", color=INK, pad=4)
        ax.set_xlim(lo_x, hi_x)
        ax.xaxis.set_major_locator(FixedLocator([5000, 6000, 7000]))
        ax.xaxis.set_major_formatter(THOUSANDS)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
    axes[0].set_ylim(-0.6, len(KINDS) - 0.4)
    axes[0].yaxis.set_major_locator(FixedLocator(range(len(KINDS))))
    axes[0].set_yticklabels([k[1] for k in reversed(KINDS)])
    fig.supxlabel("Lines covered beyond the startup at 24 h (M2, joint lines), every trial", fontsize=7.5,
                  color=INK_2, y=0.03)
    fig.subplots_adjust(left=0.2, right=0.985, top=0.86, bottom=0.27, wspace=0.08)
    save(fig, out, "trials-at-end")


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__.split("\n\n")[1])
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    trials, series = read(d)
    rows: list = []
    over_time(series, out, rows)
    at_end(trials, out, rows)
    with open(out / "figure-data.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["figure", "arm", "metric", "t", "median", "q1", "q3", "interval_low", "interval_high"])
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
