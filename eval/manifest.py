#!/usr/bin/env python3
"""Write the build manifest of the evaluation: the sha256 of every binary
eval/build.sh made, the tool versions and the pinned sources.

    eval/manifest.py --out FILE TREE...

The trial scheduler (eval/run.py) copies each binary into its trial and
records the copy's sha256, so the manifest ties every trial to one build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import ROOT, UH_PROGRAMS


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def first_line(cmd: list[str]) -> str:
    """The first non-empty line a command prints, or "unavailable"."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False,
                             env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    for line in (out.stdout + out.stderr).splitlines():
        if line.strip():
            return line.strip()
    return "unavailable"


def source_commit() -> str:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                             text=True, check=True)
        commit = out.stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return commit + (" with uncommitted changes" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return os.environ.get("SOURCE_COMMIT", "unknown")


def versions_env() -> dict[str, str]:
    pins = {}
    for line in (ROOT / "third_party" / "versions.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            pins[key.strip()] = value.strip()
    return pins


def binaries(tree: str) -> list[Path]:
    base = ROOT / "build" / "eval" / tree
    paths = [ROOT / "build" / tree / "cov_lwip", base / "lf" / "fuzz_lwip", base / "lf" / "fuzz_lwip_igmp",
             base / "afl" / "fuzz_lwip", base / "afl-cmplog" / "fuzz_lwip"]
    for kind in ("uh-afl", "uh-cmplog", "uh-cov"):
        paths += [base / kind / p for p in UH_PROGRAMS]
    return paths


def tool(*names: str) -> str:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit(f"none of {', '.join(names)} found")


def features(path: Path) -> dict[str, bool]:
    """What a binary was built with, read from its symbols and code, so the
    manifest shows that each arm got the instrumentation it should."""
    symbols = subprocess.run([tool("llvm-nm-18", "llvm-nm", "nm"), "-C", str(path)], capture_output=True,
                             text=True, check=True).stdout
    names = {line.split()[-1] for line in symbols.splitlines() if line.split()}
    code = subprocess.run([tool("llvm-objdump-18", "llvm-objdump", "objdump"), "-d", "--no-show-raw-insn",
                           str(path)], capture_output=True, text=True, check=True).stdout
    return {
        "asan": "__asan_init" in names,
        "ubsan_abort": "__ubsan_handle_type_mismatch_v1_abort" in names,
        "afl": "__afl_area_ptr" in names,
        "cmplog": re.search(r"call.*<__cmplog_ins_hook", code) is not None,
        "libfuzzer": any(n.startswith("fuzzer::Fuzzer::") for n in names),
        "source_coverage": "__llvm_profile_write_file" in names,
        "replay_clock": {"__wrap_clock_gettime", "__wrap_fread"} <= names,
    }


def dict_tokens(path: Path) -> int:
    if not path.is_file():
        return 0
    return sum(1 for line in path.read_text(errors="replace").splitlines()
               if line.strip() and not line.lstrip().startswith("#"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("trees", nargs="+")
    args = parser.parse_args()

    record = {
        "source_commit": source_commit(),
        "clang": first_line(["clang", "--version"]),
        "aflplusplus": re.sub(r"\x1b\[[0-9;]*m", "", first_line(["afl-fuzz", "-h"])),
        "aflplusplus_commit": os.environ.get("AFLPP_COMMIT", "unknown"),
        "pins": versions_env(),
        "binaries": {},
        "dictionaries": {},
    }
    missing = []
    for tree in args.trees:
        for path in binaries(tree):
            rel = str(path.relative_to(ROOT))
            if not path.is_file():
                missing.append(rel)
                continue
            record["binaries"][rel] = {"sha256": sha256(path), "bytes": path.stat().st_size,
                                       "built_with": features(path)}
        for d in (ROOT / "build" / "eval" / tree / "afl" / "autodict.dict",
                  ROOT / "build" / "eval" / tree / "uh-afl" / "autodict.dict"):
            record["dictionaries"][str(d.relative_to(ROOT))] = dict_tokens(d)
    record["dictionaries"]["corpus/lwip.dict"] = dict_tokens(ROOT / "corpus" / "lwip.dict")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    if missing:
        print("missing binaries: " + ", ".join(missing), file=sys.stderr)
        return 1
    print(f"wrote {args.out}: {len(record['binaries'])} binaries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
