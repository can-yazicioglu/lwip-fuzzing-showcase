# Background

This primer explains, in plain language, every concept the project relies on
and how the project uses each one. It is written for a reader who knows C but
has not fuzzed a network stack before, and it is meant to be read from top to
bottom. Each section links to the primary documentation. The concepts that
only this harness has are described in full in [harness.md](harness.md).

## Why fuzz an embedded network stack

A small device on a network spends much of its code parsing bytes that anyone
on the link can send it. On a microcontroller that parsing is usually written
in C and often runs with no memory protection set up to catch a stray write,
so a single out-of-bounds read or write in the network stack can crash the
device or let an attacker change its behaviour.

The motivation for this project is hardware cryptographic reverse firewalls.
A reverse firewall sits between a device and the network and checks or
rewrites the device's traffic, so that even a compromised device cannot leak
secrets through it ([Mironov and Stephens-Davidowitz, EUROCRYPT 2015](https://eprint.iacr.org/2014/758)).
A hardware implementation needs Cortex-M firmware that parses untrusted
network input, which is exactly the job of an embedded TCP/IP stack such as
lwIP. If that parser has a memory-safety bug, the component meant to protect
the host becomes the weak point. Hardening the stack is part of hardening the
firewall.

## lwIP in one page

lwIP (lightweight IP) is an open-source TCP/IP stack written in C for systems
with little memory. It ships in many microcontroller SDKs, among them NXP's
MCUXpresso SDK, whose fork of lwIP this project fuzzes alongside upstream
([project page](https://savannah.nongnu.org/projects/lwip/),
[source mirror](https://github.com/lwip-tcpip/lwip)).

The parts that matter here:

- **Configuration.** Everything is chosen at compile time in `lwipopts.h`:
  which protocols exist, buffer sizes, and whether checksums are verified.
  This project's file is `src/config/lwipopts.h`.
- **NO_SYS mode.** With `NO_SYS=1` lwIP runs without an operating system.
  There are no threads. The application calls lwIP directly through the
  callback ("raw") API and drives the timers itself. The harness uses this
  mode, which keeps every run single-threaded.
- **pbufs.** A packet lives in a `struct pbuf`, or in a chain of them when it
  does not fit in one buffer. Every parser must cope with a header that is
  split across two pbufs, a classic source of bugs, so the harness can split
  an injected frame into a chain on purpose.
- **netif.** Each network interface is a `struct netif` with an `input`
  function, called with every received frame, and output functions, called
  to send. The harness implements two mock Ethernet interfaces whose output
  goes nowhere instead of onto a wire, unless a packet trace is asked for
  (`LWIP_FUZZ_PCAP`, see [harness.md](harness.md)).
- **Timers.** Retransmissions, ARP and neighbour cache expiry, and DHCP and
  DNS retries are all timeouts. In NO_SYS mode the application calls
  `sys_check_timeouts()` to run the ones that are due.

### The receive path

A received Ethernet frame takes this path through the source:

1. `ethernet_input` reads the EtherType and hands the rest of the frame to
   `etharp_input` (ARP), `ip4_input` (IPv4) or `ip6_input` (IPv6). It does not
   check the destination MAC. A real network card drops frames meant for
   other hosts in hardware, so lwIP leaves that job to the card. The harness
   has no such filter. `ethernet_input` only marks broadcast and multicast
   frames, and in this configuration nothing reads those marks (only IPv4
   forwarding would, and it is off), so the destination never changes what
   the stack does with a frame.
2. `ip4_input` checks the header and drops packets that are not addressed to
   one of the interfaces, to a broadcast address or to a joined multicast
   group. The one exception lets DHCP replies reach a client that has no
   address yet. Fragments go to `ip4_reass`, which reassembles them. The
   complete packet goes to `icmp_input`, `igmp_input`, `udp_input` or
   `tcp_input`.
3. `ip6_input` does the same for IPv6, walks the extension headers, and
   reassembles fragments with `ip6_reass`. ICMPv6 goes to `icmp6_input`, which
   hands Neighbor Discovery to `nd6_input` and multicast listener messages to
   `mld6_input`.
4. `udp_input` finds the protocol control block (pcb) bound to the
   destination port and calls its receive callback. Several of lwIP's own
   clients are such callbacks: `dns_recv` for DNS answers, `dhcp_recv` for
   DHCPv4, `dhcp6_recv` for DHCPv6 and `mdns_recv` for multicast DNS.
5. `tcp_input` finds the connection and runs the TCP state machine, and
   `tcp_receive` accepts data and acknowledgements before the application's
   receive callback sees the data.

A fuzzer can only test a function it reaches. Gate 3 checks that the seed
corpus alone, without the boot, reaches every function in this list on every
tree (see [VERIFICATION.md](VERIFICATION.md)).

## Fuzzing and coverage-guided fuzzing

Fuzzing means running a program on a very large number of generated inputs
and watching for failures: crashes, hangs, failed assertions and sanitizer
reports. It finds the inputs a programmer did not think of, which is exactly
where parsers go wrong.

Random bytes rarely get far into a parser, because almost every random input
fails the first length or type check. Coverage-guided fuzzing fixes this with
a feedback loop. The program is compiled with instrumentation that records
which branches each input takes. The fuzzer keeps a corpus of inputs, picks
one, mutates it (flips bits, inserts or deletes bytes, splices two inputs,
inserts dictionary tokens), runs the result, and keeps it only if it reached
code that no earlier input reached. Over millions of iterations the corpus
works its way step by step into deeper code. AFL, libFuzzer and honggfuzz all
work this way at heart ([Google's fuzzing documentation](https://github.com/google/fuzzing)).

## libFuzzer

libFuzzer is the coverage-guided fuzzer that ships with LLVM. It runs inside
the process under test, so no new process is started per input, which makes
it fast ([documentation](https://llvm.org/docs/LibFuzzer.html)). A target
provides one function, which libFuzzer calls with each input:

```c
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
```

An optional `LLVMFuzzerInitialize` runs once at start-up. This harness uses
it to boot lwIP once, before the first input, instead of inside every call.

The features this project uses:

- **Coverage instrumentation.** The library is compiled with
  `-fsanitize=fuzzer-no-link` and the binary linked with `-fsanitize=fuzzer`.
  This adds the branch counters libFuzzer needs and also traces comparison
  instructions: when the code compares input bytes with a constant,
  libFuzzer learns the constant and tries it. Many magic values are found
  this way with no help ([SanitizerCoverage](https://clang.llvm.org/docs/SanitizerCoverage.html)).
- **Dictionaries** (`-dict=`), described below.
- **Corpus merge** (`-merge=1`), which keeps only the inputs that add
  coverage, giving a smaller corpus with the same coverage.
- **Fork mode** (`-fork=N`), which fuzzes in N child processes. Timeouts and
  out-of-memory errors are skipped by default in this mode, but a crash
  still stops the run unless `-ignore_crashes=1` is given. With it, the
  crashing input is saved and the campaign keeps going.
- **Limits.** `-max_len` caps the input size, `-timeout` reports an input
  that runs too long, and `-rss_limit_mb` reports runaway memory use.

## Sanitizers

A crash only happens when a bug corrupts something important. Most memory
errors corrupt nothing visible at once and go unnoticed, so fuzzing without
sanitizers misses most bugs. Sanitizers add checks at compile time that turn
silent errors into immediate, precise reports.

- **AddressSanitizer (ASan)** finds out-of-bounds reads and writes on the
  heap, the stack and globals, use after free, and double free. It surrounds
  each object with poisoned "redzones" and keeps a shadow map of which bytes
  are valid, so the first invalid access stops the program with a report of
  where the memory was allocated and freed
  ([documentation](https://clang.llvm.org/docs/AddressSanitizer.html)). Its
  LeakSanitizer part finds memory that is never freed
  ([documentation](https://clang.llvm.org/docs/LeakSanitizer.html)).
- **UndefinedBehaviorSanitizer (UBSan)** finds operations the C standard
  leaves undefined, such as signed integer overflow, shifts by too much or
  into the sign bit, misaligned pointers and out-of-range values
  ([documentation](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html)).
  The project enables the whole `undefined` group and builds with
  `-fno-sanitize-recover=all`, so the first report stops the run and is
  saved like a crash.
- **MemorySanitizer (MSan)** finds reads of uninitialised memory. Every piece
  of code must be instrumented for it, and it cannot be combined with ASan,
  so the project builds it as a separate, optional variant
  (`scripts/build.sh --msan`)
  ([documentation](https://clang.llvm.org/docs/MemorySanitizer.html)). It is
  feasible here, because lwIP and the harness are plain C that is
  instrumented completely, and Gate 2 replays the seeds and the minimised
  corpus of every tree through it without a report. The campaign and the
  trials use the ASan and UBSan build.
- **lwIP's own assertions.** `LWIP_ASSERT` is enabled and calls `abort()`
  with a tagged message (`src/harness/fuzz_port.c`), so a broken internal
  invariant counts as a crash too.

The fuzzer and the sanitizers run on a Linux x86-64 host, where they stand in
for checks the real microcontroller does not have. On the device the same bug
might corrupt memory silently, which is worse, not better.

## Source-based code coverage

Coverage shows which parts of lwIP the inputs actually executed. It is the
main evidence that a harness reaches the code it claims to test, and it shows
what is still missed.

The project uses LLVM's source-based coverage
([documentation](https://clang.llvm.org/docs/SourceBasedCodeCoverage.html)).
A separate build, `cov_lwip`, is compiled with
`-fprofile-instr-generate -fcoverage-mapping`. Running it writes raw counters
to a `.profraw` file. `llvm-profdata merge` turns raw files into an indexed
`.profdata` file, and `llvm-cov` maps the counters back to source lines,
functions and regions and prints a report or exports JSON. A region is a span
of code that runs as a unit, finer than a line: the two sides of `a && b` are
separate regions.

Coverage has its own build because source-based instrumentation records an
exact count for every region, which the fuzzing build's lighter branch
counters do not, and leaving it out keeps the fuzzing build fast. To guard
against a mistake in the tooling, `tools/check_coverage.py` reads the count of
each required function two independent ways, from the llvm-cov JSON export and
from the raw counters, and requires them to agree.

Because the boot runs once before the first input, a normal coverage run
counts it as well, and the boot alone reaches about a quarter of lwIP's
lines. With `--exclude-boot` the tool writes one profile per input instead
and adds those up, so it counts only what the inputs executed. The project
reports both numbers, and Gate 3 uses the inputs-only one.

## The harness

The harness is the glue that turns a byte string from the fuzzer into network
traffic for lwIP. [harness.md](harness.md) describes it in full. The ideas
behind it:

- **Multi-packet inputs.** One frame rarely gets past a protocol's first
  step, because most protocols are conversations. So one input holds a
  sequence of records, each a time delay and a frame. When a test
  application receives data, it takes its reply from the input as well,
  right after the record that delivered the data. The format follows lwIP's
  own fuzz harness ([test/fuzz](https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz)).
- **Virtual time.** The harness owns the clock. A record's delay moves it
  forward and lwIP's timers run when their time comes, so a whole
  retransmission sequence takes microseconds of real time.
- **Determinism.** The same input must always do the same thing, or a crash
  cannot be reproduced and coverage cannot be trusted. Besides the virtual
  clock, lwIP's random number source (`LWIP_RAND`, which picks ephemeral
  ports, DNS and DHCP transaction ids and MLD delays) is replaced by a fixed
  generator.
- **Snapshot and restore.** lwIP has no function that shuts it down so it can
  start again, and booting it for every input would be slow. The harness
  boots it once, takes a snapshot of every lwIP global variable and every
  heap block lwIP allocated, and after each input puts everything back
  exactly. `tools/check_determinism.py` checks the restore by its effect:
  each seed gives the same coverage profile whatever ran before it, and a
  deliberately broken build that skips the restore fails the check. It
  compares coverage, not every byte of lwIP's memory.

## Corpus and dictionaries

- **Corpus.** The set of inputs the fuzzer keeps and mutates. It starts from
  a seed corpus and grows whenever the fuzzer finds an input that reaches new
  code. A good seed corpus saves the fuzzer from rediscovering the basics:
  each seed is a valid conversation that already gets deep into one protocol,
  so mutations start from there.
- **How the seeds are made.** A valid conversation depends on values lwIP
  chooses at run time, such as its TCP initial sequence number, its ephemeral
  ports and its DNS and DHCP transaction ids. So `tools/gen_seeds.py` builds
  each seed by probing: it runs the partial conversation through the harness
  with a packet capture, reads what lwIP sent, and writes the next frame the
  way a real peer would. It builds packets with
  [scapy](https://scapy.net/), a Python library for crafting and dissecting
  packets, and `tools/check_seeds.py` reads every seed back and confirms that
  scapy dissects it into the intended layers.
- **Checksums.** The fuzzing configuration turns off lwIP's checksum
  verification for IPv4, UDP, TCP, ICMP and ICMPv6, as lwIP's own fuzz harness
  does, so that mutated packets are not all thrown away at the first checksum
  test. IGMP always verifies its checksum, so the IGMP seed carries a valid
  one. The flip side is that a crash only counts as reachable on a real
  device once it reproduces with correct checksums.
- **Dictionary.** A libFuzzer dictionary is a list of byte strings the
  mutator may insert into inputs. It supplies magic values a mutation would
  rarely produce, such as an EtherType, a port, the DHCP magic cookie or an
  encoded DNS name ([documentation](https://llvm.org/docs/LibFuzzer.html#dictionaries)).
  Comparison tracing already finds many constants on its own, so a dictionary
  is a head start rather than a requirement. `corpus/lwip.dict` takes every
  token from the running harness or from a protocol's wire format, and its
  comments say why each group is there.
- **Minimisation.** After a campaign, `-merge=1` keeps only the inputs that
  add coverage, so the corpus becomes smaller and faster to replay without
  losing coverage.
- **Fault injection and ground truth.** A fuzzer that finds no crash is only
  reassuring if it would have found one. To show that it would, a known
  memory-safety bug is deliberately placed in a copy of a parsing routine, in
  a build that is never shipped, and the fuzzer with AddressSanitizer must
  report it quickly, while the same code without the bug stays silent. This is
  the idea behind the [Magma](https://hexhive.epfl.ch/magma/) benchmark, which
  measures fuzzers by seeding real bugs with checkable triggers. Here it is a
  single off-by-one read in a routine shaped like lwIP's DNS name parsing, run
  by `scripts/selftest.sh`.

## Responsible disclosure

When fuzzing finds a real bug in software that others depend on, publishing
it at once would hand attackers a weapon before users can patch.
Coordinated disclosure is the usual practice: report the bug privately to
the maintainers with what they need to fix it (the affected versions, a
minimal reproducer, the sanitizer report and, if it is obvious, a suggested
fix), agree on a timeline, and publish the details only after a fix is
available ([CERT Guide to Coordinated Vulnerability Disclosure](https://certcc.github.io/CERT-Guide-to-CVD/)).

This project follows that rule strictly. Reproducers and reports for unfixed
issues are kept out of the repository and out of its history. Only after a
fix is public does a short summary go into the `findings/` folder. The
decision to contact the lwIP maintainers or NXP is made by the project owner.

## Further reading

- [libFuzzer documentation](https://llvm.org/docs/LibFuzzer.html)
- [OSS-Fuzz](https://github.com/google/oss-fuzz), Google's continuous fuzzing
  service for open-source projects
- [llvm-cov](https://llvm.org/docs/CommandGuide/llvm-cov.html) and
  [llvm-profdata](https://llvm.org/docs/CommandGuide/llvm-profdata.html)
  command references
- [The NXP MCUXpresso fork of lwIP](https://github.com/nxp-mcuxpresso/lwip)
