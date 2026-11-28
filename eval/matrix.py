"""The configurations of the evaluation, defined in this one place.

Every other evaluation script (run.py, measure.py, stats.py) reads the arms
from here, so a configuration cannot differ between running and measuring.
The design and its reasons are in eval/README.md.

An arm is an engine plus a harness on one lwIP tree:

    lf-TREE      libFuzzer on our harness (fuzz_lwip)
    afl-TREE     AFL++ on our harness, the same source through libAFLDriver
    uh-TREE      AFL++ on lwIP's own harness (test/fuzz from lwIP master)
    igmp-master  libFuzzer on our harness with the IGMP checksum mutator

The pilot also has uhsel-BIN-master, one arm for each of lwIP's three fuzz
programs, to choose which of them stands for lwIP's harness (UH_BINARY).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TREES = ("upstream", "master", "nxp")

# One trial runs for this long, in wall-clock seconds from its start.
TRIAL_SECONDS = 24 * 3600

# The longest input for our harness, as scripts/fuzz.sh uses it. lwIP's
# harness keeps the engine's own limit, which belongs to its input format.
OUR_MAX_LEN = 8192

# The program of lwIP's test/fuzz that stands for lwIP's harness in the main
# run. Chosen by the rule written down before the pilot (eval/README.md):
# the one with the highest median coverage after the pilot hour. The pilot
# of 2026-11-28 gave medians of 3,571 (lwip_fuzz), 4,642 (lwip_fuzz2) and
# 5,423 (lwip_fuzz3) lines, so lwip_fuzz3 (eval/README.md, "Pilot result").
UH_BINARY = "lwip_fuzz3"
UH_PROGRAMS = ("lwip_fuzz", "lwip_fuzz2", "lwip_fuzz3")

# The lwIP source files with code in both harnesses' coverage builds, on all
# three trees, so a cross-harness comparison counts only files both can
# reach. Our CMake build compiles 39 lwIP files (CMakeLists.txt,
# LWIP_SOURCES). Five of them are left out: raw.c, sys.c and ipv6/inet6.c
# compile to no code in either build (LWIP_RAW off, NO_SYS, no sockets),
# stats.c has code only in lwIP's build (LWIP_STATS defaults to on there),
# and ipv6/dhcp6.c only in ours (lwIP's harness leaves DHCPv6 off).
# measure.py stops if a file here has no code in a build it measures.
COMMON_FILES = (
    "src/core/init.c", "src/core/def.c", "src/core/dns.c", "src/core/inet_chksum.c",
    "src/core/ip.c", "src/core/mem.c", "src/core/memp.c", "src/core/netif.c",
    "src/core/pbuf.c", "src/core/tcp.c", "src/core/tcp_in.c", "src/core/tcp_out.c",
    "src/core/timeouts.c", "src/core/udp.c",
    "src/core/ipv4/acd.c", "src/core/ipv4/autoip.c", "src/core/ipv4/dhcp.c",
    "src/core/ipv4/etharp.c", "src/core/ipv4/icmp.c", "src/core/ipv4/igmp.c",
    "src/core/ipv4/ip4_frag.c", "src/core/ipv4/ip4.c", "src/core/ipv4/ip4_addr.c",
    "src/core/ipv6/ethip6.c", "src/core/ipv6/icmp6.c", "src/core/ipv6/ip6.c",
    "src/core/ipv6/ip6_addr.c", "src/core/ipv6/ip6_frag.c", "src/core/ipv6/mld6.c",
    "src/core/ipv6/nd6.c",
    "src/netif/ethernet.c",
    "src/apps/mdns/mdns.c", "src/apps/mdns/mdns_out.c", "src/apps/mdns/mdns_domain.c",
)


@dataclass(frozen=True)
class Arm:
    """One configuration. Paths are relative to the repository root."""

    name: str
    engine: str  # "libfuzzer" or "aflpp"
    harness: str  # "ours" or "upstream"
    tree: str
    binary: str
    cmplog: str | None
    dicts: tuple[str, ...]
    seeds: str
    max_len: int | None
    cov_binary: str


def _ours(name: str, engine: str, tree: str, binary: str, cmplog: str | None,
          dicts: tuple[str, ...]) -> Arm:
    return Arm(name=name, engine=engine, harness="ours", tree=tree, binary=binary, cmplog=cmplog,
               dicts=dicts, seeds="corpus/seed", max_len=OUR_MAX_LEN,
               cov_binary=f"build/{tree}/cov_lwip")


def _upstream(name: str, tree: str, program: str) -> Arm:
    base = f"build/eval/{tree}"
    return Arm(name=name, engine="aflpp", harness="upstream", tree=tree,
               binary=f"{base}/uh-afl/{program}", cmplog=f"{base}/uh-cmplog/{program}",
               dicts=(f"{base}/uh-afl/autodict.dict",), seeds=f"{base}/uh-afl/test/fuzz/inputs",
               max_len=None, cov_binary=f"{base}/uh-cov/{program}")


def all_arms() -> dict[str, Arm]:
    arms: list[Arm] = []
    for tree in TREES:
        base = f"build/eval/{tree}"
        arms.append(_ours(f"lf-{tree}", "libfuzzer", tree, f"{base}/lf/fuzz_lwip", None,
                          ("corpus/lwip.dict",)))
        arms.append(_ours(f"afl-{tree}", "aflpp", tree, f"{base}/afl/fuzz_lwip",
                          f"{base}/afl-cmplog/fuzz_lwip",
                          (f"{base}/afl/autodict.dict", "corpus/lwip.dict")))
        arms.append(_upstream(f"uh-{tree}", tree, UH_BINARY))
    arms.append(_ours("igmp-master", "libfuzzer", "master", "build/eval/master/lf/fuzz_lwip_igmp", None,
                      ("corpus/lwip.dict",)))
    for program in UH_PROGRAMS:
        arms.append(_upstream(f"uhsel-{program}-master", "master", program))
    return {a.name: a for a in arms}


# The arm sets. The main run has 10 arms. The smoke set runs every arm once
# (run it with a short --seconds) to check that each one starts, fuzzes and
# can be measured. The pilot runs our-harness arms once and gives each of
# lwIP's three programs on master three trials, for the choice of UH_BINARY.
# It fills the 16 E-cores exactly.
MAIN = ("lf-upstream", "lf-master", "lf-nxp", "afl-upstream", "afl-master", "afl-nxp",
        "uh-upstream", "uh-master", "uh-nxp", "igmp-master")
PILOT_ONCE = ("lf-upstream", "lf-master", "lf-nxp", "afl-upstream", "afl-master", "afl-nxp",
              "igmp-master")
PILOT_SELECT = tuple(f"uhsel-{p}-master" for p in UH_PROGRAMS)


def arm_set(name: str) -> list[tuple[str, int]]:
    """(arm, how many trials) for a named set."""
    if name == "main":
        return [(a, 10) for a in MAIN]
    if name == "smoke":
        return [(a, 1) for a in MAIN + PILOT_SELECT]
    if name == "pilot":
        return [(a, 1) for a in PILOT_ONCE] + [(a, 3) for a in PILOT_SELECT]
    raise SystemExit(f"unknown arm set {name!r}, use main, smoke or pilot")
