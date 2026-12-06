# Main run of the comparison of engines and harnesses

The data, statistics and figures of the main run of the comparison that
[eval/README.md](../../../eval/README.md) describes. Ten arms ran ten trials
of 24 hours each on one machine, from 28 November to 6 December 2026, and
the trials were measured on 6 December. Sixteen trials that a shutdown of
the machine interrupted on 29 November were started again from the
beginning by the rule fixed in advance, so trials.csv lists them as
attempt 2. The method, the planned tests and their verdict rules were
published before the run started. The difference bounds and the engine cost
in report.md were added before any measurement, while the last four trials
still ran. The two robustness checks and the times at which one arm reached
the other's final median were added after the results were seen.

| File | What it holds |
|---|---|
| [trials.csv](trials.csv) | one row per trial: its engine, status and attempt, the engine's own time and the wall time, the inputs it kept and the inputs it wrote after the budget, its executions, whether every kept input replayed to the end, whether the two independent line counts agreed, and its coverage at the end of the budget |
| [series.csv](series.csv) | each trial's coverage at the twelve measured times, from the seeds at time 0 to the end of the budget |
| [aflpp.csv](aflpp.csv) | AFL++'s own execution count, run time and rate for each AFL++ trial |
| [arms.jsonl](arms.jsonl) | one record per arm: its trials, the budget, the checks of its build and the line counts of its tree |
| [comparisons.jsonl](comparisons.jsonl) | the eleven planned comparisons with every number of their tests, and a last record that names the campaign |
| [stats.json](stats.json) | everything `eval/stats.py` computed, with the per-trial values that `stats.py --check` recomputes it from |
| [stats.md](stats.md) | the coverage of each arm and the planned tests with their verdicts |
| [report.md](report.md) | the cost of each engine, the bounds of each difference, the seeds' own coverage, when each arm reached the other arm's final median, and two robustness checks |
| [figures/](figures/) | coverage over time and every trial at 24 hours, as PDF and PNG, with `figure-data.csv` holding every number they draw |

## Reading the results

- Each harness runs as its project ships it, with its own seeds and
  dictionary, because the two harnesses read different input formats. Our
  seeds alone cover far more than lwIP's at time 0 (report.md, "Seeds and
  time"), more than our lead at 24 hours, so the comparison of the two
  harnesses cannot separate harness code from seeds.
- lwIP's harness runs under AFL++ only, so the comparison of the engines
  runs on our harness only.
- The two robustness checks in report.md were added after the results were
  seen and are not part of the plan.
- The trees differ in their code, so no test compares them with each other.
- Line coverage is a proxy for testing power, not a count of bugs found.

## Recomputing every number

From the repository's root, with Python 3 and, for the figures, matplotlib
as pinned in tools/requirements.txt:

```sh
python3 eval/stats.py --check docs/fuzz-stats/eval-main/stats.json
python3 eval/report.py docs/fuzz-stats/eval-main --leave-out lf-nxp:10,lf-upstream:10,afl-master:10,uh-master:10 --leave-out-why "the four trials of the last block, which ran with 4 trials on the machine instead of 16" --markdown docs/fuzz-stats/eval-main/report.md
python3 eval/figures.py docs/fuzz-stats/eval-main docs/fuzz-stats/eval-main/figures
```

The first command recomputes every number of stats.json from the per-trial
values. The second writes the same bytes as the committed report.md, and
the third the same figure-data.csv. The PDF and PNG files also come out byte
for byte the same with the library versions used here, matplotlib 3.11.2,
Pillow 13.0.0, fontTools 4.69.1 and NumPy 2.5.5 on Python 3.13 with
zlib 1.3. Other versions can write other bytes for the same figures.
