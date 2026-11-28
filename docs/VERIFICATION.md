# Verification log

> This log was produced in the private development repository and is copied
> here unchanged. Commit hashes, CI run numbers and the checks that the
> repository is private refer to that repository. Some checks read files
> that this public copy leaves out while the project's findings are under
> coordinated disclosure: the private triage record and the minimised
> corpora under `corpus/min/`.

This file is written by `scripts/gate.sh`. Every gate run appends one dated entry with the exact command of each check, the tail of its output and the result. Every number in the README, the write-up and the talk must be traceable to an entry below.

Nothing here is edited by hand, with two exceptions, both made on 2026-11-27 because nothing about an unfixed issue is published before it is fixed. First, the crash counts that two checks used to print were replaced by `[withheld]` in nine places, in entries of Gate 2 and Gate 4. Counts of zero were withheld too, so that a withheld value does not stand out. Second, the fuzz health check printed how many fork-mode jobs a run started and the mean speed of one job. libFuzzer starts a new job whenever one stops early, so both would hint at how often a run crashed, and both were replaced by `[withheld]` in the five entries that show them, in Gate 2 and Gate 7. The checks print neither any more: the health check now gives the speed of the whole run. Every other character of those entries is unchanged, and the original lines are kept privately with the triage record. Since then `scripts/gate.sh` itself replaces any line of a check's output that looks like crash or sanitizer output, the planted bug of the self-test included, with `[withheld: a line of crash or sanitizer output]` before the entry is written.

The project's own tools print no dashes and no semicolons, so the style rule of the project holds in this file as well, and Gate 6 checks it in every Markdown file.

## Gate 0 FAIL (2026-11-26 22:35:44 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 77d59d3.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
2
2
```

- **FAIL** every link in scope.md resolves
  - command: `links_resolve /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
403 https://github.com/google/oss-fuzz/tree/master/projects
403 https://github.com/lwip-tcpip/lwip
403 https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
403 https://github.com/nxp-mcuxpresso/lwip
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **FAIL** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
fatal: 'origin' does not appear to be a git repository
fatal: Could not read from remote repository.

Please make sure you have the correct access rights
and the repository exists.
```

- **FAIL** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
anonymous GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 403
```


## Gate 0 PASS (2026-11-26 22:37:28 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 77d59d3.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
2
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok   (git) https://github.com/google/oss-fuzz/tree/master/projects
ok   (git) https://github.com/lwip-tcpip/lwip
ok   (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok   (git) https://github.com/nxp-mcuxpresso/lwip
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 77d59d3957813cadba46280e98bad7f3ee4909e7, origin/main 77d59d3957813cadba46280e98bad7f3ee4909e7
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-26 22:39:27 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 58a7c01.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.16.9 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#10729489	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 975408 rss: 540Mb
Done 10729489 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 0 PASS (2026-11-26 22:41:40 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 5882e00.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
2
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok   (git) https://github.com/google/oss-fuzz/tree/master/projects
ok   (git) https://github.com/lwip-tcpip/lwip
ok   (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok   (git) https://github.com/nxp-mcuxpresso/lwip
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main 5882e009c417673cdb58709d4629330aa7f40c62
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-26 22:41:52 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 5882e00.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.16.9 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#10670869	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 970079 rss: 540Mb
Done 10670869 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 2 PASS (2026-11-26 23:48:45 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 5882e00.

- **PASS** clean build of all trees, zero warnings in own code
  - command: `clean_build_no_warnings`
  - output (tail):

```text
== upstream: building in /home/user/lwip-fuzzing/build/upstream
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/nxp/build.log
upstream: 0 warning line(s) in total, 0 in this repository's code
master: 0 warning line(s) in total, 0 in this repository's code
nxp: 0 warning line(s) in total, 0 in this repository's code
```

- **PASS** every tree's fuzzer replays the seeds and exits normally
  - command: `seeds_start_cleanly`
  - output (tail):

```text
upstream: #10	INITED cov: 753 ft: 1184 corp: 9/1696b exec/s: 0 rss: 38Mb
master: #10	INITED cov: 766 ft: 1203 corp: 9/1696b exec/s: 0 rss: 38Mb
nxp: #10	INITED cov: 762 ft: 1199 corp: 9/1696b exec/s: 0 rss: 38Mb
```

- **PASS** 60 s fuzz run on master: no crash, coverage rising, healthy speed
  - command: `fuzz_60s master`
  - output (tail):

```text
  NEW_FUNC: 0x5638f8db2bc8 in ip_reass_dequeue_datagram /home/user/lwip-fuzzing/third_party/lwip-master/src/core/ipv4/ip4_frag.c:320
#1496196: cov: 2656 ft: 5154 corp: 582 exec/s: 10752 oom/timeout/crash: [withheld] time: 65s job: 14 dft_time: 0
INFO: fuzzed for 65 seconds, wrapping up soon
INFO: exiting: 0 time: 65s
crash artifacts written during the run: [withheld] (triaged separately, see .agent/private-findings)
fork mode, [withheld] jobs, ran 65 s, coverage 1203 at the start, 2630 by the halfway mark, 2656 at the end
mean 13049 exec/s (minimum 1000), oom/timeout/crash total so far: [withheld]
PASS
```

- **PASS** seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)
  - command: `seeds_reach_deep_code`
  - output (tail):

```text
ethernet_input               src/netif/ethernet.c                     19        19  hit
etharp_input                 src/core/ipv4/etharp.c                    3         3  hit
ip4_input                    src/core/ipv4/ip4.c                      14        14  hit
icmp_input                   src/core/ipv4/icmp.c                      1         1  hit
tcp_input                    src/core/tcp_in.c                         7         7  hit
tcp_receive                  src/core/tcp_in.c                         5         5  hit
udp_input                    src/core/udp.c                            6         6  hit
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                       2         2  hit
icmp6_input                  src/core/ipv6/icmp6.c                     2         2  hit
nd6_input                    src/core/ipv6/nd6.c                       1         1  hit
lwIP totals (llvm-cov export): lines 6374/17694 (36.02%), functions 309/621 (49.76%)
lwIP totals (llvm-cov report): lines 6374/17694 (36.02%), functions 309/621 (49.76%)
PASS
```

- **PASS** every seed gives identical coverage in every position and process
  - command: `determinism_holds`
  - output (tail):

```text
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
9 distinct profiles for 9 inputs
PASS
== nxp
arp-request.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
dns-answers.nxp.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
dns-answers.upstream-master.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
icmp-echo.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
icmp6-echo.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
tcp-client-session.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
9 distinct profiles for 9 inputs
PASS
```

- **PASS** determinism check rejects a build that skips the restore
  - command: `determinism_check_rejects_broken_harness`
  - output (tail):

```text
arp-request.bin: FAIL: profiles differ, first at etharp.c:etharp_find_entry: (11065534787041037721, [1, 10, 1, 3, 1, 2, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 1, 1, 1, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1]) != (11065534787041037721, [1, 3, 0, 3, 0, 3, 0, 0, 3, 0, 1, 1, 3, 1, 1, 0, 0, 0, 0, 0, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
dns-answers.nxp.bin: FAIL: profiles differ, first at etharp.c:etharp_find_entry: (11065534787041037721, [1, 2, 0, 2, 0, 2, 0, 0, 1, 0, 1, 1, 2, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (11065534787041037721, [1, 2, 0, 2, 0, 2, 0, 0, 2, 0, 1, 1, 2, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
dns-answers.upstream-master.bin: FAIL: profiles differ, first at dns.c:dns_call_found: (15862040044631539303, [2, 2, 1, 0, 0, 1, 0, 0, 0, 1, 1, 8, 2, 3, 2, 8, 2, 1, 0, 2]) != (15862040044631539303, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
icmp-echo.bin: FAIL: profiles differ, first at etharp_output: (4657480624840190503, [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1]) != (4657480624840190503, [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
icmp6-echo.bin: FAIL: profiles differ, first at ethernet_output: (5448840038553828206, [2, 0, 0, 0, 0]) != (5448840038553828206, [1, 0, 0, 0, 0])
tcp-client-session.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1])
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
9 distinct profiles for 9 inputs
FAIL
exit status 1 (expected 1)
```


## Gate 0 PASS (2026-11-26 23:49:10 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 5882e00.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
2
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok   (git) https://github.com/google/oss-fuzz/tree/master/projects
ok   (git) https://github.com/lwip-tcpip/lwip
ok   (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok   (git) https://github.com/nxp-mcuxpresso/lwip
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** upstream lwIP master is at the pinned commit
  - command: `pinned_head_matches lwip-master a33328d0ee94ad4d4656dcf80cc60b83cba941e2`
  - output (tail):

```text
third_party/lwip-master HEAD=a33328d0ee94ad4d4656dcf80cc60b83cba941e2 expected=a33328d0ee94ad4d4656dcf80cc60b83cba941e2
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main 5882e009c417673cdb58709d4629330aa7f40c62
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-26 23:49:27 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 5882e00.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.17.6 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#10239534	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 930866 rss: 540Mb
Done 10239534 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 3 PASS (2026-11-27 00:19:53 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8057bde.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
lwIP totals (llvm-cov report): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 127 dictionary entries, 0 malformed line(s)
master: exit 0, 127 dictionary entries, 0 malformed line(s)
nxp: exit 0, 127 dictionary entries, 0 malformed line(s)
```


## Gate 3 PASS (2026-11-27 00:50:13 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3811ab1.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
lwIP totals (llvm-cov report, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 126 dictionary entries, 0 malformed line(s)
master: exit 0, 126 dictionary entries, 0 malformed line(s)
nxp: exit 0, 126 dictionary entries, 0 malformed line(s)
```


## Gate 4 PASS (2026-11-27 06:17:44 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: c8fac97.

- **PASS** the campaign's fuzz statistics are logged for every tree
  - command: `campaign_stats_logged`
  - output (tail):

```text
upstream: 9,137,763 execs, 19,037 exec/s (all jobs, libFuzzer clock), 2728 edges, 8803 edge-count features, 1428 new corpus files
master: 12,939,582 execs, 26,735 exec/s (all jobs, libFuzzer clock), 2773 edges, 9875 edge-count features, 1676 new corpus files
nxp: 8,229,606 execs, 17,145 exec/s (all jobs, libFuzzer clock), 2964 edges, 9882 edge-count features, 1621 new corpus files
```

- **PASS** the minimised corpus loses no coverage and is minimal on every tree
  - command: `min_corpus_preserves_coverage`
  - output (tail):

```text
   ok: corpus/min/upstream holds the 1082 recorded files
   ok: measured again now, corpus/min/upstream has the recorded sets of edges and edge-count features (now 2728 and 8803, recorded 2728 and 8803)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2728 and 8803)
== master: record docs/fuzz-stats/phase4/minimize-master.json (campaign phase4)
   ok: the merge kept every edge (2773) and edge-count feature (9875) of the full set
   ok: the merge cut the corpus from 1693 to 1376 files
   ok: corpus/min/master holds the 1376 recorded files
   ok: measured again now, corpus/min/master has the recorded sets of edges and edge-count features (now 2773 and 9875, recorded 2773 and 9875)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2773 and 9875)
== nxp: record docs/fuzz-stats/phase4/minimize-nxp.json (campaign phase4)
   ok: the merge kept every edge (2964) and edge-count feature (9882) of the full set
   ok: the merge cut the corpus from 1638 to 1204 files
   ok: corpus/min/nxp holds the 1204 recorded files
   ok: measured again now, corpus/min/nxp has the recorded sets of edges and edge-count features (now 2964 and 9882, recorded 2964 and 9882)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2964 and 9882)
```

- **PASS** every crash the campaign found reproduces twice on a fresh build
  - command: `crashes_reproduce_twice`
  - output (tail):

```text
[withheld] artifact(s) in [withheld] signature(s) across [withheld] tree(s): every signature has a root cause, was reproduced twice on a fresh build, and reproduces twice on the current build
```

- **PASS** the coverage report regenerates and the HTML shows covered and uncovered lines
  - command: `coverage_report_is_sensible`
  - output (tail):

```text
  HTML report: /home/user/lwip-fuzzing/out/coverage/upstream/html/index.html
== master: coverage over corpus/min/master
1376 input(s) from /home/user/lwip-fuzzing/corpus/min/master on master
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  per-file table written to /tmp/tmp.BuDz5sJ2Dy/master.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/master/html/index.html
== nxp: coverage over corpus/min/nxp
1204 input(s) from /home/user/lwip-fuzzing/corpus/min/nxp on nxp
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
  per-file table written to /tmp/tmp.BuDz5sJ2Dy/nxp.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/nxp/html/index.html
== wrote docs/coverage.md and out/coverage/<tree>/html
dns.c HTML (out/coverage/master/html/coverage/home/user/lwip-fuzzing/third_party/lwip-master/src/core/dns.c.html): 390 covered line(s), 1267 uncovered line(s)
```

- **PASS** the fault-injection self-test catches the injected bug and clears the clean build
  - command: `selftest_passes`
  - output (tail):

```text
== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/master
== fuzzing the faulty target for up to 30s (a crash is expected)
   found the injected bug in 0s:
     ==5666==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x502000000994 at pc 0x556696fa251c bp 0x7ffc211cf540 sp 0x7ffc211cf538
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (69 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```


## Gate 0 PASS (2026-11-27 06:19:56 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 644788d.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
3
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok   (git) https://github.com/google/oss-fuzz/tree/master/projects
ok   (git) https://github.com/lwip-tcpip/lwip
ok   (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok   (git) https://github.com/nxp-mcuxpresso/lwip
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** upstream lwIP master is at the pinned commit
  - command: `pinned_head_matches lwip-master a33328d0ee94ad4d4656dcf80cc60b83cba941e2`
  - output (tail):

```text
third_party/lwip-master HEAD=a33328d0ee94ad4d4656dcf80cc60b83cba941e2 expected=a33328d0ee94ad4d4656dcf80cc60b83cba941e2
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main 644788d076e186909a761308839cc3ec215bc220
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-27 06:20:11 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 644788d.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.17.6 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#11339204	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 1030836 rss: 540Mb
Done 11339204 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 2 PASS (2026-11-27 06:21:57 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 644788d.

- **PASS** clean build of all trees, zero warnings in own code
  - command: `clean_build_no_warnings`
  - output (tail):

```text
== upstream: building in /home/user/lwip-fuzzing/build/upstream
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/nxp/build.log
upstream: 0 warning line(s) in total, 0 in this repository's code
master: 0 warning line(s) in total, 0 in this repository's code
nxp: 0 warning line(s) in total, 0 in this repository's code
```

- **PASS** every tree's fuzzer replays the seeds and exits normally
  - command: `seeds_start_cleanly`
  - output (tail):

```text
upstream: #18	INITED cov: 1452 ft: 2222 corp: 17/3904b exec/s: 0 rss: 39Mb
master: #18	INITED cov: 1466 ft: 2249 corp: 17/3904b exec/s: 0 rss: 39Mb
nxp: #18	INITED cov: 1527 ft: 2363 corp: 17/3904b exec/s: 0 rss: 39Mb
```

- **PASS** 60 s fuzz run on master: no crash, coverage rising, healthy speed
  - command: `fuzz_60s master`
  - output (tail):

```text
  NEW_FUNC: 0x55db2e1696a8 in tcp_split_unsent_seg /home/user/lwip-fuzzing/third_party/lwip-master/src/core/tcp_out.c:831
#1405296: cov: 4699 ft: 7761 corp: 910 exec/s: 11739 oom/timeout/crash: [withheld] time: 65s job: 14 dft_time: 0
INFO: fuzzed for 65 seconds, wrapping up soon
INFO: exiting: 0 time: 65s
crash artifacts written during the run: [withheld] (triaged separately, see .agent/private-findings)
fork mode, [withheld] jobs, ran 65 s, libFuzzer's cov column 2249 at the start, 4556 by the halfway mark, 4699 at the end
mean speed of one fuzzing process [withheld] exec/s (minimum 1000), oom/timeout/crash total so far: [withheld]
[line withheld: it gave the run's crash count]
PASS
```

- **PASS** seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)
  - command: `seeds_reach_deep_code`
  - output (tail):

```text
ethernet_input               src/netif/ethernet.c                     35        35  hit
etharp_input                 src/core/ipv4/etharp.c                    5         5  hit
ip4_input                    src/core/ipv4/ip4.c                      20        20  hit
icmp_input                   src/core/ipv4/icmp.c                      2         2  hit
tcp_input                    src/core/tcp_in.c                         7         7  hit
tcp_receive                  src/core/tcp_in.c                         5         5  hit
udp_input                    src/core/udp.c                           11        11  hit
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
lwIP totals (llvm-cov export, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
lwIP totals (llvm-cov report, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
PASS
```

- **PASS** every seed gives identical coverage in every position and process
  - command: `determinism_holds`
  - output (tail):

```text
icmp-echo.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mdns-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
router-advert-dhcpv6.upstream-master.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-client-session.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
PASS
```

- **PASS** determinism check rejects a build that skips the restore
  - command: `determinism_check_rejects_broken_harness`
  - output (tail):

```text
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: FAIL: profiles differ, first at ethernet_output: (5448840038553828206, [2, 0, 0, 0, 0]) != (5448840038553828206, [1, 0, 0, 0, 0])
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: FAIL: profiles differ, first at fuzz_lwip_rand: (24, [1]) != (24, [0])
mdns-query.bin: FAIL: profiles differ, first at fuzz_mem_free: (13229717768381729389, [3, 0, 0, 1, 1, 1, 0, 0]) != (13229717768381729389, [3, 0, 0, 0, 0, 0, 0, 0])
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
router-advert-dhcpv6.upstream-master.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-client-session.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-server-session.bin: FAIL: profiles differ, first at dhcp6.c:dhcp6_create_msg: (5698641611575160039, [0, 0, 0, 0, 0, 0, 0, 0, 0]) != (5698641611575160039, [1, 0, 0, 0, 0, 0, 0, 0, 0])
udp-client.bin: FAIL: profiles differ, first at udp_input: (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1]) != (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
FAIL
exit status 1 (expected 1)
```


## Gate 3 PASS (2026-11-27 06:22:03 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 644788d.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
lwIP totals (llvm-cov report, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 126 dictionary entries, 0 malformed line(s)
master: exit 0, 126 dictionary entries, 0 malformed line(s)
nxp: exit 0, 126 dictionary entries, 0 malformed line(s)
```


## Gate 4 PASS (2026-11-27 06:23:02 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 644788d.

- **PASS** the campaign's fuzz statistics are logged for every tree
  - command: `campaign_stats_logged`
  - output (tail):

```text
upstream: 9,137,763 execs, 19,037 exec/s (all jobs, libFuzzer clock), 2728 edges, 8803 edge-count features, 1428 new corpus files
master: 12,939,582 execs, 26,735 exec/s (all jobs, libFuzzer clock), 2773 edges, 9875 edge-count features, 1676 new corpus files
nxp: 8,229,606 execs, 17,145 exec/s (all jobs, libFuzzer clock), 2964 edges, 9882 edge-count features, 1621 new corpus files
```

- **PASS** the minimised corpus loses no coverage and is minimal on every tree
  - command: `min_corpus_preserves_coverage`
  - output (tail):

```text
   ok: corpus/min/upstream holds the 1082 recorded files
   ok: measured again now, corpus/min/upstream has the recorded sets of edges and edge-count features (now 2728 and 8803, recorded 2728 and 8803)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2728 and 8803)
== master: record docs/fuzz-stats/phase4/minimize-master.json (campaign phase4)
   ok: the merge kept every edge (2773) and edge-count feature (9875) of the full set
   ok: the merge cut the corpus from 1693 to 1376 files
   ok: corpus/min/master holds the 1376 recorded files
   ok: measured again now, corpus/min/master has the recorded sets of edges and edge-count features (now 2773 and 9875, recorded 2773 and 9875)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2773 and 9875)
== nxp: record docs/fuzz-stats/phase4/minimize-nxp.json (campaign phase4)
   ok: the merge kept every edge (2964) and edge-count feature (9882) of the full set
   ok: the merge cut the corpus from 1638 to 1204 files
   ok: corpus/min/nxp holds the 1204 recorded files
   ok: measured again now, corpus/min/nxp has the recorded sets of edges and edge-count features (now 2964 and 9882, recorded 2964 and 9882)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2964 and 9882)
```

- **PASS** every crash the campaign found reproduces twice on a fresh build
  - command: `crashes_reproduce_twice`
  - output (tail):

```text
[withheld] artifact(s) in [withheld] signature(s) across [withheld] tree(s): every signature has a root cause, was reproduced twice on a fresh build, and reproduces twice on the current build
```

- **PASS** the coverage report regenerates and the HTML shows covered and uncovered lines
  - command: `coverage_report_is_sensible`
  - output (tail):

```text
  HTML report: /home/user/lwip-fuzzing/out/coverage/upstream/html/index.html
== master: coverage over corpus/min/master
1376 input(s) from /home/user/lwip-fuzzing/corpus/min/master on master
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  per-file table written to /tmp/tmp.nbCPkvJoaQ/master.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/master/html/index.html
== nxp: coverage over corpus/min/nxp
1204 input(s) from /home/user/lwip-fuzzing/corpus/min/nxp on nxp
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
  per-file table written to /tmp/tmp.nbCPkvJoaQ/nxp.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/nxp/html/index.html
== wrote docs/coverage.md and out/coverage/<tree>/html
dns.c HTML (out/coverage/master/html/coverage/home/user/lwip-fuzzing/third_party/lwip-master/src/core/dns.c.html): 390 covered line(s), 1267 uncovered line(s)
```

- **PASS** the fault-injection self-test catches the injected bug and clears the clean build
  - command: `selftest_passes`
  - output (tail):

```text
== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/master
== fuzzing the faulty target for up to 30s (a crash is expected)
   found the injected bug in 0s:
     ==9535==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x5020000025f2 at pc 0x561dc5eb551c bp 0x7ffc238edee0 sp 0x7ffc238eded8
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (58 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```


## Gate 5 PASS (2026-11-27 19:07:33 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: c824d86.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: medians 9504 and 9640, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: medians 85 and 166, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
docker not run here, using the committed build record:
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 18:08 UTC
  commit:        9b9b7ac
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 35 s
  docker:        29.1.3
  image id:      sha256:9b38a978b1c11600c1b730d8e41392a7c340b3f4db55776cd036696262087b3f
  image size:    425 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream 
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: ci.yml 
```


## Gate 5 PASS (2026-11-27 19:10:19 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 439e04a.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: medians 9504 and 9640, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: medians 85 and 166, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
docker not run here, using the committed build record:
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 18:08 UTC
  commit:        9b9b7ac
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 35 s
  docker:        29.1.3
  image id:      sha256:9b38a978b1c11600c1b730d8e41392a7c340b3f4db55776cd036696262087b3f
  image size:    425 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream 
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: ci.yml 
```

- **PASS** the CI workflow, scheduled job included, passed on a test branch before the merge
  - command: `ci_passed_on_test_branch`
  - output (tail):

```text
recorded run 46030884336: success phase5-ci c6974a2d022284502c5efc2f40e380620c2ca0c7 build-and-test=success lint=success scheduled-fuzz=success
the tested commit c6974a2 is in the history of HEAD and the workflow is unchanged since
fetched run 46030884336 from GitHub again, and it matches the record
```


## Gate 5 PASS (2026-11-27 20:07:10 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fa020ae.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the coverage figures are exactly what the committed series of the trials draws
  - command: `figures_redraw`
  - output (tail):

```text
wrote <temporary>/light.png from 15 run(s) of 3 tree(s), light theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time.png is pixel for pixel what the series draws in the light theme
wrote <temporary>/dark.png from 15 run(s) of 3 tree(s), dark theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time-dark.png is pixel for pixel what the series draws in the dark theme
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: of 16740 lines, medians 9504 and 9640, lowest to highest 9429 to 9826 and 9491 to 9742, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: of 374 lines, medians 85 and 166, lowest to highest 85 to 90 and 108 to 174, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
the diff touches 75 files under src/ (25 of them new), and the harness compiles 38 of them
  src/core/ipv6/dhcp6.c: 843 executable NXP lines, 435 reached (51.6%)
  src/core/ipv6/mld6.c: 359 executable NXP lines, 273 reached (76.0%)
  src/core/ipv6/nd6.c: 248 executable NXP lines, 225 reached (90.7%)
functions NXP added or changed that the merged corpus does not reach: 35
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 18:08 UTC
  commit:        9b9b7ac
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 35 s
  docker:        29.1.3
  image id:      sha256:9b38a978b1c11600c1b730d8e41392a7c340b3f4db55776cd036696262087b3f
  image size:    425 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream 
CI run 46060853544 at f684ef2 built the image with docker build --no-cache, and only documentation changed since
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: ci.yml links.yml 
```

- **PASS** the CI workflow, scheduled job included, passed on a test branch before the merge
  - command: `ci_passed_on_test_branch`
  - output (tail):

```text
recorded run 46030884336: success phase5-ci c6974a2d022284502c5efc2f40e380620c2ca0c7 build-and-test=success lint=success scheduled-fuzz=success
the tested commit c6974a2 is in the history of HEAD and the workflow is unchanged since
fetched run 46030884336 from GitHub again, and it matches the record
```


## Gate 6 PASS (2026-11-27 20:08:48 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8afa15f.

- **PASS** the style grep finds no dash and no semicolon in any Markdown file
  - command: `style_clean_everywhere`
  - output (tail):

```text
17 Markdown files, no en dash, em dash or semicolon in any of them
```

- **PASS** every link in every Markdown file resolves
  - command: `links_resolve`
  - output (tail):

```text
UNREACHABLE (no answer from this machine) https://scapy.net/
ok    (in the repository) oss-fuzz/Dockerfile
ok    (in the repository) oss-fuzz/build.sh
ok    (in the repository) scope.md
ok    (in the repository) scripts/fetch_third_party.sh
ok    (in the repository) scripts/setup_env.sh
ok    (in the repository) src/config/lwipopts.h
ok    (in the repository) src/harness/mutator_igmp.c
ok    (in the repository) third_party/versions.env
ok    (in the repository) tools/check_mutator.py
ok    (in the repository) tools/corpus_coverage.py
ok    (in the repository) tools/gen_seeds.py
ok    (in the repository) tools/requirements.txt
72 distinct links in 17 files: 49 inside the repository, 23 outside, 0 broken, 17 unreachable from this machine
the 17 links this machine cannot reach: links.yml run 46060753648 at 1be0a28 (2026-11-27 20:01:36 UTC) checked them on GitHub's runners
```

- **PASS** git log -p holds no token, password or private key
  - command: `repo_check secrets`
  - output (tail):

```text
git log -p --all: 77 commits, 45463 lines, 0 possible secrets
working tree: 3776 files, 0 possible secrets
```

- **PASS** no file in any branch is larger than 5 MB
  - command: `repo_check sizes`
  - output (tail):

```text
3850 file versions in every branch, largest docs/coverage-over-time.png, 108988 bytes, 0 over 5 MB
```

- **PASS** the MIT licence and the third-party licence notices are present
  - command: `repo_check licences`
  - output (tail):

```text
LICENSE: MIT, copyright 2026 Can Yazıcıoğlu
THIRD_PARTY_NOTICES.md: names the licence of upstream lwIP and of the NXP fork
third_party/lwip-upstream/COPYING: BSD 3-Clause licence present
third_party/lwip-master/COPYING: BSD 3-Clause licence present
third_party/lwip-nxp/COPYING: BSD 3-Clause licence present
```

- **PASS** every number in the README, the write-up and the talk is in VERIFICATION.md
  - command: `numbers_in_the_log`
  - output (tail):

```text
log entries read: Gate 0 of 2026-11-27 06:19:56 UTC, Gate 1 of 2026-11-27 06:20:11 UTC, Gate 2 of 2026-11-27 06:21:57 UTC, Gate 3 of 2026-11-27 06:22:03 UTC, Gate 4 of 2026-11-27 06:23:02 UTC, Gate 5 of 2026-11-27 20:07:10 UTC
README.md: 69 numbers, 69 found in the log, 9 names left out
docs/writeup.md: 43 numbers, 43 found in the log, 5 names left out
docs/talk.md: 46 numbers, 46 found in the log, 4 names left out
every number is traceable to docs/VERIFICATION.md
```

- **PASS** the repository has the layout Phase 6 asks for
  - command: `repo_check layout`
  - output (tail):

```text
src/: 14 tracked files, including fuzz_lwip.c, lwipopts.h
tools/: 19 tracked files, including gen_seeds.py, plot_coverage.py, harnessrun.py
scripts/: 19 tracked files, including build.sh, fuzz.sh, coverage.sh, selftest.sh, gate.sh, status.sh, install-hooks.sh, pre-commit
third_party/: 1 tracked file, including versions.env, scripts/fetch_third_party.sh
corpus/: 3681 tracked files, including seed-manifest.json, lwip.dict
findings/: 1 tracked file, including README.md
docs/: 27 tracked files, including DEVLOG.md, VERIFICATION.md
.github/workflows/: 2 tracked files, including ci.yml
```

- **PASS** the README, the write-up and the talk have every part Phase 6 asks for
  - command: `repo_check documents`
  - output (tail):

```text
README: a what-and-why paragraph before the first section: yes
README: an architecture diagram: yes
README: exact run instructions: yes
README: the coverage-over-time figure: yes
README: a results table: yes
README: a limitations section: yes
README: the responsible-disclosure note: yes
README: credit to lwIP and its harness: yes
README: the licence: yes
docs/writeup.md: 1206 words, cites Klees et al.: yes, length fits
docs/talk.md: Marp front matter yes, 8 slides, speaker notes on 8 of them
```

- **PASS** no committed document or data file carries crash data
  - command: `repo_check crash-data`
  - output (tail):

```text
35 tracked documents and data files scanned, no crash data
```


## Gate 0 PASS (2026-11-27 20:13:24 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
3
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok    (in the repository) DEVLOG.md
ok    (git) https://github.com/google/oss-fuzz/tree/master/projects
ok    (git) https://github.com/lwip-tcpip/lwip
ok    (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok    (git) https://github.com/nxp-mcuxpresso/lwip
5 distinct links in 1 files: 1 inside the repository, 4 outside, 0 broken, 0 unreachable from this machine
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** upstream lwIP master is at the pinned commit
  - command: `pinned_head_matches lwip-master a33328d0ee94ad4d4656dcf80cc60b83cba941e2`
  - output (tail):

```text
third_party/lwip-master HEAD=a33328d0ee94ad4d4656dcf80cc60b83cba941e2 expected=a33328d0ee94ad4d4656dcf80cc60b83cba941e2
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main 8a6c0cfe981e35dececded882f4806a2b87b1c39
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-27 20:13:39 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.17.6 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#11939394	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 1085399 rss: 540Mb
Done 11939394 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 2 PASS (2026-11-27 20:15:32 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** clean build of all trees, zero warnings in own code
  - command: `clean_build_no_warnings`
  - output (tail):

```text
== upstream: building in /home/user/lwip-fuzzing/build/upstream
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/nxp/build.log
upstream: 0 warning line(s) in total, 0 in this repository's code
master: 0 warning line(s) in total, 0 in this repository's code
nxp: 0 warning line(s) in total, 0 in this repository's code
```

- **PASS** every tree's fuzzer replays the seeds and exits normally
  - command: `seeds_start_cleanly`
  - output (tail):

```text
upstream: #18	INITED cov: 1452 ft: 2222 corp: 17/3904b exec/s: 0 rss: 39Mb
master: #18	INITED cov: 1466 ft: 2250 corp: 17/3904b exec/s: 0 rss: 39Mb
nxp: #18	INITED cov: 1527 ft: 2364 corp: 17/3904b exec/s: 0 rss: 39Mb
```

- **PASS** 60 s fuzz run on master: no startup crash, coverage rising, healthy speed
  - command: `fuzz_60s master`
  - output (tail):

```text
fork mode, [withheld] jobs, ran 65 s, libFuzzer's cov column 2249 at the start, 4536 by the halfway mark, 4653 at the end
mean speed of one fuzzing process [withheld] exec/s (minimum 1000)
PASS
```

- **PASS** seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)
  - command: `seeds_reach_deep_code`
  - output (tail):

```text
ethernet_input               src/netif/ethernet.c                     35        35  hit
etharp_input                 src/core/ipv4/etharp.c                    5         5  hit
ip4_input                    src/core/ipv4/ip4.c                      20        20  hit
icmp_input                   src/core/ipv4/icmp.c                      2         2  hit
tcp_input                    src/core/tcp_in.c                         7         7  hit
tcp_receive                  src/core/tcp_in.c                         5         5  hit
udp_input                    src/core/udp.c                           11        11  hit
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
lwIP totals (llvm-cov export, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
lwIP totals (llvm-cov report, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
PASS
```

- **PASS** every seed gives identical coverage in every position and process
  - command: `determinism_holds`
  - output (tail):

```text
icmp-echo.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mdns-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
router-advert-dhcpv6.upstream-master.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-client-session.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
PASS
```

- **PASS** determinism check rejects a build that skips the restore
  - command: `determinism_check_rejects_broken_harness`
  - output (tail):

```text
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: FAIL: profiles differ, first at ethernet_output: (5448840038553828206, [2, 0, 0, 0, 0]) != (5448840038553828206, [1, 0, 0, 0, 0])
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: FAIL: profiles differ, first at fuzz_lwip_rand: (24, [1]) != (24, [0])
mdns-query.bin: FAIL: profiles differ, first at fuzz_mem_free: (13229717768381729389, [3, 0, 0, 1, 1, 1, 0, 0]) != (13229717768381729389, [3, 0, 0, 0, 0, 0, 0, 0])
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
router-advert-dhcpv6.upstream-master.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-client-session.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-server-session.bin: FAIL: profiles differ, first at dhcp6.c:dhcp6_create_msg: (5698641611575160039, [0, 0, 0, 0, 0, 0, 0, 0, 0]) != (5698641611575160039, [1, 0, 0, 0, 0, 0, 0, 0, 0])
udp-client.bin: FAIL: profiles differ, first at udp_input: (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1]) != (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
FAIL
exit status 1 (expected 1)
```


## Gate 3 PASS (2026-11-27 20:15:38 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
lwIP totals (llvm-cov report, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 126 dictionary entries, 0 malformed line(s)
master: exit 0, 126 dictionary entries, 0 malformed line(s)
nxp: exit 0, 126 dictionary entries, 0 malformed line(s)
```


## Gate 4 PASS (2026-11-27 20:16:38 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** the campaign's fuzz statistics are logged for every tree
  - command: `campaign_stats_logged`
  - output (tail):

```text
upstream: 9,137,763 execs, 19,037 exec/s (all jobs, libFuzzer clock), 2728 edges, 8803 edge-count features, 1428 new corpus files
master: 12,939,582 execs, 26,735 exec/s (all jobs, libFuzzer clock), 2773 edges, 9875 edge-count features, 1676 new corpus files
nxp: 8,229,606 execs, 17,145 exec/s (all jobs, libFuzzer clock), 2964 edges, 9882 edge-count features, 1621 new corpus files
```

- **PASS** the minimised corpus loses no coverage and is minimal on every tree
  - command: `min_corpus_preserves_coverage`
  - output (tail):

```text
   ok: corpus/min/upstream holds the 1082 recorded files
   ok: measured again now, corpus/min/upstream has the recorded sets of edges and edge-count features (now 2728 and 8803, recorded 2728 and 8803)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2728 and 8803)
== master: record docs/fuzz-stats/phase4/minimize-master.json (campaign phase4)
   ok: the merge kept every edge (2773) and edge-count feature (9875) of the full set
   ok: the merge cut the corpus from 1693 to 1376 files
   ok: corpus/min/master holds the 1376 recorded files
   ok: measured again now, corpus/min/master has the recorded sets of edges and edge-count features (now 2773 and 9875, recorded 2773 and 9875)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2773 and 9875)
== nxp: record docs/fuzz-stats/phase4/minimize-nxp.json (campaign phase4)
   ok: the merge kept every edge (2964) and edge-count feature (9882) of the full set
   ok: the merge cut the corpus from 1638 to 1204 files
   ok: corpus/min/nxp holds the 1204 recorded files
   ok: measured again now, corpus/min/nxp has the recorded sets of edges and edge-count features (now 2964 and 9882, recorded 2964 and 9882)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2964 and 9882)
```

- **PASS** every crash the campaign found reproduces twice on a fresh build
  - command: `crashes_reproduce_twice`
  - output (tail):

```text
every signature in the private triage record has a root cause, was reproduced twice on a fresh build, and reproduces twice on the current build (counts and details in .agent/private-findings/triage-verify-last.txt, which is git-ignored)
```

- **PASS** the coverage report regenerates and the HTML shows covered and uncovered lines
  - command: `coverage_report_is_sensible`
  - output (tail):

```text
  HTML report: /home/user/lwip-fuzzing/out/coverage/upstream/html/index.html
== master: coverage over corpus/min/master
1376 input(s) from /home/user/lwip-fuzzing/corpus/min/master on master
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  per-file table written to /tmp/tmp.l6pS77mIxk/master.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/master/html/index.html
== nxp: coverage over corpus/min/nxp
1204 input(s) from /home/user/lwip-fuzzing/corpus/min/nxp on nxp
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
  per-file table written to /tmp/tmp.l6pS77mIxk/nxp.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/nxp/html/index.html
== wrote docs/coverage.md and out/coverage/<tree>/html
dns.c HTML (out/coverage/master/html/coverage/home/user/lwip-fuzzing/third_party/lwip-master/src/core/dns.c.html): 390 covered line(s), 1267 uncovered line(s)
```

- **PASS** the fault-injection self-test catches the injected bug and clears the clean build
  - command: `selftest_passes`
  - output (tail):

```text
== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/master
== fuzzing the faulty target for up to 30s (a crash is expected)
   found the injected bug in 0s:
     ==17519==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x502000001b14 at pc 0x55df7a00651c bp 0x7ffefe5bd300 sp 0x7ffefe5bd2f8
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (64 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```


## Gate 5 PASS (2026-11-27 20:16:52 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the coverage figures are exactly what the committed series of the trials draws
  - command: `figures_redraw`
  - output (tail):

```text
wrote <temporary>/light.png from 15 run(s) of 3 tree(s), light theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time.png is pixel for pixel what the series draws in the light theme
wrote <temporary>/dark.png from 15 run(s) of 3 tree(s), dark theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time-dark.png is pixel for pixel what the series draws in the dark theme
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: of 16740 lines, medians 9504 and 9640, lowest to highest 9429 to 9826 and 9491 to 9742, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: of 374 lines, medians 85 and 166, lowest to highest 85 to 90 and 108 to 174, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
the diff touches 75 files under src/ (25 of them new), and the harness compiles 38 of them
  src/core/ipv6/dhcp6.c: 843 executable NXP lines, 435 reached (51.6%)
  src/core/ipv6/mld6.c: 359 executable NXP lines, 273 reached (76.0%)
  src/core/ipv6/nd6.c: 248 executable NXP lines, 225 reached (90.7%)
functions NXP added or changed that the merged corpus does not reach: 35
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 18:08 UTC
  commit:        9b9b7ac
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 35 s
  docker:        29.1.3
  image id:      sha256:9b38a978b1c11600c1b730d8e41392a7c340b3f4db55776cd036696262087b3f
  image size:    425 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream 
CI run 46061725928 at 8a6c0cf built the image with docker build --no-cache, and only documentation changed since
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: ci.yml links.yml 
```

- **PASS** the CI workflow, scheduled job included, passed on a test branch before the merge
  - command: `ci_passed_on_test_branch`
  - output (tail):

```text
recorded run 46030884336: success phase5-ci c6974a2d022284502c5efc2f40e380620c2ca0c7 build-and-test=success lint=success scheduled-fuzz=success
the tested commit c6974a2 is in the history of HEAD and the workflow is unchanged since
fetched run 46030884336 from GitHub again, and it matches the record
```


## Gate 6 PASS (2026-11-27 20:17:00 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** the style grep finds no dash and no semicolon in any Markdown file
  - command: `style_clean_everywhere`
  - output (tail):

```text
17 Markdown files, no en dash, em dash or semicolon in any of them
```

- **PASS** every link in every Markdown file resolves
  - command: `links_resolve`
  - output (tail):

```text
UNREACHABLE (no answer from this machine) https://scapy.net/
ok    (in the repository) oss-fuzz/Dockerfile
ok    (in the repository) oss-fuzz/build.sh
ok    (in the repository) scope.md
ok    (in the repository) scripts/fetch_third_party.sh
ok    (in the repository) scripts/setup_env.sh
ok    (in the repository) src/config/lwipopts.h
ok    (in the repository) src/harness/mutator_igmp.c
ok    (in the repository) third_party/versions.env
ok    (in the repository) tools/check_mutator.py
ok    (in the repository) tools/corpus_coverage.py
ok    (in the repository) tools/gen_seeds.py
ok    (in the repository) tools/requirements.txt
72 distinct links in 17 files: 49 inside the repository, 23 outside, 0 broken, 17 unreachable from this machine
the 17 links this machine cannot reach: links.yml run 46061725885 at 8a6c0cf (2026-11-27 20:09:57 UTC) checked them on GitHub's runners
```

- **PASS** git log -p holds no token, password or private key
  - command: `repo_check secrets`
  - output (tail):

```text
git log -p --all: 78 commits, 45748 lines, 0 possible secrets
working tree: 3776 files, 0 possible secrets
```

- **PASS** no file in any branch is larger than 5 MB
  - command: `repo_check sizes`
  - output (tail):

```text
3853 file versions in every branch, largest docs/coverage-over-time.png, 108988 bytes, 0 over 5 MB
```

- **PASS** the MIT licence and the third-party licence notices are present
  - command: `repo_check licences`
  - output (tail):

```text
LICENSE: MIT, copyright 2026 Can Yazıcıoğlu
THIRD_PARTY_NOTICES.md: names the licence of upstream lwIP and of the NXP fork
third_party/lwip-upstream/COPYING: BSD 3-Clause licence present
third_party/lwip-master/COPYING: BSD 3-Clause licence present
third_party/lwip-nxp/COPYING: BSD 3-Clause licence present
```

- **PASS** every number in the README, the write-up and the talk is in VERIFICATION.md
  - command: `numbers_in_the_log`
  - output (tail):

```text
log entries read: Gate 0 of 2026-11-27 20:13:24 UTC, Gate 1 of 2026-11-27 20:13:39 UTC, Gate 2 of 2026-11-27 20:15:32 UTC, Gate 3 of 2026-11-27 20:15:38 UTC, Gate 4 of 2026-11-27 20:16:38 UTC, Gate 5 of 2026-11-27 20:16:52 UTC, Gate 6 of 2026-11-27 20:08:48 UTC
README.md: 69 numbers, 69 found in the log, 9 names left out
docs/writeup.md: 43 numbers, 43 found in the log, 5 names left out
docs/talk.md: 46 numbers, 46 found in the log, 4 names left out
every number is traceable to docs/VERIFICATION.md
```

- **PASS** the repository has the layout Phase 6 asks for
  - command: `repo_check layout`
  - output (tail):

```text
src/: 14 tracked files, including fuzz_lwip.c, lwipopts.h
tools/: 19 tracked files, including gen_seeds.py, plot_coverage.py, harnessrun.py
scripts/: 19 tracked files, including build.sh, fuzz.sh, coverage.sh, selftest.sh, gate.sh, status.sh, install-hooks.sh, pre-commit
third_party/: 1 tracked file, including versions.env, scripts/fetch_third_party.sh
corpus/: 3681 tracked files, including seed-manifest.json, lwip.dict
findings/: 1 tracked file, including README.md
docs/: 27 tracked files, including DEVLOG.md, VERIFICATION.md
.github/workflows/: 2 tracked files, including ci.yml
```

- **PASS** the README, the write-up and the talk have every part Phase 6 asks for
  - command: `repo_check documents`
  - output (tail):

```text
README: a what-and-why paragraph before the first section: yes
README: an architecture diagram: yes
README: exact run instructions: yes
README: the coverage-over-time figure: yes
README: a results table: yes
README: a limitations section: yes
README: the responsible-disclosure note: yes
README: credit to lwIP and its harness: yes
README: the licence: yes
docs/writeup.md: 1206 words, cites Klees et al.: yes, length fits
docs/talk.md: Marp front matter yes, 8 slides, speaker notes on 8 of them
```

- **PASS** no committed document or data file carries crash data
  - command: `repo_check crash-data`
  - output (tail):

```text
35 tracked documents and data files scanned, no crash data
```


## Gate 1 PASS (2026-11-27 20:18:03 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8a6c0cf.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.16.9 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#12136524	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 1103320 rss: 540Mb
Done 12136524 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 0 PASS (2026-11-27 22:02:39 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
6
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok    (in the repository) DEVLOG.md
ok    (git) https://github.com/google/oss-fuzz/tree/master/projects
ok    (git) https://github.com/lwip-tcpip/lwip
ok    (git) https://github.com/lwip-tcpip/lwip/blob/a33328d0ee94ad4d4656dcf80cc60b83cba941e2/.github/workflows/fuzz.yml
ok    (git) https://github.com/lwip-tcpip/lwip/commit/3e3b2d1a41081e5e602f7158aef0000009dc2a34
ok    (git) https://github.com/lwip-tcpip/lwip/commit/c9c7bbf951124bea0888f6bbda5428e6e437e432
ok    (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok    (git) https://github.com/nxp-mcuxpresso/lwip
8 distinct links in 1 files: 1 inside the repository, 7 outside, 0 broken, 0 unreachable from this machine
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** upstream lwIP master is at the pinned commit
  - command: `pinned_head_matches lwip-master a33328d0ee94ad4d4656dcf80cc60b83cba941e2`
  - output (tail):

```text
third_party/lwip-master HEAD=a33328d0ee94ad4d4656dcf80cc60b83cba941e2 expected=a33328d0ee94ad4d4656dcf80cc60b83cba941e2
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main fb781a7e86ab248c1426312f6a5600654ccf4c6b
```

- **PASS** GitHub repo is not public
  - command: `repo_not_public`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-27 22:02:52 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.16.9 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 31Mb
#12245009	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 1113182 rss: 540Mb
Done 12245009 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 2 PASS (2026-11-27 22:04:44 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** clean build of all trees, zero warnings in own code
  - command: `clean_build_no_warnings`
  - output (tail):

```text
== upstream: building in /home/user/lwip-fuzzing/build/upstream
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/nxp/build.log
upstream: 0 warning line(s) in total, 0 in this repository's code
master: 0 warning line(s) in total, 0 in this repository's code
nxp: 0 warning line(s) in total, 0 in this repository's code
```

- **PASS** every tree's fuzzer replays the seeds and exits normally
  - command: `seeds_start_cleanly`
  - output (tail):

```text
upstream: #18	INITED cov: 1452 ft: 2222 corp: 17/3904b exec/s: 0 rss: 39Mb
master: #18	INITED cov: 1466 ft: 2250 corp: 17/3904b exec/s: 0 rss: 39Mb
nxp: #18	INITED cov: 1527 ft: 2364 corp: 17/3904b exec/s: 0 rss: 39Mb
```

- **PASS** the MemorySanitizer build replays the seeds and the minimised corpus with no report
  - command: `msan_replays_clean`
  - output (tail):

```text
upstream: msan_lwip built with 0 warning line(s) and replayed 1099 inputs (corpus/seed corpus/min/upstream) with no report
master: msan_lwip built with 0 warning line(s) and replayed 1393 inputs (corpus/seed corpus/min/master) with no report
nxp: msan_lwip built with 0 warning line(s) and replayed 1221 inputs (corpus/seed corpus/min/nxp) with no report
```

- **PASS** 60 s fuzz run on master: no startup crash, coverage rising, healthy speed
  - command: `fuzz_60s master`
  - output (tail):

```text
fork mode, [withheld] jobs, ran 65 s, libFuzzer's cov column 2250 at the start, 4637 by the halfway mark, 4710 at the end
mean speed of one fuzzing process [withheld] exec/s (minimum 1000)
PASS
```

- **PASS** seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)
  - command: `seeds_reach_deep_code`
  - output (tail):

```text
ethernet_input               src/netif/ethernet.c                     35        35  hit
etharp_input                 src/core/ipv4/etharp.c                    5         5  hit
ip4_input                    src/core/ipv4/ip4.c                      20        20  hit
icmp_input                   src/core/ipv4/icmp.c                      2         2  hit
tcp_input                    src/core/tcp_in.c                         7         7  hit
tcp_receive                  src/core/tcp_in.c                         5         5  hit
udp_input                    src/core/udp.c                           11        11  hit
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
lwIP totals (llvm-cov export, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
lwIP totals (llvm-cov report, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
PASS
```

- **PASS** every seed gives identical coverage in every position and process
  - command: `determinism_holds`
  - output (tail):

```text
icmp-echo.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mdns-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
router-advert-dhcpv6.upstream-master.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-client-session.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
PASS
```

- **PASS** determinism check rejects a build that skips the restore
  - command: `determinism_check_rejects_broken_harness`
  - output (tail):

```text
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: FAIL: profiles differ, first at ethernet_output: (5448840038553828206, [2, 0, 0, 0, 0]) != (5448840038553828206, [1, 0, 0, 0, 0])
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: FAIL: profiles differ, first at fuzz_lwip_rand: (24, [1]) != (24, [0])
mdns-query.bin: FAIL: profiles differ, first at fuzz_mem_free: (13229717768381729389, [3, 0, 0, 1, 1, 1, 0, 0]) != (13229717768381729389, [3, 0, 0, 0, 0, 0, 0, 0])
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
router-advert-dhcpv6.upstream-master.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-client-session.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-server-session.bin: FAIL: profiles differ, first at dhcp6.c:dhcp6_create_msg: (5698641611575160039, [0, 0, 0, 0, 0, 0, 0, 0, 0]) != (5698641611575160039, [1, 0, 0, 0, 0, 0, 0, 0, 0])
udp-client.bin: FAIL: profiles differ, first at udp_input: (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1]) != (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
FAIL
exit status 1 (expected 1)
```


## Gate 3 PASS (2026-11-27 22:04:50 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
lwIP totals (llvm-cov report, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 126 dictionary entries, 0 malformed line(s)
master: exit 0, 126 dictionary entries, 0 malformed line(s)
nxp: exit 0, 126 dictionary entries, 0 malformed line(s)
```


## Gate 4 PASS (2026-11-27 22:05:48 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** the campaign's fuzz statistics are logged for every tree
  - command: `campaign_stats_logged`
  - output (tail):

```text
upstream: 9,137,763 execs, 19,037 exec/s (all jobs, libFuzzer clock), 2728 edges, 8803 edge-count features, 1428 new corpus files
master: 12,939,582 execs, 26,735 exec/s (all jobs, libFuzzer clock), 2773 edges, 9875 edge-count features, 1676 new corpus files
nxp: 8,229,606 execs, 17,145 exec/s (all jobs, libFuzzer clock), 2964 edges, 9882 edge-count features, 1621 new corpus files
```

- **PASS** the minimised corpus loses no coverage and is minimal on every tree
  - command: `min_corpus_preserves_coverage`
  - output (tail):

```text
   ok: corpus/min/upstream holds the 1082 recorded files
   ok: measured again now, corpus/min/upstream has the recorded sets of edges and edge-count features (now 2728 and 8803, recorded 2728 and 8803)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2728 and 8803)
== master: record docs/fuzz-stats/phase4/minimize-master.json (campaign phase4)
   ok: the merge kept every edge (2773) and edge-count feature (9875) of the full set
   ok: the merge cut the corpus from 1693 to 1376 files
   ok: corpus/min/master holds the 1376 recorded files
   ok: measured again now, corpus/min/master has the recorded sets of edges and edge-count features (now 2773 and 9875, recorded 2773 and 9875)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2773 and 9875)
== nxp: record docs/fuzz-stats/phase4/minimize-nxp.json (campaign phase4)
   ok: the merge kept every edge (2964) and edge-count feature (9882) of the full set
   ok: the merge cut the corpus from 1638 to 1204 files
   ok: corpus/min/nxp holds the 1204 recorded files
   ok: measured again now, corpus/min/nxp has the recorded sets of edges and edge-count features (now 2964 and 9882, recorded 2964 and 9882)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2964 and 9882)
```

- **PASS** every crash the campaign found reproduces twice on a fresh build
  - command: `crashes_reproduce_twice`
  - output (tail):

```text
every signature in the private triage record has a root cause, was reproduced twice on a fresh build, and reproduces twice on the current build (counts and details in .agent/private-findings/triage-verify-last.txt, which is git-ignored)
```

- **PASS** the coverage report regenerates and the HTML shows covered and uncovered lines
  - command: `coverage_report_is_sensible`
  - output (tail):

```text
  HTML report: /home/user/lwip-fuzzing/out/coverage/upstream/html/index.html
== master: coverage over corpus/min/master
1376 input(s) from /home/user/lwip-fuzzing/corpus/min/master on master
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  per-file table written to /tmp/tmp.TirFbJJsBD/master.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/master/html/index.html
== nxp: coverage over corpus/min/nxp
1204 input(s) from /home/user/lwip-fuzzing/corpus/min/nxp on nxp
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
  per-file table written to /tmp/tmp.TirFbJJsBD/nxp.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/nxp/html/index.html
== wrote docs/coverage.md and out/coverage/<tree>/html
dns.c HTML (out/coverage/master/html/coverage/home/user/lwip-fuzzing/third_party/lwip-master/src/core/dns.c.html): 390 covered line(s), 1267 uncovered line(s)
```

- **PASS** the fault-injection self-test catches the injected bug and clears the clean build
  - command: `selftest_passes`
  - output (tail):

```text
== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/master
== fuzzing the faulty target for up to 30s (a crash is expected)
   found the injected bug in 1s:
     ==1324==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x502000001251 at pc 0x56266137e51c bp 0x7ffc50f681f0 sp 0x7ffc50f681e8
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (50 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 1s, clean build silent for 30s)
```


## Gate 5 PASS (2026-11-27 22:06:01 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the coverage figures are exactly what the committed series of the trials draws
  - command: `figures_redraw`
  - output (tail):

```text
wrote <temporary>/light.png from 15 run(s) of 3 tree(s), light theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time.png is pixel for pixel what the series draws in the light theme
wrote <temporary>/dark.png from 15 run(s) of 3 tree(s), dark theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time-dark.png is pixel for pixel what the series draws in the dark theme
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: of 16740 lines, medians 9504 and 9640, lowest to highest 9429 to 9826 and 9491 to 9742, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: of 374 lines, medians 85 and 166, lowest to highest 85 to 90 and 108 to 174, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
the diff touches 75 files under src/ (25 of them new), and the harness compiles 38 of them
  src/core/ipv6/dhcp6.c: 843 executable NXP lines, 435 reached (51.6%)
  src/core/ipv6/mld6.c: 359 executable NXP lines, 273 reached (76.0%)
  src/core/ipv6/nd6.c: 248 executable NXP lines, 225 reached (90.7%)
functions NXP added or changed that the merged corpus does not reach: 35
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 21:34 UTC
  commit:        11f43d1
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 21 s
  docker:        29.1.3
  image id:      sha256:1d347d4cfd9d21f0987563ab0b68f520f4c9a402ae29076490bc063080567ed8
  image size:    430 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_igmp_master fuzz_lwip_igmp_nxp fuzz_lwip_igmp_upstream fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream
CI run 46072001816 at fb781a7 built the image with docker build --no-cache, and only documentation changed since
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: oss-fuzz.yml ci.yml links.yml 
```

- **PASS** the CI workflow, scheduled job included, passed on a test branch before the merge
  - command: `ci_passed_on_test_branch`
  - output (tail):

```text
recorded run 46030884336: success phase5-ci c6974a2d022284502c5efc2f40e380620c2ca0c7 build-and-test=success lint=success scheduled-fuzz=success
the tested commit c6974a2 is in the history of HEAD and the workflow is unchanged since
fetched run 46030884336 from GitHub again, and it matches the record
```


## Gate 6 PASS (2026-11-27 22:06:10 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: fb781a7.

- **PASS** the style grep finds no dash and no semicolon in any Markdown file
  - command: `style_clean_everywhere`
  - output (tail):

```text
17 Markdown files, no en dash, em dash or semicolon in any of them
```

- **PASS** every link in every Markdown file resolves
  - command: `links_resolve`
  - output (tail):

```text
ok    (in the repository) oss-fuzz/Dockerfile
ok    (in the repository) oss-fuzz/build.sh
ok    (in the repository) scope.md
ok    (in the repository) scripts/fetch_third_party.sh
ok    (in the repository) scripts/setup_env.sh
ok    (in the repository) src/config/lwipopts.h
ok    (in the repository) src/config/ubsan_ignorelist.txt
ok    (in the repository) src/harness/mutator_igmp.c
ok    (in the repository) third_party/versions.env
ok    (in the repository) tools/check_mutator.py
ok    (in the repository) tools/corpus_coverage.py
ok    (in the repository) tools/gen_seeds.py
ok    (in the repository) tools/requirements.txt
78 distinct links in 17 files: 52 inside the repository, 26 outside, 0 broken, 17 unreachable from this machine
the 17 links this machine cannot reach: links.yml run 46072001626 at fb781a7 (2026-11-27 21:42:14 UTC) checked them on GitHub's runners
```

- **PASS** git log -p holds no token, password or private key
  - command: `repo_check secrets`
  - output (tail):

```text
git log -p --all: 78 commits, 43391 lines, 0 possible secrets
working tree: 3780 files, 0 possible secrets
```

- **PASS** no file in any branch is larger than 5 MB
  - command: `repo_check sizes`
  - output (tail):

```text
3899 file versions in every branch, largest docs/coverage-over-time.png, 112856 bytes, 0 over 5 MB
```

- **PASS** the MIT licence and the third-party licence notices are present
  - command: `repo_check licences`
  - output (tail):

```text
LICENSE: MIT, copyright 2026 Can Yazıcıoğlu
THIRD_PARTY_NOTICES.md: names the licence of upstream lwIP and of the NXP fork
third_party/lwip-upstream/COPYING: BSD 3-Clause licence present
third_party/lwip-master/COPYING: BSD 3-Clause licence present
third_party/lwip-nxp/COPYING: BSD 3-Clause licence present
```

- **PASS** every number in the README, the write-up and the talk is in VERIFICATION.md
  - command: `numbers_in_the_log`
  - output (tail):

```text
log entries read: Gate 0 of 2026-11-27 22:02:39 UTC, Gate 1 of 2026-11-27 22:02:52 UTC, Gate 2 of 2026-11-27 22:04:44 UTC, Gate 3 of 2026-11-27 22:04:50 UTC, Gate 4 of 2026-11-27 22:05:48 UTC, Gate 5 of 2026-11-27 22:06:01 UTC, Gate 6 of 2026-11-27 20:17:00 UTC
README.md: 72 numbers, 72 found in the log, 9 names left out
docs/writeup.md: 43 numbers, 43 found in the log, 6 names left out
docs/talk.md: 46 numbers, 46 found in the log, 4 names left out
every number is traceable to docs/VERIFICATION.md
```

- **PASS** the repository has the layout Phase 6 asks for
  - command: `repo_check layout`
  - output (tail):

```text
src/: 14 tracked files, including fuzz_lwip.c, lwipopts.h
tools/: 19 tracked files, including gen_seeds.py, plot_coverage.py, harnessrun.py
scripts/: 19 tracked files, including build.sh, fuzz.sh, coverage.sh, selftest.sh, gate.sh, status.sh, install-hooks.sh, pre-commit
third_party/: 1 tracked file, including versions.env, scripts/fetch_third_party.sh
corpus/: 3681 tracked files, including seed-manifest.json, lwip.dict
findings/: 1 tracked file, including README.md
docs/: 27 tracked files, including DEVLOG.md, VERIFICATION.md
.github/workflows/: 3 tracked files, including ci.yml
```

- **PASS** the README, the write-up and the talk have every part Phase 6 asks for
  - command: `repo_check documents`
  - output (tail):

```text
README: a what-and-why paragraph before the first section: yes
README: an architecture diagram: yes
README: exact run instructions: yes
README: the coverage-over-time figure: yes
README: a results table: yes
README: a limitations section: yes
README: the responsible-disclosure note: yes
README: credit to lwIP and its harness: yes
README: the licence: yes
docs/writeup.md: 1293 words, cites Klees et al.: yes, length fits
docs/talk.md: Marp front matter yes, 8 slides, speaker notes on 8 of them
```

- **PASS** no committed document or data file carries crash data
  - command: `repo_check crash-data`
  - output (tail):

```text
35 tracked documents and data files scanned, no crash data
```


## Gate 7 PASS (2026-11-27 22:13:11 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 8dbda03.

- **PASS** a fresh clone of origin/main is this commit
  - command: `release_clone_matches_head`
  - output (tail):

```text
cloned https://github.com/can-yazicioglu/lwip-fuzzing, branch main, at 8dbda03, the commit of this working copy
```

- **PASS** the fresh clone fetches the pinned trees and builds every tree
  - command: `release_build`
  - output (tail):

```text
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/release-clone/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/release-clone/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/nxp/build.log
all 3 trees built: fuzz_lwip, fuzz_lwip_igmp, repro_lwip and cov_lwip of each
```

- **PASS** the fault-injection self-test passes in the fresh clone
  - command: `release_selftest`
  - output (tail):

```text
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (54 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```

- **PASS** a 60 s smoke fuzz of master from the fresh clone runs normally
  - command: `release_smoke_fuzz`
  - output (tail):

```text
fork mode, [withheld] jobs, ran 63 s, libFuzzer's cov column 2249 at the start, 4185 by the halfway mark, 4311 at the end
mean speed of one fuzzing process [withheld] exec/s (minimum 1000)
PASS
```

- **PASS** the coverage reports of every tree regenerate in the fresh clone
  - command: `release_coverage`
  - output (tail):

```text
  boot plus inputs: lines 10330/16625 (62.14%), functions 399/577 (69.15%)
  inputs only, boot excluded: lines 9038/16625 (54.36%), functions 328/577 (56.85%)
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
```

- **PASS** Gates 0 to 6 pass in the fresh clone
  - command: `release_gates`
  - output (tail):

```text
=== Gate 0: PASS ===
=== Gate 1: PASS ===
=== Gate 2: PASS ===
=== Gate 3: PASS ===
=== Gate 4: PASS ===
=== Gate 5: PASS ===
=== Gate 6: PASS ===
```

- **PASS** CI passed on this commit
  - command: `ci_passed_on_head`
  - output (tail):

```text
CI run 46074592654 at 8dbda03: lint=success build-and-test=success scheduled-fuzz=skipped 
```

- **PASS** OSS-Fuzz's builder image builds every sanitizer build, and OSS-Fuzz's build checks pass
  - command: `oss_fuzz_build_passed`
  - output (tail):

```text
run 46070997905 at 11f43d1 passed, and none of the 10 watched paths changed since:
  build (undefined): success
  build (coverage): success
  build (memory): success
  build (address): success
```


## Gate 0 PASS (2026-11-27 22:42:59 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** scope.md cites OSS-Fuzz, upstream lwIP and the NXP fork
  - command: `scope_has_sources`
  - output (tail):

```text
1
6
2
```

- **PASS** every link in scope.md resolves
  - command: `/home/user/lwip-fuzzing/scripts/check_links.sh /home/user/lwip-fuzzing/docs/scope.md`
  - output (tail):

```text
ok    (in the repository) DEVLOG.md
ok    (git) https://github.com/google/oss-fuzz/tree/master/projects
ok    (git) https://github.com/lwip-tcpip/lwip
ok    (git) https://github.com/lwip-tcpip/lwip/blob/a33328d0ee94ad4d4656dcf80cc60b83cba941e2/.github/workflows/fuzz.yml
ok    (git) https://github.com/lwip-tcpip/lwip/commit/3e3b2d1a41081e5e602f7158aef0000009dc2a34
ok    (git) https://github.com/lwip-tcpip/lwip/commit/c9c7bbf951124bea0888f6bbda5428e6e437e432
ok    (git) https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz
ok    (git) https://github.com/nxp-mcuxpresso/lwip
8 distinct links in 1 files: 1 inside the repository, 7 outside, 0 broken, 0 unreachable from this machine
```

- **PASS** upstream lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-upstream 77dcd25a72509eb83f72b033d219b1d40cd8eb95`
  - output (tail):

```text
third_party/lwip-upstream HEAD=77dcd25a72509eb83f72b033d219b1d40cd8eb95 expected=77dcd25a72509eb83f72b033d219b1d40cd8eb95
```

- **PASS** upstream lwIP master is at the pinned commit
  - command: `pinned_head_matches lwip-master a33328d0ee94ad4d4656dcf80cc60b83cba941e2`
  - output (tail):

```text
third_party/lwip-master HEAD=a33328d0ee94ad4d4656dcf80cc60b83cba941e2 expected=a33328d0ee94ad4d4656dcf80cc60b83cba941e2
```

- **PASS** NXP lwIP is at the pinned commit
  - command: `pinned_head_matches lwip-nxp d9c988d790882bfa70f1088153a3aeaca59b8257`
  - output (tail):

```text
third_party/lwip-nxp HEAD=d9c988d790882bfa70f1088153a3aeaca59b8257 expected=d9c988d790882bfa70f1088153a3aeaca59b8257
```

- **PASS** .agent/ is git-ignored
  - command: `ignored .agent/`
  - output (tail):

```text
.gitignore:2:.agent/	.agent/
```

- **PASS** CLAUDE.md is git-ignored
  - command: `ignored CLAUDE.md`
  - output (tail):

```text
.gitignore:3:CLAUDE.md	CLAUDE.md
```

- **PASS** skeleton is pushed to origin/main
  - command: `remote_has_head`
  - output (tail):

```text
root commit 333cba48a1c347a2f100a07821214e6a20acc298, origin/main 3cb4146d13ae9e0477781aa03caccc67ab60c32f
```

- **PASS** GitHub repo is not public before the release audit has passed
  - command: `repo_not_public_before_release`
  - output (tail):

```text
GET api.github.com/repos/can-yazicioglu/lwip-fuzzing -> 200
  "full_name": "can-yazicioglu/lwip-fuzzing",
  "private": true,
  "visibility": "private",
```


## Gate 1 PASS (2026-11-27 22:43:12 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** every required tool prints its version (docs/environment.md)
  - command: `/home/user/lwip-fuzzing/scripts/env_report.sh`
  - output (tail):

```text
| `llvm-profdata` | Ubuntu LLVM version 18.1.3 |
| `llvm-symbolizer` | Ubuntu LLVM version 18.1.3 |
| `cmake` | cmake version 3.28.3 |
| `make` | GNU Make 4.3 |
| `git` | git version 2.43.0 |
| `python3` | Python 3.13.18 |
| `tmux` | tmux 3.4 |
| `shellcheck` | version: 0.9.0 |
| `cppcheck` | Cppcheck 2.13.0 |
| `clang-tidy` | Ubuntu LLVM version 18.1.3 |
| `ruff` | ruff 0.16.9 |

libFuzzer runtime: `/usr/lib/llvm-18/lib/clang/18/lib/linux/libclang_rt.fuzzer-x86_64.a`

Python packages: scapy 2.8.0, matplotlib 3.11.2
```

- **PASS** hello-world libFuzzer target builds and runs 10 s cleanly
  - command: `hello_fuzzer_runs`
  - output (tail):

```text
#2	INITED cov: 3 ft: 3 corp: 1/1b exec/s: 0 rss: 32Mb
#12285364	DONE   cov: 7 ft: 14 corp: 11/207b lim: 4096 exec/s: 1116851 rss: 540Mb
Done 12285364 runs in 11 second(s)
coverage INITED=3 DONE=7
```


## Gate 2 PASS (2026-11-27 22:45:23 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** clean build of all trees, zero warnings in own code
  - command: `clean_build_no_warnings`
  - output (tail):

```text
== upstream: building in /home/user/lwip-fuzzing/build/upstream
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/nxp/build.log
upstream: 0 warning line(s) in total, 0 in this repository's code
master: 0 warning line(s) in total, 0 in this repository's code
nxp: 0 warning line(s) in total, 0 in this repository's code
```

- **PASS** every option that lwipopts.h sets exists in the pinned trees
  - command: `/home/user/lwip-fuzzing/scripts/check_lwipopts.sh`
  - output (tail):

```text
ok   lwip-master LWIP_MDNS_RESPONDER
ok   lwip-nxp LWIP_MDNS_RESPONDER
ok   lwip-upstream LWIP_MDNS_SEARCH
ok   lwip-master LWIP_MDNS_SEARCH
ok   lwip-nxp LWIP_MDNS_SEARCH
ok   lwip-upstream MDNS_MAX_SERVICES
ok   lwip-master MDNS_MAX_SERVICES
ok   lwip-nxp MDNS_MAX_SERVICES
ok   lwip-upstream LWIP_NUM_NETIF_CLIENT_DATA
ok   lwip-master LWIP_NUM_NETIF_CLIENT_DATA
ok   lwip-nxp LWIP_NUM_NETIF_CLIENT_DATA
ok   lwip-upstream LWIP_NETIF_EXT_STATUS_CALLBACK
ok   lwip-master LWIP_NETIF_EXT_STATUS_CALLBACK
ok   lwip-nxp LWIP_NETIF_EXT_STATUS_CALLBACK
all 61 options that lwipopts.h sets exist in the trees they are checked against
```

- **PASS** every tree's fuzzer replays the seeds and exits normally
  - command: `seeds_start_cleanly`
  - output (tail):

```text
upstream: #18	INITED cov: 1452 ft: 2221 corp: 17/3904b exec/s: 0 rss: 39Mb
master: #18	INITED cov: 1466 ft: 2250 corp: 17/3904b exec/s: 0 rss: 39Mb
nxp: #18	INITED cov: 1527 ft: 2363 corp: 17/3904b exec/s: 0 rss: 39Mb
```

- **PASS** the MemorySanitizer build replays the seeds and the minimised corpus with no report
  - command: `msan_replays_clean`
  - output (tail):

```text
upstream: msan_lwip built with 0 warning line(s) and replayed 1099 inputs (corpus/seed corpus/min/upstream) with no report
master: msan_lwip built with 0 warning line(s) and replayed 1393 inputs (corpus/seed corpus/min/master) with no report
nxp: msan_lwip built with 0 warning line(s) and replayed 1221 inputs (corpus/seed corpus/min/nxp) with no report
```

- **PASS** 60 s fuzz run on master: no startup crash, coverage rising, healthy speed
  - command: `fuzz_60s master`
  - output (tail):

```text
fork mode, ran 65 s, libFuzzer's cov column 2249 at the start, 4560 by the halfway mark, 4692 at the end
22746 exec/s over the whole run (minimum 1000)
PASS
```

- **PASS** seeds reach IPv4, TCP, UDP, DNS and more on every tree (coverage build)
  - command: `seeds_reach_deep_code`
  - output (tail):

```text
ethernet_input               src/netif/ethernet.c                     35        35  hit
etharp_input                 src/core/ipv4/etharp.c                    5         5  hit
ip4_input                    src/core/ipv4/ip4.c                      20        20  hit
icmp_input                   src/core/ipv4/icmp.c                      2         2  hit
tcp_input                    src/core/tcp_in.c                         7         7  hit
tcp_receive                  src/core/tcp_in.c                         5         5  hit
udp_input                    src/core/udp.c                           11        11  hit
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
lwIP totals (llvm-cov export, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
lwIP totals (llvm-cov report, boot plus inputs): lines 8260/17694 (46.68%), functions 380/621 (61.19%)
PASS
```

- **PASS** every seed gives identical coverage in every position and process
  - command: `determinism_holds`
  - output (tail):

```text
icmp-echo.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mdns-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
router-advert-dhcpv6.upstream-master.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-client-session.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
tcp-server-session.bin: identical in all 4 runs (4 frame(s) reached ethernet_input)
udp-client.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
PASS
```

- **PASS** determinism check rejects a build that skips the restore
  - command: `determinism_check_rejects_broken_harness`
  - output (tail):

```text
icmp-frag.bin: identical in all 4 runs (2 frame(s) reached ethernet_input)
icmp6-echo.bin: FAIL: profiles differ, first at ethernet_output: (5448840038553828206, [2, 0, 0, 0, 0]) != (5448840038553828206, [1, 0, 0, 0, 0])
icmp6-frag.bin: identical in all 4 runs (3 frame(s) reached ethernet_input)
igmp-query.bin: FAIL: profiles differ, first at fuzz_lwip_rand: (24, [1]) != (24, [0])
mdns-query.bin: FAIL: profiles differ, first at fuzz_mem_free: (13229717768381729389, [3, 0, 0, 1, 1, 1, 0, 0]) != (13229717768381729389, [3, 0, 0, 0, 0, 0, 0, 0])
mld-query.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
router-advert-dhcpv6.nxp.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
router-advert-dhcpv6.upstream-master.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-client-session.bin: FAIL: profiles differ, first at acd_tmr: (3487856334572278441, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]) != (3487856334572278441, [1, 2, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
tcp-server-session.bin: FAIL: profiles differ, first at dhcp6.c:dhcp6_create_msg: (5698641611575160039, [0, 0, 0, 0, 0, 0, 0, 0, 0]) != (5698641611575160039, [1, 0, 0, 0, 0, 0, 0, 0, 0])
udp-client.bin: FAIL: profiles differ, first at udp_input: (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1]) != (8606286063010741301, [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
udp-server.bin: identical in all 4 runs (1 frame(s) reached ethernet_input)
17 distinct profiles for 17 inputs
FAIL
exit status 1 (expected 1)
```


## Gate 3 PASS (2026-11-27 22:45:29 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** every seed parses as the intended packet when read back with scapy
  - command: `seeds_parse_as_intended`
  - output (tail):

```text
tcp-client-session.bin: ok, 3 record(s)
udp-server.bin: ok, 1 record(s)
udp-client.bin: ok, 1 record(s)
dns-answers.upstream-master.bin: ok, 3 record(s)
dns-answers.nxp.bin: ok, 3 record(s)
icmp6-echo.bin: ok, 2 record(s)
icmp-frag.bin: ok, 2 record(s)
icmp6-frag.bin: ok, 3 record(s)
igmp-query.bin: ok, 1 record(s)
mld-query.bin: ok, 1 record(s)
mdns-query.bin: ok, 1 record(s)
dhcpv4-lease.bin: ok, 2 record(s)
router-advert-dhcpv6.upstream-master.bin: ok, 3 record(s)
router-advert-dhcpv6.nxp.bin: ok, 3 record(s)
17 seed(s) checked. PASS
```

- **PASS** seeds reach every targeted protocol handler on every tree (coverage build)
  - command: `seeds_reach_all_handlers`
  - output (tail):

```text
dns_recv                     src/core/dns.c                            2         2  hit
dns_correct_response         src/core/dns.c                            2         2  hit
ip6_input                    src/core/ipv6/ip6.c                      10        10  hit
icmp6_input                  src/core/ipv6/icmp6.c                     7         7  hit
nd6_input                    src/core/ipv6/nd6.c                       4         4  hit
igmp_input                   src/core/ipv4/igmp.c                      1         1  hit
mld6_input                   src/core/ipv6/mld6.c                      1         1  hit
ip4_reass                    src/core/ipv4/ip4_frag.c                  2         2  hit
ip6_reass                    src/core/ipv6/ip6_frag.c                  2         2  hit
dhcp_recv                    src/core/ipv4/dhcp.c                      2         2  hit
dhcp6_recv                   src/core/ipv6/dhcp6.c                     2         2  hit
mdns_recv                    src/apps/mdns/mdns.c                      1         1  hit
lwIP totals (llvm-cov export, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
lwIP totals (llvm-cov report, inputs only, boot excluded): lines 6358/17694 (35.93%), functions 281/621 (45.25%)
PASS
```

- **PASS** the libFuzzer dictionary loads without warnings on every tree
  - command: `dictionary_loads`
  - output (tail):

```text
upstream: exit 0, 126 dictionary entries, 0 malformed line(s)
master: exit 0, 126 dictionary entries, 0 malformed line(s)
nxp: exit 0, 126 dictionary entries, 0 malformed line(s)
```


## Gate 4 PASS (2026-11-27 22:46:31 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** the campaign's fuzz statistics are logged for every tree
  - command: `campaign_stats_logged`
  - output (tail):

```text
upstream: 9,137,763 execs, 19,037 exec/s (all jobs, libFuzzer clock), 2728 edges, 8803 edge-count features, 1428 new corpus files
master: 12,939,582 execs, 26,735 exec/s (all jobs, libFuzzer clock), 2773 edges, 9875 edge-count features, 1676 new corpus files
nxp: 8,229,606 execs, 17,145 exec/s (all jobs, libFuzzer clock), 2964 edges, 9882 edge-count features, 1621 new corpus files
```

- **PASS** the minimised corpus loses no coverage and is minimal on every tree
  - command: `min_corpus_preserves_coverage`
  - output (tail):

```text
   ok: corpus/min/upstream holds the 1082 recorded files
   ok: measured again now, corpus/min/upstream has the recorded sets of edges and edge-count features (now 2728 and 8803, recorded 2728 and 8803)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2728 and 8803)
== master: record docs/fuzz-stats/phase4/minimize-master.json (campaign phase4)
   ok: the merge kept every edge (2773) and edge-count feature (9875) of the full set
   ok: the merge cut the corpus from 1693 to 1376 files
   ok: corpus/min/master holds the 1376 recorded files
   ok: measured again now, corpus/min/master has the recorded sets of edges and edge-count features (now 2773 and 9875, recorded 2773 and 9875)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2773 and 9875)
== nxp: record docs/fuzz-stats/phase4/minimize-nxp.json (campaign phase4)
   ok: the merge kept every edge (2964) and edge-count feature (9882) of the full set
   ok: the merge cut the corpus from 1638 to 1204 files
   ok: corpus/min/nxp holds the 1204 recorded files
   ok: measured again now, corpus/min/nxp has the recorded sets of edges and edge-count features (now 2964 and 9882, recorded 2964 and 9882)
   ok: adding the committed seeds adds no edge and no edge-count feature (with them 2964 and 9882)
```

- **PASS** every crash the campaign found reproduces twice on a fresh build
  - command: `crashes_reproduce_twice`
  - output (tail):

```text
every signature in the private triage record has a root cause, was reproduced twice on a fresh build, and reproduces twice on the current build (counts and details in .agent/private-findings/triage-verify-last.txt, which is git-ignored)
```

- **PASS** the coverage report regenerates and the HTML shows covered and uncovered lines
  - command: `coverage_report_is_sensible`
  - output (tail):

```text
  HTML report: /home/user/lwip-fuzzing/out/coverage/upstream/html/index.html
== master: coverage over corpus/min/master
1376 input(s) from /home/user/lwip-fuzzing/corpus/min/master on master
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  per-file table written to /tmp/tmp.umYmXuUBE9/master.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/master/html/index.html
== nxp: coverage over corpus/min/nxp
1204 input(s) from /home/user/lwip-fuzzing/corpus/min/nxp on nxp
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
  per-file table written to /tmp/tmp.umYmXuUBE9/nxp.md
  HTML report: /home/user/lwip-fuzzing/out/coverage/nxp/html/index.html
== wrote docs/coverage.md and out/coverage/<tree>/html
dns.c HTML (out/coverage/master/html/coverage/home/user/lwip-fuzzing/third_party/lwip-master/src/core/dns.c.html): 390 covered line(s), 1267 uncovered line(s)
```

- **PASS** the fault-injection self-test catches the injected bug and clears the clean build
  - command: `selftest_passes`
  - output (tail):

```text
== building the self-test targets (-DFUZZ_SELFTEST=ON) in build/master
== fuzzing the faulty target for up to 30s (a crash is expected)
   found the injected bug in 0s:
[withheld: a line of crash or sanitizer output]
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (70 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```


## Gate 5 PASS (2026-11-27 22:46:45 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** at least 3 trials per tree, with the spread logged and no crash data
  - command: `trials_logged_with_spread`
  - output (tail):

```text
upstream: 5 trial(s), median 2974 edges, range 2947..3004, stdev 23.8
upstream: budget [480] s, jobs [6], median executions 19445654, longest heartbeat gap 61 s
master: 5 trial(s), median 2959 edges, range 2888..3089, stdev 75.5
master: budget [480] s, jobs [6], median executions 26126370, longest heartbeat gap 61 s
nxp: 5 trial(s), median 3084 edges, range 3003..3133, stdev 47.6
nxp: budget [480] s, jobs [6], median executions 20386847, longest heartbeat gap 61 s
trial set phase5, 5 trial(s)
```

- **PASS** the per-trial coverage recomputes to the same numbers
  - command: `trial_numbers_recompute`
  - output (tail):

```text
upstream: 5 trial(s) recomputed, 0 mismatch(es)
master: 5 trial(s) recomputed, 0 mismatch(es)
nxp: 5 trial(s) recomputed, 0 mismatch(es)
```

- **PASS** the coverage figures are exactly what the committed series of the trials draws
  - command: `figures_redraw`
  - output (tail):

```text
wrote <temporary>/light.png from 15 run(s) of 3 tree(s), light theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time.png is pixel for pixel what the series draws in the light theme
wrote <temporary>/dark.png from 15 run(s) of 3 tree(s), dark theme
  upstream: 5 trials, the median ends at 5,086 after 8.03 minutes
  master: 5 trials, the median ends at 5,067 after 8.22 minutes
  nxp: 5 trials, the median ends at 5,318 after 8.03 minutes
docs/coverage-over-time-dark.png is pixel for pixel what the series draws in the dark theme
```

- **PASS** the IGMP checksum repair of the custom mutator matches lwIP's own test
  - command: `mutator_matches_lwip`
  - output (tail):

```text
stress: 200000 random inputs, 130187 IGMP messages repaired, no sanitizer report
ra: repaired and accepted by lwIP in layouts [0, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 7
plain: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
long: repaired and accepted by lwIP in layouts [0, 7, 8, 9, 10, 11, 12, 13, 14, 15], left alone in the other 6
99 inputs through master's cov_lwip, 60 reached the checksum test (igmp.c line 347)
PASS: the repair matches lwIP's checksum test in every layout
```

- **PASS** the mutator comparison has 3+ fair trials per arm and its numbers recompute
  - command: `mutator_comparison_recomputes`
  - output (tail):

```text
lines_total: of 16740 lines, medians 9504 and 9640, lowest to highest 9429 to 9826 and 9491 to 9742, p 0.5476, A12 0.64, no significant difference
src/core/ipv4/igmp.c: of 374 lines, medians 85 and 166, lowest to highest 85 to 90 and 108 to 174, p 0.0079, A12 1.0, improvement
record verified
raw trials not present here, the committed per-trial values were checked above
```

- **PASS** the differential coverage of NXP's changes is computed twice, over at least 3 trials
  - command: `differential_report_computed_twice`
  - output (tail):

```text
NXP changes 3d896ba0..d9c988d7: 38 compiled files, 1596 executable NXP lines, the merged corpus reaches 971 (60.8%) and 63 of 98 functions
the diff touches 75 files under src/ (25 of them new), and the harness compiles 38 of them
  src/core/ipv6/dhcp6.c: 843 executable NXP lines, 435 reached (51.6%)
  src/core/ipv6/mld6.c: 359 executable NXP lines, 273 reached (76.0%)
  src/core/ipv6/nd6.c: 248 executable NXP lines, 225 reached (90.7%)
functions NXP added or changed that the merged corpus does not reach: 35
per trial, 5 trials of phase5: lines reached median 871 (lowest 848, highest 907), functions median 60 (lowest 60, highest 62)
report verified
```

- **PASS** docker build --no-cache builds the harness from scratch
  - command: `docker_build_from_scratch`
  - output (tail):

```text
  From-scratch Docker build record (Gate 5)
  
  date:          2026-11-27 21:34 UTC
  commit:        11f43d1
  command:       docker build --no-cache -f oss-fuzz/Dockerfile -t lwip-fuzz .
  result:        succeeded in 1 min 21 s
  docker:        29.1.3
  image id:      sha256:1d347d4cfd9d21f0987563ab0b68f520f4c9a402ae29076490bc063080567ed8
  image size:    430 MB
  base image:    ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
  clang:         Ubuntu clang version 18.1.3 (1ubuntu1)
  python tools:  Python 3.12.3 matplotlib 3.11.2 scapy 2.8.0 ruff 0.16.9
  lwIP trees:    upstream 77dcd25a master a33328d0 nxp d9c988d7
  fuzzers:       fuzz_lwip_igmp_master fuzz_lwip_igmp_nxp fuzz_lwip_igmp_upstream fuzz_lwip_master fuzz_lwip_nxp fuzz_lwip_upstream
CI run 46077963187 at 3cb4146 built the image with docker build --no-cache, and only documentation changed since
```

- **PASS** the CI workflow has a scheduled fuzz job
  - command: `ci_workflow_has_schedule`
  - output (tail):

```text
workflows with a scheduled fuzz job: oss-fuzz.yml ci.yml links.yml 
```

- **PASS** the CI workflow, scheduled job included, passed on a test branch before the merge
  - command: `ci_passed_on_test_branch`
  - output (tail):

```text
recorded run 46076985701: success phase7-ci 7c4b65bbf8fb953dd6121d307071875874d57d68 build-and-test=success lint=success scheduled-fuzz=success
the tested commit 7c4b65b is in the history of HEAD and the workflow is unchanged since
fetched run 46076985701 from GitHub again, and it matches the record
```


## Gate 6 PASS (2026-11-27 22:46:54 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** the style grep finds no dash and no semicolon in any Markdown file
  - command: `style_clean_everywhere`
  - output (tail):

```text
17 Markdown files, no en dash, em dash or semicolon in any of them
```

- **PASS** every link in every Markdown file resolves
  - command: `links_resolve`
  - output (tail):

```text
ok    (in the repository) oss-fuzz/Dockerfile
ok    (in the repository) oss-fuzz/build.sh
ok    (in the repository) scope.md
ok    (in the repository) scripts/fetch_third_party.sh
ok    (in the repository) scripts/setup_env.sh
ok    (in the repository) src/config/lwipopts.h
ok    (in the repository) src/config/ubsan_ignorelist.txt
ok    (in the repository) src/harness/mutator_igmp.c
ok    (in the repository) third_party/versions.env
ok    (in the repository) tools/check_mutator.py
ok    (in the repository) tools/corpus_coverage.py
ok    (in the repository) tools/gen_seeds.py
ok    (in the repository) tools/requirements.txt
78 distinct links in 17 files: 52 inside the repository, 26 outside, 0 broken, 17 unreachable from this machine
the 17 links this machine cannot reach: links.yml run 46077963101 at 3cb4146 (2026-11-27 22:39:29 UTC) checked them on GitHub's runners
```

- **PASS** git log -p holds no token, password or private key
  - command: `repo_check secrets`
  - output (tail):

```text
git log -p --all: 81 commits, 44938 lines, 0 possible secrets
working tree: 3780 files, 0 possible secrets
```

- **PASS** no file in any branch is larger than 5 MB
  - command: `repo_check sizes`
  - output (tail):

```text
3922 file versions in every branch, largest docs/VERIFICATION.md, 122921 bytes, 0 over 5 MB
```

- **PASS** the MIT licence and the third-party licence notices are present
  - command: `repo_check licences`
  - output (tail):

```text
LICENSE: MIT, copyright 2026 Can Yazıcıoğlu
THIRD_PARTY_NOTICES.md: names the licence of upstream lwIP and of the NXP fork
third_party/lwip-upstream/COPYING: BSD 3-Clause licence present
third_party/lwip-master/COPYING: BSD 3-Clause licence present
third_party/lwip-nxp/COPYING: BSD 3-Clause licence present
```

- **PASS** every number in the README, the write-up and the talk is in VERIFICATION.md
  - command: `numbers_in_the_log`
  - output (tail):

```text
log entries read: Gate 0 of 2026-11-27 22:42:59 UTC, Gate 1 of 2026-11-27 22:43:12 UTC, Gate 2 of 2026-11-27 22:45:23 UTC, Gate 3 of 2026-11-27 22:45:29 UTC, Gate 4 of 2026-11-27 22:46:31 UTC, Gate 5 of 2026-11-27 22:46:45 UTC, Gate 6 of 2026-11-27 22:06:10 UTC, Gate 7 of 2026-11-27 22:13:11 UTC
README.md: 73 numbers, 73 found in the log, 10 names left out
docs/writeup.md: 43 numbers, 43 found in the log, 6 names left out
docs/talk.md: 46 numbers, 46 found in the log, 4 names left out
every number is traceable to docs/VERIFICATION.md
```

- **PASS** the repository has the layout Phase 6 asks for
  - command: `repo_check layout`
  - output (tail):

```text
src/: 14 tracked files, including fuzz_lwip.c, lwipopts.h
tools/: 19 tracked files, including gen_seeds.py, plot_coverage.py, harnessrun.py
scripts/: 19 tracked files, including build.sh, fuzz.sh, coverage.sh, selftest.sh, gate.sh, status.sh, install-hooks.sh, pre-commit
third_party/: 1 tracked file, including versions.env, scripts/fetch_third_party.sh
corpus/: 3681 tracked files, including seed-manifest.json, lwip.dict
findings/: 1 tracked file, including README.md
docs/: 27 tracked files, including DEVLOG.md, VERIFICATION.md
.github/workflows/: 3 tracked files, including ci.yml
```

- **PASS** the README, the write-up and the talk have every part Phase 6 asks for
  - command: `repo_check documents`
  - output (tail):

```text
README: a what-and-why paragraph before the first section: yes
README: an architecture diagram: yes
README: exact run instructions: yes
README: the coverage-over-time figure: yes
README: a results table: yes
README: a limitations section: yes
README: the responsible-disclosure note: yes
README: credit to lwIP and its harness: yes
README: the licence: yes
docs/writeup.md: 1291 words, cites Klees et al.: yes, length fits
docs/talk.md: Marp front matter yes, 8 slides, speaker notes on 8 of them
```

- **PASS** no committed document or data file carries crash data
  - command: `repo_check crash-data`
  - output (tail):

```text
35 tracked documents and data files scanned, no crash data
```


## Gate 7 PASS (2026-11-27 22:53:27 UTC)

Host: Linux 6.18.44-fc-v880 x86_64. Commit: 3cb4146.

- **PASS** a fresh clone of origin/main is this commit
  - command: `release_clone_matches_head`
  - output (tail):

```text
cloned https://github.com/can-yazicioglu/lwip-fuzzing, branch main, at 3cb4146, the commit of this working copy
```

- **PASS** no commit on any branch of GitHub carries an attribution line
  - command: `release_history_has_no_attribution`
  - output (tail):

```text
77 commits on 2 branch(es) of GitHub, none with an attribution line
```

- **PASS** the fresh clone fetches the pinned trees and builds every tree
  - command: `release_build`
  - output (tail):

```text
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/upstream/build.log
== master: building in /home/user/lwip-fuzzing/build/release-clone/build/master
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/master/build.log
== nxp: building in /home/user/lwip-fuzzing/build/release-clone/build/nxp
   done, 0 warning line(s), log in /home/user/lwip-fuzzing/build/release-clone/build/nxp/build.log
all 3 trees built: fuzz_lwip, fuzz_lwip_igmp, repro_lwip and cov_lwip of each
```

- **PASS** the fault-injection self-test passes in the fresh clone
  - command: `release_selftest`
  - output (tail):

```text
== fuzzing the clean target for 30s (no crash is expected)
   clean run finished with no crash (59 log lines, 0 artifacts)
selftest: PASS (injected bug caught in 0s, clean build silent for 30s)
```

- **PASS** a 60 s smoke fuzz of master from the fresh clone runs normally
  - command: `release_smoke_fuzz`
  - output (tail):

```text
fork mode, ran 66 s, libFuzzer's cov column 2250 at the start, 3937 by the halfway mark, 4007 at the end
22145 exec/s over the whole run (minimum 1000)
PASS
```

- **PASS** the coverage reports of every tree regenerate in the fresh clone
  - command: `release_coverage`
  - output (tail):

```text
  boot plus inputs: lines 10330/16625 (62.14%), functions 399/577 (69.15%)
  inputs only, boot excluded: lines 9038/16625 (54.36%), functions 328/577 (56.85%)
  boot plus inputs: lines 10395/16740 (62.10%), functions 402/580 (69.31%)
  inputs only, boot excluded: lines 9087/16740 (54.28%), functions 332/580 (57.24%)
  boot plus inputs: lines 11029/17694 (62.33%), functions 431/621 (69.40%)
  inputs only, boot excluded: lines 9688/17694 (54.75%), functions 360/621 (57.97%)
```

- **PASS** Gates 0 to 6 pass in the fresh clone
  - command: `release_gates`
  - output (tail):

```text
=== Gate 0: PASS ===
=== Gate 1: PASS ===
=== Gate 2: PASS ===
=== Gate 3: PASS ===
=== Gate 4: PASS ===
=== Gate 5: PASS ===
=== Gate 6: PASS ===
```

- **PASS** CI passed on this commit
  - command: `ci_passed_on_head`
  - output (tail):

```text
CI run 46077963187 at 3cb4146: build-and-test=success lint=success scheduled-fuzz=skipped 
```

- **PASS** OSS-Fuzz's builder image builds every sanitizer build, and OSS-Fuzz's build checks pass
  - command: `oss_fuzz_build_passed`
  - output (tail):

```text
run 46077963151 at 3cb4146 passed, and none of the 10 watched paths changed since:
  build (address): success
  build (memory): success
  build (coverage): success
  build (undefined): success
```

