"""Run the harness binaries and read back what lwIP sent.

Every tool that executes a harness binary goes through this module. It
refuses to run as root, following the project rule that fuzzers and harness
binaries only ever run as a normal user.

The packet trace comes from the harness itself: when LWIP_FUZZ_PCAP names a
file, the harness writes every frame it injects and every frame lwIP sends
to it, stamped with the virtual clock (src/harness/fuzz_lwip.c).
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLAVORS = ("upstream", "master", "nxp")

# MAC addresses of the two harness interfaces, "fz" and "dh".
HARNESS_MACS = (bytes.fromhex("0023c1ded00d"), bytes.fromhex("0023c1ded00e"))

PCAP_MAGIC = 0xA1B2C3D4


def refuse_root() -> None:
    """Stop if this process runs as root."""
    if os.geteuid() == 0:
        raise SystemExit("refusing to run as root: harness binaries must run as a normal user")


def harness_binary(flavor: str, variant: str) -> Path:
    """Path of one built harness variant, for example repro_lwip."""
    if flavor not in FLAVORS:
        raise SystemExit(f"unknown flavor {flavor!r}, expected one of {', '.join(FLAVORS)}")
    path = ROOT / "build" / flavor / variant
    if not path.is_file():
        raise SystemExit(f"{path} is missing. Run scripts/build.sh first.")
    return path


def read_pcap(path: Path) -> list[tuple[int, bytes]]:
    """Return (virtual time in ms, frame) for every frame of a classic pcap file."""
    data = path.read_bytes()
    if len(data) < 24:
        raise ValueError(f"{path} is not a pcap file")
    if struct.unpack_from("<I", data, 0)[0] == PCAP_MAGIC:
        order = "<"
    elif struct.unpack_from(">I", data, 0)[0] == PCAP_MAGIC:
        order = ">"
    else:
        raise ValueError(f"{path} has no pcap magic number")
    frames = []
    pos = 24
    while pos < len(data):
        sec, usec, incl_len, _orig_len = struct.unpack_from(order + "IIII", data, pos)
        pos += 16
        frames.append((sec * 1000 + usec // 1000, data[pos:pos + incl_len]))
        pos += incl_len
    return frames


@dataclass
class TraceFrame:
    """One frame of a harness run after the boot."""

    time_ms: int
    data: bytes
    sent: bool  # True: lwIP sent it. False: the harness injected it.
    after: int  # index of the last record injected before it, -1 if none


class Harness:
    """Runs one flavor's repro_lwip binary on probe inputs.

    The boot is deterministic, so every run starts with the same frames. They
    are recorded once and stripped from every later trace.
    """

    def __init__(self, flavor: str, workdir: Path):
        refuse_root()
        self.flavor = flavor
        self.binary = harness_binary(flavor, "repro_lwip")
        self.workdir = workdir
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.boot = self._trace(b"")

    def _trace(self, data: bytes) -> list[tuple[int, bytes]]:
        inp = self.workdir / "probe.bin"
        pcap = self.workdir / "probe.pcap"
        inp.write_bytes(data)
        pcap.unlink(missing_ok=True)
        env = dict(os.environ, LWIP_FUZZ_PCAP=str(pcap))
        proc = subprocess.run([str(self.binary), str(inp)], env=env, capture_output=True,
                              text=True, timeout=120, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"{self.binary} exited with status {proc.returncode} on a probe "
                               f"input:\n{proc.stderr[-3000:]}")
        return read_pcap(pcap)

    def run(self, data: bytes, injected: list[bytes]) -> list[TraceFrame]:
        """Run one input and classify every frame after the boot.

        injected lists the frames of the input's records, in order. A frame
        that is neither the next injected frame nor sent from a harness MAC
        means the input was not parsed as intended, for example because an
        application read a reply that the input does not contain.
        """
        frames = self._trace(data)
        n = len(self.boot)
        if frames[:n] != self.boot:
            raise RuntimeError("the boot trace changed between runs, so the harness is not deterministic")
        out = []
        nxt = 0
        for index, (time_ms, frame) in enumerate(frames[n:]):
            if nxt < len(injected) and frame == injected[nxt]:
                out.append(TraceFrame(time_ms, frame, False, nxt))
                nxt += 1
            elif frame[6:12] in HARNESS_MACS:
                out.append(TraceFrame(time_ms, frame, True, nxt - 1))
            else:
                raise RuntimeError(f"frame {index} after the boot is neither record {nxt} nor sent "
                                   "by lwIP. The input was not split into records as intended.")
        if nxt != len(injected):
            raise RuntimeError(f"only {nxt} of {len(injected)} records reached the stack. An "
                               "application probably read a reply that the input does not contain.")
        return out


# ------------------------------------------------------------------ LLVM tools


def _major_version(cmd: list[str]) -> int:
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    match = re.search(r"version (\d+)\.", out)
    if match is None:
        raise SystemExit(f"cannot read a version from {' '.join(cmd)}")
    return int(match.group(1))


@cache
def llvm_tool(name: str) -> str:
    """Path of llvm-cov or llvm-profdata with the same major version as
    clang. Profiles from one LLVM version cannot be read by another."""
    major = _major_version(["clang", "--version"])
    for candidate in (f"{name}-{major}", name):
        path = shutil.which(candidate)
        if path is not None and _major_version([path, "--version"]) == major:
            return path
    raise SystemExit(f"no {name} for LLVM {major} found")


def run_coverage(flavor: str, inputs: list[Path], workdir: Path, per_input: bool = False,
                 variant: str = "cov_lwip") -> Path:
    """Run a coverage build on inputs, in one process and in order.

    Returns the profile written at exit (boot plus all inputs), or with
    per_input the directory holding input-<i>.profraw for each input i
    (counting from 1), which do not include the boot.
    """
    refuse_root()
    binary = harness_binary(flavor, variant)
    workdir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, LLVM_PROFILE_FILE=str(workdir / "all.profraw"))
    if per_input:
        env["LWIP_FUZZ_PROFILE_DIR"] = str(workdir)
    proc = subprocess.run([str(binary), *map(str, inputs)], env=env, capture_output=True,
                          text=True, timeout=600, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{binary} exited with status {proc.returncode}:\n{proc.stderr[-3000:]}")
    return workdir if per_input else workdir / "all.profraw"


def merge_profile(*raws: Path, out: Path) -> Path:
    """Merge one or more raw profiles into the indexed profile out. The
    counters of several profiles add up."""
    subprocess.run([llvm_tool("llvm-profdata"), "merge", "-sparse", "-o", str(out), *map(str, raws)],
                   check=True)
    return out


def profile_counters(*raws: Path) -> dict[str, tuple[int, list[int]]]:
    """Every function of one raw profile, or of several added together:
    name -> (hash, counter values)."""
    text = subprocess.run([llvm_tool("llvm-profdata"), "merge", "--text", "-o", "-", *map(str, raws)],
                          capture_output=True, text=True, check=True).stdout
    functions = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line or line.startswith(("#", ":")):
            i += 1
            continue
        # name, "# Func Hash:", hash, "# Num Counters:", n, "# Counter Values:", n values.
        # Anything else (value profiles, MC/DC bitmaps) is not expected from
        # this build and stops the parse instead of being misread.
        markers = (lines[i + 1], lines[i + 3], lines[i + 5])
        if markers != ("# Func Hash:", "# Num Counters:", "# Counter Values:"):
            raise ValueError(f"unexpected text profile layout at function {line!r}: {markers}")
        name = line
        func_hash = int(lines[i + 2])
        count = int(lines[i + 4])
        values = [int(v) for v in lines[i + 6:i + 6 + count]]
        if len(values) != count or name in functions:
            raise ValueError(f"malformed text profile entry for {name!r}")
        functions[name] = (func_hash, values)
        i += 6 + count
        if i < len(lines) and lines[i] != "":
            raise ValueError(f"unexpected text profile layout after function {name!r}")
    return functions
