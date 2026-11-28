# Fuzzing lwIP and NXP's fork of it

## The question

[lwIP](https://savannah.nongnu.org/projects/lwip/) is a small TCP/IP stack
for microcontrollers, and NXP ships a fork of it,
[MCUXpresso lwIP](https://github.com/nxp-mcuxpresso/lwip), with the SDK for
its Cortex-M parts. The motivating device for this project is an inline
hardware firewall on such a part, for example an i.MX RT1170, that parses
every frame it receives in lwIP while it keeps secret keys in the same
memory. For that device a memory-safety bug in the network stack is a
security bug, so the question is how robust lwIP's receive path is, upstream
and in NXP's fork, and how much of NXP's own code a fuzzer actually reaches.

OSS-Fuzz has no lwIP project. lwIP's own harness in `test/fuzz/` is built
for AFL, and in the 2.2.1 release it has no sanitizer build, coverage report
or continuous run. Just before this project pinned the development head,
upstream added a CI job that fuzzes that head with AFL++, AddressSanitizer
and UndefinedBehaviorSanitizer for a few minutes on every push. None of this
fuzzing runs the code NXP added ([scope](scope.md)).

## The approach

The harness is a libFuzzer target that boots the real stack once on two mock
Ethernet interfaces, takes a snapshot of lwIP's whole state, and then plays
each input through `ethernet_input`, the function a network driver calls. An
input is a sequence of records, each a time delay and a frame, the format of
lwIP's own harness, so the fuzzer also controls the virtual clock and lwIP's
timers. After every input the snapshot is restored, and a determinism check
shows that each input then gets the same coverage whatever ran before it.
AddressSanitizer and UndefinedBehaviorSanitizer watch every run, and each
frame sits in a buffer of exactly its length, so a one-byte overread is
caught ([harness](harness.md)).

Three practices shaped the measurements. Line and function coverage is
measured in a separate source-coverage build with llvm-cov, not read from
the fuzzer's own counters, and the boot is left out, because the boot runs
code that no input reaches. On the development head, for example, the
minimised corpus of the main campaign reaches 54.28% of the lines without
the boot and 62.10% with it. A fault-injection self-test, in the spirit of
the ground-truth bugs of the [Magma](https://hexhive.epfl.ch/magma/)
benchmark, plants an overread in a test copy of a DNS-style name parser.
libFuzzer and AddressSanitizer, built with the same compiler and flags, must
find it within seconds and stay silent on the clean copy. This tests the
fuzzer and the sanitizer, not the harness, whose reach the coverage checks
show. And every comparison follows Klees et
al., [Evaluating Fuzz Testing](https://arxiv.org/abs/1808.09700) (CCS 2018):
independent trials with equal budgets and the same seeds, the median and the
range rather than one run, and an exact Mann-Whitney U test with the
Vargha-Delaney A12 effect size before any improvement is claimed. Each arm
has five trials, fewer than Klees et al. ran, so only a large effect can
reach significance. The fairness of each trial is checked from its own
statistics, every number is computed twice, and every phase ends with a gate
script whose output is logged in [VERIFICATION.md](VERIFICATION.md).

## What was built

The project builds the harness against three pinned trees: lwIP 2.2.1, the
upstream development head, and NXP's fork. A Docker image packages it with
the pinned toolchain, and a GitHub Actions workflow builds that image from
scratch, runs the self-test and a short fuzz run on every push, and runs a
short fuzz of every tree once a week. The same build script also works under
OSS-Fuzz and ClusterFuzzLite, with their compiler, flags and sanitizers, and
a second workflow checks that with OSS-Fuzz's own builder image and build
checks. Scripts run bounded campaigns and
repeated trials, measure coverage, compare sets of trials, draw the coverage
figure and map which of NXP's changed lines the inputs reach. A
structure-aware variant, `fuzz_lwip_igmp`, adds a custom mutator that
repairs IGMP checksums.

## What was found

**Coverage.** In five trials of eight minutes with six parallel jobs, the
trial corpora reached a median of 2,974 edges on lwIP 2.2.1, 2,959 on the
development head and 3,084 on NXP's fork, counted with the boot included.
Each tree is its own program, so these totals say little across trees. The
median curve of every tree was still rising when the time ran out, so longer
runs would probably reach more.

**A map of NXP's own code.** NXP's diff from the upstream commit it branched
from touches 75 files under `src/`, and the harness compiles 38 of them, with
1,596 executable lines that NXP added or changed. The seeds and the trial
corpora of the fork, merged, reach 971 of those lines (60.8%) with the boot
left out, and 63 of the 98 functions NXP added or changed. Of NXP's lines,
90.7% of the 248 in Neighbor Discovery are reached and 76.0% of the 359 in
MLD, but only 51.6% of the 843 in DHCPv6, and the functions that no input
reaches include the DHCPv6 client's renew, rebind and release
([report](fuzz-stats/phase5/differential.md)). DHCPv6 is where the fork most
needs a closer look, by fuzzing and by review.

**One checksum can hide a parser.** The configuration turns checksum
verification off, as lwIP's own harness does, but lwIP always verifies the
IGMP checksum, so a mutated IGMP message is almost always dropped before the
code behind the check runs. The custom mutator rewrites that checksum over
exactly the bytes lwIP checks, which a test with lwIP as the oracle confirms,
and leaves one mutation in eight unrepaired so that the rejection path stays
reachable. Every one of its five trials on the development head beat every
plain trial on `igmp.c`, with a median of 166 of the file's 374 lines against
85 (p = 0.008, A12 = 1.0). Over the whole tree, a median of 9,640 lines
against 9,504 of 16,740, the difference is not significant (p = 0.55), and no
improvement is claimed there ([comparison](fuzz-stats/phase5/mutator.md)).

**A trap in the tooling.** Computing each number twice exposed that llvm-cov
has two notions of a file's lines. Its per-file line view counts the lines of
a macro definition that ran through its expansions, and its function
summaries do not, so a header full of macros has covered lines in one and
none in the other. The reports now always compare like with like.

**Crashes.** Any crash that a campaign or a trial saves is minimised,
reproduced twice on a fresh build and grouped by root cause, in private,
before any report is final. Nothing about the results is described here. An
issue goes first to the affected maintainers, with the project owner's
approval, and appears in the repository only once its fix is public. The
project's findings are under coordinated disclosure now and will be
published later.

## What comes next

This harness tests lwIP's source on a 64-bit host with malloc in place of
lwIP's allocators, which makes it fast and lets the sanitizers see every
buffer, but it cannot see the product. The next step is the real firmware of
the RT1170: rehosting the shipped binary, for example with a transplantation
approach like [EmbedFuzz](https://arxiv.org/abs/2412.12746), or fuzzing on
the device, to confirm that a bug found here is reachable in a product and
to find the bugs that only exist there. Closer to this harness, a 32-bit
build, a configuration with lwIP's own allocators, a threaded harness for
the socket API and NXP's HTTP server, stateful inputs for the DHCPv6 client,
and a mutator that keeps DNS names well formed would each widen what the
fuzzer can reach. The [FAQ](FAQ.md#what-would-you-do-with-more-time) lists
these in more detail.
