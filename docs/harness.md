# The harness and its input format

This document describes exactly what one fuzz input is, so a reviewer can
read a crash file by hand or craft an input without running the fuzzer. The
authoritative code is `src/harness/fuzz_lwip.c`, and the Python
encoder and decoder are in `tools/fuzzinput.py`.

## What the harness does

The harness builds lwIP once into the fuzzer process, drives it entirely
through the real packet receive path, and makes every input start from the
same stack state. The steps are:

1. Boot. `stack_boot()` initialises lwIP with two mock Ethernet interfaces,
   their DHCP and DHCPv6 clients, the mDNS responder and the TCP and UDP
   servers (all described below), then runs the lwIP timers for ten seconds
   of virtual time so that startup traffic (mDNS probing, IPv6 duplicate
   address detection, router solicitation, the first DHCP attempts) is over.
   Only then does it start the TCP, UDP and DNS clients, so that their first
   packets are still in flight when the snapshot is taken. This runs once, in
   `LLVMFuzzerInitialize`, so it is not counted as the coverage of any single
   input.

2. Snapshot. `fuzz_snapshot_take()` records the whole lwIP state: both of its
   memory sections (collected into the linker sections `lwip_bss` and
   `lwip_data` by a forced `#pragma clang section`) and every heap block lwIP
   has allocated. `src/harness/snapshot.c` explains the mechanism.

3. Per input. The input bytes are split into Ethernet frames with time
   offsets (the format below). For each frame the harness moves a virtual
   clock forward, runs the lwIP timers, and injects the frame through
   `netif->input`, which is lwIP's real `ethernet_input`. When a frame
   delivers data to one of the harness applications, the application reads
   its reply from the same input and sends it back.

4. Restore. `fuzz_snapshot_restore()` frees everything the input allocated
   and copies the snapshot back, so the next input starts from step 2's
   state. `tools/check_determinism.py` checks the restore by its effect:
   each input gets the same coverage whatever ran before it.

Received frames are delivered as `PBUF_REF` custom pbufs whose backing
buffer is allocated at exactly the frame length, so a one-byte overread
lands in an AddressSanitizer redzone rather than in slack space.

## Input format

An input is a sequence of records, read until fewer than seven bytes remain:

```
input  := record*
record := delay    : u32 big endian
          len_flags: u16 big endian
          frame    : u8[length]
```

`len_flags` packs three fields:

| bits  | field     | meaning                                                   |
|-------|-----------|-----------------------------------------------------------|
| 0..10 | length    | frame length, capped at 1514 and at the bytes left        |
| 11..14| chunk     | pbuf chain layout, an index into the chunk size table     |
| 15    | interface | 0 selects interface "fz", 1 selects interface "dh" (DHCP) |

`delay` is taken modulo 2^24 + 1, so one step advances the clock by at most
about 4.7 hours, which still reaches every lwIP timer. At most 64 frames are
processed per input.

This is the record layout of lwIP's own AFL harness in its multi-packet mode
with time offsets (`LWIP_FUZZ_MULTIPACKET_TIME` in `test/fuzz/fuzz_common.c`,
the mode that `fuzz3.c` selects, with the clock offset that
`LWIP_FUZZ_SYS_NOW` turns on). That harness ignores bits 11 to 15, so an
input written for it means the same frames here.

### Chunk layouts (bits 11..14)

Layout 0 delivers the frame as a single pbuf, as a driver with large receive
buffers would. A non-zero index k splits the frame into pbufs of
`chunk_sizes[k]` bytes, with a shorter final pbuf, as a driver with small
buffers or a scatter or gather DMA ring would. The sizes are

```
index:  0  1  2   3   4   5   6   7   8   9  10  11   12   13   14    15
bytes:  1* 1  8  14  20  34  40  42  54  60  62  64  128  256  512  1024
```

Index 0 means "one pbuf" (the `1*` is not used). Several sizes cut just
inside or just after a header boundary (14 Ethernet, 34 plus IPv4, 42 plus
UDP, 54 plus TCP or plus IPv6, 62 plus IPv6 and UDP), which exercises parsers
that assume a header is contiguous in the first pbuf.

### Application replies

Whenever a TCP or UDP endpoint in the harness receives data, the application
reads one reply from the rest of the input, right after the record that
delivered the data:

```
reply := len : u16 big endian
         data: u8[len]
```

`len` is capped at the protocol maximum and at the bytes left. A reply is
read only while more than two bytes remain (the same rule as the lwIP
harness). For a TCP endpoint, a zero length closes the connection. Because a
reply cannot be told apart from the next record without running the stack,
`tools/fuzzinput.py` can decode records exactly only for inputs that contain
no replies. The seed manifest records the byte offset of every reply so the
seeds can still be decoded.

## The booted stack

`stack_boot()` configures (see `src/harness/fuzz_lwip.c` for the exact
calls):

- Interface "fz": MAC `00:23:C1:DE:D0:0D`, IPv4 `172.30.115.84/24`, gateway
  `172.30.115.1`, an IPv6 link-local address, the default interface.
- Interface "dh": MAC `00:23:C1:DE:D0:0E`, no address, a DHCPv4 client.
- A peer host at `172.30.115.37`, MAC `28:00:00:22:2B:38`, reachable through
  a static ARP entry. The TCP and UDP clients talk to it.
- TCP server on port 80, and a TCP client that connects to the peer on port
  80 during boot (so the snapshot holds a connection in SYN_SENT).
- UDP server on port 161, and a UDP client connected to the peer on port 161
  that sends one datagram during boot (so its local port is known).
- DNS: server 0 is the gateway, server 1 an IPv6 link-local router. One A and
  one AAAA query are in flight at snapshot time, queued behind the gateway's
  ARP resolution.
- mDNS: a responder named `lwipfuzz` with one `_http` service, and one active
  search for `_ipp`, so answers from other hosts are parsed.
- DHCPv6: stateless on upstream, stateful on the NXP fork (which adds the
  stateful client).

The interface and peer addresses and MACs are those of the lwIP AFL harness,
so its sample inputs address this harness too. The gateway has no static ARP
entry, so its ARP exchange, and the DNS traffic queued behind it, are fuzzed.

## Environment variables

These change the harness only for debugging and tooling, never during normal
fuzzing:

- `LWIP_FUZZ_PCAP=path` writes every frame injected and every frame lwIP
  sends to a pcap file, stamped with the virtual clock. `tools/gen_seeds.py`
  uses it to learn the values lwIP chooses at run time.
- `LWIP_FUZZ_PROFILE_DIR=dir` (coverage build only) resets the coverage
  counters before each input and writes one profile per input, which
  `tools/check_determinism.py` compares.
- `LWIP_FUZZ_PROFILE_AFTER_BOOT=file` (coverage build only) resets the
  counters once after the boot and writes one profile of all the inputs to
  `file` after the last one. It gives the same counts as adding up the
  per-input profiles, in one file, which `eval/measure.py` needs for large
  corpora. What runs after it goes to `file.exit`.
- `LWIP_FUZZ_INPUT_LIST=file` runs every path listed in `file`, one per
  line, after the inputs on the command line, for corpora too large for a
  command line.
- `LWIP_FUZZ_LEAK_AUDIT=1` runs a LeakSanitizer check after each input.

## Seed corpus and dictionary

- `corpus/seed/*.bin` is a small corpus of valid conversations, one record or
  a few per file, covering ARP, ICMP echo, TCP and UDP to the server and to
  the client, DNS answers, ICMPv6 echo and Neighbor Discovery, IPv4 and IPv6
  fragment reassembly, IGMP, MLD, mDNS, DHCPv4 and DHCPv6. `tools/gen_seeds.py`
  writes them by driving a packet trace through the harness, so the sequence
  numbers, ports and transaction ids are the ones lwIP actually chose.
- `corpus/seed-manifest.json` describes every seed: the offset, length and
  parsed summary of each frame and each application reply.
  `tools/check_seeds.py` reads the seeds back and confirms each one re-dissects
  with scapy into exactly that, and that the records tile the file.
- `corpus/lwip.dict` is a libFuzzer dictionary of the magic values a blind
  mutation rarely guesses: the harness MACs and addresses, EtherTypes and
  protocol numbers, ports, and per-protocol headers, option codes and names.
  Pass it with `-dict=corpus/lwip.dict`.
