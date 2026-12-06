Coverage of campaign `main` (eval/stats.py). Lines are counted over the 34 lwIP files with code in both harnesses' builds, and the joint lines are those of them that are code in both builds of the tree. M1 is the startup plus every input, M2 is M1 minus what the startup alone executes, M3 is what the inputs executed (our harness only).

| Arm | Trials | M2 median [Q1, Q3] | M2 range | M2 joint median | M1 median | M3 median | Inputs kept (median) |
|-----|:------:|:------------------:|:--------:|:---------------:|:---------:|:---------:|:-------------------:|
| afl-master | 10 | 7,659.5 [7,577.5, 7,839.2] | 7,485 to 7,883 | 7,422.5 | 11,823.5 | 10,695.5 | 4,479 |
| afl-nxp | 10 | 7,710.5 [7,628.2, 7,831.2] | 7,530 to 8,044 | 7,423.5 | 11,982.5 | 10,824.5 | 4,368.5 |
| afl-upstream | 10 | 7,479.5 [7,439.2, 7,607] | 7,406 to 7,672 | 7,242.5 | 11,628.5 | 10,506.5 | 4,247.5 |
| igmp-master | 10 | 6,947.5 [6,548.8, 7,117.2] | 6,096 to 7,344 | 6,710.5 | 11,111.5 | 9,891 | 4,502 |
| lf-master | 10 | 7,037.5 [6,525.5, 7,131.5] | 6,244 to 7,218 | 6,800.5 | 11,201.5 | 9,935.5 | 4,345.5 |
| lf-nxp | 10 | 7,055.5 [7,037.8, 7,174.2] | 6,970 to 7,362 | 6,807.5 | 11,327.5 | 10,166 | 3,602.5 |
| lf-upstream | 10 | 6,984.5 [6,939.8, 7,015.5] | 6,926 to 7,130 | 6,748.5 | 11,133.5 | 9,991 | 3,561.5 |
| uh-master | 10 | 5,790 [5,651, 5,929.8] | 4,556 to 5,996 | 5,733 | 7,495 | n/a | 2,807.5 |
| uh-nxp | 10 | 6,102 [6,010.2, 6,156] | 4,916 to 6,214 | 6,045 | 7,814 | n/a | 2,869 |
| uh-upstream | 10 | 5,290.5 [4,652.5, 5,809.5] | 4,603 to 5,891 | 5,246.5 | 6,991.5 | n/a | 2,438 |

Planned comparisons, two-sided exact Mann-Whitney U, Holm-adjusted over the family, A12 = P(second arm higher).

| Question | First | Second | Number | Medians | p | p (Holm) | A12 | Verdict |
|----------|-------|--------|--------|:-------:|:-:|:--------:|:---:|---------|
| RQ1 our harness vs lwIP's harness | uh-upstream | lf-upstream | m2_lines_joint | 5,246.5 vs 6,748.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ1 our harness vs lwIP's harness | uh-master | lf-master | m2_lines_joint | 5,733 vs 6,800.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ1 our harness vs lwIP's harness | uh-nxp | lf-nxp | m2_lines_joint | 6,045 vs 6,807.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ2 engine: AFL++ vs libFuzzer on our harness | afl-upstream | lf-upstream | m2_lines_common | 7,479.5 vs 6,984.5 | 1.083e-05 | 0.0001191 | 0.000 | first higher |
| RQ2 engine: AFL++ vs libFuzzer on our harness | afl-master | lf-master | m2_lines_common | 7,659.5 vs 7,037.5 | 1.083e-05 | 0.0001191 | 0.000 | first higher |
| RQ2 engine: AFL++ vs libFuzzer on our harness | afl-nxp | lf-nxp | m2_lines_common | 7,710.5 vs 7,055.5 | 1.083e-05 | 0.0001191 | 0.000 | first higher |
| RQ2 harness under AFL++: lwIP's vs ours | uh-upstream | afl-upstream | m2_lines_joint | 5,246.5 vs 7,242.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ2 harness under AFL++: lwIP's vs ours | uh-master | afl-master | m2_lines_joint | 5,733 vs 7,422.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ2 harness under AFL++: lwIP's vs ours | uh-nxp | afl-nxp | m2_lines_joint | 6,045 vs 7,423.5 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ3 IGMP mutator | lf-master | igmp-master | src/core/ipv4/igmp.c:m2 | 67 vs 102 | 1.083e-05 | 0.0001191 | 1.000 | second higher |
| RQ3 IGMP mutator | lf-master | igmp-master | m2_lines_common | 7,037.5 vs 6,947.5 | 0.9705 | 0.9705 | 0.490 | no significant difference |

Secondary numbers: the exact permutation test of the difference of the means (Holm-adjusted over the same family) and a 95 % bootstrap interval of the median difference (second minus first).

| First | Second | Number | Median difference [95 % bootstrap] | p (means) | p (means, Holm) |
|-------|--------|--------|:----------------------------------:|:---------:|:---------------:|
| uh-upstream | lf-upstream | m2_lines_joint | 1,502 [954, 2,147] | 1.083e-05 | 0.0001191 |
| uh-master | lf-master | m2_lines_joint | 1,067.5 [525, 1,465.6] | 1.083e-05 | 0.0001191 |
| uh-nxp | lf-nxp | m2_lines_joint | 762.5 [697.5, 1,291.5] | 1.083e-05 | 0.0001191 |
| afl-upstream | lf-upstream | m2_lines_common | -495 [-659.5, -429.5] | 1.083e-05 | 0.0001191 |
| afl-master | lf-master | m2_lines_common | -622 [-1,275, -451] | 1.083e-05 | 0.0001191 |
| afl-nxp | lf-nxp | m2_lines_common | -655 [-793, -486] | 1.083e-05 | 0.0001191 |
| uh-upstream | afl-upstream | m2_lines_joint | 1,996 [1,465.5, 2,700] | 1.083e-05 | 0.0001191 |
| uh-master | afl-master | m2_lines_joint | 1,689.5 [1,472, 2,147.6] | 1.083e-05 | 0.0001191 |
| uh-nxp | afl-nxp | m2_lines_joint | 1,378.5 [1,259.5, 1,896] | 1.083e-05 | 0.0001191 |
| lf-master | igmp-master | src/core/ipv4/igmp.c:m2 | 35 [35, 35] | 1.083e-05 | 0.0001191 |
| lf-master | igmp-master | m2_lines_common | -90 [-578.5, 539.5] | 0.8313 | 0.8313 |
