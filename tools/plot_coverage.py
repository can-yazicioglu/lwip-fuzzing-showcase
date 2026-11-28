#!/usr/bin/env python3
"""Draw a coverage-over-time figure from the fuzzers' heartbeat logs.

scripts/fuzz.sh records a heartbeat once a minute: the wall-clock time and
the latest libFuzzer status line. This reads the heartbeats of every trial in
a trial set and draws one panel per tree, with the median over the trials as
a line and the band from the lowest to the highest trial around it.

    tools/plot_coverage.py (--name NAME [--series-out FILE] | --from-series FILE)
        [--out FILE] [--theme light|dark] [upstream|master|nxp ...]

--name NAME reads the trials out/fuzz/NAME-t1, -t2 ... that scripts/trials.sh
made, and --series-out writes the points it read from them, the minutes and
the cov count of every heartbeat of every run, to a JSON file. That file is
committed, because the heartbeat logs are not: --from-series draws the same
figure from it, on any machine, and Gate 5 checks that the committed figures
are exactly what it draws. --out is the image to write (default
docs/coverage-over-time.png), and --theme dark draws the same figure for a
dark page. The tool prints the median each panel ends on, the number the
figure labels.

Each tree is a different program whose edges are counted in its own binary,
so the panels do not share a y axis: compare the shapes of the curves, not
their heights. The y value is libFuzzer's running cov count. It shows the
shape of coverage over time but it is not the exact edge total, which
tools/trial_stats.py reports per trial, so the figure is labelled as
illustrative.

Time zero is the start of each run. scripts/fuzz.sh writes the last heartbeat
as the run ends and records the run's wall-clock length in its public
statistics, so the start is the one minus the other, and the trials line up
even though the first heartbeat comes about a minute in.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from itertools import pairwise
from pathlib import Path

from fuzzlog import public
from harnessrun import FLAVORS, ROOT

# A heartbeat line is "<epoch> #<n>: cov: <C> ft: <F> ...", or just "<epoch> "
# before libFuzzer has printed a status line.
EPOCH = re.compile(r"^(\d+)\b")
STATUS = re.compile(r"^(\d+)\s+#\d+:\s+cov:\s+(\d+)")
HEARTBEAT_S = 60  # how often scripts/fuzz.sh records a heartbeat
GRID_STEP_MIN = 0.25

# Each tree keeps one colour in every figure. These are the first three slots
# of a categorical palette checked for colour-vision separation in both
# themes, with the matching surface, ink and rule colours. Text never takes a
# series colour, so the light orange and aqua need no text contrast.
THEMES = {
    "light": {"surface": "#ffffff", "ink": "#191919", "ink2": "#666666",
              "grid": "#e7e7e7", "axis": "#c2c2c2",
              "series": {"upstream": "#257de0", "master": "#f47230", "nxp": "#00b894"}},
    "dark": {"surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c",
             "grid": "#303030", "axis": "#474747",
             "series": {"upstream": "#338ced", "master": "#e76624", "nxp": "#00a888"}},
}


def trial_dirs(name: str) -> list[Path]:
    base = ROOT / "out" / "fuzz"
    found = []
    i = 1
    while (base / f"{name}-t{i}").is_dir():
        found.append(base / f"{name}-t{i}")
        i += 1
    return found


def read_run(tree_dir: Path) -> list[tuple[float, int]]:
    """(minutes since the run started, libFuzzer cov) for one tree's run, or
    an empty list when the run has no heartbeat log with a status line."""
    hb = tree_dir / "heartbeat.log"
    if not hb.is_file():
        return []
    last = None
    status: list[tuple[int, int]] = []
    for line in hb.read_text().splitlines():
        m = EPOCH.match(line)
        if not m:
            continue
        last = int(m.group(1))
        s = STATUS.match(line)
        if s:
            status.append((int(s.group(1)), int(s.group(2))))
    if not status:
        return []
    # Without the statistics, the first heartbeat comes one interval in.
    start = status[0][0] - HEARTBEAT_S
    stats = tree_dir / "stats.json"
    if stats.is_file() and last is not None:
        wall = public(json.loads(stats.read_text())).get("wall_seconds_script")
        if isinstance(wall, (int, float)) and wall > 0:
            start = last - wall
    return [((t - start) / 60.0, c) for t, c in status]


def interpolate(points: list[tuple[float, int]], x: float) -> float:
    """The run's coverage at x minutes, linear between two heartbeats."""
    for (x0, y0), (x1, y1) in pairwise(points):
        if x0 <= x <= x1:
            return float(y0) if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    raise ValueError(f"{x} is outside the run")


def summarise(runs: list[list[tuple[float, int]]]) -> tuple[list[float], ...]:
    """The median, lowest and highest run on a common time grid. The grid
    covers only the time every run has data for, so every point of the
    median is a median over all the runs."""
    lo = max(r[0][0] for r in runs)
    hi = min(r[-1][0] for r in runs)
    xs: list[float] = []
    x = lo
    while x < hi:
        xs.append(x)
        x += GRID_STEP_MIN
    xs.append(hi)
    med, low, high = [], [], []
    for x in xs:
        ys = [interpolate(r, x) for r in runs]
        med.append(statistics.median(ys))
        low.append(min(ys))
        high.append(max(ys))
    return xs, med, low, high


def series_json(name: str, runs_by_tree: dict[str, list[list[tuple[float, int]]]]) -> str:
    """The points of every run as JSON, one run per line so that a diff of
    the file stays readable. Floats keep their exact value."""
    what = ("for each tree, one list per trial of [minutes since the run started, "
            "libFuzzer's running cov count] at every heartbeat with a status line")
    lines = ["{", f' "name": {json.dumps(name)},', f' "what": {json.dumps(what)},', ' "trees": {']
    trees = list(runs_by_tree.items())
    for i, (flavor, runs) in enumerate(trees):
        lines.append(f"  {json.dumps(flavor)}: [")
        lines += ["   " + json.dumps([[x, c] for x, c in run]) + ("," if j < len(runs) - 1 else "")
                  for j, run in enumerate(runs)]
        lines.append("  ]" + ("," if i < len(trees) - 1 else ""))
    lines += [" }", "}"]
    return "\n".join(lines) + "\n"


def tick_formatter(axis_max: float):
    """Clean y ticks, one style per axis: in full below 10,000, compact (12K,
    12.5K) on an axis that reaches it."""
    compact = axis_max >= 10_000

    def fmt(v: float, _pos: int | None = None) -> str:
        if compact:
            return f"{v / 1000:.1f}".rstrip("0").rstrip(".") + "K"
        return f"{v:,.0f}"

    return fmt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--name", help="trial set base name (out/fuzz/NAME-tI)")
    source.add_argument("--from-series", type=Path, metavar="FILE",
                        help="draw from a series file that --series-out wrote")
    parser.add_argument("--series-out", type=Path, metavar="FILE",
                        help="with --name, also write the points read from the heartbeat logs")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "coverage-over-time.png")
    parser.add_argument("--theme", choices=sorted(THEMES), default="light",
                        help="light (default) or dark, for the page the figure sits on")
    parser.add_argument("flavors", nargs="*", default=[],
                        help="trees to include (default: all three)")
    # parse_intermixed_args accepts the trees after the options on Python 3.12
    # too (3.13 is lenient about positionals after options, 3.12 is not).
    args = parser.parse_intermixed_args()
    flavors = args.flavors or list(FLAVORS)
    bad = [f for f in flavors if f not in FLAVORS]
    if bad:
        parser.error(f"unknown tree(s): {', '.join(bad)}")
    if args.series_out and not args.name:
        parser.error("--series-out needs --name")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import FuncFormatter
    except ImportError:
        print("matplotlib is not installed. Run scripts/setup_env.sh or pip install matplotlib.",
              file=sys.stderr)
        return 1

    if args.from_series:
        series = json.loads(args.from_series.read_text(encoding="utf-8"))
        runs_by_tree = {f: [[(float(x), int(c)) for x, c in run] for run in series["trees"].get(f, [])]
                        for f in flavors}
    else:
        dirs = trial_dirs(args.name)
        if not dirs:
            raise SystemExit(f"no trial directories out/fuzz/{args.name}-t1 ... found")
        runs_by_tree = {f: [r for r in (read_run(trial / f) for trial in dirs) if len(r) >= 2]
                        for f in flavors}
        if args.series_out:
            args.series_out.parent.mkdir(parents=True, exist_ok=True)
            args.series_out.write_text(series_json(args.name, runs_by_tree), encoding="utf-8")
            print(f"wrote the series of {sum(len(r) for r in runs_by_tree.values())} run(s) to {args.series_out}")

    panels = []
    for flavor in flavors:
        runs = runs_by_tree[flavor]
        if not runs:
            print(f"   warning: no heartbeat log with two status lines for {flavor}, leaving it out")
            continue
        panels.append((flavor, len(runs), summarise(runs)))
    if not panels:
        raise SystemExit("no heartbeat logs with at least two status lines were found")

    th = THEMES[args.theme]
    # A site or user matplotlibrc can change the font, the hinting and the
    # resolution, so the figure starts from matplotlib's own defaults and
    # comes out the same on every machine.
    matplotlib.rcdefaults()
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10})
    fig, axes = plt.subplots(1, len(panels), figsize=(3.3 * len(panels), 3.3),
                             sharex=True, squeeze=False, layout="constrained")
    fig.patch.set_facecolor(th["surface"])
    x_end = max(summary[0][-1] for _, _, summary in panels)
    counts = {n for _, n, _ in panels}

    for ax, (flavor, n, (xs, med, low, high)) in zip(axes[0], panels):
        colour = th["series"].get(flavor, th["ink2"])
        ax.set_facecolor(th["surface"])
        ax.fill_between(xs, low, high, color=colour, alpha=0.12, linewidth=0)
        ax.plot(xs, med, color=colour, linewidth=1.5, solid_capstyle="round",
                solid_joinstyle="round")
        ax.plot(xs[-1], med[-1], marker="o", markersize=6, color=colour,
                markeredgecolor=th["surface"], markeredgewidth=1.2, zorder=3)
        ax.annotate(f"{med[-1]:,.0f}", (xs[-1], med[-1]), xytext=(-6, 7),
                    textcoords="offset points", ha="right", va="bottom",
                    color=th["ink"], fontsize=9)
        title = flavor if len(counts) == 1 else f"{flavor} ({n} trials)"
        ax.set_title(title, loc="left", color=th["ink"], fontweight="bold")
        ax.set_xlim(0, x_end + 0.3)  # room for the end dot
        lo_y, hi_y = min(low), max(high)
        pad = max((hi_y - lo_y) * 0.15, 1)
        ax.set_ylim(lo_y - pad, hi_y + pad)
        ax.yaxis.set_major_formatter(FuncFormatter(tick_formatter(hi_y + pad)))
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(th["axis"])
            ax.spines[side].set_linewidth(0.8)
        ax.tick_params(colors=th["ink2"], length=0, pad=4)
        ax.yaxis.grid(True, color=th["grid"], linewidth=0.8, linestyle="-")
        ax.set_axisbelow(True)

    per_tree = f", {counts.pop()} trials per tree" if len(counts) == 1 else ""
    fig.suptitle(f"Coverage over time{per_tree}", x=0.0, ha="left",
                 color=th["ink"], fontsize=12, fontweight="bold")
    fig.supxlabel("minutes since the run started", color=th["ink2"], fontsize=9)
    # libFuzzer's cov column is a running count, not an exact edge count (see
    # the README and the FAQ), so the axis says so.
    fig.supylabel("libFuzzer's cov counter\n(not an exact edge count)", color=th["ink2"], fontsize=9)
    fig.text(0.0, -0.03,
             ("Line: median of the trials. Band: lowest to highest trial. Dot: the final median.\n"
              "Each tree is a different program, so compare the shapes of the curves, not their "
              "heights.\nIllustrative: libFuzzer's running cov count. The exact per-trial edge "
              "totals are in the trials table."),
             ha="left", va="top", color=th["ink2"], fontsize=7.5, linespacing=1.5)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=150, bbox_inches="tight", facecolor=th["surface"])
    print(f"wrote {args.out} from {sum(n for _, n, _ in panels)} run(s) "
          f"of {len(panels)} tree(s), {args.theme} theme")
    for flavor, n, (xs, med, _, _) in panels:
        print(f"  {flavor}: {n} trials, the median ends at {med[-1]:,.0f} after {xs[-1]:.2f} minutes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
