# Development log

Each entry records one meaningful step: the goal, what was done and how, why this approach was chosen, the results, the problems and the next step. Read it from top to bottom to follow the whole project. Numbers link to gate runs in [VERIFICATION.md](VERIFICATION.md).

> This log was kept in the private development repository and is copied
> here as it was, with the details of the findings left out while they are
> under coordinated disclosure. Commit hashes and run numbers refer to that
> repository. The minimised corpora under `corpus/min/` and the weekly
> scheduled CI job it mentions are not part of this public copy.

---

## 2026-11-26. Phase 0. Repository skeleton and recon

**Goal.** Set up an empty but well-structured repository, find out whether lwIP is already fuzzed by OSS-Fuzz, pin exact versions of upstream lwIP and of the NXP fork, and decide what to fuzz first.

**What was done.**

1. Created the repository at `/home/user/lwip-fuzzing` on the native Linux disk of the build machine (a cloud container running Ubuntu 24.04 with clang 18, 4 cores and 15 GB of RAM). Created `.agent/` for private working notes, such as the project brief and the private findings. Wrote `.gitignore` so that `.agent/`, `CLAUDE.md`, the fetched third-party trees, build output and raw crash blobs never reach git.
2. Wrote the gate framework. `scripts/lib/common.sh` provides a `check` function that runs one command, prints PASS or FAIL, and keeps the command and the tail of its output. `gate_end` appends all of that, with a UTC timestamp, the host and the commit, to `docs/VERIFICATION.md`. `scripts/gate.sh <N>` runs the checks of one gate. `scripts/verify_all.sh` reruns every gate that has passed before. `scripts/status.sh` prints a one-screen status.
3. Wrote the git hooks (`scripts/hooks/pre-commit` and `scripts/hooks/commit-msg`, installed by `scripts/install-hooks.sh`). The pre-commit hook runs the prose style grep on Markdown, `shellcheck` on shell scripts, `cppcheck` on our own C files, `ruff` on Python, a 5 MB size limit, and a regular-expression secrets scan. The commit-msg hook runs the style grep on the message.
4. OSS-Fuzz recon. Cloned `google/oss-fuzz` sparsely and searched it:

   ```text
   git clone --depth 1 --filter=blob:none --sparse https://github.com/google/oss-fuzz
   ls projects | wc -l                         -> 1412
   ls projects | grep -i lwip                  -> no match
   grep -il lwip projects/*/project.yaml       -> no match
   grep -il lwip projects/*/Dockerfile         -> no match
   ```

   The OSS-Fuzz commit was `3a14bf2b977624aac553c60ba3513a256af60117`.
5. Version recon. `git ls-remote --tags` on `github.com/lwip-tcpip/lwip` shows `STABLE-2_2_1_RELEASE` as the newest release tag (commit `77dcd25a72509eb83f72b033d219b1d40cd8eb95`). The Savannah host returned HTTP 403 through the network proxy of the build machine, so the GitHub repository is used. In 2.2.1 the former contrib repository is part of the main tree under `contrib/`, and the AFL harness is in `test/fuzz/`.
6. NXP fork recon. `github.com/nxp-mcuxpresso/lwip` has a `mcux_main` branch at `d9c988d790882bfa70f1088153a3aeaca59b8257`. `git describe` gives `STABLE-2_2_0_RELEASE-220-gd9c988d7` and `git merge-base` with upstream is exactly the 2.2.1 release commit. `git diff --shortstat` over `src/` gives 93 files changed, 13173 insertions and 1276 deletions. The largest parser changes are in DHCPv6, Neighbor Discovery and MLD.
7. Wrote `third_party/versions.env` (machine-readable pins) and `scripts/fetch_third_party.sh`, which clones each repository, checks out the pinned commit and fails if `HEAD` does not match.
8. Wrote `docs/scope.md` with the decision and the evidence.

**Why this approach.** Fetching third-party code with a pinned script, instead of git submodules, keeps the main history small and makes it trivial to check the pin (`git rev-parse HEAD` against `versions.env`). Gates as scripts, rather than checklists, make every claim reproducible by anyone with a clone.

**Results.** lwIP has no OSS-Fuzz project. The NXP fork adds about 13 thousand lines on top of 2.2.1, and no fuzzing that we know of covers them. This makes the fork the headline target, with upstream as the baseline for differential coverage in Phase 5.

**Problems.** Savannah was unreachable, so the GitHub repository is used. The build machine cannot create GitHub repositories, so Can created the private repository by hand, and the GitHub App needs access to it before the skeleton can be pushed.

**What it means.** The scope is fixed and the novelty is clear, so the rest of the project can be judged against it.

**Next step.** Push the skeleton once repository access works, then run Gate 0.

---

## 2026-11-26. Phase 0. Gate 0 and the link checker

**Goal.** Push the skeleton and pass Gate 0.

**What was done.** Can created the private repository `can-yazicioglu/lwip-fuzzing` and gave the build machine push access to it. The skeleton was pushed to `main`. The first Gate 0 run failed on three checks, and that run is kept in VERIFICATION.md as it happened. Two of the failures were real (no remote yet). The third showed that the build machine's egress proxy answers HTTP 403 for github.com web pages while still allowing git. So a plain `curl` cannot tell a broken link from a blocked one.

To fix that honestly, `scripts/check_links.sh` checks GitHub links through git. For a repository link it runs `git ls-remote`. For a `tree` or `blob` link it makes a blobless, no-checkout clone of that ref and runs `git ls-tree` on the path. This proves the same thing a browser would, namely that the repository, the ref and the path exist. The checker was tested on a deliberately broken path and a non-existent repository, and it reported both as FAIL. Other links still go through `curl`.

The "repository is not public" check reads the `private` field from the GitHub API (200 with `"private": true` passes, and an anonymous 404 also passes).

**Results.** Gate 0 passed on the second run (see the second Gate 0 entry in VERIFICATION.md).

**Next step.** Phase 1, the toolchain check and a hello-world libFuzzer target.

---

## 2026-11-26. Phase 1. Toolchain

**Goal.** Make sure every tool the project depends on is present and that clang, libFuzzer and AddressSanitizer work together before any real code depends on them.

**What was done.**

1. Checked each tool with its own version flag. `shellcheck` and `cppcheck` were missing and were installed with apt. A first attempt to build a libFuzzer target would have failed: Ubuntu 24.04 ships clang 18 without the compiler-rt runtime archives (`/usr/lib/llvm-18/lib/clang/18/lib/linux` did not exist). They come from the separate package `libclang-rt-18-dev`, which was then installed.
2. Wrote `scripts/setup_env.sh`. It installs the apt packages (including `libclang-rt-18-dev`, so nobody hits the same problem) and creates a project-local Python virtual environment from `tools/requirements.txt` (scapy, matplotlib and ruff, pinned).
3. Wrote `scripts/env_report.sh`, which regenerates [environment.md](environment.md) and fails if any tool is missing.
4. Wrote `tests/toolchain/hello_fuzzer.c`, a tiny target that checksums its input and branches on the first two bytes. The first version returned `sum & 0`, and the optimiser deleted the whole loop, so libFuzzer saw a coverage of 1 that never changed. Writing the result to a `volatile` global fixed that, and coverage then rose from 3 to 7 edges in 10 seconds.

**Why.** Gate 1 requires coverage to rise, not only a clean exit. A target that the optimiser has emptied runs cleanly too, but it proves nothing about coverage feedback.

**Results.** Gate 1 passed. See the Gate 1 entry in VERIFICATION.md for the tool versions and the hello-world run.

**Next step.** Phase 2, the baseline lwIP harness.

## 2026-11-26. Phase 2. Isolation by snapshot and restore

**Goal.** Run many fuzz inputs in one long-lived process, each starting from the same lwIP state, without re-initialising the whole stack per input (slow) and without state leaking between inputs (false crashes and irreproducible coverage).

**What was done.** The harness boots lwIP once, takes a snapshot of its entire state, and restores that snapshot after every input. The snapshot has two parts.

1. Global state. Every lwIP source file and the harness state file are compiled with a forced `-include` of `src/config/fuzz_sections.h`, which is one `#pragma clang section bss="lwip_bss" data="lwip_data"`. That collects all of lwIP's globals into two named linker sections. The linker then provides `__start_lwip_bss` and the matching symbols, and the snapshot copies the two sections out and back with a raw byte loop. The copy loop carries `__attribute__((no_sanitize("address","alignment")))` and uses a `volatile` pointer, so AddressSanitizer does not object to copying across the redzones between globals.

2. Heap state. All lwIP allocation is routed through the harness (`MEM_CUSTOM_ALLOCATOR` plus `MEMP_MEM_MALLOC` in `lwipopts.h`). The allocator records every block in an out-of-band open-addressed hash table that stores the pointers XOR-masked, so LeakSanitizer never sees them as live references. Blocks allocated before the snapshot are "init" blocks, and after it they are "iteration" blocks. On restore, iteration blocks are freed for real, and init blocks are restored to their snapshot contents. An init block freed by lwIP during an input is poisoned (manual ASan poisoning) instead of being handed back to the C allocator, then unpoisoned and restored, so a use-after-free inside an input is still caught while the block comes back for the next input.

**Why this way.** Re-initialising lwIP per input was measured to be far slower, and lwIP has no teardown entry point that frees everything, so leaks would accumulate. A fork-per-input server avoids shared state but costs a fork each time. The snapshot keeps one warm process and still isolates inputs, which the determinism check later proved exactly.

**Results.** In the upstream build the `lwip_bss` section is about 8 KB and `lwip_data` about 300 bytes. Determinism is verified below.

**Next step.** The receive path and the application set.

## 2026-11-26. Phase 2. The harness and three trees

**Goal.** Feed fuzz bytes into lwIP exactly where a real driver does, reach the protocols in scope, and build the same harness against all three pinned trees.

**What was done.**

1. Wrote `src/harness/fuzz_lwip.c`. It boots two mock Ethernet interfaces, a TCP server and client, a UDP server and client, the DNS client, and the mDNS responder, then runs ten seconds of virtual time so startup traffic settles before the snapshot. The input format (documented in full in [harness.md](harness.md)) is the record layout of lwIP's own AFL harness in multi-packet-with-time mode, so inputs are portable between the two. Received frames become exact-size `PBUF_REF` custom pbufs, so a one-byte overread hits a redzone. The pbuf chain layout field lets one frame arrive split at awkward header boundaries, which exercises parsers that assume a header is contiguous.
2. Tuned `src/config/lwipopts.h` for `NO_SYS=1`, enabling the protocols in scope and turning off inbound checksum verification (`CHECKSUM_CHECK_*`), without which almost every mutated packet is dropped at the first checksum and coverage stays shallow. Every option was checked against the pinned source with `scripts/check_lwipopts.sh`, which fails if any `#define` names an option none of the trees knows.
3. Wrote `CMakeLists.txt` and `scripts/build.sh`, which configure and build each tree into its own directory. Four variants build per tree: the libFuzzer plus ASan and UBSan fuzzer, a standalone replayer for reproducing and coverage, a coverage build with source-based coverage and no sanitizers, and, on request, a MemorySanitizer fuzzer and the deliberately broken selftest variants.

**Problems.** UndefinedBehaviorSanitizer reported undefined behaviour in lwIP that triage found to be no memory-safety issue. It is handled with a documented entry in `src/config/ubsan_ignorelist.txt` that turns off exactly one check in exactly one function and leaves every other check on everywhere. The reports surfaced during this phase are being triaged privately under `.agent/private-findings/` (git-ignored) and nothing about an unfixed issue is written to the git history, following the project disclosure rule. A disclosure decision will be brought to Can.

**Results.** All three trees build with zero warnings in the project's own code (which is compiled with `-Wall -Wextra -Werror`). A 60-second run reaches thousands of executions per second with coverage still climbing.

**Next step.** Prove the inputs reach deep code and that the isolation is exact.

## 2026-11-26. Phase 2. Seeds that learn, coverage and determinism

**Goal.** Build the tooling Gate 2 needs: inputs that reach each protocol, a two-way coverage proof, and a determinism check, all three driven from scripts.

**What was done.**

1. `tools/gen_seeds.py` writes a seed corpus of short, valid conversations (ARP, ICMP echo, a full TCP server session and a full TCP client session, UDP to the server and to the client, DNS answers, ICMPv6 echo with Neighbor Discovery). Values lwIP chooses at run time, such as TCP initial sequence numbers, local ports and DNS transaction ids, cannot be hard-coded, so the generator runs each partial seed through the harness with a packet trace, reads what lwIP sent, and writes the next frame the way a real peer would. The harness is deterministic, so a learned value stays valid on replay. A seed is generated once per tree and shared when the trees agree. The DNS seed differs only because the trees pick different query ports and transaction ids, so it is written twice. Every file is described in `corpus/seed-manifest.json`.
2. `tools/check_coverage.py` runs the coverage build over the seeds and reads the execution count of each required function two independent ways, from the llvm-cov JSON export and from the raw counters read with llvm-profdata, and fails if the two disagree or any count is zero. The line and function totals are also computed twice, from the summed per-file JSON and from the TOTAL row of `llvm-cov report`.
3. `tools/check_determinism.py` runs the coverage build with one profile per input on the sequence `x1..xn xn..x1`, twice, in two processes, so each input runs four times and follows two different predecessors. All four profiles of an input must match counter for counter. Two sanity checks stop it passing vacuously: every input must show frames reaching `ethernet_input`, and the inputs must not all give the same profile. A deliberately broken build that skips the restore (`-DFUZZ_SELFTEST`) must make this check fail, and the gate confirms it does.

**Problems.** The first determinism run failed on the very first input. The cause was the LLVM profile runtime appending once more at process exit to the last per-input file, so the final input looked different from its earlier runs. The standalone replayer now switches the profile file name to a throwaway `exit.profraw` after the last input, which fixed it. This is exactly the kind of harness artifact the determinism check is meant to catch, so it was reassuring that it caught one.

**Results.** On every tree all required functions (`ethernet_input`, `etharp_input`, `ip4_input`, `icmp_input`, `tcp_input`, `tcp_receive`, `udp_input`, `dns_recv`, `dns_correct_response`, `ip6_input`, `icmp6_input`, `nd6_input`) are hit, with the two counts agreeing. Line coverage, counting the boot as well, is about 37 percent on each tree. (Corrected in Phase 3: this sentence first said "from the seeds alone", but the figure includes the boot, see the second Phase 3 entry.) Every seed gives identical coverage in all four positions, and the broken build is rejected. The numbers are in the Gate 2 entry of VERIFICATION.md.

## 2026-11-26. Phase 2. Running as a normal user and Gate 2

**Goal.** Follow the rule that fuzzers run as a normal user, and pass Gate 2.

**What was done.** The container runs as root, so an unprivileged `fuzz` user was created, the repository handed to it, and every script that launches a fuzzer or harness binary now refuses to run as root (`refuse_root` in `scripts/lib/common.sh`, mirrored in `tools/harnessrun.py`). All builds, fuzz runs and checks run as that user. Gate 2 was added to `scripts/gate.sh` with six checks: a clean build of all trees with zero own-code warnings, every tree's fuzzer replaying the seeds and exiting normally, a 60-second fuzz run on master, the coverage proof, the determinism check, and the negative test that the determinism check rejects a broken harness. The 60-second run uses fork mode with `-ignore_crashes` so that discovering an already-catalogued issue does not make a harness-health check flaky, and any crash found is reported for triage, not treated as a gate failure. A master pin check was also added to Gate 0.

**Results.** Gate 2 passed, all six checks. Gates 0 and 1 still pass. See VERIFICATION.md.

**Next step.** Phase 3: the full seed corpus with a dictionary and the complete harness documentation.
## 2026-11-27. Phase 3. Seed corpus, dictionary and Gate 3

**Goal.** Grow the seed corpus so it reaches every protocol the harness speaks, write a libFuzzer dictionary of the magic values a blind mutation almost never guesses, prove that each seed parses back as the intended packet, and pass Gate 3.

**What was done.**

1. `tools/gen_seeds.py` gained eight more learned seeds, for 17 in total: IPv4 and IPv6 fragment reassembly (a two and a three fragment ICMP echo), an IGMP membership query, an MLD query, an mDNS query, a DHCPv4 lease, and a DHCPv6 exchange behind a Router Advertisement. The same learn-by-probing method as before drives them, so no run-time value is hard-coded. A seed is written once and shared across trees when the trees agree, and twice when they differ, which is why the DNS and the router-advertisement seeds have an upstream-master file and an nxp file. It runs as the `fuzz` user with `python3 tools/gen_seeds.py`.
2. `tools/check_seeds.py` is Gate 3's parse proof. For every seed the manifest describes, it reads the file back, confirms the size and SHA-256, walks the records and replies to check that they start at the recorded offsets and tile the whole file, and re-dissects each frame with scapy into exactly the layers and the summary the manifest recorded.
3. `corpus/lwip.dict` is a libFuzzer dictionary of 126 tokens, each drawn from the running harness or from a protocol's on-wire format: the two interface MACs, the EtherTypes and IP protocol numbers that select a parser, the open ports, the interface, peer and gateway IPv4 addresses, the interface's own IPv6 addresses and the IPv6 multicast groups, the DHCP magic cookie and option codes, the DNS compression pointer and the exact names the harness resolves and serves, and the TCP option kinds. Its comments say why each group is there.
4. Gate 3 in `scripts/gate.sh` has three checks: every seed re-dissects as intended (`check_seeds.py`), the coverage build over the seed corpus alone hits every targeted protocol handler on every tree (`check_coverage.py --exclude-boot`), and the dictionary loads on every tree with no malformed entry (`fuzz_lwip -dict=corpus/lwip.dict -runs=0`). The handler list is Gate 2's set plus `igmp_input`, `mld6_input`, `ip4_reass`, `ip6_reass`, `dhcp_recv`, `dhcp6_recv` and `mdns_recv`, each confirmed to exist at the same path in all three trees.

**Why this way.** Reading each seed back with scapy does not depend on how the generator built it, so it catches a generator that writes bytes other than the packet it meant to write. The dictionary takes its values from this harness rather than from a generic network dictionary, because the magic values that gate lwIP's parsers here are the harness's own addresses, ports and names. The DHCPv6 client pcb is already bound at boot by `dhcp6_enable`, so the router-advertisement seed answers port 546 directly rather than driving the whole advertise-and-solicit exchange inside the snapshot window.

**Problems.** Reading a seed back first gave a bare `Raw` layer above Ethernet. scapy only knows that EtherType 0x0800 means IPv4 once the module that defines IPv4 is imported, and the checker imported only Ethernet. It now loads the same layer modules the generator loads, so the dissection bindings match. Two claims in the first version of this work were wrong and were corrected the same day, see the next entry.

**Results.** Gate 3 passed, all three checks, first at 00:19 UTC and again at 00:50 UTC after the corrections in the next entry. All 17 seeds re-dissect into the intended packets. Counting only what the inputs execute, the seeds cover about 36 percent of lwIP's lines and 44 to 45 percent of its functions on each tree. Counting the boot as well, the figures are about 47 percent of lines and 61 percent of functions. The seeds hit every targeted handler, with both counting methods agreeing. The dictionary loads as 126 entries on all three trees. The numbers are in the two Gate 3 entries of VERIFICATION.md.

**What it means.** Phase 4's campaigns start from inputs that already reach every parser in scope, so fuzzing time goes into the parsers themselves rather than into rediscovering valid framing.

## 2026-11-27. Phase 3. Checking the claims, the primer and the FAQ

**Goal.** Write the concept primer (`docs/background.md`) and the FAQ (`docs/FAQ.md`), which the project instructions ask to keep current and which did not exist yet, and check every claim they make against the source and the tools.

**What was done.**

**The Ethernet destination.** The receive-path section of the primer raised a question about the dictionary's first version, which said a unicast frame is dropped unless it carries one of the harness MACs. That is not true for lwIP. In none of the three trees does `ethernet_input` compare the destination with the interface's address, because a real network card filters in hardware. It only marks broadcast and multicast frames, and the only code that reads those marks is `ip4_canforward`, which is compiled only with `IP_FORWARD`, and that is 0. So in this configuration the Ethernet destination never changes what the stack does. The MACs still matter inside protocols, and each remaining MAC token now has a checked reason: `dhcp_recv` drops a reply whose client hardware address is not the interface's MAC, address conflict detection compares the sender of each ARP message with the interface's own MAC (it is compiled in because `LWIP_DHCP_DOES_ACD_CHECK` and `LWIP_AUTOIP` are set), and the NXP fork's stateful DHCPv6 client builds its client identifier from the MAC. Four tokens that cannot change anything were removed: the peer MAC, the broadcast address and the two multicast prefixes. Three that were missing were added: the "fz" interface's own link-local address, its interface identifier and its solicited-node group. They are fixed because they derive from the MAC, they decide whether `ip6_input` accepts a packet, and the seed manifest confirms the address. The dictionary went from 127 to 126 tokens. A consequence for triage: since lwIP ignores the destination, a crashing input also crashes with its destination rewritten to the interface's MAC, and triage does that before calling a crash reachable.

**The boot in the coverage numbers.** The coverage section raised a second question: does the coverage count include the boot? It did. `check_coverage.py` ran the coverage build once over all inputs, so its profile held the boot as well. A separate measurement on all three trees split the coverage three ways, using the per-input profiles, which leave the boot out:

| Tree | Boot only, lines | Seeds only, lines and functions | Both, lines and functions |
|------|-----------------:|--------------------------------:|--------------------------:|
| upstream | 25.34% | 36.48%, 44.19% | 47.30%, 60.83% |
| master | 25.25% | 36.51%, 44.48% | 47.29%, 61.03% |
| nxp | 24.68% | 35.93%, 45.25% | 46.68%, 61.19% |

The boot-only column comes from running `build/<tree>/cov_lwip` with no input files and `LLVM_PROFILE_FILE` pointing at a new file, then `llvm-profdata merge` and `llvm-cov export`. The other two columns come from `tools/check_coverage.py` with and without `--exclude-boot`. The boot alone reaches none of the 19 gated handlers, and the seeds reach all of them without the boot, so Gates 2 and 3 were right in substance. But the figures reported as "from the seeds alone", about 47 percent in the first version of this work and about 37 percent in the Gate 2 entry, included the boot. `check_coverage.py` now has `--exclude-boot`, which runs the build with one profile per input and adds those profiles up, and both of its counting methods accept several profiles. Gate 3 uses it, so it now measures what its definition says, "the seed corpus alone". The default is unchanged, so Gate 2 still runs as it was logged. The wrong sentences in this log were corrected in place. The message of commit `9d931fc` still carries the wrong figure, since pushed history is not rewritten.

**The primer and the FAQ.** `docs/background.md` explains every concept the project uses, from the motivation and lwIP's receive path through libFuzzer, the sanitizers and source-based coverage to the corpus, the dictionary and coordinated disclosure. `docs/FAQ.md` answers the hard questions, including the limitations and how the harness relates to rehosting tools such as EmbedFuzz. The source-level claims were checked against the pinned trees: checksum verification is off for IPv4, UDP, TCP, ICMP and ICMPv6, exactly as in lwIP's own fuzz harness, while IGMP always checks its checksum. `LWIP_ASSERT` ends in `abort()`. Of lwIP's applications only mDNS is compiled. The NXP fork's HTTP server needs the socket API and FreeRTOS, so a NO_SYS harness cannot run it. The libFuzzer flag behaviour was checked against the installed version's `-help=1`: in fork mode, timeouts and out-of-memory errors are ignored by default but crashes are not. The EmbedFuzz description follows the abstract of its paper.

**Links.** The GitHub links pass `scripts/check_links.sh`. Every other link fails there, because this cloud container's network policy refuses them: the proxy answers 403 to the tunnel request for llvm.org, clang.llvm.org, arxiv.org and the rest. So the checker cannot verify them here. They were confirmed instead with a web search on 2026-11-27, which returned each exact URL, and they must still pass `check_links.sh` on a machine with open network access, such as the CI planned for Phase 6.

**Why this way.** A reader trusts the dictionary's comments and the coverage numbers, so wrong ones had to be corrected rather than left for a later phase. A gate that measures something other than its definition would pass for the wrong reason the day the boot starts to reach a handler. The boot split was measured independently before the tool was changed, so the tool's new numbers could be checked against it.

**Results.** Gate 3 passed again at commit `3811ab1`, with the corrected dictionary and the boot excluded (see VERIFICATION.md). The tool's default mode still reports 47.30 percent of lines for upstream and the new mode reports 36.48 percent, the same as the independent measurement to the line. `check_determinism.py`, which uses the changed profile helper too, still passes.

**What it means.** The two coverage numbers now say what they measure, and Gate 3 cannot pass on the strength of the boot. The FAQ lists the limitations a crash report has to account for: no checksum verification, no network card address filter, a 64-bit host instead of a 32-bit target, and malloc in place of lwIP's own allocators. Phase 4 triage must therefore confirm every crash with correct checksums and the interface's MAC as the destination before calling it reachable.

**Next step.** Phase 4: run each harness for a bounded budget, minimise the corpus with `-merge=1`, produce the llvm-cov report with both coverage numbers, triage any crash under the rules above, and add the fault-injection self-test. Before the first run longer than ten minutes, ask Can where long runs should go.

## 2026-11-27. Phase 4. Run, minimise, measure, and the self-test

**Goal.** Run each harness for a bounded budget, minimise the corpus without
losing coverage, produce the llvm-cov reports with both coverage numbers and a
committed per-file table, add the fault-injection self-test that shows the
fuzzer and the sanitizer catch a planted bug, triage every crash privately
under the disclosure rule, and pass Gate 4.

**What was done.**

1. `scripts/fuzz.sh` runs a bounded libFuzzer campaign on one or more trees.
   It fuzzes in fork mode (`-fork=N`), scaled to the CPU count, in the
   background as the `fuzz` user, with `-dict=corpus/lwip.dict`,
   `-ignore_crashes=1` (so that a crash, if there is one, does not end the
   run), and `-max_len`, `-timeout` and `-rss_limit_mb` checked against the
   installed libFuzzer's `-help=1`. Every flag was confirmed before use. A watchdog
   stops a tree early if the disk runs low, the output grows past a cap, or a
   STOP file appears, and a once-a-minute heartbeat records progress so that a
   machine that slept shows as a gap rather than as work. The run fuzzes a
   private copy of the binary, so rebuilding `build/` during a campaign cannot
   change the code under test halfway through. Everything is written under
   `out/fuzz/NAME/` (git-ignored). After each tree the corpus is replayed to
   measure its final coverage exactly (see point 2). `tools/fuzzlog.py summary`
   reports each number two ways where it can, the speed from libFuzzer's own
   line and from the wall clock, the corpus from the status line and from the
   files on disk, and `tools/fuzzlog.py public` writes the committable subset,
   which drops every crash count, artifact count and exit status so the
   committed per-tree statistics have the same shape whatever a tree found.
2. Coverage is measured as exact sets, not as libFuzzer's summary numbers,
   which do not compare (see Problems). `tools/corpus_coverage.py` runs
   `fuzz_lwip -merge=1` with a control file, which lists for every input the
   edges and features it reached first, and reads back the union: the edges
   and the edge-count features are the corpus's code coverage, and the
   stack-depth feature is reported but never compared. `scripts/minimize.sh`
   uses it to merge the seeds, the previous `corpus/min/<tree>` and the
   campaign's new inputs into a new `corpus/min/<tree>`, and replaces the
   committed corpus only when the merge keeps every edge and edge-count
   feature of the full set. It writes a record, and `tools/corpus_coverage.py
   verify` re-checks that record and the committed corpus from scratch.
   `corpus/min/` and the records under `docs/fuzz-stats/` are committed.
3. `scripts/coverage.sh` and `tools/coverage_report.py` replay a corpus
   through the separate llvm-cov coverage build and produce the HTML report,
   the text report, `docs/coverage.md` (a committed per-file table with real
   percentages), and both headline totals, each labelled: the inputs-only
   number (boot excluded) and boot plus inputs. Every total is computed twice,
   from the JSON export and from the `report` TOTAL row, and the two must
   agree. The HTML for at least one file was opened and shown to mark executed
   and never-run lines.
4. `scripts/selftest.sh` is the fault-injection ground truth. It builds two
   libFuzzer plus AddressSanitizer targets from one self-contained source,
   `src/harness/selftest_dns.c`, a routine shaped like lwIP's DNS name parsing
   (a walk over length-prefixed labels, compressed names rejected). One copy
   has a single deliberate off-by-one read, the other does not. The fuzzer
   must report a heap-buffer-overflow in the faulty copy fast and find nothing
   in the clean copy. The real lwIP source is untouched and the targets are
   built only with `-DFUZZ_SELFTEST=ON`.
5. `tools/triage.py` groups a campaign's crash, timeout and out-of-memory
   files by root cause (the kind of sanitizer report and the first three lwIP
   stack frames, so addresses and harness frames do not split one cause into
   many), then takes the smallest file of each group, minimises it, and
   replays it twice on a fresh build: the reproduce-twice rule. Everything it
   writes stays in the git-ignored `.agent/private-findings/`.
6. `gate_4` in `scripts/gate.sh` checks five durable invariants: the
   campaign's statistics are logged for every tree, the committed minimised
   corpus loses no coverage and is minimal (its record re-verifies and the
   corpus measures to exactly the recorded edge and edge-count feature sets),
   every crash the campaign found reproduces twice on a fresh build, the
   coverage report regenerates and its HTML marks covered and uncovered lines,
   and the self-test passes. The coverage and corpus checks re-run from the
   committed tree. The crash check runs from the private triage record where
   it is present, and in a bare clone, where no crash data is committed by
   design, it says so rather than failing.

**Why this way.** Fork mode keeps a campaign going past a crash, so that one
crash does not end a run that still has the rest of the code to explore.
Copying the binary and logging its checksum makes a long run reproducible
even if someone rebuilds meanwhile. Measuring coverage as exact edge sets, rather than trusting
libFuzzer's `cov` and `ft` columns, is what lets the minimisation gate mean
what it says. The self-test follows the Magma benchmark's ground-truth idea: a
real injected bug with a checkable trigger, so that a later "no crash found"
from the harness means something. The committed statistics and records carry
no crash information, so publishing them never hints at an unfixed bug.

**Problems.**
- A first short campaign exposed that libFuzzer's own coverage numbers cannot
  show that two corpora cover the same code, which the minimisation gate
  needs. Two separate causes. First, the harness tracks lwIP's heap blocks in
  a hash table keyed by the block's address, and how far a lookup probes
  depends on the addresses malloc returns, which differ between processes, so the
  same input reported different edge hit counts, and on two trees even
  different edges, from one run to the next. The four hash functions are now
  excluded from the fuzzer's coverage feedback with `no_sanitize("coverage")`
  and `noinline`, and AddressSanitizer still checks them. Second, libFuzzer's `ft`
  column includes a stack-depth feature, on by default with `-fsanitize=
  fuzzer`, which moves with the random alignment of the stack: one input gave
  it in three of eight fresh processes and not in the other five, and always
  with address randomisation turned off. And the fork-mode `cov` column is not
  an edge count at all, it starts from the seed corpus's feature count. So
  coverage is now compared as the exact sets of edges and edge-count features
  from a merge control file, with the stack-depth feature set aside. After the
  hash-table fix, four merges of the same inputs gave identical edge and
  edge-count feature sets.
- A short test run also surfaced a new UBSan report that ended almost every
  fork-mode job within seconds. It was triaged as no memory-safety issue and
  suppressed for one function in the ignorelist, so campaigns run. It is
  under coordinated disclosure with the project's other findings, and the
  details will be published with them.
- The self-test's injected read was at first optimised away at `-O1`, because
  the value it produced was unused, so AddressSanitizer saw no access. Folding
  each label byte into a `volatile` sink made the reads a real side effect,
  and the faulty target then crashes within seconds while the clean one runs
  tens of millions of times in silence.
- The machine this session runs on restarted mid-campaign and killed the
  background fuzzer. The files survived, the process did not. The campaign was
  relaunched from the committed seeds, and the handoff now records that a
  restart wakes this session and that `scripts/status.sh` shows what is still
  running.

**Results.** Each tree was fuzzed for eight minutes with four jobs from the
seed corpus. The budget is short because the shared cloud machine restarts
often and a longer run did not finish, and Phase 5's comparisons will use
equal, longer budgets with repeated trials. The runs reached 8.2 to 12.9
million executions per tree at 17 to 27 thousand executions a second across
the four jobs. Replaying each run's whole corpus gave an exact 2,773 edges and
9,875 edge-count features on upstream master, 2,728 and 8,803 on 2.2.1, and
2,964 and 9,882 on the NXP fork. Minimisation cut each corpus by about a
quarter, from 1,445 to 1,082 files on 2.2.1 for example, with every edge and
edge-count feature kept. Over the minimised corpus llvm-cov reports about 54
percent of lines with the boot excluded and about 62 percent with it, on every
tree, up from 36 and 47 percent for the 17 seeds alone at Gate 3.

The self-test caught the injected overread in under a second and the clean
build fuzzed for its whole 30 second budget with no report. Gate 4 passed, all
five checks (see VERIFICATION.md).

**Crash handling.** Crash files are triaged under the Phase 4 rules
(recompute checksums, set the destination to the interface MAC, reproduce
twice on fresh separate builds) entirely in `.agent/private-findings/`, which
is git-ignored. `tools/triage.py` groups the saved files by root cause,
minimises one input for each and replays it twice on a fresh build, and
Gate 4 checks that each one reproduces. Each root cause is mapped privately
to whether a fix exists upstream. Nothing about an unfixed issue is in this
repository.

**What it means.** The harness now has a measured coverage baseline per tree,
a minimised corpus that provably keeps that coverage, reproducible campaign
tooling that survives a closed terminal, a new chat or a machine restart, and
a self-test that makes "no crash found" meaningful. Phase 5 can build the
differential-coverage and packaging work on top of this, with the statistical
rigour Klees et al. ask for.

**Next step.** Phase 5: differential coverage across the trees with equal
budgets and at least three trials, OSS-Fuzz-style packaging with a Dockerfile,
an optional structure-aware mutator measured honestly, and the threat-model
framing in the README.

## 2026-11-27. Phase 5. Packaging, CI, fair trials, differential coverage and a structure-aware mutator

**Goal.** Make the harness reproducible anywhere and the comparisons
trustworthy: package it the OSS-Fuzz way in a Docker image, run it in CI with
a scheduled fuzz job, compare the three trees with repeated trials under
equal budgets, report which of NXP's own changes the inputs reach, add one
structure-aware mutator and measure it honestly, frame the threat model in
the README, and pass Gate 5.

**What was done.**

1. **Docker packaging.** `oss-fuzz/Dockerfile` starts from Ubuntu 24.04,
   pinned by digest, and installs clang 18.1.3, the toolchain every number in
   the docs was measured with, instead of using the OSS-Fuzz base image. It
   installs the pinned Python tools into `.venv`, creates an unprivileged
   `fuzz` user with uid 1000, and runs `oss-fuzz/build.sh`, which fetches the
   pinned trees, builds all three with the project's own `scripts/build.sh`
   and copies each fuzzer, the seeds and the dictionary into `$OUT` in the
   OSS-Fuzz layout. `.dockerignore` keeps `.agent/`, `.git`, build output and
   the fetched trees out of the build context.
   `scripts/docker_build_record.sh` rebuilds the image with `--no-cache` and
   writes a provenance record of the build.
2. **CI.** `.github/workflows/ci.yml` has three jobs. Lint runs shellcheck,
   ruff and cppcheck. Build-and-test builds the image from scratch, runs the
   self-test, and fuzzes master briefly with its output filtered, so that no
   crash detail reaches a public log. A weekly scheduled job (Mondays, 04:23
   UTC) fuzzes every tree for a bounded time and uploads only the corpus.
   As Gate 5 asks, the workflow ran on the test branch `phase5-ci` first (run
   46030884336, all three jobs green, the scheduled job started through
   `workflow_dispatch`) and was merged only after that. It has been green on
   main since. A committed record of that run lets Gate 5 check that every
   job passed, that the tested commit is in main's history and that the
   workflow has not changed since.
3. **Repeated trials.** `scripts/trials.sh` runs N independent trials. Each
   trial fuzzes every tree for the same budget from the seed corpus alone,
   with a fresh libFuzzer seed. `tools/trial_stats.py` reports the median,
   mean, standard deviation and range of each tree's exact edge count,
   measures every trial again from its corpus with `--recompute`, and checks
   from each run's own public statistics that the trials were fair: one
   budget and job count, the same seed corpus, a different libFuzzer seed
   per trial, no early stop, one fuzzer build, and no heartbeat gap above
   150 seconds. That last check matters because libFuzzer's time budget is
   wall-clock time, so a laptop that sleeps during a run fuzzes for less than
   its budget.
4. **The figure.** `tools/plot_coverage.py` draws one panel per tree with the
   median of the trials as a line and the range from the lowest to the
   highest trial as a band, in a light and a dark version. Each panel has its
   own y axis, because each tree is a different program and its edges are
   counted in its own binary.
5. **Differential coverage.** `tools/diff_coverage.py` takes NXP's own changes
   to be exactly `git diff` from the fork's merge base with upstream master
   (`3d896ba0`, now pinned in `third_party/versions.env`) to the pinned NXP
   commit, under `src/`. It measures which changed lines and functions the
   inputs reach, with the boot excluded, through the coverage build, and
   reports them by area and by file, next to the same files in the two
   upstream trees. Changed files the harness does not compile are listed
   separately. Every number is read two ways that must agree, the lines from
   llvm-cov's LCOV export and from `llvm-cov show`, the functions from the
   LCOV export and from the JSON export, and every trial is also measured on
   its own, so the report gives the median and range over the trials next to
   the merged corpus. `--check` recomputes a committed report.
6. **The structure-aware option.** lwIP verifies the IGMP checksum
   unconditionally, unlike the other checksums, which the configuration
   turns off. A mutation inside an IGMP message therefore almost always gets
   the message dropped before the code behind the check runs, and libFuzzer
   cannot learn its way past a test that depends on every byte.
   `fuzz_lwip_igmp` is the same fuzz target plus a libFuzzer custom mutator
   (`src/harness/mutator_igmp.c`). libFuzzer mutates as usual, then in seven
   mutations out of eight the mutator walks the input the way the harness
   reads it and rewrites the checksum of every IGMP message over exactly the
   bytes `igmp_input` checks. `tools/check_mutator.py` tests that model with
   lwIP as the oracle: IGMP queries of three shapes, each in all 16 pbuf
   chain layouts, stale and repaired, replayed through the coverage build,
   plus a sanitizer stress test of the repair on its own.
   `tools/compare_trials.py` compares two trial sets of one tree through the
   same coverage build, every number two ways, with an exact two-sided
   Mann-Whitney U test and the Vargha-Delaney A12 effect size, and claims an
   improvement only when p < 0.05 and A12 > 0.5.
7. **The README** now exists, with the threat model the phase asks for: the
   motivating device is an inline firewall that parses attacker-controlled
   frames next to its secret keys, so a memory-safety bug in its network
   stack is a security bug in the device.

**Why this way.** A container pinned to the exact toolchain makes every
number in the docs reproducible on any machine with docker, and following
the OSS-Fuzz layout means the harness could be upstreamed without changes.
Verifying fairness from each run's own statistics turns "equal budgets" from
an assumption into a checked fact. Measuring both arms of the mutator
comparison through one coverage build makes them comparable whichever fuzzer
produced the corpus. Keeping one mutation in eight unrepaired keeps
`igmp_input`'s rejection path, real code a device runs, reachable.

**Problems.**
- The Docker build failed three times before it worked, each time for a
  reason worth knowing. Ubuntu 24.04's base image already has a user at uid
  1000 (`ubuntu`), so creating `fuzz` with that uid failed until the old user
  was removed. `WORKDIR` created the project directory as root, so the `fuzz`
  user could not create `build/` in it. And `.dockerignore` excluded all of
  `third_party/`, including the tracked `versions.env` the fetch script
  reads. The build is also bounded to six compile jobs so that it does not
  exhaust memory on a laptop that is running other applications.
- The laptop's Docker has no BuildKit, and the legacy builder rejects
  `--progress`, so the first run of `docker_build_record.sh` stopped at
  once. The flag was never needed, because the log goes to a file, where
  BuildKit writes plain text anyway.
- The container has Python 3.12, whose argparse rejects positional arguments
  after options, which 3.13 accepts. The tools now use
  `parse_intermixed_args`, and `fuzz.sh` passes the corpora first. The
  container also has no `.git`, so the tools fall back to a `SOURCE_COMMIT`
  variable for their provenance line.
- This cloud container has no docker daemon and its network proxy refuses
  most hosts, so the image builds and the long runs happened on Can's laptop
  (through a remote session, as his normal user) and in GitHub's CI. The
  proxy also refuses to delete branches, so the finished review branches stay
  on GitHub until they are deleted from the laptop or the web page.
- The first coverage figure drew all three trees on one axis. Edges are
  counted per binary, so that invited a comparison the numbers cannot
  support. It became one panel per tree.
- libFuzzer turns its length control off when a binary has a custom
  mutator, unless `-len_control` is given. `fuzz.sh` now passes
  `-len_control=100`, the default, for every build, so the comparison
  changes only the mutator.
- `igmp_input` computes the checksum over `p->len`, the first pbuf only, not
  the whole message. When the harness delivers a frame as a chain, a
  correct checksum over the whole message is therefore wrong in lwIP's eyes.
  The mutator models this exactly, and a deliberately wrong model that sums
  the whole message fails `check_mutator.py` in seven cases.
- A first 20-second test of a mutator that repaired every checksum lost
  `igmp_input`'s rejection path, which the plain fuzzer reaches at once. That
  is why one mutation in eight keeps its checksum.
- The first differential report read its numbers one way only, which Gate 5
  does not allow. Adding the second way showed that llvm-cov has two notions
  of a file's lines. Its per-file line view, behind the LCOV export and
  `llvm-cov show`, counts the lines of a macro definition that ran through
  its expansions. Its function summaries, behind `llvm-cov report` and the
  summaries of the JSON export, do not, so a header full of macros has lines
  in the first and none in the second, and most source files differ by a
  few lines. The report now pairs the LCOV export with `llvm-cov show`, which
  share the line view, and the functions with the JSON export, and says why
  its line counts can be a little higher than those in docs/coverage.md.
- The mutator trials were first started without the CPU pinning of the
  baseline trials. This was noticed within seconds, the partial trial was
  deleted, and the trials were started again on the same six cores as the
  baseline.

**Results.** Each tree was fuzzed in five trials of eight minutes with six
jobs from the 17 seeds, in the Docker image on a laptop, with the container
pinned to the same six performance cores throughout. Every fairness check
held: one budget and job count, the same seed corpus, a distinct libFuzzer
seed in every trial, no early stop, one fuzzer build per tree, and a longest
heartbeat gap of 61 seconds, so no run lost time to a sleeping machine. The
exact edges reached, measured by replaying the seeds and each trial's corpus
with the boot included, had medians of 2,974 on 2.2.1 (2,947 to 3,004), 2,959
on master (2,888 to 3,089) and 3,084 on the NXP fork (3,003 to 3,133). All 15
values came out the same when each trial was measured a second time from its
corpus. The median trial ran 19.4 million executions on 2.2.1, 26.1 million
on master and 20.4 million on the fork.

NXP's own changes touch 75 files under `src/`. The harness compiles 38 of
them, with 1,596 executable lines that NXP added or changed, and the merged
corpora of the fork reach 971 of those lines (60.8 percent) with the boot
excluded, and 63 of the 98 functions NXP added or changed. Most of that code
is NXP's DHCPv6 rewrite (843 lines, 51.6 percent reached), its MLD (359
lines, 76.0 percent) and its Neighbor Discovery (248 lines, 90.7 percent).
The unreached functions include code that only the boot calls, such as
`netif_add`, and the DHCPv6 client's renew, rebind and release paths. Each
trial on its own reaches a median of 871 of those lines (848 to 907) and 60
of the functions (60 to 62). Every one of these numbers was read two ways,
and the two agree.

The image built from scratch with `--no-cache` in 1 min 35 s.

The structure-aware variant ran five trials on master with the budget, jobs
and seed corpus of the plain master trials, and both arms were measured
through the same coverage build. Every mutator trial reached more of
`igmp.c` than any plain trial, 108 to 174 of its 374 lines with a median of
166, against 85 to 90 with a median of 85. That is an exact two-sided
Mann-Whitney p of 0.008, the smallest five trials per arm can give, with an
A12 of 1.0. Over the whole tree the medians were 9,640 and 9,504 of 16,740
lines, with p = 0.55, so the improvement is claimed for `igmp.c` only. The
repair costs little speed: the median mutator trial ran 25.1 million
executions, against 26.1 million for the plain fuzzer.

Gate 5 passed, all eight checks (see VERIFICATION.md).

**What it means.** Every comparison in the project now rests on repeated
trials whose fairness is checked from the runs' own statistics, every number
behind it is computed twice, and the harness builds wherever docker runs.
The differential report turns "the fork is tested" into a map. NXP's
Neighbor Discovery and MLD changes are mostly reached, while about half of
its DHCPv6 client is not, including renew, rebind and release, which is
where the fork most needs a closer look. The IGMP mutator shows how a
single integrity check in front of a parser can hide most of the parser from
a fuzzer, and how a small structure-aware repair, checked against lwIP
itself, opens it up again.

**Next step.** Phase 6: the licence, the final README with the figure and
the results table, the write-up and the talk, and Gate 6.

## 2026-11-27. Phase 6. A repository ready for other people

**Goal.** Make the repository ready to be read and run by someone else: the
layout and the licences, a README that is clear, modest and precise, a
two-page write-up, a three-minute talk, and checks that hold every link and
every number of those three documents to account, and pass Gate 6.

**What was done.**

1. **Licences.** The project's own code, scripts, documentation and corpora
   are under the MIT licence in `LICENSE`. `THIRD_PARTY_NOTICES.md` names the
   BSD 3-Clause licence of lwIP and of NXP's fork, whose sources are fetched
   at build time and not stored here, and the licences of the tools the
   project runs. `findings/README.md` says what that folder will hold, and
   the `.gitignore` keeps build output, fuzzing output and raw crash files
   out.
2. **Crash data out of the committed log.** Two checks printed crash counts,
   and their output is committed in VERIFICATION.md. The fuzz check of Gate 2
   now prints only whether the run ended normally, and the triage check of
   Gate 4 writes its counts and details to a private file and prints one
   line. The nine places in older entries that held a count now read
   `[withheld]`, zeros included, as the header of the log explains, and the
   original lines are kept privately with the triage record.
3. **The README.** It now opens with what the project is and why, keeps the
   threat model, draws one input's path and the whole pipeline from the
   pinned source to the log, and adds the limitations, the
   responsible-disclosure note and the licence to the results, the quick
   start and the credit.
4. **The write-up and the talk.** `docs/writeup.md` tells the project from
   the question to what comes next, cites Klees et al. for the trials and
   names rehosting or on-device fuzzing of the RT1170 firmware as the next
   step. `docs/talk.md` is an eight-slide Marp deck with a speaker note on
   every slide, about three minutes spoken. Marp CLI 4.5.1 exported it to a
   PDF with the notes as annotations, and every slide was looked at.
5. **The figure from committed data.** The coverage figures are drawn from
   heartbeat logs that stay on the laptop. `tools/plot_coverage.py` can now
   save the points it reads, the minutes and libFuzzer's running cov count of
   every heartbeat, and draw the same figure from them. The series was
   written on the laptop, and the figures drawn from it equal the committed
   ones pixel for pixel, in the Docker image there and in this container. A
   new Gate 5 check redraws them and logs the medians the panels end on, so
   the numbers inside the figure are in the log too.
6. **Both fuzzers in the OSS-Fuzz layout.** `oss-fuzz/build.sh` now copies
   `fuzz_lwip_igmp` next to `fuzz_lwip` for every tree. A changed build
   script needs fresh evidence that the image builds, so Gate 5's Docker
   check, where no docker daemon answers, also requires the newest CI run on
   main that built the image with `--no-cache`, at a commit from which only
   documentation has changed since.
7. **The Gate 6 tools.** `tools/check_links.py` checks every link of every
   Markdown file: paths inside the repository against what git tracks,
   anchors against GitHub's heading slugs, GitHub links through git, and
   other links over HTTP. Where this machine gets no answer, it accepts the
   newest successful run of a new Links workflow on main, which checks the
   same links from GitHub's runners and must contain the link.
   `tools/check_numbers.py` looks every number of the README, the write-up
   and the talk up in the newest PASS entry of each gate.
   `tools/check_repo.py` checks the layout, the licences, the whole history
   for secrets, the size of every file in every branch, the parts of the
   three documents, and every committed document and data file for crash
   data.

**Problems and fixes.**

- The style grep over every Markdown file failed on VERIFICATION.md itself:
  a Gate 2 line printed by an old check. That line also gave a crash count,
  so it was withheld with the counts, and the check now prints neither.
- The first draft of the write-up said that the boot alone runs a quarter of
  the stack. That figure is in this devlog's Phase 3 table, not in the
  verification log, so the number check rejected it. The write-up now gives
  the logged figures, 54.28 percent of the development head's lines without
  the boot and 62.10 percent with it.
- The README's figures for NXP's DHCPv6, MLD and Neighbor Discovery lines,
  the 75 files of NXP's diff and the 374 lines of `igmp.c` were in the
  committed reports but not in the log. The Gate 5 checks that recompute
  those reports now print them.
- The first draft of the write-up also gave a reason why the DHCPv6 client's
  renew, rebind and release are not reached. Coverage shows that they are
  not reached, not why, so the reason was removed, and the Phase 5 entry
  above no longer says that fuzzing should aim at them.
- This container has a site-wide matplotlibrc with another font, no hinting
  and a higher resolution, so the same series drew a figure 15 pixels taller
  than the Docker image did. The tool now starts from matplotlib's own
  defaults. Pillow, which writes the PNG, is not pinned and can encode the
  same pixels differently, so the check compares pixels, not bytes.
- The first pixel comparison used Pillow's `ImageChops.difference` and
  `getbbox`, which on an RGBA image looks at the alpha channel only, so a
  changed pixel counted as equal. A test with a one-pixel change caught it
  before it was used, and the check now compares the raw pixel data.
- The talk's style block needs CSS, and CSS separates declarations with
  semicolons. Each rule now holds one declaration, which needs none.
- The commit that added the series, `f684ef2`, carries only the message of
  the matplotlib fix in the same commit, because the series was already
  staged. Pushed history is not rewritten, so this note records it.
- A first Gate 6 run at 20:08:03 UTC passed, but its entry was dropped
  before it was committed, when the wording of the layout check was
  corrected: it called scripts/fetch_third_party.sh part of third_party/.
  The rerun at 20:08:48 UTC is the entry in the log. From now on every
  entry is kept.

**Results.** Gate 5 was run again with its new check and passed all nine
checks. Every number of the README, the write-up and the talk is now in the
newest entry of some gate. Gate 6 passed all nine checks: no dash and no
semicolon in any of the 17 Markdown files, all 72 distinct links resolve,
with the 17 outside GitHub that this container cannot reach checked by the
Links workflow, no secret in 76 commits of history, no file in any branch
above 5 MB, the licences present, every number traceable, the layout and
the parts of the three documents complete, and no crash data in any
committed document or data file.

**What it means.** The repository can be read, built and checked by someone
who was not there: every claim in its three main documents points to a
logged check, and the figure can be redrawn from committed data. What is
left is the owner's part: any disclosure under the policy, the decision on
the withheld counts that older commits of the log still hold, and the
release.

**Next step.** Phase 7: the final audit and the release, with Can.

## 2026-11-27. Phase 7. The final audit

**Goal.** Review the whole repository twice with fresh eyes and fix
everything between the rounds, rerun the pipeline from a fresh clone, see CI
green, and leave the release ready for the owner, whose decision it is.

**What was done.**

1. **Two fresh-eyes reviews.** In each round a reviewer read the whole
   repository cold, and every finding was fixed before the next round. The
   first round found 15. The most important was that two fields of the
   committed fuzz statistics, the number of status lines and the median
   speed of one process, hint at how often fork-mode jobs start again, and
   so at how often a run crashes. Both are now private fields.
   The others were wording that claimed more than a check shows, such as
   "proves the restore is exact" for a check that compares coverage, a scope
   table that named only one of NXP's two diffs, and no mention of the
   AFL++ fuzzing that upstream lwIP added to its own CI on 2026-11-24. The
   second round found 12. The health check of a fuzz run still printed the
   number of jobs and the speed of one job, and five older entries of the
   verification log held them. The check now prints only the speed of the
   whole run, and those lines read `[withheld]`, as the log's header
   explains. A failing check can no longer carry a line that looks like
   crash output into the log, because `check` replaces such lines with a
   placeholder, and the reason a watchdog stopped a run is now private.
   Gate 2 now runs `scripts/check_lwipopts.sh`, which the header of
   `lwipopts.h` already said ran automatically, and the CI lint covers every
   shell script and the C code under `tests/`. The rest was wording.
2. **MemorySanitizer.** Every tree also builds with MemorySanitizer, and a
   new Gate 2 check replays the seeds and the minimised corpus under it with
   no report.
3. **OSS-Fuzz's own builder.** When `LIB_FUZZING_ENGINE` is set,
   `oss-fuzz/build.sh` now builds through CMake's `FUZZ_OSS_FUZZ` mode with
   the compiler, flags and sanitizer that OSS-Fuzz or ClusterFuzzLite
   choose, and `.clusterfuzzlite/` holds the image definition on OSS-Fuzz's
   builder image. OSS-Fuzz's own compile and run steps set
   `vm.mmap_rnd_bits` with sysctl, which needs a privileged container and
   changes a setting of the host's kernel, so they do not run on the laptop.
   A new workflow, `oss-fuzz.yml`, runs them on GitHub's runners instead. It
   builds with AddressSanitizer, UndefinedBehaviorSanitizer and
   MemorySanitizer and for OSS-Fuzz's coverage reports, in OSS-Fuzz's
   builder image, then runs OSS-Fuzz's build checks (`test_all.py` from its
   runner image) on the three sanitizer builds with no broken target
   allowed. It prints only which fuzzers were checked and the verdict. Its
   first run, at `11f43d1`, passed all four jobs.
4. **Gate 7.** It clones `origin/main` afresh, which must be the commit
   being checked, and in the clone fetches the pinned trees, builds every
   tree, runs the self-test, a 60 second smoke fuzz of master, the coverage
   reports of every tree and Gates 0 to 6. It also requires CI to have
   passed on that commit, the newest run of `oss-fuzz.yml` to have passed at
   a commit from which none of the paths it watches has changed, and, since
   the second review, no attribution line in any commit on any branch of
   GitHub. Gate 0 now accepts a public repository once Gate 7 has passed, so
   the gates still pass after the release.
5. **A clean machine.** On the laptop, the README's steps without Docker ran
   in a fresh `ubuntu:24.04` container as a normal user: setup, fetch,
   build, the self-test, a 60 second fuzz of master and the coverage report,
   which gave master's committed 54.28 percent of lines. A from-scratch
   build of the image at `11f43d1` took 1 min 21 s, and its record, which
   the README quotes, replaces the older one.

**Problems and fixes.**

- In a build with OSS-Fuzz's MemorySanitizer flags, MemorySanitizer
  reported that the IGMP mutator read uninitialised memory. libFuzzer itself
  is not instrumented, so the bytes its mutations copy in, such as a
  dictionary entry, keep a shadow that says uninitialised although every
  byte is set.
  The mutator now marks the input as initialised after `LLVMFuzzerMutate`,
  as libFuzzer does before it calls the mutator.
- The first run of the clean-machine steps stopped without an error right
  after `scripts/setup_env.sh`. The steps came from a here-document on
  standard input, and apt read the rest of them. Both apt lines now read
  from `/dev/null`.
- The crash-data check of `tools/check_repo.py` flagged a line of
  `docs/scope.md` on which the word AddressSanitizer and a link to an lwIP
  commit stood close together. The line was reworded.
- The laptop's commit with the new build record carried an attribution
  trailer, which this project's commits do not have. Its file reached main
  in `fb781a7` without it, and Can deleted the branch. That is why the
  commit-msg hook now rejects such lines and Gate 7 looks for them.
- A changed CI workflow needs a new run on a test branch, so the wider lint
  ran first on the branch `phase7-ci`, in run 46076985701, with every job
  including the scheduled fuzz, and its record replaces the one of Phase 5.

**Results.** `scripts/verify_all.sh` passed every gate, 0 to 7, at
`3cb4146` between 22:42 and 22:53 UTC. Gate 7 passed all ten checks. The
fresh clone of `origin/main` was that commit, and none of the 77 commits on
GitHub's two branches carries an attribution line. In the clone every tree
built with zero warnings, the self-test caught the planted bug and stayed
silent on the clean copy, master fuzzed for 60 seconds normally, the
coverage reports of every tree were regenerated, with `docs/coverage.md`
coming out identical to the committed file, and Gates 0 to 6 passed. CI run
46077963187 passed on the commit, and run 46077963151 of the OSS-Fuzz
workflow passed all four builds and OSS-Fuzz's build checks at the same
commit.

**What it means.** Two readers who were not there have been through the
repository, and every claim, number and check they questioned is fixed or
withdrawn. The fuzzers now build in OSS-Fuzz's own image with each of its
sanitizers and pass its build checks, which is what an integration into
OSS-Fuzz or ClusterFuzzLite needs from the build. The release is the
owner's decision, under the responsible disclosure section of the README.

**Next step.** The release, with Can.
