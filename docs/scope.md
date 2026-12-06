# Scope and novelty

This document records what the project fuzzes, why, and the evidence behind each decision. Every claim links to a source that was opened while writing it.

## 1. Is lwIP already fuzzed, by OSS-Fuzz or by its own developers?

Not by OSS-Fuzz. The OSS-Fuzz project list lives in the `projects/` directory of [google/oss-fuzz](https://github.com/google/oss-fuzz/tree/master/projects). On 2026-11-26 a sparse clone of that repository at commit `3a14bf2b977624aac553c60ba3513a256af60117` contained 1412 project directories. None of them is named after lwIP, and a case-insensitive search for `lwip` across every `projects/*/project.yaml` and every `projects/*/Dockerfile` returned zero matches. The exact commands are in the 2026-11-26 Phase 0 entry of [DEVLOG.md](DEVLOG.md).

lwIP does ship its own fuzzing harness, in `test/fuzz/`. In the 2.2.1 release ([test/fuzz at STABLE-2_2_1_RELEASE](https://github.com/lwip-tcpip/lwip/tree/STABLE-2_2_1_RELEASE/test/fuzz)) its README says it is meant for AFL and AFL++, reading one Ethernet frame (or a length-prefixed sequence of frames) from stdin per process run. Its Makefile builds with `afl-gcc` and `-O2` by default. It has no libFuzzer entry point, no sanitizer build and no coverage reporting, and none of the release's GitHub workflows runs it.

The development head changed this in the days before the project pinned it, and the pinned `master` holds all of the following.

- On 2026-11-24 the harness moved to AFL++ persistent mode, which resets lwIP's state between inputs instead of starting a new process for each ([c9c7bbf9](https://github.com/lwip-tcpip/lwip/commit/c9c7bbf951124bea0888f6bbda5428e6e437e432)).
- The same day a GitHub workflow was added that builds the harness and fuzzes its multi-packet target with AFL++ for 180 seconds on every push to `master` and every pull request ([fuzz.yml](https://github.com/lwip-tcpip/lwip/blob/a33328d0ee94ad4d4656dcf80cc60b83cba941e2/.github/workflows/fuzz.yml)). That build uses the Makefile's defaults. Since c9c7bbf9 its compiler is `afl-clang-fast` ([Makefile](https://github.com/lwip-tcpip/lwip/blob/a33328d0ee94ad4d4656dcf80cc60b83cba941e2/test/fuzz/Makefile)), and when the compiler's name contains `clang`, lwIP's shared makefile ([Common.allports.mk](https://github.com/lwip-tcpip/lwip/blob/a33328d0ee94ad4d4656dcf80cc60b83cba941e2/contrib/ports/Common.allports.mk)) adds AddressSanitizer and UndefinedBehaviorSanitizer, without the alignment check. So the CI fuzzing runs with both sanitizers.
- On 2026-11-25, in [3e3b2d1a](https://github.com/lwip-tcpip/lwip/commit/3e3b2d1a41081e5e602f7158aef0000009dc2a34), the harness gained its own allocator, so that AddressSanitizer sees overflows of packet buffers that used to sit inside lwIP's buffer pool.

So upstream lwIP is not on OSS-Fuzz, and its own continuous fuzzing is two days older than this project's pin, three minutes long per push, and run on upstream's code only. This project adds a libFuzzer harness, measured coverage, the 2.2.1 release, and first of all the NXP fork, for the reason in section 2.

## 2. Why the NXP MCUXpresso fork

The [NXP MCUXpresso lwIP fork](https://github.com/nxp-mcuxpresso/lwip) is the lwIP that ships in the NXP MCUXpresso SDK. Its README states that it carries NXP adaptation layers, an NXP HTTP server, and "bugfixes and modifications of upstream code, which could not be upstreamed directly".

Measured on the pinned commits (section 3), `git merge-base` of the fork and the upstream 2.2.1 release is exactly the `STABLE-2_2_1_RELEASE` commit, so the fork contains all of 2.2.1. On top of that base, the fork changes 93 files under `src/`, with 13173 lines added and 1276 removed. The largest changes are these, counted with `git diff --numstat` against 2.2.1 and against the merge base `3d896ba0` described below. The second pair of columns is the vendor's own work.

| File | Added since 2.2.1 | Removed since 2.2.1 | Added since `3d896ba0` | Removed since `3d896ba0` |
|------|------:|------:|------:|------:|
| `src/core/ipv6/dhcp6.c` | 1335 | 408 | 1335 | 408 |
| `src/core/ipv6/nd6.c` | 810 | 241 | 779 | 219 |
| `src/core/ipv6/mld6.c` | 605 | 239 | 605 | 239 |
| `src/apps/lwiperf/lwiperf.c` | 1229 | 143 | 1229 | 143 |
| `src/apps/httpsrv/` (new NXP HTTP server, all files) | 7490 | 0 | 7490 | 0 |

Upstream's fuzzing runs on upstream's own tree, so none of it runs this vendor code, and the fork's tree has no CI workflow at all (the pinned commit has no `.github` directory). DHCPv6, Neighbor Discovery and MLD all parse unauthenticated packets from the local link, so they are the most interesting part of the fork.

### Where the fork branched

The fork contains all of the `STABLE-2_2_1_RELEASE` history, so 2.2.1 is an ancestor of it, and the fork can be read as 2.2.1 plus later work. Measured on the pinned commits, the merge-base of the fork and the current upstream `master` is upstream commit `3d896ba0` (2026-06-16, "tcp_in: Add bounds check for next option byte"), which is 34 commits after 2.2.1. So the vendor took a mid-2026 snapshot of upstream and added its own changes on top. Two diffs matter:

- Fork against 2.2.1: 93 files, 13173 insertions, 1276 deletions under `src/`. This includes the 34 upstream commits the vendor picked up as well as the vendor's own work.
- Fork against its merge-base `3d896ba0`: 75 files, 12871 insertions, 1153 deletions under `src/`. This isolates the vendor-only changes. In the table above only `nd6.c` differs between the two diffs, because three of the upstream commits between 2.2.1 and `3d896ba0` change it.

Either way the vendor-specific parsing code is large, and neither OSS-Fuzz nor upstream's own fuzzing runs it. The exact commands are in the Phase 0 and Phase 2 entries of [DEVLOG.md](DEVLOG.md).

## 3. Pinned versions

| Source | Ref | Commit |
|--------|-----|--------|
| [lwip-tcpip/lwip](https://github.com/lwip-tcpip/lwip) (release) | `STABLE-2_2_1_RELEASE` | `77dcd25a72509eb83f72b033d219b1d40cd8eb95` |
| [lwip-tcpip/lwip](https://github.com/lwip-tcpip/lwip) (master) | `master` | `a33328d0ee94ad4d4656dcf80cc60b83cba941e2` |
| [nxp-mcuxpresso/lwip](https://github.com/nxp-mcuxpresso/lwip) | `mcux_main` | `d9c988d790882bfa70f1088153a3aeaca59b8257` |

`STABLE-2_2_1_RELEASE` is the newest release tag in the upstream repository, and it is the baseline the NXP fork is built on. Upstream `master` is pinned too, as of 2026-11-26: it holds 118 commits since 2.2.1, many of them bug fixes that no release carries yet, so it is the best tree for finding new upstream bugs rather than ones already fixed. In 2.2.1 the contrib code (the unix port, example apps and the port headers the AFL harness needs) lives in `contrib/` inside the main repository, so no separate contrib pin is needed. The canonical Savannah git host was not reachable from the build machine, so the pins use the GitHub repository `lwip-tcpip/lwip`. The pins are machine-readable in `third_party/versions.env` and enforced by `scripts/fetch_third_party.sh`.

## 4. First target set

The harness feeds raw Ethernet frames into a mock network interface, so every protocol below is reached through the real receive path, starting at `ethernet_input`.

1. Core receive path: Ethernet, ARP, IPv4 (with fragment reassembly), IPv6 (with fragment reassembly), ICMP, ICMPv6, TCP and UDP.
2. IPv6 link-local control plane: Neighbor Discovery, MLD and DHCPv6. These are the places the NXP fork changes most.
3. Application parsers that read untrusted packets: the DNS client and the mDNS responder.

The NXP HTTP server is out of scope for the first round. It needs an OS abstraction (tasks, sockets), so it cannot be driven by the single-threaded raw API harness without a much larger port.

## 5. Out of scope

1. Real hardware, drivers and the MCU porting layer. These need a rehosting or on-device approach and are listed as future work.
2. TLS (`altcp_tls_mbedtls.c`). It depends on mbed TLS, which is fuzzed separately upstream.
3. PPP, 6LoWPAN and SLIP. They are not used on the Ethernet board this project is motivated by.
