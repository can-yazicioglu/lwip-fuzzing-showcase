#!/usr/bin/env python3
"""Check that inputs reach given functions, counted in two independent ways.

Runs the coverage build (build/<flavor>/cov_lwip) on the inputs in one
process, then reads the execution count of every required function twice:

  1. from the llvm-cov JSON export, which maps the counters to source code,
  2. from the raw counters in the profile, read with llvm-profdata.

A function passes when both counts agree and are above zero. The line and
function totals for the lwIP sources are also computed twice, by summing
the per-file JSON summaries and from the TOTAL row of llvm-cov report.

By default the counts include the lwIP boot, which runs once before the
first input. With --exclude-boot the build writes one profile per input
instead (the boot is in none of them) and the counts are those profiles
added together, so they show only what the inputs themselves executed.

Usage: tools/check_coverage.py --flavor NAME [--exclude-boot] --require FILE:FUNCTION... INPUT...
FILE is relative to the lwIP tree, for example src/core/dns.c:dns_recv.
Exits with status 1 if any required function is missed or the two
methods disagree. Must not run as root.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from harnessrun import (
    FLAVORS,
    ROOT,
    harness_binary,
    llvm_tool,
    merge_profile,
    profile_counters,
    run_coverage,
)


def lwip_root(flavor: str) -> Path:
    return ROOT / "third_party" / f"lwip-{flavor}"


def export_json(flavor: str, profdata: Path) -> dict:
    out = subprocess.run([llvm_tool("llvm-cov"), "export", "-format=text", f"-instr-profile={profdata}",
                          str(harness_binary(flavor, "cov_lwip"))],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["data"][0]


def report_totals(flavor: str, profdata: Path) -> tuple[int, int, int, int]:
    """(lines, covered lines, functions, covered functions) from the TOTAL
    row of llvm-cov report, restricted to the lwIP tree."""
    # Everything outside the lwIP tree (the harness, the port, the config)
    # is left out. llvm-cov uses POSIX extended regular expressions.
    ours = "^" + re.sub(r"([.\[\]()*+?{}|^$\\])", r"\\\1", str(ROOT / "src")) + "/"
    out = subprocess.run([llvm_tool("llvm-cov"), "report", f"-instr-profile={profdata}",
                          f"-ignore-filename-regex={ours}", str(harness_binary(flavor, "cov_lwip"))],
                         capture_output=True, text=True, check=True).stdout
    total = [line for line in out.splitlines() if line.startswith("TOTAL")]
    if len(total) != 1:
        raise SystemExit("llvm-cov report printed no TOTAL row")
    # Columns: regions, missed, cover, functions, missed, executed, lines,
    # missed, cover, branches, missed, cover.
    cols = total[0].split()[1:]
    functions, functions_missed = int(cols[3]), int(cols[4])
    lines, lines_missed = int(cols[6]), int(cols[7])
    return lines, lines - lines_missed, functions, functions - functions_missed


def json_totals(data: dict, flavor: str) -> tuple[int, int, int, int]:
    prefix = str(lwip_root(flavor)) + "/"
    lines = covered = functions = fcovered = 0
    for f in data["files"]:
        if f["filename"].startswith(prefix):
            lines += f["summary"]["lines"]["count"]
            covered += f["summary"]["lines"]["covered"]
            functions += f["summary"]["functions"]["count"]
            fcovered += f["summary"]["functions"]["covered"]
    return lines, covered, functions, fcovered


def find_function(data: dict, path: Path, name: str) -> dict | None:
    """The JSON entry of one function. File-local (static) functions are
    named "<file>:<function>" by LLVM, global ones just "<function>"."""
    for f in data["functions"]:
        if f["name"].split(":")[-1] == name and Path(f["filenames"][0]) == path:
            return f
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--flavor", required=True, choices=FLAVORS)
    parser.add_argument("--require", action="append", default=[], metavar="FILE:FUNCTION")
    parser.add_argument("--exclude-boot", action="store_true",
                        help="count only what the inputs execute, not the boot before them")
    parser.add_argument("--workdir", type=Path, default=None)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()

    workdir = args.workdir or ROOT / "build" / args.flavor / "check_coverage"
    if args.exclude_boot:
        rundir = run_coverage(args.flavor, args.inputs, workdir, per_input=True)
        raws = [rundir / f"input-{i}.profraw" for i in range(1, len(args.inputs) + 1)]
        missing = [r for r in raws if not r.is_file()]
        if missing:
            raise RuntimeError(f"no per-input profile for {len(missing)} input(s), first {missing[0]}")
        scope = "inputs only, boot excluded"
    else:
        raws = [run_coverage(args.flavor, args.inputs, workdir)]
        scope = "boot plus inputs"
    profdata = merge_profile(*raws, out=workdir / "all.profdata")
    data = export_json(args.flavor, profdata)
    counters = profile_counters(*raws)

    ok = True
    print(f"{len(args.inputs)} input(s) on {args.flavor}, counting {scope}")
    print(f"{'function':28} {'file':34} {'json':>8} {'profdata':>9}  result")
    for item in args.require:
        rel, _, name = item.rpartition(":")
        path = lwip_root(args.flavor) / rel
        entry = find_function(data, path, name)
        if entry is None:
            print(f"{name:28} {rel:34} {'-':>8} {'-':>9}  NOT FOUND in the coverage mapping")
            ok = False
            continue
        json_count = entry["count"]
        raw_counts = counters.get(entry["name"])
        prof_count = raw_counts[1][0] if raw_counts else None
        if prof_count is None:
            result = "MISSING from the raw profile"
        elif json_count != prof_count:
            result = "MISMATCH between the two methods"
        elif json_count == 0:
            result = "MISSED"
        else:
            result = "hit"
        ok = ok and result == "hit"
        print(f"{name:28} {rel:34} {json_count:>8} {prof_count!s:>9}  {result}")

    jt = json_totals(data, args.flavor)
    rt = report_totals(args.flavor, profdata)
    for label, (lines, covered, functions, fcovered) in (("llvm-cov export", jt), ("llvm-cov report", rt)):
        print(f"lwIP totals ({label}, {scope}): lines {covered}/{lines} ({100.0 * covered / lines:.2f}%), "
              f"functions {fcovered}/{functions} ({100.0 * fcovered / functions:.2f}%)")
    if jt != rt:
        print("the two totals disagree")
        ok = False
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
