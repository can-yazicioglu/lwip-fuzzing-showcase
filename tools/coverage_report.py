#!/usr/bin/env python3
"""Source-based coverage of the lwIP tree for one corpus, both ways.

Runs the coverage build (build/<flavor>/cov_lwip) over every input in a
corpus and produces, for one tree:

  - an llvm-cov HTML report under the output directory,
  - an llvm-cov text report next to it,
  - a per-file Markdown table with real line and function percentages,
  - the two headline totals, each labelled:
      boot plus inputs   the whole coverage build, boot included,
      inputs only        one profile per input, added up, boot excluded.

Every number is computed twice, from the llvm-cov JSON export and from the
TOTAL row of llvm-cov report, and the run fails if the two disagree, the same
double check tools/check_coverage.py makes. The boot-excluded total is the
honest measure of what a corpus reaches, so it is the one the table reports
per file.

Usage: tools/coverage_report.py --flavor NAME --corpus DIR [--out DIR] [--table FILE]
Must not run as root.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from check_coverage import export_json, json_totals, report_totals
from harnessrun import ROOT, harness_binary, llvm_tool, merge_profile, run_coverage


def corpus_inputs(corpus: Path) -> list[Path]:
    files = sorted(f for f in corpus.rglob("*") if f.is_file())
    if not files:
        raise SystemExit(f"no inputs under {corpus}")
    return files


def profiles_both_ways(flavor: str, inputs: list[Path], workdir: Path) -> tuple[Path, Path]:
    """Return (boot plus inputs, inputs only) indexed profiles."""
    # Boot plus inputs: one profile for the whole run.
    whole = run_coverage(flavor, inputs, workdir / "whole")
    boot_inputs = merge_profile(whole, out=workdir / "boot_plus_inputs.profdata")
    # Inputs only: one profile per input, none of which holds the boot.
    rundir = run_coverage(flavor, inputs, workdir / "per_input", per_input=True)
    raws = [rundir / f"input-{i}.profraw" for i in range(1, len(inputs) + 1)]
    missing = [r for r in raws if not r.is_file()]
    if missing:
        raise RuntimeError(f"no per-input profile for {len(missing)} input(s), first {missing[0]}")
    inputs_only = merge_profile(*raws, out=workdir / "inputs_only.profdata")
    return boot_inputs, inputs_only


def html_report(flavor: str, profdata: Path, out_dir: Path) -> None:
    ours = _tree_regex()
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run([llvm_tool("llvm-cov"), "show", "-format=html", f"-output-dir={out_dir}",
                    f"-instr-profile={profdata}", f"-ignore-filename-regex={ours}",
                    "-show-line-counts-or-regions", str(harness_binary(flavor, "cov_lwip"))], check=True)


def text_report(flavor: str, profdata: Path, out_file: Path) -> None:
    ours = _tree_regex()
    out = subprocess.run([llvm_tool("llvm-cov"), "report", f"-instr-profile={profdata}",
                          f"-ignore-filename-regex={ours}", str(harness_binary(flavor, "cov_lwip"))],
                         capture_output=True, text=True, check=True).stdout
    out_file.write_text(out)


def _tree_regex() -> str:
    import re
    return "^" + re.sub(r"([.\[\]()*+?{}|^$\\])", r"\\\1", str(ROOT / "src")) + "/"


def per_file_rows(data: dict, flavor: str) -> list[tuple[str, int, int, int, int]]:
    """(path relative to the tree, lines, covered lines, functions, covered
    functions) for every lwIP file, sorted by path."""
    prefix = str(ROOT / "third_party" / f"lwip-{flavor}") + "/"
    rows = []
    for f in data["files"]:
        name = f["filename"]
        if not name.startswith(prefix):
            continue
        s = f["summary"]
        rows.append((name[len(prefix):], s["lines"]["count"], s["lines"]["covered"],
                     s["functions"]["count"], s["functions"]["covered"]))
    return sorted(rows)


def write_table(path: Path, flavor: str, rows: list, inputs_only: tuple[int, int, int, int],
                boot_plus: tuple[int, int, int, int], n_inputs: int) -> None:
    lines, covered, functions, fcovered = inputs_only

    def pct(a: int, b: int) -> str:
        return f"{100.0 * a / b:.1f}%" if b else "n/a"

    bl, bcov, bfn, bfcov = boot_plus
    intro = (f"Source coverage of the lwIP tree from {n_inputs} corpus input(s). The "
             "per-file table and its TOTAL count only what the inputs execute, with the "
             "boot excluded. For reference, counting the boot as well brings the tree to "
             f"{pct(bcov, bl)} of lines and {pct(bfcov, bfn)} of functions. Files the "
             "harness does not compile are not listed.")
    out = [f"### {flavor}", "", intro, "",
           "| File | Lines | Line coverage | Functions | Function coverage |",
           "| ---- | ----: | ----: | ----: | ----: |"]
    for name, ln, cov, fn, fcov in rows:
        out.append(f"| {name} | {ln} | {pct(cov, ln)} | {fn} | {pct(fcov, fn)} |")
    out.append(f"| **TOTAL** | **{lines}** | **{pct(covered, lines)}** | "
               f"**{functions}** | **{pct(fcovered, functions)}** |")
    out.append("")
    path.write_text("\n".join(out))


def main() -> int:
    from harnessrun import FLAVORS
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--flavor", required=True, choices=FLAVORS)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=None, help="directory for the HTML and text reports")
    parser.add_argument("--table", type=Path, default=None, help="write the per-file Markdown table here")
    parser.add_argument("--workdir", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.out or ROOT / "out" / "coverage" / args.flavor
    workdir = args.workdir or ROOT / "build" / args.flavor / "coverage_report"
    inputs = corpus_inputs(args.corpus)

    boot_inputs, inputs_only = profiles_both_ways(args.flavor, inputs, workdir)

    # Reports come from the inputs-only profile, the honest corpus measure.
    html_report(args.flavor, inputs_only, out_dir / "html")
    text_report(args.flavor, inputs_only, out_dir / "report.txt")

    print(f"{len(inputs)} input(s) from {args.corpus} on {args.flavor}")
    results = {}
    for label, profdata in (("boot plus inputs", boot_inputs), ("inputs only, boot excluded", inputs_only)):
        data = export_json(args.flavor, profdata)
        jt = json_totals(data, args.flavor)
        rt = report_totals(args.flavor, profdata)
        if jt != rt:
            print(f"  {label}: the llvm-cov export and report totals disagree: {jt} vs {rt}")
            return 1
        lines, covered, functions, fcovered = jt
        print(f"  {label}: lines {covered}/{lines} ({100.0 * covered / lines:.2f}%), "
              f"functions {fcovered}/{functions} ({100.0 * fcovered / functions:.2f}%)")
        results[label] = (data, jt)

    if args.table:
        data, jt = results["inputs only, boot excluded"]
        _, boot_jt = results["boot plus inputs"]
        write_table(args.table, args.flavor, per_file_rows(data, args.flavor), jt, boot_jt, len(inputs))
        print(f"  per-file table written to {args.table}")
    print(f"  HTML report: {out_dir / 'html' / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
