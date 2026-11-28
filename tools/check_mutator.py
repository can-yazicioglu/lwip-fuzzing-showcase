#!/usr/bin/env python3
"""Check the IGMP checksum repair of the custom mutator against lwIP itself.

src/harness/mutator_igmp.c models which bytes lwIP's igmp_input() checks:
the part of the IGMP message that lies in the first pbuf of the chain the
harness builds, after the Ethernet and IPv4 headers are removed and the
packet is trimmed to its IPv4 total length. This tool tests that model with
lwIP as the oracle.

It builds IGMP membership queries of three shapes, from the seed
corpus/seed/igmp-query.bin:

  ra     the seed's own frame: an IPv4 header with the router alert option
  plain  no IPv4 options, with Ethernet padding behind the packet
  long   no IPv4 options and a 12-byte message, longer than lwIP reads

It changes the maximum response time of each, so the checksum no longer
matches, and delivers each in all 16 pbuf chain layouts, once as it is and
once after build/TREE/igmp_repair_tool repaired it. Then the coverage build
runs every input with its own profile, and the tool reads for each input
whether igmp_input() got past its checksum test.

The check passes when four things hold. lwIP accepts the checksum of a
repaired input exactly when the tool says it repaired the message, never
accepts a stale one, and accepts the unchanged seed. A UDP frame next to an
IGMP frame comes out of the repair byte for byte unchanged. A fragment is
left alone. Finally, igmp_repair_tool --stress finds no sanitizer report.

Usage: tools/check_mutator.py [--tree NAME]
Must not run as root.
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from harnessrun import (
    FLAVORS,
    ROOT,
    harness_binary,
    llvm_tool,
    merge_profile,
    refuse_root,
    run_coverage,
)

SEED = ROOT / "corpus" / "seed" / "igmp-query.bin"
CHUNK_SHIFT = 11
LAYOUTS = range(16)
STRESS_ROUNDS = 200_000


def record(frame: bytes, layout: int) -> bytes:
    """One input record: no delay, the frame on interface fz."""
    return struct.pack(">IH", 0, len(frame) | (layout << CHUNK_SHIFT)) + frame


def ip_checksum(header: bytes) -> bytes:
    total = sum(struct.unpack(f">{len(header) // 2}H", header))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return struct.pack(">H", ~total & 0xFFFF)


def ipv4(template: bytes, ihl_words: int, total: int, options: bytes = b"", flags: int = 0) -> bytes:
    """An IPv4 header from the seed's addresses, with a valid header checksum
    (lwIP does not check it here, but a real router would send one)."""
    header = (bytes([0x40 | ihl_words, template[1]]) + struct.pack(">HHH", total, 1, flags)
              + template[8:10] + b"\0\0" + template[12:20] + options)
    return header[:10] + ip_checksum(header) + header[12:]


def shapes() -> dict[str, bytes]:
    """name -> an Ethernet frame holding an IGMP query whose checksum is
    stale, because its maximum response time was changed."""
    seed = SEED.read_bytes()
    frame = seed[6:6 + struct.unpack(">H", seed[4:6])[0]]
    eth, ip, igmp = frame[:14], frame[14:38], frame[38:46]
    if ip[0] != 0x46 or ip[9] != 2 or igmp[0] != 0x11:
        raise SystemExit(f"{SEED.name} is not the IGMP query with a router alert option this check expects")
    stale = bytes([igmp[0], (igmp[1] + 37) & 0xFF]) + igmp[2:]
    return {
        "ra": eth + ip + stale,
        "plain": eth + ipv4(ip, 5, 28) + stale + bytes(18),
        "long": eth + ipv4(ip, 5, 32) + stale + bytes([0, 125, 0, 0]),
    }


def udp_frame() -> bytes:
    """A UDP datagram from the gateway to a closed port of interface fz,
    which the repair must leave alone. No application receives it, so the
    harness reads no reply and the next record follows right after it."""
    template = (bytes([0x45, 0]) + bytes(6) + bytes([64, 17]) + bytes(2)
                + bytes([172, 30, 115, 1]) + bytes([172, 30, 115, 84]))
    ip = ipv4(template, 5, 20 + 8 + 4)
    udp = struct.pack(">HHHH", 40000, 9, 12, 0) + b"ping"
    return bytes.fromhex("0023c1ded00d") + bytes.fromhex("280000000001") + b"\x08\x00" + ip + udp


def repair(tool: Path, data: bytes, workdir: Path, name: str) -> tuple[bytes, int]:
    src = workdir / f"{name}.in"
    dst = workdir / f"{name}.out"
    src.write_bytes(data)
    proc = subprocess.run([str(tool), str(src), str(dst)], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(f"igmp_repair_tool failed on {name}:\n{proc.stderr[-2000:]}")
    return dst.read_bytes(), int(proc.stdout.strip())


def checksum_lines(tree: str) -> tuple[Path, int, int]:
    """igmp.c of the tree, the line of the checksum test in igmp_input()
    and the first line after it, which runs only if the checksum is good."""
    source = ROOT / "third_party" / f"lwip-{tree}" / "src" / "core" / "ipv4" / "igmp.c"
    lines = source.read_text().splitlines()
    test = next(i for i, text in enumerate(lines, 1) if "inet_chksum(igmp, p->len)" in text)
    passed = next(i for i, text in enumerate(lines, 1) if i > test and "igmp_lookfor_group(inp, dest)" in text)
    return source, test, passed


def line_counts(tree: str, profraw: Path, source: Path) -> dict[int, int]:
    profdata = merge_profile(profraw, out=profraw.with_suffix(".profdata"))
    out = subprocess.run([llvm_tool("llvm-cov"), "export", "-format=lcov", f"-instr-profile={profdata}",
                          str(harness_binary(tree, "cov_lwip")), str(source)],
                         capture_output=True, text=True, check=True).stdout
    counts: dict[int, int] = {}
    current = None
    for line in out.splitlines():
        tag, _, rest = line.partition(":")
        if tag == "SF":
            current = Path(rest)
        elif tag == "DA" and current == source:
            number, count = rest.split(",")[:2]
            counts[int(number)] = counts.get(int(number), 0) + int(count)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", choices=FLAVORS, default="master")
    args = parser.parse_args()
    refuse_root()

    tool = harness_binary(args.tree, "igmp_repair_tool")
    workdir = ROOT / "build" / args.tree / "check_mutator"
    shutil.rmtree(workdir, ignore_errors=True)
    (workdir / "inputs").mkdir(parents=True)
    failures: list[str] = []

    stress = subprocess.run([str(tool), "--stress", str(STRESS_ROUNDS)], capture_output=True, text=True,
                            check=False)
    print(stress.stdout.strip() or f"stress: {stress.stderr.strip()[-300:]}")
    if stress.returncode != 0:
        failures.append("igmp_repair_tool --stress reported an error")

    # Each case: (name, input bytes, whether lwIP must accept the checksum).
    cases: list[tuple[str, bytes, bool]] = [("seed", SEED.read_bytes(), True)]
    repaired_at: dict[str, set[int]] = {}
    for shape, frame in shapes().items():
        repaired_at[shape] = set()
        for layout in LAYOUTS:
            stale = record(frame, layout)
            fixed, count = repair(tool, stale, workdir, f"{shape}-{layout}")
            if count not in (0, 1) or (count == 0 and fixed != stale):
                failures.append(f"{shape} layout {layout}: the tool repaired {count} messages")
            if count:
                repaired_at[shape].add(layout)
            cases.append((f"{shape}-{layout}-stale", stale, False))
            cases.append((f"{shape}-{layout}-repaired", fixed, bool(count)))

    plain = shapes()["plain"]
    udp = udp_frame()
    pair = record(udp, 0) + record(plain, 0)
    fixed, count = repair(tool, pair, workdir, "udp-then-igmp")
    if count != 1 or fixed[:6 + len(udp)] != pair[:6 + len(udp)]:
        failures.append(f"udp-then-igmp: {count} repaired, or the UDP frame changed")
    cases.append(("udp-then-igmp-repaired", fixed, True))

    fragment = plain[:20] + bytes([plain[20] | 0x20]) + plain[21:]  # the more-fragments flag
    fixed, count = repair(tool, record(fragment, 0), workdir, "fragment")
    if count != 0 or fixed != record(fragment, 0):
        failures.append("fragment: the tool changed a fragment, which igmp_input only sees after reassembly")
    cases.append(("fragment", fixed, False))

    files = []
    for i, (name, data, _) in enumerate(cases, 1):
        path = workdir / "inputs" / f"{i:03d}-{name}"
        path.write_bytes(data)
        files.append(path)
    source, test, passed = checksum_lines(args.tree)
    rundir = run_coverage(args.tree, files, workdir / "profiles", per_input=True)

    reached_any = 0
    for i, (name, _, expect) in enumerate(cases, 1):
        counts = line_counts(args.tree, rundir / f"input-{i}.profraw", source)
        reached = counts.get(test, 0) > 0
        accepted = counts.get(passed, 0) > 0
        reached_any += reached
        if accepted != expect:
            failures.append(f"{name}: lwIP {'accepted' if accepted else 'rejected'} the checksum, "
                            f"expected {'acceptance' if expect else 'rejection'}")
    for shape, layouts in repaired_at.items():
        print(f"{shape}: repaired and accepted by lwIP in layouts {sorted(layouts)}, "
              f"left alone in the other {16 - len(layouts)}")
    print(f"{len(cases)} inputs through {args.tree}'s cov_lwip, {reached_any} reached the checksum test "
          f"(igmp.c line {test})")
    if failures:
        print("FAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print("PASS: the repair matches lwIP's checksum test in every layout")
    return 0


if __name__ == "__main__":
    sys.exit(main())
