Repeated-trial coverage, 5 trial(s), base `phase5`.

Edges reached per tree (seed corpus plus the trial's corpus, replayed through the tree's fuzzer, boot included). More trials narrow the spread.

| Tree | Trials | Median edges | Mean | Std dev | Min | Max |
|------|:------:|:------------:|:----:|:-------:|:---:|:---:|
| upstream | 5 | 2974 | 2972.2 | 23.8 | 2947 | 3004 |
| master | 5 | 2959 | 2982.0 | 75.5 | 2888 | 3089 |
| nxp | 5 | 3084 | 3079.2 | 47.6 | 3003 | 3133 |

Each tree's edges are counted in its own binary, so compare the spread within a tree, not the totals across trees.

Equal budgets, checked from every run's own statistics:

| Tree | Budget per trial | Jobs | Median executions | Same seed corpus | Distinct libFuzzer seeds | No early stop | Longest heartbeat gap |
|------|:----------------:|:----:|:-----------------:|:----------------:|:------------------------:|:-------------:|:---------------------:|
| upstream | 480 s | 6 | 19,445,654 | yes | yes | yes | 61 s |
| master | 480 s | 6 | 26,126,370 | yes | yes | yes | 61 s |
| nxp | 480 s | 6 | 20,386,847 | yes | yes | yes | 61 s |
