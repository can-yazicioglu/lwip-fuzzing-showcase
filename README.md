# lwIP fuzzing

[![CI](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/ci.yml/badge.svg)](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/ci.yml)
[![OSS-Fuzz build](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/oss-fuzz.yml/badge.svg)](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/oss-fuzz.yml)
[![Links](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/links.yml/badge.svg)](https://github.com/can-yazicioglu/lwip-fuzzing-showcase/actions/workflows/links.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

Coverage-guided fuzzing of [lwIP](https://savannah.nongnu.org/projects/lwip/),
a small TCP/IP stack for microcontrollers, and of
[NXP's MCUXpresso fork](https://github.com/nxp-mcuxpresso/lwip) of it, with
libFuzzer, AddressSanitizer and UndefinedBehaviorSanitizer. The harness boots
the real stack on a Linux host, feeds it sequences of Ethernet frames through
its normal receive path, and restores a snapshot of the booted stack after
every input. The project measures how much of each tree those inputs reach,
maps which of NXP's own changes they reach, and triages every crash privately
for the maintainers.

The motivation is a kind of device that parses untrusted frames next to
secret keys, such as an inline hardware firewall on a Cortex-M
microcontroller, where a memory-safety bug in the network stack is a security
bug in the device.

## Highlights

- **The real input path.** Frames enter only through `ethernet_input`, the
  way a network driver delivers them, and each one sits in a buffer of
  exactly its length, so a read one byte past the end is caught.
- **Deterministic by design.** The booted stack, with its TCP, UDP, DNS,
  mDNS, DHCP and DHCPv6 applications, is restored from a snapshot after every
  input. Time is virtual and the random source is fixed, so runs are
  reproducible.
- **Three trees, one harness.** lwIP 2.2.1, the upstream development head
  and NXP's fork are built unmodified at pinned commits, with fuzzer,
  replay, coverage and MemorySanitizer builds of each.
- **Coverage of the vendor's own code.** A differential report finds the
  1,596 executable lines that NXP added or changed in the compiled code, and
  the inputs reach 971 of them (60.8%).
- **Measured like an experiment.** Five independent trials per tree with
  equal budgets, medians with their spread, and an exact Mann-Whitney U test
  with the A12 effect size, following Klees et al.
- **A structure-aware mutator.** A libFuzzer custom mutator that repairs the
  IGMP checksum nearly doubled the median coverage of `igmp.c`, from 85 to
  166 lines (p = 0.008).
- **Proof that the fuzzer finds bugs.** A fault-injection self-test plants an
  out-of-bounds read. The fuzzer must catch it, and must stay silent on the
  clean copy.
- **Built the way OSS-Fuzz builds.** A Docker image, OSS-Fuzz and
  ClusterFuzzLite build scripts, and GitHub Actions workflows that lint,
  self-test and smoke-fuzz every push and run OSS-Fuzz's own build checks.
- **Every number is checked.** A script traces each number in this README,
  the write-up and the talk to a gate run in the
  [verification log](docs/VERIFICATION.md).
- **An evaluation fixed before it ran.** [eval/](eval/README.md) compares
  libFuzzer and AFL++ on this harness, and AFL++ on lwIP's own fuzz harness,
  in repeated day-long trials. Its method and its planned tests were
  published before the main run, and the
  [main run's results](docs/fuzz-stats/eval-main/README.md) are published
  with every trial's numbers and the scripts that recompute them.
- **Responsible disclosure.** Findings go privately to the affected
  maintainers first, and they are under coordinated disclosure now.

To read more, start with the [write-up](docs/writeup.md), the
[talk](docs/talk.pdf) or the [FAQ](docs/FAQ.md).

> **About this copy.** This is the public showcase of the project. It holds
> the harness, the build, the Docker and CI setup, the documentation, the
> coverage method and its results, and the talk. The project's findings are
> under coordinated disclosure with the affected maintainers, so everything
> about them is left out here, together with the minimised corpora and the
> private triage records. They will be published once the fixes are public
> or the disclosure deadline has passed, along with the full development
> history. The verification log was produced in the private development
> repository, so the commit hashes it names refer to that history.

[PROGRESS.md](PROGRESS.md) lists the phases of the project and the gate that
closes each one, and [docs/VERIFICATION.md](docs/VERIFICATION.md) logs every
check behind them, with its command and its output. Every number in this
README is in that log, and a check of the last gate makes sure of it.

The same harness is built against three trees. Each is fetched at the commit
pinned in [third_party/versions.env](third_party/versions.env) and built
unmodified.

| Tree | What it is | Why it is here |
|---|---|---|
| `upstream` | lwIP 2.2.1, the latest stable release | the version a new product starts from |
| `master` | the upstream development head, pinned on 2026-11-26 | shows whether a bug is already fixed, and covers the code written since 2.2.1 |
| `nxp` | NXP's MCUXpresso fork, branch `mcux_main` | what NXP-based firmware is built from, including NXP's own rewrites of DHCPv6, Neighbor Discovery and MLD |

## Threat model

The motivating device is an inline firewall, such as a hardware
cryptographic reverse firewall ([background](docs/background.md)): a Cortex-M
microcontroller, for example an NXP i.MX RT1170 running firmware built with
the MCUXpresso SDK and its lwIP, placed on the wire between a host and the
network. Two facts about such a device make its network stack a security
boundary.

- **It parses attacker-controlled frames.** The frames it receives go through
  lwIP's receive path: Ethernet and ARP, IPv4 and IPv6 with fragment
  reassembly, ICMP, IGMP, Neighbor Discovery, MLD, UDP and TCP, and the DHCP,
  DHCPv6, DNS and mDNS code above them. Anyone who can send the device a
  frame reaches this code, and no credentials are needed.
- **It holds secret key material next to that parser.** The firewall's keys
  live in the same memory as the network stack, and firmware of this kind
  often runs without memory protection that would keep a stray read or write
  away from them.

So a memory-safety bug in the stack is a security bug in the device.

- **Disclosure.** An out-of-bounds read can leak adjacent memory, key bytes
  included, when the bytes it reads end up in a packet the device sends.
- **Compromise.** An out-of-bounds write or a use after free can corrupt the
  keys or the firewall's state, or hand the attacker control of the firmware.
- **Denial of service.** A crash or a failed assertion stops or resets the
  device. A firewall that is down either cuts its host off the network or,
  if it fails open, stops protecting it.

This threat model shapes the harness.

- Frames enter only through lwIP's real input function, `ethernet_input`, the
  way a network driver delivers them. The harness calls no internal parser
  directly, so the code it reaches runs because of a frame from the link, or
  because of a reply that one of the harness's applications sends, which the
  input chooses as well ([harness](docs/harness.md)).
- Each frame sits in a buffer of exactly its length, so a read one byte past
  the end is caught by AddressSanitizer instead of landing in slack space.
- Every sanitizer report and failed assertion counts as a potential
  vulnerability until triage shows otherwise. Checksum verification is off
  while fuzzing, as in lwIP's own fuzz harness, so triage only calls a crash
  reachable once it reproduces with every checksum correct.

**In scope:** memory-safety bugs, undefined behaviour and failed assertions
that received frames can trigger, in the three trees, with the protocols that
[src/config/lwipopts.h](src/config/lwipopts.h) enables.

**Out of scope:** the firewall's own logic and cryptography, side channels,
the Ethernet driver and the hardware, flooding by sheer traffic volume, and
lwIP code the harness does not compile, such as the socket and netconn APIs
and the NXP fork's HTTP server.

## How it works

One fuzz input is a sequence of records, each a time delay and an Ethernet
frame, and this is what happens to it.

```text
 seed corpus and dictionary
          |
          v
 libFuzzer, coverage-guided, with ASan and UBSan
          |  one input = a sequence of records (time delay, Ethernet frame)
          v
 harness: lwIP booted once on two mock Ethernet interfaces, snapshot taken
          |  for each record: advance the virtual clock by the delay,
          |                   then hand the frame to ethernet_input
          v
 lwIP receive path: Ethernet, ARP, IPv4, IPv6, ICMP, IGMP, ND, MLD,
                    UDP, TCP, DHCP, DHCPv6, DNS, mDNS
          |
          v
 restore the snapshot, report coverage to libFuzzer, take the next input
```

The booted stack runs a TCP and a UDP server and client, a DNS client, an
mDNS responder, and DHCP and DHCPv6 clients, so the frames have something to
talk to. [docs/harness.md](docs/harness.md) describes the input format byte
by byte, and the seed corpus is a set of valid conversations with those
applications, written by [tools/gen_seeds.py](tools/gen_seeds.py).

Around the harness, the project goes from pinned source to numbers that a
script has checked.

```text
 third_party/versions.env      the pinned commits of the three trees
          |
          |  scripts/fetch_third_party.sh, then scripts/build.sh (CMake, clang 18)
          v
 builds of each tree
   fuzz_lwip         libFuzzer, ASan and UBSan                the fuzzer
   fuzz_lwip_igmp    the same, plus an IGMP custom mutator    structure-aware variant
   repro_lwip        ASan and UBSan, no libFuzzer             replays an input
   cov_lwip          source-based coverage, no sanitizers     measures coverage
          |
          |  scripts/fuzz.sh, scripts/trials.sh, from corpus/seed and corpus/lwip.dict
          v
 out/fuzz/<run>/<tree>         corpus, statistics and crash files, never committed
          |                                    |
          |  replayed: cov_lwip for lines,     |  tools/triage.py, in private
          |  fuzz_lwip for edges               |
          v                                    v
 coverage reports              each crash reproduced twice on a fresh build,
 (scripts/coverage.sh,         then a report for the maintainers
  tools/trial_stats.py,
  tools/diff_coverage.py,
  tools/compare_trials.py)
          |
          v
 docs/coverage.md, docs/fuzz-stats/, the figure below
          |
          |  scripts/gate.sh N, one gate per phase
          v
 docs/VERIFICATION.md          every check, its command and its output
```

Line and function coverage is always measured in the separate coverage
build, by replaying a corpus and reading llvm-cov
([docs/coverage.md](docs/coverage.md)). Edge counts come from libFuzzer
itself: a corpus is replayed through the fuzzer with `-merge=1`, which lists
the edges each input adds, and their union is the corpus's set of edges
([tools/corpus_coverage.py](tools/corpus_coverage.py)).

## Results

Each tree was fuzzed in five independent trials of eight minutes with six
parallel jobs, all from the same seed corpus. Every run's own statistics
confirm that the budgets were equal and that no run lost time to a sleeping
machine, and every number was measured a second time from the corpora
([trial statistics](docs/fuzz-stats/phase5/trials.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/coverage-over-time-dark.png">
  <img src="docs/coverage-over-time.png" alt="Coverage over time in three panels, one per tree. Each panel shows the median of five trials as a line and the range from the lowest to the highest trial as a band. All three medians are still rising at eight minutes.">
</picture>

The figure plots libFuzzer's own running count, which shows the shape of
each curve but is not an exact edge count
([FAQ](docs/FAQ.md#how-do-you-know-the-minimised-corpus-loses-no-coverage)).
The exact counts, measured afterwards by replaying the seeds and each
trial's corpus with the boot included, are these.

| Tree | Edges reached, median of five | Lowest to highest | Executions per trial, median |
|---|:---:|:---:|:---:|
| `upstream` | 2,974 | 2,947 to 3,004 | 19.4 million |
| `master` | 2,959 | 2,888 to 3,089 | 26.1 million |
| `nxp` | 3,084 | 3,003 to 3,133 | 20.4 million |

Each tree is a different program, and its edges are counted in its own
binary, so compare the spread within a tree, not the totals across trees.

**NXP's own changes.** The fork's diff from the upstream commit it branched
from touches 75 files under `src/`. The harness compiles 38 of them, which
hold 1,596 executable lines that NXP added or changed. The seeds and the five
trial corpora of the `nxp` tree, merged, reach 971 of those lines (60.8%)
with the boot excluded, and 63 of the 98 functions NXP added or changed. Each
trial on its own reaches a median of 871 of those lines, between 848 and 907.
Most of the 1,596 lines are in NXP's rewrites of DHCPv6 (843 lines, 51.6%
reached), MLD (359 lines, 76.0%) and Neighbor Discovery (248 lines, 90.7%).
The 35 unreached functions include code that only the boot calls, such as
`netif_add`, and the DHCPv6 client's renew, rebind and release paths
([differential coverage report](docs/fuzz-stats/phase5/differential.md)).

**A structure-aware mutator.** lwIP verifies the IGMP checksum even though
the configuration turns the other checksums off, so almost every mutated IGMP
message is dropped before the code behind that check runs. `fuzz_lwip_igmp`
is the same fuzzer with a libFuzzer custom mutator
([src/harness/mutator_igmp.c](src/harness/mutator_igmp.c)) that rewrites the
checksum after seven mutations in eight, over exactly the bytes lwIP checks,
which [tools/check_mutator.py](tools/check_mutator.py) confirms with lwIP
itself as the oracle. Five trials of it on `master`, with the budget and seed
corpus of the five plain `master` trials above, all reached more of `igmp.c`
than any plain trial, and the median nearly doubled, from 85 to 166 of the
file's 374 lines (exact two-sided Mann-Whitney p = 0.008, the smallest five
trials per arm can give, and A12 = 1.0). Over the whole tree the difference,
a median of 9,640 lines against 9,504 of 16,740, is not significant (p =
0.55), so no improvement is claimed there
([comparison](docs/fuzz-stats/phase5/mutator.md)).

**Findings.** Any crash that a campaign or a trial saves is minimised,
reproduced twice on a fresh build and triaged, all in private, before any
report is final. The findings are under coordinated disclosure and will be
published later, as the [responsible disclosure](#responsible-disclosure)
section explains.

## Quick start

With Docker, from the repository root:

```sh
docker build -f oss-fuzz/Dockerfile -t lwip-fuzz .

# The self-test: the fuzzer must catch a deliberately injected bug.
docker run --rm lwip-fuzz scripts/selftest.sh

# Fuzz upstream master for five minutes. Results land in ./out on the host.
mkdir -p out
docker run --rm -v "$PWD/out:/src/lwip-fuzzing/out" lwip-fuzz \
  scripts/fuzz.sh --seeds-only --time 300 --jobs 4 --name try --foreground master
```

The build fetches the pinned lwIP trees and Python tools, so it needs network
access to github.com and pypi.org. A build from scratch with `--no-cache` took
1 min 21 s on a laptop
([build record](docs/fuzz-stats/phase5/docker-build.txt)). Inside the
container everything runs as an unprivileged user with uid 1000, so `out/`
must be writable by that user.

The build follows OSS-Fuzz's conventions.
[oss-fuzz/build.sh](oss-fuzz/build.sh) leaves `fuzz_lwip_<tree>` and
`fuzz_lwip_igmp_<tree>` in `/out`, each with the seed corpus, the dictionary
and a libFuzzer options file beside it. Under OSS-Fuzz or ClusterFuzzLite the
same script builds with the compiler, the flags and the sanitizer that they
choose, on OSS-Fuzz's own builder image
([.clusterfuzzlite/](.clusterfuzzlite/)). A GitHub Actions workflow builds it
that way with AddressSanitizer, UndefinedBehaviorSanitizer and
MemorySanitizer, and for OSS-Fuzz's coverage reports, then runs OSS-Fuzz's
own build checks on the sanitizer builds
([oss-fuzz.yml](.github/workflows/oss-fuzz.yml)).

Without Docker, on Ubuntu 24.04:

```sh
scripts/setup_env.sh          # clang 18, cmake and the Python tools (apt asks for sudo)
source .venv/bin/activate     # puts the pinned Python tools, ruff among them, on PATH
scripts/fetch_third_party.sh  # the three lwIP trees at their pinned commits
scripts/build.sh              # the fuzzer, reproducer and coverage builds of each tree
scripts/selftest.sh
scripts/fuzz.sh --time 10m --foreground master
scripts/coverage.sh master    # the llvm-cov report, under out/coverage/master
```

The scripts refuse to run a fuzzer or a harness binary as root.

## Scripts and tools

| Command | What it does |
|---|---|
| `scripts/build.sh` | builds the fuzzer, reproducer and coverage binaries of each tree |
| `scripts/selftest.sh` | fault injection: the fuzzer must find a deliberate bug and stay silent on the fixed copy |
| `scripts/fuzz.sh` | a bounded fuzzing campaign whose statistics are logged |
| `scripts/trials.sh` | repeated independent trials with equal budgets, for comparisons |
| `scripts/minimize.sh` | minimises a campaign's corpus and proves that no coverage is lost |
| `scripts/coverage.sh` | llvm-cov line and function coverage reports |
| `scripts/gate.sh N` | every check of phase gate N, logged in `docs/VERIFICATION.md` |
| `scripts/verify_all.sh` | reruns every gate passed so far |
| `scripts/docker_build_record.sh` | builds the Docker image from scratch and records the build |
| `tools/trial_stats.py` | median and spread over trials, and the checks that the trials were comparable |
| `tools/plot_coverage.py` | the coverage-over-time figure |
| `tools/diff_coverage.py` | which of NXP's own changes the inputs reach |
| `tools/compare_trials.py` | compares two sets of trials of one tree with an exact Mann-Whitney U test and the A12 effect size |
| `tools/check_mutator.py` | checks the IGMP mutator's checksum repair against lwIP itself |
| `tools/check_links.py` | checks every link in the Markdown files |
| `tools/check_numbers.py` | checks that every number in the README, the write-up and the talk is in the verification log |
| `tools/check_repo.py` | the other release checks: layout, licences, secrets, file sizes and crash data |
| `eval/` | the long comparison of engines and harnesses: build, trial scheduler, measurement and statistics ([method](eval/README.md)) |

Gate 7, and Gate 5 on a machine without Docker, read the development
repository's runs on GitHub Actions, so they need the GitHub CLI, signed in
with `gh auth login`. Gate 4 and the release checks also read the private
triage record and the minimised corpora, which this copy leaves out, so in
this copy those checks are documentation of the method rather than
something a reader can rerun.

## Limitations

- **It tests lwIP's source, not shipped firmware.** lwIP is compiled for an
  x86-64 Linux host with a test configuration, not with a product's
  compiler, configuration and Ethernet driver on a 32-bit Cortex-M. A bug that
  depends on those is out of reach here.
- **Only part of lwIP is compiled.** The harness uses the callback API with
  `NO_SYS`, so the socket and netconn APIs, lwIP's threading code and the NXP
  fork's HTTP server are not tested, and neither are protocols the
  configuration leaves out, such as PPP and IP forwarding.
- **lwIP's own allocators are replaced by malloc**, so that AddressSanitizer
  sees every buffer, which leaves bugs inside those allocators untested.
- **Checksums are not verified**, except IGMP's, which lwIP always checks. A
  crash therefore counts as reachable only once it reproduces with correct
  checksums.
- **Time is virtual and the random source is fixed.** Runs are reproducible,
  but timing is explored only as far as the inputs' delays explore it.
- **The campaigns are short.** Each trial ran for eight minutes, and the
  median curve of every tree in the figure is still rising at the end, so
  longer runs would reach more code.
- **Coverage is not correctness.** A logic error that causes no crash,
  sanitizer report or failed assertion goes unnoticed.

The [FAQ](docs/FAQ.md#what-are-the-limitations) explains each of these and
what it means for a real device.

## Documentation

- [docs/writeup.md](docs/writeup.md): the project in two pages, from the question to what comes next
- [docs/talk.md](docs/talk.md): a three-minute talk as Marp slides with a speaker script, also rendered as [docs/talk.pdf](docs/talk.pdf)
- [docs/background.md](docs/background.md): every concept the project relies on, in plain language
- [docs/harness.md](docs/harness.md): the input format and the booted configuration
- [docs/scope.md](docs/scope.md): what is fuzzed, why, and what fuzzing of lwIP already existed
- [docs/coverage.md](docs/coverage.md): source coverage of each tree
- [docs/fuzz-stats/](docs/fuzz-stats/): the statistics of every committed campaign
- [docs/FAQ.md](docs/FAQ.md): the hard questions, including the limitations
- [docs/environment.md](docs/environment.md): the exact toolchain
- [docs/DEVLOG.md](docs/DEVLOG.md): what was done, step by step, and what went wrong
- [docs/VERIFICATION.md](docs/VERIFICATION.md): the log of every gate run
- [eval/README.md](eval/README.md): the controlled comparison of engines and harnesses, its method fixed before the runs
- [docs/fuzz-stats/eval-main/](docs/fuzz-stats/eval-main/README.md): the data, statistics and figures of the comparison's main run

## Responsible disclosure

Memory-safety bugs and failed assertions that this project finds are
reported privately to the affected maintainers first, and only with the
project owner's approval. The details of an unfixed issue, such as where it
is, which tree it affects, a reproducer or a sanitizer report, stay out of
this repository, and the verification log withholds crash counts, so that it
does not hint at an issue before it is fixed.

The project's findings are under coordinated disclosure now. They will be
published once the fixes are public or the disclosure deadline has passed,
with a short summary of each in [findings/](findings/README.md). The
UndefinedBehaviorSanitizer ignorelist in
[src/config/ubsan_ignorelist.txt](src/config/ubsan_ignorelist.txt) is
broader in this copy for the same reason, as the file explains.

## Credit

- [lwIP](https://savannah.nongnu.org/projects/lwip/) is by Adam Dunkels and
  the lwIP developers. The harness's input format, a sequence of records that
  each hold a time delay and an Ethernet frame, comes from lwIP's own AFL
  harness in
  [test/fuzz/](https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz),
  and so do the interface and peer addresses the harness boots with.
- [NXP's MCUXpresso lwIP](https://github.com/nxp-mcuxpresso/lwip) is
  maintained by NXP.
- [libFuzzer](https://llvm.org/docs/LibFuzzer.html) and the sanitizers are
  part of the LLVM project.
- The trials follow the method of Klees et al.,
  [Evaluating Fuzz Testing](https://arxiv.org/abs/1808.09700) (CCS 2018).

## AI use

This project received help from Claude (Anthropic), used as a coding and
research assistant. I set the goals, scope and rules, made the key decisions,
including the disclosure and publication choices, reviewed the results and
sent the disclosure reports myself. I also ran the fuzzing campaigns and
statistics, finalized the documentation and reports. Claude wrote most of the
harness under my supervision, guidance and checks, helped building and
analysis code, and drafted the vulnerability reports for my review. All
findings were reproduced on fresh builds and checked before disclosure. I
take responsibility for the content.

## Licence

The project's own code, scripts, documentation and corpora are under the
[MIT licence](LICENSE). lwIP and NXP's fork are under the BSD 3-Clause
licence, and the tools the project runs keep their own licences, as
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists. The lwIP trees are
fetched at build time and are not stored here.
