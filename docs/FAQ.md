# FAQ

The hard questions a reviewer is likely to ask, with honest answers. Where
something is planned but not built yet, the answer says so, and
[PROGRESS.md](../PROGRESS.md) shows how far the project has got. The concepts
behind the answers are explained in [background.md](background.md).

## Why lwIP?

lwIP is one of the most widely used TCP/IP stacks on microcontrollers, so a
bug in it can reach many devices. It is also the stack NXP ships in its
MCUXpresso SDK for Cortex-M parts such as the i.MX RT1170, the platform the
motivating firmware targets ([background.md](background.md)). Its core is
portable C with no operating system dependency, so it compiles for a Linux
host and can be fuzzed with LLVM's sanitizers. And as of 2026-11-26 it is not
on OSS-Fuzz. Upstream's own CI started fuzzing the development head two days
earlier, for three minutes per push with AFL++ on upstream's code only, so a
libFuzzer harness with measured coverage that also runs the 2.2.1 release and
NXP's fork is still useful on its own ([scope.md](scope.md), section 1).

## Why three trees?

- **lwIP 2.2.1** is the current stable release, the version a new product
  starts from.
- **Upstream master** shows whether a problem found in 2.2.1 is already
  fixed, and covers the code written since.
- **The NXP MCUXpresso fork** is what NXP-based firmware is built from. It is
  2.2.1 plus a mid-2026 snapshot of upstream plus NXP's own changes, which
  include large rewrites of DHCPv6, Neighbor Discovery and MLD. That vendor
  code parses unauthenticated packets from the local link, and upstream's
  fuzzing, which runs on upstream's own tree, never runs it
  ([scope.md](scope.md), section 2).

One harness builds all three, and every gate runs on all three.

## How does the harness work?

lwIP is compiled for a Linux host together with a small harness that gives it
two mock Ethernet interfaces and a set of test applications: a TCP and a UDP
server and client, a DNS client, an mDNS responder, and DHCPv4 and DHCPv6
clients. The harness boots lwIP once and takes a snapshot. For each input
from libFuzzer it decodes a sequence of records, each a time delay and an
Ethernet frame, advances a virtual clock, and injects each frame into lwIP's
real receive path. Then it restores the snapshot, so the next input starts
from exactly the same state. [harness.md](harness.md) has the full input
format and the booted configuration.

## How do you know the harness works?

Each claim below is checked by a script, and every run is logged in
[VERIFICATION.md](VERIFICATION.md).

- **It reaches the code.** The coverage build replays the seed corpus and must
  show a non-zero execution count in every targeted handler, from
  `ethernet_input` up to the DHCPv6 and mDNS parsers, on all three trees. The
  count is read two independent ways, which must agree. The boot is left out
  of this count, so a handler only counts when an input reached it.
- **Inputs are isolated from each other.** `tools/check_determinism.py` runs
  the seeds forwards and then backwards, so that each one follows two
  different predecessors, and does this in two separate processes. It
  requires identical coverage all four times. It is also run on a deliberately
  broken build that skips the snapshot restore, where it must fail, so it is
  shown to catch the problem it looks for.
- **The seeds are what they claim to be.** `tools/check_seeds.py` re-dissects
  every seed with scapy and compares it with the manifest.
- **The build is clean.** Every tree builds from scratch with zero warnings in
  the project's own code, which is compiled with `-Wall -Wextra -Werror`, and
  cppcheck, ruff and shellcheck run on every commit.
- **The fuzzer and the sanitizer catch a planted bug.** `scripts/selftest.sh`
  builds two copies of a self-contained routine shaped like lwIP's DNS name
  parsing, one with a deliberate off-by-one read and one without, and fuzzes
  each with ASan. The faulty copy must report a heap-buffer-overflow within a
  fixed time, and the clean copy must stay silent for the same budget. If the
  faulty copy were not caught, "no crash found" from the real harness would
  mean nothing. The test runs libFuzzer and AddressSanitizer with the
  project's compiler and flags, not the harness, whose reach the coverage
  checks show. The real lwIP source is untouched, and the targets are never
  part of the shipped harness. This is the ground-truth idea behind the Magma
  benchmark.

## What are the limitations?

- **It tests lwIP's source, not shipped firmware.** lwIP is compiled for
  x86-64 Linux with a test configuration. A product uses its own
  configuration, compiler and Ethernet driver on a 32-bit Cortex-M. A bug
  that depends on those, for example on 32-bit pointer and size arithmetic,
  on struct layout, or on the driver, is out of reach here.
- **Only the callback API in NO_SYS mode.** The socket and netconn APIs and
  lwIP's threading code are not compiled. The NXP fork's HTTP server needs
  the socket API and FreeRTOS threads, so it is not tested either.
- **Only the protocols the harness enables.** ARP, IPv4 with fragments, ICMP,
  IGMP, DHCPv4 with address conflict detection and AutoIP, IPv6 with
  fragments, Neighbor Discovery with address autoconfiguration, MLD, DHCPv6,
  UDP, TCP, DNS and mDNS. Of lwIP's applications only mDNS is built. PPP and
  IP forwarding are off.
- **lwIP's own heap and pool allocators are replaced by malloc**, so that
  AddressSanitizer sees every buffer. Bugs inside those allocators are
  therefore not tested.
- **Checksums are not verified** for IPv4, UDP, TCP, ICMP and ICMPv6, as in
  lwIP's own fuzz harness, so a crash only counts as reachable on a real
  device once it reproduces with correct checksums (see below).
- **There is no network card address filter.** A real card drops unicast
  frames meant for other hosts, and the harness does not. In this
  configuration lwIP never acts on the Ethernet destination, so this changes
  no result. Triage still sets the destination to the interface MAC before
  calling a crash reachable.
- **Time is virtual and the random source is fixed.** This makes runs
  reproducible, but timing behaviour, such as a timer firing in the middle of
  a burst of traffic, is explored only as far as the inputs' delays explore
  it.
- **The campaigns are short.** Each trial ran for eight minutes, and the
  median curve of every tree in the README's figure is still rising at the
  end, so longer runs would reach more code. The weekly CI run keeps the
  fuzzers going, but only for two minutes per tree.
- **Coverage is not correctness.** Fuzzing finds crashes, sanitizer reports
  and failed assertions. A logic error that causes none of these goes
  unnoticed.

## How does this relate to rehosting tools such as EmbedFuzz?

Rehosting runs the firmware binary itself, as it ships, without the real
hardware. The common way is to emulate the processor and model or
approximate the peripherals. [EmbedFuzz](https://arxiv.org/abs/2412.12746)
takes a different route that its authors call transplantation: it rewrites
binary Cortex-M firmware so that it runs as a user-space process on a
Cortex-A host at native speed, redirects hardware abstraction layer calls to
high-level peripheral handlers, and emulates the Cortex-M exception and
interrupt behaviour in its runtime. Its stated aim is to avoid the speed cost
of instruction emulation and the difficulty of emulating many different
peripherals.

This project works at the other end. It needs the source code, and it tests
lwIP alone, compiled for the fuzzing host with full sanitizer
instrumentation. That makes it fast, it lets the sanitizers see every lwIP
buffer, and it makes coverage exact to the source line. What it cannot see is
what a rehosting tool sees: the compiled binary, the product's configuration,
its drivers and the rest of the firmware.

The two approaches complement each other. A source-level harness is the
quickest way to find bugs in the stack itself. A rehosted or on-device setup
is how to confirm that such a bug is reachable in a real product, and how to
find the bugs that only appear there.

## Why snapshot and restore instead of starting lwIP fresh for each input?

lwIP has no shutdown function, so starting fresh means a new process and a
full boot for every input. Keeping one process without resetting it would let
each input change what the next one sees, so a crash could depend on the
whole history before it and fail to reproduce on its own. The snapshot gives
both speed and isolation: the boot happens once, and every input starts from
an identical state. The determinism check is the evidence that the restore is
exact.

## Doesn't turning off checksum verification make the results unrealistic?

It makes the search efficient without making the results less real. With
verification on, almost every mutated packet would fail its checksum and be
dropped before it reached the parser behind it, which is where the bugs are.
lwIP's own fuzz harness makes the same choice. The cost is a rule for triage:
a crash is only reported as reachable after it reproduces with every checksum
recomputed correctly.

IGMP checks its checksum unconditionally, so most mutated IGMP messages stop
there. The structure-aware variant `fuzz_lwip_igmp` closes that gap with a
libFuzzer custom mutator that rewrites the checksum after seven mutations in
eight. It sums exactly the bytes lwIP checks, which for a packet delivered as
a chain of buffers is only the first buffer, and `tools/check_mutator.py`
confirms this with lwIP itself in all 16 chain layouts the harness uses. The
eighth mutation keeps whatever checksum it produced, so lwIP's own rejection
path stays reachable. In five trials against the plain fuzzer on upstream
master, with equal budgets and the same seed corpus, it nearly doubled the
lines of `igmp.c` the corpus reaches, with no significant change for the tree
as a whole ([comparison](fuzz-stats/phase5/mutator.md)).

## Where do the seeds come from?

`tools/gen_seeds.py` writes them. A valid conversation depends on values lwIP
picks at run time, such as TCP initial sequence numbers, ephemeral ports and
DNS and DHCP transaction ids, so they cannot be hard-coded. The generator runs
each partial conversation through the harness with a packet capture, reads
what lwIP sent, and writes the next frame the way a real peer would. Because
the harness is deterministic, a learned value stays valid when the seed is
replayed. Where the trees choose different values, a seed is written once for
each group of trees that agree. `tools/check_seeds.py` then confirms that
every seed re-dissects into the intended packets.

## Does the dictionary help?

Probably somewhat, but that is a question for measurement, not assumption.
libFuzzer already traces comparisons and learns many of the constants the code
compares input bytes with, so the dictionary is a head start rather than a
requirement. Its tokens are chosen to be ones that matter: each comes from the
running harness or from a protocol's wire format, and values that cannot
change what the stack does were left out. Any claim that it improves coverage
needs repeated trials with equal budgets, as Klees et al. argue
([Evaluating Fuzz Testing, CCS 2018](https://arxiv.org/abs/1808.09700)), and
the project's Phase 5 comparisons follow that rule.

## Why are there two coverage numbers?

The boot runs once, before the first input, and it executes a lot of lwIP by
itself: it brings up the interfaces, starts the DHCP client, sends DNS
queries and opens a TCP connection. A normal coverage run counts all of that.
`tools/check_coverage.py --exclude-boot` writes one profile per input instead
and adds them up, so it counts only what the inputs executed. At Gate 3 the
seed corpus reached about 36 percent of lwIP's lines with the boot excluded
and about 47 percent with it, and the boot alone reached about 25 percent. The
inputs-only number is the honest measure of the corpus, and Gate 3 uses it.
After a campaign the minimised corpus of each tree reaches about 54 percent of
lines with the boot excluded and about 62 percent with it.

## How do you know the minimised corpus loses no coverage?

By comparing the coverage of the full set and the minimised set as exact sets,
not as libFuzzer's own numbers, which do not compare. libFuzzer's fork-mode
`cov` column is not an edge count. It starts from the seed corpus's feature
count and grows from there, so the same corpus can report different values in
two runs. Its `ft` column also includes a stack-depth feature that moves with
the random alignment of the stack. Instead, `tools/corpus_coverage.py` runs
`-merge=1` with a control file, which lists for every input the edges and
features it reached first, and compares the union of the edges and of the
edge-count features. Minimisation is accepted only when those two sets are
identical before and after, and a committed record lets Gate 4 re-check it.
The harness's own address-keyed bookkeeping is kept out of this measurement,
so the sets depend only on lwIP.

## How are crashes handled?

Any crash that a campaign or a trial saves is minimised with
`-minimize_crash=1`, reproduced twice on a fresh build and grouped by root
cause, all in private, before any report is final. Nothing about an unfixed
issue goes into the repository or its history: not where it is, not a
reproducer or a sanitizer report, and not how many crashes a run found, which
is why the verification log withholds crash counts. For each distinct issue a
private report is drafted for the maintainers, and the decision to contact
the lwIP project or NXP is the project owner's. Only after a fix is public
does a short summary appear in [findings/](../findings/README.md).

The project's findings are under coordinated disclosure now and will be
published once the fixes are public or the disclosure deadline has passed.

## Why does everything run as a normal user?

The fuzzer pushes millions of attacker-shaped inputs through C code that is,
by design, being tested for memory errors. Running that as root would turn a
harness bug into a root-level problem on the build machine. The scripts
refuse to start a fuzzer or a harness binary as root.

## What would you do with more time?

- **Fuzz the real firmware.** Rehost the shipped binary or fuzz on the device,
  to confirm that a bug found here is reachable in a product and to find the
  bugs that only appear there.
- **A 32-bit build** of the harness, to match the pointer and size arithmetic
  of a Cortex-M target.
- **lwIP's own allocators** in a second configuration that keeps them, so
  that their code is tested too.
- **A threaded harness** for the socket and netconn APIs, which would also
  reach the NXP fork's HTTP server.
- **Stateful fuzzing** that models TCP, DHCP and DHCPv6 sessions explicitly,
  so that deep protocol states are reached on purpose rather than by chance.
  Only about half of the lines NXP added to the DHCPv6 client are reached
  now.
- **More structure-aware mutators.** One that keeps DNS and mDNS names
  well formed, with valid label lengths and compression pointers, would let
  the fuzzer spend its mutations on the name parsers instead of on inputs
  they reject at once, as the IGMP mutator does for the IGMP checksum.
