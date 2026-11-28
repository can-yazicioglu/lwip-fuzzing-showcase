### master: phase5 (fuzz_lwip) against phase5-igmp (fuzz_lwip_igmp)

Source commit 9b9b7ac. Each trial's corpus, the seed corpus plus what the trial added, was replayed through the tree's coverage build with the boot left out. Every number was read from the llvm-cov JSON export and again from llvm-cov report, and the two agree. The arms ran 5 and 5 trials of 480 s with 6 jobs from the same seed corpus.

| Lines covered in | Baseline median (range) | Treatment median (range) | Difference | Mann-Whitney p | A12 | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| the whole lwIP tree | 9504 (9429 to 9826) | 9640 (9491 to 9742) | +136 | 0.5476 | 0.640 | no significant difference |
| src/core/ipv4/igmp.c | 85 (85 to 90) | 166 (108 to 174) | +81 | 0.0079 | 1.000 | improvement |

Per-trial values, in trial order:

- whole tree: baseline [9467, 9504, 9429, 9826, 9671], treatment [9491, 9592, 9695, 9742, 9640]
- src/core/ipv4/igmp.c: baseline [85, 85, 85, 90, 85], treatment [170, 174, 154, 166, 108]

An improvement is claimed only when p < 0.05 and A12 > 0.5. The checks that make the arms comparable: baseline_fair True, treatment_fair True, same_budget_and_jobs True, same_seed_corpus True, different_fuzzers True, enough_trials True, computed_twice True, comparable True.
