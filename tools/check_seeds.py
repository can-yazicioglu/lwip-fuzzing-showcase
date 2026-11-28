#!/usr/bin/env python3
"""Check the seed corpus against its manifest.

For every seed file the manifest describes, this reads the file back and
confirms:

  1. the file exists, its size and its SHA-256 match the manifest,
  2. each record starts at the recorded offset and its frame parses with
     scapy into the recorded layers with the recorded summary,
  3. the application replies sit at the recorded offsets,
  4. the records and replies tile the whole file with nothing left over.

This is Gate 3's "every seed parses as the intended packet when read back
with scapy" check. It runs offline and does not need a build.

Usage: tools/check_seeds.py [--manifest FILE] [--dir DIR]
Exits non-zero if any seed disagrees with the manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
from pathlib import Path

from scapy.layers.l2 import Ether
from scapy.packet import NoPayload

from fuzzinput import record_at
from harnessrun import ROOT

# Load the layer modules for their side effect of registering dissection
# bindings (for example Ethernet type 0x0800 to IPv4), so that reading a frame
# back parses into the same layers the manifest recorded. This is the set
# tools/gen_seeds.py loads when it writes the manifest.
for _module in ("scapy.layers.inet", "scapy.layers.inet6", "scapy.layers.dns",
                "scapy.layers.dhcp", "scapy.layers.dhcp6", "scapy.contrib.igmp"):
    importlib.import_module(_module)


def check_seed(entry: dict, seed_dir: Path) -> list[str]:
    """Return a list of problems with one seed file, empty if it is correct."""
    problems = []
    path = seed_dir / entry["file"]
    if not path.is_file():
        return [f"missing file {path}"]
    data = path.read_bytes()
    if len(data) != entry["size"]:
        problems.append(f"size {len(data)} != manifest {entry['size']}")
    digest = hashlib.sha256(data).hexdigest()
    if digest != entry["sha256"]:
        problems.append(f"sha256 {digest[:12]} != manifest {entry['sha256'][:12]}")

    pos = 0
    for i, rec in enumerate(entry["records"]):
        if rec["offset"] != pos:
            problems.append(f"record {i} starts at {pos}, manifest says {rec['offset']}")
            pos = rec["offset"]
        decoded = record_at(data, pos)
        if len(decoded.frame) != rec["length"]:
            problems.append(f"record {i} frame length {len(decoded.frame)} != manifest {rec['length']}")
        if decoded.chunk != rec["chunk"] or decoded.netif != rec["netif"]:
            problems.append(f"record {i} chunk/netif {decoded.chunk}/{decoded.netif} != "
                            f"manifest {rec['chunk']}/{rec['netif']}")
        if decoded.delay_ms != rec["delay_ms"]:
            problems.append(f"record {i} delay {decoded.delay_ms} != manifest {rec['delay_ms']}")
        pkt = Ether(decoded.frame)
        summary = pkt.summary()
        if summary != rec["summary"]:
            problems.append(f"record {i} parses as {summary!r}, manifest {rec['summary']!r}")
        if layer_names(pkt) != rec["layers"]:
            problems.append(f"record {i} layers {layer_names(pkt)} != manifest {rec['layers']}")
        pos += 6 + rec["length"]
        if "reply" in rec:
            rep = rec["reply"]
            if rep["offset"] != pos:
                problems.append(f"record {i} reply starts at {pos}, manifest says {rep['offset']}")
                pos = rep["offset"]
            pos += 2 + rep["length"]

    # The records and replies must tile the whole file. A seed that ends with
    # a zero-length TCP close has one pad byte after the last reply.
    leftover = len(data) - pos
    if leftover not in (0, 1):
        problems.append(f"{leftover} bytes left after the last record, expected 0 or 1")
    return problems


def layer_names(pkt) -> list[str]:
    names = []
    layer = pkt
    while not isinstance(layer, NoPayload):
        names.append(type(layer).__name__)
        layer = layer.payload
    return names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--manifest", type=Path, default=ROOT / "corpus" / "seed-manifest.json")
    parser.add_argument("--dir", type=Path, default=None)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text())
    seed_dir = args.dir or args.manifest.parent / "seed"
    seeds = manifest["seeds"]

    ok = True
    for entry in seeds:
        problems = check_seed(entry, seed_dir)
        if problems:
            ok = False
            print(f"{entry['file']}: FAIL")
            for p in problems:
                print(f"    {p}")
        else:
            print(f"{entry['file']}: ok, {len(entry['records'])} record(s)")

    # Every .bin in the directory must be described, so no stale file is shipped.
    described = {e["file"] for e in seeds}
    for f in sorted(seed_dir.glob("*.bin")):
        if f.name not in described:
            print(f"{f.name}: FAIL, present on disk but not in the manifest")
            ok = False

    print(f"{len(seeds)} seed(s) checked. {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
