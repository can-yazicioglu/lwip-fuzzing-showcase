# Descriptive numbers and robustness checks, campaign `main`

Written by eval/report.py from trials.csv, series.csv and stats.json. The planned tests and their verdicts are in stats.md.

## Engine cost

Executions per second of each trial, the engine's own execution count (libFuzzer's runs in its last fork status line, AFL++'s execs_done) over the engine's own time, as median and range over the trials. Inputs after the budget: inputs a trial wrote with a time stamp after its budget, which the measurement leaves out (libFuzzer's last fork job can end after the budget).

| Arm | Engine | Harness | Tree | Executions per second, median [range] | Inputs after the budget |
|-----|--------|---------|------|:-------------------------------------:|:-----------------------:|
| lf-upstream | libFuzzer | ours | lwIP 2.2.1 | 6,857 [6,400, 11,178] | 0 in every trial |
| afl-upstream | AFL++ | ours | lwIP 2.2.1 | 2,326 [1,994, 3,430] | 0 in every trial |
| uh-upstream | AFL++ | lwIP's | lwIP 2.2.1 | 10,996 [7,837, 13,649] | 0 in every trial |
| lf-master | libFuzzer | ours | lwIP master | 6,199 [5,314, 6,721] | 21 in all, 0 to 6 per trial |
| afl-master | AFL++ | ours | lwIP master | 3,311 [2,589, 5,390] | 0 in every trial |
| uh-master | AFL++ | lwIP's | lwIP master | 16,197 [14,696, 25,712] | 0 in every trial |
| igmp-master | libFuzzer | ours with the IGMP mutator | lwIP master | 6,314 [4,729, 6,773] | 16 in all, 0 to 4 per trial |
| lf-nxp | libFuzzer | ours | NXP fork | 6,812 [6,082, 11,968] | 1 in all, 0 to 1 per trial |
| afl-nxp | AFL++ | ours | NXP fork | 2,183 [1,894, 3,073] | 0 in every trial |
| uh-nxp | AFL++ | lwIP's | NXP fork | 10,384 [7,302, 12,463] | 0 in every trial |

## Difference bounds

Second minus first, in lines. The bootstrap interval is the pre-registered secondary number. The bound comes from the two distribution-free median intervals (2nd to 9th of 10 trials) and holds with the probability given (union bound). Neither is adjusted for the 11 comparisons.

| Comparison | Medians (first, second) | Median difference | 95 % bootstrap | Bound | Probability | Verdict |
|------------|:-----------------------:|:-----------------:|:--------------:|:-----:|:-----------:|---------|
| uh-upstream vs lf-upstream, m2_lines_joint | 5,246.5, 6,748.5 | 1,502 | [954, 2,147] | [869, 2,256] | 95.7 % | second higher |
| uh-master vs lf-master, m2_lines_joint | 5,733, 6,800.5 | 1,067.5 | [525, 1,465.6] | [344, 2,107] | 95.7 % | second higher |
| uh-nxp vs lf-nxp, m2_lines_joint | 6,045, 6,807.5 | 762.5 | [697.5, 1,291.5] | [666, 1,889] | 95.7 % | second higher |
| afl-upstream vs lf-upstream, m2_lines_common | 7,479.5, 6,984.5 | -495 | [-659.5, -429.5] | [-716, -325] | 95.7 % | first higher |
| afl-master vs lf-master, m2_lines_common | 7,659.5, 7,037.5 | -622 | [-1,275, -451] | [-1,503, -345] | 95.7 % | first higher |
| afl-nxp vs lf-nxp, m2_lines_common | 7,710.5, 7,055.5 | -655 | [-793, -486] | [-933, -346] | 95.7 % | first higher |
| uh-upstream vs afl-upstream, m2_lines_joint | 5,246.5, 7,242.5 | 1,996 | [1,465.5, 2,700] | [1,346, 2,820] | 95.7 % | second higher |
| uh-master vs afl-master, m2_lines_joint | 5,733, 7,422.5 | 1,689.5 | [1,472, 2,147.6] | [1,375, 2,818] | 95.7 % | second higher |
| uh-nxp vs afl-nxp, m2_lines_joint | 6,045, 7,423.5 | 1,378.5 | [1,259.5, 1,896] | [1,175, 2,607] | 95.7 % | second higher |
| lf-master vs igmp-master, src/core/ipv4/igmp.c:m2 | 67, 102 | 35 | [35, 35] | [35, 35] | 95.7 % | second higher |
| lf-master vs igmp-master, m2_lines_common | 7,037.5, 6,947.5 | -90 | [-578.5, 539.5] | [-766, 867] | 95.7 % | no significant difference |

Comparisons that are not significant:

* igmp-master against lf-master on m2_lines_common is not significant (p = 0.9705, Holm 0.9705, A12 = 0.490). The median difference is -90 lines, with a 95 % bootstrap interval of -578.5 to 539.5. With probability at least 95.7 %, the median of igmp-master is at most 766 lines (10.9 % of the median of lf-master) below that of lf-master, and at most 867 lines above it. Larger losses are excluded, smaller ones are not.

## Robustness checks (added after the results, not part of the plan)

Trials whose inputs did not all replay to the end: uh-nxp t4. An input that does not run to the end in the coverage build adds none or only part of its lines, so such a trial's coverage is a lower bound. Each planned test with such a trial is run again with its value above every value of both arms, the worst case for a verdict that the other arm is higher.

| Comparison | Planned p (Holm), A12 | Again p (Holm), A12 | Trials | Verdict | Same verdict |
|------------|:---------------------:|:-------------------:|:------:|---------|:------------:|
| uh-nxp vs lf-nxp, m2_lines_joint | 0.000119, 1.000 | 0.00451, 0.900 | 10 and 10 | second higher | yes |
| uh-nxp vs afl-nxp, m2_lines_joint | 0.000119, 1.000 | 0.00451, 0.900 | 10 and 10 | second higher | yes |

Left out: lf-nxp t10, lf-upstream t10, afl-master t10, uh-master t10, the four trials of the last block, which ran with 4 trials on the machine instead of 16. Their executions per second against the median of the other trials of their arm:

* lf-nxp t10: 11,968 against 6,772, 1.77 times
* lf-upstream t10: 11,178 against 6,805, 1.64 times
* afl-master t10: 5,390 against 3,239, 1.66 times
* uh-master t10: 25,712 against 16,165, 1.59 times

Every planned test again without them:

| Comparison | Planned p (Holm), A12 | Again p (Holm), A12 | Trials | Verdict | Same verdict |
|------------|:---------------------:|:-------------------:|:------:|---------|:------------:|
| uh-upstream vs lf-upstream, m2_lines_joint | 0.000119, 1.000 | 0.000173, 1.000 | 10 and 9 | second higher | yes |
| uh-master vs lf-master, m2_lines_joint | 0.000119, 1.000 | 0.000173, 1.000 | 9 and 10 | second higher | yes |
| uh-nxp vs lf-nxp, m2_lines_joint | 0.000119, 1.000 | 0.000173, 1.000 | 10 and 9 | second higher | yes |
| afl-upstream vs lf-upstream, m2_lines_common | 0.000119, 0.000 | 0.000173, 0.000 | 10 and 9 | first higher | yes |
| afl-master vs lf-master, m2_lines_common | 0.000119, 0.000 | 0.000173, 0.000 | 9 and 10 | first higher | yes |
| afl-nxp vs lf-nxp, m2_lines_common | 0.000119, 0.000 | 0.000173, 0.000 | 10 and 9 | first higher | yes |
| uh-upstream vs afl-upstream, m2_lines_joint | 0.000119, 1.000 | 0.000119, 1.000 | as planned | second higher | yes |
| uh-master vs afl-master, m2_lines_joint | 0.000119, 1.000 | 0.000173, 1.000 | 9 and 9 | second higher | yes |
| uh-nxp vs afl-nxp, m2_lines_joint | 0.000119, 1.000 | 0.000119, 1.000 | as planned | second higher | yes |
| lf-master vs igmp-master, src/core/ipv4/igmp.c:m2 | 0.000119, 1.000 | 0.000119, 1.000 | as planned | second higher | yes |
| lf-master vs igmp-master, m2_lines_common | 0.971, 0.490 | 0.971, 0.490 | as planned | no significant difference | yes |

## Seeds and time

Medians over the trials at time 0 (the seeds' own coverage, M2) and at the end of the budget.

| Arm | M2 common at 0 | M2 common at the end | M2 joint at 0 | M2 joint at the end |
|-----|:--------------:|:--------------------:|:-------------:|:-------------------:|
| lf-upstream | 3,443 | 6,984.5 | 3,337 | 6,748.5 |
| afl-upstream | 3,477.5 | 7,479.5 | 3,371.5 | 7,242.5 |
| uh-upstream | 247 | 5,290.5 | 247 | 5,246.5 |
| lf-master | 3,481 | 7,037.5 | 3,375 | 6,800.5 |
| afl-master | 3,496.5 | 7,659.5 | 3,390.5 | 7,422.5 |
| uh-master | 249 | 5,790 | 249 | 5,733 |
| igmp-master | 3,481 | 6,947.5 | 3,375 | 6,710.5 |
| lf-nxp | 3,469 | 7,055.5 | 3,352 | 6,807.5 |
| afl-nxp | 3,469 | 7,710.5 | 3,352 | 7,423.5 |
| uh-nxp | 253 | 6,102 | 253 | 6,045 |

For each significant comparison, the first measured time at which the median of the higher arm reaches the median of the lower arm at the end:

| Comparison | Higher arm | Lower arm's median at the end | Reached by the higher arm at |
|------------|------------|:-----------------------------:|:----------------------------:|
| uh-upstream vs lf-upstream, m2_lines_joint | lf-upstream | 5,246.5 | 15 min |
| uh-master vs lf-master, m2_lines_joint | lf-master | 5,733 | 30 min |
| uh-nxp vs lf-nxp, m2_lines_joint | lf-nxp | 6,045 | 1 h |
| afl-upstream vs lf-upstream, m2_lines_common | afl-upstream | 6,984.5 | 2 h |
| afl-master vs lf-master, m2_lines_common | afl-master | 7,037.5 | 1 h |
| afl-nxp vs lf-nxp, m2_lines_common | afl-nxp | 7,055.5 | 1 h |
| uh-upstream vs afl-upstream, m2_lines_joint | afl-upstream | 5,246.5 | 15 min |
| uh-master vs afl-master, m2_lines_joint | afl-master | 5,733 | 15 min |
| uh-nxp vs afl-nxp, m2_lines_joint | afl-nxp | 6,045 | 15 min |
