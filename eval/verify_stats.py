#!/usr/bin/env python3
"""Check eval/stats.py against SciPy and statsmodels.

    python eval/verify_stats.py

It needs the packages of eval/requirements-verify.txt, which the evaluation
itself does not use (stats.py is standard library only). Each check runs on
random data from a fixed seed:

1. The exact Mann-Whitney U test on tie-free data, against
   scipy.stats.mannwhitneyu(method="exact"), for equal and unequal groups.
2. The same test on tied data (coverage counts often tie), against an
   exhaustive scipy.stats.permutation_test of U over midranks
   (scipy.stats.rankdata). SciPy's two-sided p-value doubles the smaller
   one-sided one. That equals stats.py's |U - n1 n2 / 2| rule when the
   groups have equal size, so equal groups must agree exactly. For unequal
   groups the check is a numpy enumeration of stats.py's own rule, and both
   values are printed.
3. A12 against U / (n1 n2) from SciPy and against the rank-sum formula of
   Vargha and Delaney (2000).
4. Holm's adjustment against statsmodels multipletests(method="holm").
5. The quartiles against numpy.percentile (linear, type 7), and the median
   interval against the binomial formula and scipy.stats.quantile_test.
6. The secondary numbers: the exact permutation test of the difference of
   the means against an exhaustive scipy.stats.permutation_test (equal
   groups, where SciPy's doubled one-sided value is the same rule), and the
   bootstrap of the median difference against scipy.stats.bootstrap. The
   two draw different resamples, so their bootstrap distributions must agree
   within resampling error (Kolmogorov distance at most 0.03 for 10,000
   resamples each), and the interval must be the 2.5 and 97.5 percentiles
   of stats.py's own distribution as numpy computes them.

It also checks that tools/compare_trials.py's test gives the same p-value.
Exit status 0 when every check passes.
"""

from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

import numpy as np
from scipy import stats as sps
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import stats

from compare_trials import mann_whitney as second_way

rng = random.Random(20261128)
failures: list[str] = []
counts: dict[str, int] = {}


def check(group: str, ok: bool, detail: str = "") -> None:
    counts[group] = counts.get(group, 0) + 1
    if not ok:
        failures.append(f"{group}: {detail}")
        print(f"FAIL {group}: {detail}")


def u_second(x: np.ndarray, y: np.ndarray, axis: int = -1) -> np.ndarray:
    """U of the second group from midranks of the pooled values, vectorised
    for scipy.stats.permutation_test."""
    pooled = np.concatenate([x, y], axis=axis)
    ranks = sps.rankdata(pooled, axis=axis)
    n1, n2 = x.shape[axis], y.shape[axis]
    return np.take(ranks, np.arange(n1, n1 + n2), axis=axis).sum(axis=axis) - n2 * (n2 + 1) / 2


def enumerate_rule(first: list[float], second: list[float]) -> float:
    """stats.py's two-sided rule, P(|U - centre| >= |u - centre|), by numpy."""
    n1, n2 = len(first), len(second)
    ranks = sps.rankdata(np.array(first + second, dtype=float))
    picks = np.array(list(itertools.combinations(range(n1 + n2), n2)))
    u = ranks[picks].sum(axis=1) - n2 * (n2 + 1) / 2
    observed = ranks[n1:].sum() - n2 * (n2 + 1) / 2
    centre = n1 * n2 / 2
    return float(np.mean(np.abs(u - centre) >= abs(observed - centre) - 1e-9))


def tie_free() -> None:
    for case in range(12):
        n1, n2 = [(10, 10), (9, 10), (10, 8), (7, 10)][case % 4]
        shift = rng.choice([0, 0.3, 0.8, 1.5, 3.0])
        values = rng.sample(range(100000), n1 + n2)
        a = [float(v) for v in values[:n1]]
        b = [float(v) + shift * 20000 for v in values[n1:]]
        mine = stats.mann_whitney_exact(a, b)
        ref = sps.mannwhitneyu(b, a, alternative="two-sided", method="exact")
        check("exact test, no ties, vs scipy mannwhitneyu", abs(mine["p_two_sided"] - ref.pvalue) < 1e-12,
              f"case {case}: {mine['p_two_sided']} vs {ref.pvalue}")
        check("U statistic vs scipy", mine["u_second"] == ref.statistic, f"case {case}")
        check("A12 vs U / (n1 n2)", abs(stats.a12(a, b) - ref.statistic / (n1 * n2)) < 1e-12, f"case {case}")


def tied() -> None:
    for case in range(10):
        n1, n2 = [(10, 10), (10, 10), (10, 10), (9, 10), (10, 7)][case % 5]
        base = rng.choice([5000, 6000])
        spread = rng.choice([2, 3, 5])
        shift = rng.choice([0, 1, 2])
        a = [float(base + rng.randrange(spread)) for _ in range(n1)]
        b = [float(base + shift + rng.randrange(spread)) for _ in range(n2)]
        mine = stats.mann_whitney_exact(a, b)
        check("exact test, ties, vs numpy enumeration", abs(mine["p_two_sided"] - enumerate_rule(a, b)) < 1e-12,
              f"case {case}")
        perm = sps.permutation_test((np.array(a), np.array(b)), u_second, permutation_type="independent",
                                    vectorized=True, n_resamples=np.inf, alternative="two-sided")
        check("U statistic with ties vs scipy", abs(perm.statistic - mine["u_second"]) < 1e-9, f"case {case}")
        if n1 == n2:
            check("exact test, ties, equal groups, vs scipy permutation_test",
                  abs(mine["p_two_sided"] - perm.pvalue) < 1e-12, f"case {case}: {mine['p_two_sided']} vs {perm.pvalue}")
        else:
            print(f"  unequal groups {n1}/{n2} with ties: stats.py p = {mine['p_two_sided']:.6f}, "
                  f"scipy (doubled one-sided) p = {perm.pvalue:.6f}")
        ranks = sps.rankdata(a + b)
        vd = (ranks[n1:].sum() / n2 - (n2 + 1) / 2) / n1
        check("A12 vs Vargha-Delaney rank formula", abs(stats.a12(a, b) - vd) < 1e-12, f"case {case}")
        if case < 4:
            other = second_way(a, b)
            check("exact test vs tools/compare_trials.py", round(mine["p_two_sided"], 4) == other["p_two_sided"],
                  f"case {case}")


def holm() -> None:
    for case in range(300):
        ps = [rng.choice([rng.random(), rng.random() ** 4, 0.05, 1.0, 0.0001]) for _ in range(11)]
        if case % 7 == 0:
            ps[3] = ps[5]
        ref = multipletests(ps, method="holm")[1]
        check("Holm vs statsmodels", bool(np.allclose(stats.holm(ps), ref, rtol=0, atol=1e-12)), f"case {case}")


def describe() -> None:
    for case in range(200):
        n = rng.choice([5, 8, 9, 10, 11, 12, 15, 20])
        v = sorted(float(rng.randrange(1000)) for _ in range(n))
        for q in (0.25, 0.5, 0.75):
            check("quartiles vs numpy.percentile", abs(stats.quantile(v, q) - np.percentile(v, q * 100)) < 1e-9,
                  f"case {case} q {q}")
        ci = stats.median_ci(v)
        ks = [k for k in range(1, n // 2 + 1) if 1 - 2 * sps.binom.cdf(k - 1, n, 0.5) >= 0.95]
        if not ks:
            check("median interval vs binomial formula", ci is None, f"case {case}")
            continue
        k = ks[-1]
        coverage = round(float(1 - 2 * sps.binom.cdf(k - 1, n, 0.5)), 4)
        check("median interval vs binomial formula",
              ci is not None and ci[0] == v[k - 1] and ci[1] == v[n - k] and ci[2] == coverage, f"case {case}")
    for n in (10, 15, 20):
        v = [float(x) for x in range(1, n + 1)]
        ref = sps.quantile_test(v, q=0, p=0.5).confidence_interval(confidence_level=0.95)
        ci = stats.median_ci(v)
        check("median interval vs scipy quantile_test", (ci[0], ci[1]) == (ref.low, ref.high), f"n {n}")
    print(f"  for 10 trials the interval is the 2nd to 9th smallest value, coverage {stats.median_ci(v[:10])[2]}")


def mean_difference(x: np.ndarray, y: np.ndarray, axis: int = -1) -> np.ndarray:
    return np.mean(y, axis=axis) - np.mean(x, axis=axis)


def median_difference(x: np.ndarray, y: np.ndarray, axis: int = -1) -> np.ndarray:
    return np.median(y, axis=axis) - np.median(x, axis=axis)


def secondary() -> None:
    for case in range(8):
        base = rng.choice([4000, 6000])
        spread = rng.choice([5, 40, 300])
        shift = rng.choice([0, 0.5, 1, 3]) * spread
        a = [float(base + rng.randrange(spread)) for _ in range(10)]
        b = [float(base + shift + rng.randrange(spread)) for _ in range(10)]
        perm = sps.permutation_test((np.array(a), np.array(b)), mean_difference, permutation_type="independent",
                                    vectorized=True, n_resamples=np.inf, alternative="two-sided")
        mine = stats.permutation_means_exact(a, b)
        check("permutation test of means vs scipy permutation_test", abs(mine - perm.pvalue) < 1e-12,
              f"case {case}: {mine} vs {perm.pvalue}")
        seed = f"case{case}"
        mine_dist = np.array(stats.bootstrap_median_differences(a, b, seed))
        ref = sps.bootstrap((np.array(a), np.array(b)), median_difference, vectorized=True, paired=False,
                            n_resamples=stats.BOOTSTRAP_RESAMPLES, method="percentile", confidence_level=0.95,
                            rng=np.random.default_rng(case))
        ref_dist = np.sort(ref.bootstrap_distribution)
        atoms = np.union1d(mine_dist, ref_dist)
        distance = np.max(np.abs(np.searchsorted(mine_dist, atoms, side="right") / mine_dist.size
                                 - np.searchsorted(ref_dist, atoms, side="right") / ref_dist.size))
        check("bootstrap distribution vs scipy bootstrap", distance <= 0.03, f"case {case}: distance {distance}")
        ci = stats.bootstrap_median_difference(a, b, seed)
        low, high = np.percentile(mine_dist, [2.5, 97.5])
        check("bootstrap interval vs numpy percentile", abs(ci["low"] - low) < 1e-9 and abs(ci["high"] - high) < 1e-9,
              f"case {case}")


def main() -> int:
    tie_free()
    tied()
    holm()
    describe()
    secondary()
    for group, n in counts.items():
        print(f"{n:4d} checks: {group}")
    print(f"{sum(counts.values())} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
