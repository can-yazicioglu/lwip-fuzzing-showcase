---
marp: true
theme: default
paginate: true
size: 16:9
title: Fuzzing lwIP and NXP's fork of it
description: A three-minute talk on fuzzing the lwIP TCP/IP stack and NXP's MCUXpresso fork of it
# Export to PDF, with the speaker notes as PDF annotations:
#   npx @marp-team/marp-cli@4.5.1 docs/talk.md --pdf --pdf-notes --allow-local-files
# One declaration per rule, so that the CSS needs no semicolon.
style: |
  section { font-size: 28px }
  section.lead h1 { font-size: 54px }
  img { display: block }
  img { margin: 0 auto }
  img { max-width: 100% }
  img { max-height: 430px }
  pre { font-size: 21px }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# Fuzzing lwIP and NXP's fork of it

Coverage-guided fuzzing of a microcontroller TCP/IP stack
with libFuzzer, AddressSanitizer and UndefinedBehaviorSanitizer

Can Yazıcıoğlu

<!--
This talk is about one question. How robust is the network stack inside a
small security device, and how much of its vendor's own code does a fuzzer
actually reach? I fuzzed lwIP, the TCP/IP stack in many microcontrollers,
and the fork of it that NXP ships with its SDK.
-->

---

## Why the network stack is a security boundary

- An inline firewall on an NXP i.MX RT1170 parses every frame it receives in lwIP
- Its secret keys sit in the same memory, often with no memory protection
- So a memory-safety bug in lwIP is a security bug in the device
- OSS-Fuzz has no lwIP project, and upstream's own CI fuzzing, added just before I started, runs a few minutes per push without sanitizers, on upstream's code only

<!--
The motivating device is an inline hardware firewall. Every frame that
reaches it goes through lwIP, and its keys live in the same memory. An
out-of-bounds read can leak key bytes, a write can take over the firmware,
and a crash takes the firewall down. OSS-Fuzz does not cover lwIP. Upstream
started fuzzing its own code in CI just before I began, for a few minutes
per push and without sanitizers, and none of that runs the code NXP added.
-->

---

## The harness: the real stack, the real input path

```text
boot lwIP once on two mock Ethernet interfaces, take a snapshot
for each input, a sequence of (time delay, Ethernet frame) records:
    advance the virtual clock by the delay, then call ethernet_input
restore the snapshot, take the next input
```

- Built against three trees: lwIP 2.2.1, the development head and NXP's fork
- Each frame sits in a buffer of exactly its length, so ASan sees a one-byte overread
- The booted stack runs TCP, UDP, DNS, mDNS, DHCP and DHCPv6, so frames have something to talk to

<!--
The harness boots the real stack once, takes a snapshot, and feeds each
input through ethernet_input, the function a network driver calls. An input
is a sequence of frames with time delays, so the fuzzer also drives lwIP's
timers. After each input the snapshot comes back, and a determinism check
shows that each input gets the same coverage whatever ran before it.
-->

---

## Measuring it honestly

- Lines come from a separate llvm-cov build with the boot left out: 54.28% of the development head's lines, not 62.10%
- A self-test plants an overread: the fuzzer must find it, and the clean copy must stay silent
- Klees et al.: five trials per arm, equal budgets, the same seeds, median and range, an exact Mann-Whitney U test and the A12 effect size
- Every number is computed twice, and every phase ends with a gate whose output is logged

<!--
Fuzzing results are easy to overstate, so three rules shaped every number.
Coverage comes from a separate build, and the boot is left out, because it
runs code that no input reaches. Without it, the corpus of the main campaign
reaches 54.28 percent of the development head's lines. A planted bug shows
that the fuzzer and the sanitizer catch one. And every comparison uses
repeated trials and an exact test, as Klees and colleagues recommend.
-->

---

## Coverage over eight minutes

![Coverage over time on the three trees, with the median of five trials as a line and the range as a band, all still rising at eight minutes](coverage-over-time.png)

Exact edges, counted afterwards, median of five: 2,974 on lwIP 2.2.1, 2,959 on the development head, 3,084 on NXP's fork

<!--
Each tree had five trials of eight minutes with six parallel jobs. The lines
are medians, the bands the range, and the curves are libFuzzer's own running
count, so read their shape, not their height. Every median is still rising
at the end, so longer campaigns would probably reach more.
-->

---

## How much of NXP's own code is reached

- NXP's changes touch 75 files under `src/`, and the harness compiles 38 of them
- 971 of their 1,596 changed executable lines are reached (60.8%), and 63 of 98 changed functions
- Neighbor Discovery: 90.7% of 248 lines. MLD: 76.0% of 359. DHCPv6: only 51.6% of 843
- No input reaches the DHCPv6 client's renew, rebind or release

<!--
A diff against the upstream commit NXP branched from isolates the vendor's
own lines. Most of them are rewrites of Neighbor Discovery, MLD and DHCPv6.
The first two are well covered. DHCPv6 is not: nearly half of NXP's lines
there, and the client's renew, rebind and release, are never reached. That
is where the fork most needs a closer look.
-->

---

## One checksum can hide a parser

- Checksums are off while fuzzing, but lwIP always checks IGMP's
- A custom mutator repairs that checksum, and leaves one mutation in eight unrepaired
- `igmp.c`: a median of 166 of 374 lines against 85, every trial better than every plain one (p = 0.008, A12 = 1.0)
- The whole tree: 9,640 against 9,504 lines, not significant (p = 0.55), so no gain is claimed

<!--
lwIP verifies the IGMP checksum even with the others off, so random
mutations almost never get past it. A small custom mutator rewrites the
checksum, and a test with lwIP itself as the oracle confirms it. On igmp.c
the median nearly doubled. Over the whole tree the gain is not significant,
and the results say so.
-->

---

## Crashes, limits and what comes next

- Crashes are minimised, reproduced twice and triaged in private, and reported to the maintainers before anything is published
- Limits: lwIP's source on an x86-64 host with malloc, not the shipped firmware, and short campaigns
- Next: the real RT1170 firmware, rehosted or on the device, then a 32-bit build, lwIP's own allocators, the socket API and stateful DHCPv6 inputs

<!--
Crashes go to the maintainers first, so their details are not in this talk.
The harness tests lwIP's source on a PC, not the shipped firmware, so the
next step is the real RT1170 firmware, rehosted or fuzzed on the device.
The harness, the scripts and the log behind every number on these slides
are in the repository. Thank you.
-->
