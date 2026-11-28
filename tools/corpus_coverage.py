#!/usr/bin/env python3
"""Measure what a corpus covers in the fuzz build, exactly, as sets.

libFuzzer's own summary numbers cannot show that two corpora cover the same
code. Two of them were measured to be unfit for that (Phase 4, 2026-11-27):

- In fork mode the cov column is not an edge count. It starts from the seed
  corpus's feature count: on master the 17 seeds gave "cov: 2287 ft: 2287"
  in the first fork-mode status line, while a replay of the same seeds with
  -runs=0 reports 1473 edges and 2287 features. Later jobs add real edges
  on top, so the column grows, but its value is not a number of edges.
- The ft column includes libFuzzer's stack-depth feature, which clang turns
  on by default with -fsanitize=fuzzer on Linux. It records the deepest
  stack an input reached, and that depth moves by a few bytes with the
  random alignment of the stack, so one input gave stack-depth feature 48
  in 3 of 8 fresh processes and 49 in the other 5, and always 49 with
  address randomisation turned off. It is not code coverage.

This tool runs the fuzz build's -merge=1 over the given corpus directories
with a control file, into a scratch directory, and reads the control file.
Each input has a COV line with the edges it reached first and an FT line
with the features it reached first, so their unions are the corpus's edges
and features. A feature below 8 times the number of edge counters is an
edge-count feature (an edge's index times 8, plus a bucket for how often it
ran). The features just above that range are stack-depth features. Edges
and edge-count features are code coverage and are compared exactly. The
stack-depth features are counted and reported, never compared.

    tools/corpus_coverage.py measure --flavor NAME [--binary PATH]
        [--merged-out DIR] [--sets FILE] DIR...

prints the measurement as JSON: the counts, and a SHA-256 of each sorted
set, so that two measurements can be compared exactly. --merged-out keeps
the minimised corpus the merge wrote, and --sets writes the full sets.

    tools/corpus_coverage.py minimize --flavor NAME --campaign NAME --record FILE

minimises the seeds, the current corpus/min/NAME and the campaign's new
inputs out/fuzz/CAMPAIGN/NAME/corpus into a new corpus/min/NAME. It
measures the full input set and the minimised corpus, and replaces
corpus/min/NAME only if both have identical edge and edge-count feature
sets. The record FILE (JSON) holds both measurements.

    tools/corpus_coverage.py verify --flavor NAME --record FILE

is the re-runnable check of Gate 4. The record must show that the merge
kept every edge and edge-count feature, and measuring the committed
corpus/min/NAME again must give exactly the recorded sets, also with the
seeds added. It needs the same compiler as the record, since another
compiler numbers the edges differently.

Must not run as root, and everything it runs stays inside the repository.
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
import tempfile
from pathlib import Path

from harnessrun import FLAVORS, ROOT, harness_binary, refuse_root

LOADED = re.compile(r"INFO: Loaded (\d+) modules\s+\((\d+) inline 8-bit counters\)")
# libFuzzer's StackDepthStepFunction maps any stack depth to a value below
# this, and the stack-depth feature is that value plus 8 times the counters.
STACK_DEPTH_RANGE = 496


def _sha256(values: set[int]) -> str:
    return hashlib.sha256("\n".join(str(v) for v in sorted(values)).encode()).hexdigest()


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def _count_files(directory: Path) -> int:
    return sum(1 for f in directory.iterdir() if f.is_file())


def clang_version() -> str:
    out = subprocess.run(["clang", "--version"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()[0].strip()


def parse_control(path: Path) -> tuple[list[str], dict[int, list[int]], dict[int, list[int]]]:
    """File names, and the FT and COV numbers per file index, of a merge
    control file."""
    lines = path.read_text().splitlines()
    n_files = int(lines[0])
    n_first = int(lines[1])
    if n_first != 0:
        raise SystemExit(f"{path}: the merge had {n_first} files in its output directory already")
    names = lines[2:2 + n_files]
    ft: dict[int, list[int]] = {}
    cov: dict[int, list[int]] = {}
    for line in lines[2 + n_files:]:
        kind, index, *rest = line.split()
        i = int(index)
        if kind == "STARTED":
            continue
        if kind not in ("FT", "COV"):
            raise SystemExit(f"{path}: unexpected control file line {line[:60]!r}")
        table = ft if kind == "FT" else cov
        if i in table:
            raise SystemExit(f"{path}: file {i} has two {kind} lines")
        table[i] = [int(v) for v in rest]
    return names, ft, cov


def measure(flavor: str, dirs: list[Path], binary: Path | None = None,
            merged_out: Path | None = None) -> tuple[dict, dict[str, set[int]]]:
    """Merge dirs into a scratch directory (or merged_out) and return the
    measurement and the full sets."""
    refuse_root()
    binary = binary or harness_binary(flavor, "fuzz_lwip")
    for d in dirs:
        if not d.is_dir():
            raise SystemExit(f"no corpus directory {d}")
    scratch = ROOT / "build" / flavor
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="corpus_coverage.", dir=scratch) as tmp:
        work = Path(tmp)
        out = merged_out if merged_out is not None else work / "merged"
        if out.exists() and any(out.iterdir()):
            raise SystemExit(f"{out} is not empty")
        out.mkdir(parents=True, exist_ok=True)
        control = work / "control.txt"
        cmd = [str(binary), "-merge=1", f"-merge_control_file={control}", str(out), *map(str, dirs)]
        proc = subprocess.run(cmd, env=dict(os.environ, TMPDIR=str(work)), capture_output=True,
                              text=True, check=False)
        log = proc.stderr
        if proc.returncode != 0:
            raise SystemExit(f"the merge failed with status {proc.returncode}:\n{log[-3000:]}")
        loaded = set(LOADED.findall(log))
        if len(loaded) != 1 or next(iter(loaded))[0] != "1":
            raise SystemExit(f"expected one instrumented module with one counter count, got {loaded}")
        counters = int(next(iter(loaded))[1])
        names, ft, cov = parse_control(control)
        unfinished = [names[i] for i in range(len(names)) if i not in ft or i not in cov]
        if unfinished:
            raise SystemExit(f"{len(unfinished)} input(s) did not finish in the merge (crash, "
                             f"timeout or out of memory), for example {unfinished[0]}")
        kept = _count_files(out)

    limit = 8 * counters
    edges = {e for values in cov.values() for e in values}
    features = {f for values in ft.values() for f in values}
    edge_count = {f for f in features if f < limit}
    stack_depth = {f - limit for f in features if f >= limit}
    if any(v >= STACK_DEPTH_RANGE for v in stack_depth):
        raise SystemExit("features beyond the stack-depth range: is value profiling on?")
    if any(e >= counters for e in edges):
        raise SystemExit("an edge index is beyond the number of counters")
    result = {
        "flavor": flavor,
        "binary": _rel(binary),
        "binary_sha256": _file_sha256(binary),
        "compiler": clang_version(),
        "edge_counters": counters,
        "input_dirs": {_rel(d): _count_files(d) for d in dirs},
        "files": len(names),
        "files_kept_by_merge": kept,
        "edges": len(edges),
        "edge_count_features": len(edge_count),
        "stack_depth_features": len(stack_depth),
        "libfuzzer_features": len(features),
        "edges_sha256": _sha256(edges),
        "edge_count_features_sha256": _sha256(edge_count),
    }
    sets = {"edges": edges, "edge_count_features": edge_count, "stack_depth_features": stack_depth}
    return result, sets


def compare(a: dict[str, set[int]], b: dict[str, set[int]], names: tuple[str, str]) -> bool:
    """Print how two measurements' sets differ. True when the edges and the
    edge-count features are identical."""
    same = True
    for key in ("edges", "edge_count_features", "stack_depth_features"):
        only_a = sorted(a[key] - b[key])
        only_b = sorted(b[key] - a[key])
        if not only_a and not only_b:
            print(f"   {key}: identical, {len(a[key])}")
            continue
        note = "" if key != "stack_depth_features" else " (not code coverage, not compared)"
        print(f"   {key}: {len(a[key])} in {names[0]}, {len(b[key])} in {names[1]}, "
              f"{len(only_a)} only in {names[0]} {only_a[:5]}, "
              f"{len(only_b)} only in {names[1]} {only_b[:5]}{note}")
        if key != "stack_depth_features":
            same = False
    return same


def cmd_measure(args: argparse.Namespace) -> int:
    result, sets = measure(args.flavor, args.dirs, args.binary, args.merged_out)
    if args.sets:
        args.sets.write_text(json.dumps({k: sorted(v) for k, v in sets.items()}))
    print(json.dumps(result, indent=2))
    return 0


def cmd_minimize(args: argparse.Namespace) -> int:
    flavor = args.flavor
    campaign_corpus = ROOT / "out" / "fuzz" / args.campaign / flavor / "corpus"
    if not campaign_corpus.is_dir():
        raise SystemExit(f"no campaign corpus at {_rel(campaign_corpus)}")
    current = ROOT / "corpus" / "min" / flavor
    inputs = [ROOT / "corpus" / "seed"]
    if current.is_dir() and any(current.iterdir()):
        inputs.append(current)
    inputs.append(campaign_corpus)
    scratch = ROOT / "build" / flavor
    scratch.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="minimize.", dir=scratch))
    try:
        print(f"== {flavor}: merging {', '.join(_rel(d) for d in inputs)}")
        before, before_sets = measure(flavor, inputs, merged_out=work / "min")
        print(f"== {flavor}: measuring the merged corpus again ({before['files_kept_by_merge']} files)")
        after, after_sets = measure(flavor, [work / "min"], merged_out=work / "remerged")
        print(f"   before: {before['files']} files, {before['edges']} edges, "
              f"{before['edge_count_features']} edge-count features, "
              f"{before['stack_depth_features']} stack-depth features")
        print(f"   after:  {after['files']} files, {after['edges']} edges, "
              f"{after['edge_count_features']} edge-count features, "
              f"{after['stack_depth_features']} stack-depth features")
        same = compare(before_sets, after_sets, ("the full set", "the merged corpus"))
        record = {
            "campaign": args.campaign,
            "flavor": flavor,
            "compiler": before["compiler"],
            "binary_sha256": before["binary_sha256"],
            "edge_counters": before["edge_counters"],
            "before": before,
            "after": after,
            "edges_equal": before_sets["edges"] == after_sets["edges"],
            "edge_count_features_equal": before_sets["edge_count_features"] == after_sets["edge_count_features"],
            "files_kept_by_a_second_merge": after["files_kept_by_merge"],
        }
        if not same:
            print(f"   FAIL: the merge changed the coverage, corpus/min/{flavor} is left as it was")
            return 1
        if current.exists():
            shutil.rmtree(current)
        current.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(work / "min"), str(current))
        record["after"]["input_dirs"] = {_rel(current): _count_files(current)}
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(json.dumps(record, indent=2) + "\n")
        print(f"   coverage preserved: corpus/min/{flavor} keeps every edge and edge-count feature "
              f"in {after['files']} of {before['files']} files. Record: {_rel(args.record)}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def cmd_verify(args: argparse.Namespace) -> int:
    flavor = args.flavor
    record = json.loads(args.record.read_text())
    before, after = record["before"], record["after"]
    ok = True

    def need(cond: bool, what: str) -> None:
        nonlocal ok
        print(f"   {'ok' if cond else 'FAIL'}: {what}")
        ok = ok and cond

    print(f"== {flavor}: record {_rel(args.record)} (campaign {record['campaign']})")
    need(record["edges_equal"] and record["edge_count_features_equal"]
         and before["edges_sha256"] == after["edges_sha256"]
         and before["edge_count_features_sha256"] == after["edge_count_features_sha256"],
         f"the merge kept every edge ({before['edges']}) and edge-count feature "
         f"({before['edge_count_features']}) of the full set")
    need(after["files"] < before["files"],
         f"the merge cut the corpus from {before['files']} to {after['files']} files")
    corpus = ROOT / "corpus" / "min" / flavor
    need(corpus.is_dir() and _count_files(corpus) == after["files"],
         f"corpus/min/{flavor} holds the {after['files']} recorded files")
    if not ok:
        return 1
    now, _ = measure(flavor, [corpus])
    if now["compiler"] != record["compiler"] or now["edge_counters"] != record["edge_counters"]:
        print(f"   note: recorded with {record['compiler']} and {record['edge_counters']} edge counters, "
              f"this build has {now['compiler']} and {now['edge_counters']}. Edges are numbered "
              f"per build, so run scripts/minimize.sh again to make a record for this build.")
    need(now["edges_sha256"] == after["edges_sha256"]
         and now["edge_count_features_sha256"] == after["edge_count_features_sha256"],
         f"measured again now, corpus/min/{flavor} has the recorded sets of edges and edge-count "
         f"features (now {now['edges']} and {now['edge_count_features']}, recorded "
         f"{after['edges']} and {after['edge_count_features']})")
    with_seeds, _ = measure(flavor, [corpus, ROOT / "corpus" / "seed"])
    need(with_seeds["edges_sha256"] == now["edges_sha256"]
         and with_seeds["edge_count_features_sha256"] == now["edge_count_features_sha256"],
         f"adding the committed seeds adds no edge and no edge-count feature (with them "
         f"{with_seeds['edges']} and {with_seeds['edge_count_features']})")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("measure", help="measure the coverage of corpus directories")
    m.add_argument("--flavor", required=True, choices=FLAVORS)
    m.add_argument("--binary", type=Path, default=None, help="fuzzer binary (default build/<flavor>/fuzz_lwip)")
    m.add_argument("--merged-out", type=Path, default=None, help="keep the merged corpus here")
    m.add_argument("--sets", type=Path, default=None, help="write the full sets here as JSON")
    m.add_argument("dirs", type=Path, nargs="+")
    n = sub.add_parser("minimize", help="minimise a campaign's corpus into corpus/min/<flavor>")
    n.add_argument("--flavor", required=True, choices=FLAVORS)
    n.add_argument("--campaign", required=True)
    n.add_argument("--record", type=Path, required=True)
    v = sub.add_parser("verify", help="check a committed minimised corpus against its record")
    v.add_argument("--flavor", required=True, choices=FLAVORS)
    v.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "measure":
        return cmd_measure(args)
    if args.command == "minimize":
        return cmd_minimize(args)
    return cmd_verify(args)


if __name__ == "__main__":
    sys.exit(main())
