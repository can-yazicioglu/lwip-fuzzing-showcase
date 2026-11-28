#!/usr/bin/env python3
"""Source-level differential coverage of the NXP fork against upstream lwIP.

The NXP fork branches from upstream lwIP at the commit pinned as
LWIP_NXP_MERGE_BASE in third_party/versions.env, so the fork's own changes
are exactly git diff <merge base> <NXP commit> -- src. This measures which of
the lines NXP added or changed the harness reaches, as inputs-only line
coverage (one profile per input, the boot excluded) of each tree's coverage
build over a corpus.

    tools/diff_coverage.py --corpus nxp=DIR [--corpus master=DIR ...]
        [--trials NAME] [--workers N] [--note TEXT] [--markdown FILE]
        [--json FILE]
    tools/diff_coverage.py --check FILE

Give the NXP tree's corpus and, for comparison, the corpus of any upstream
tree. For each file NXP added or changed, the report gives the executable
lines NXP added or changed, how many of them the corpus reaches, and the
whole file's line coverage in every tree given. It lists the functions NXP
added or changed as reached or not reached. Changed files that the harness
does not compile (applications such as httpsrv and lwiperf) are listed
separately as out of scope for a packet-input fuzzer.

Every number is computed twice and the two ways must agree: the lines from
llvm-cov's LCOV export and again from llvm-cov show, the functions from the
LCOV export and again from the JSON export. Both ways read llvm-cov's
per-file line view, which also counts the lines of a macro definition that
ran through its expansions. A file can therefore have a few more lines here
than in the per-file tables of docs/coverage.md, which come from llvm-cov's
function summaries.

With --trials NAME every trial of scripts/trials.sh (out/fuzz/NAME-tI) is
also measured on its own, the seed corpus plus that trial's corpus, for
every tree given, so the report gives the median and the range over the
trials next to the merged corpus. --check recomputes every total and
statistic of a committed JSON report from its own per-file and per-trial
values.

Must not run as root. Nothing about crashes is read or written: the inputs
are corpora, and the outputs are line and function counts.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_coverage import export_json
from coverage_report import corpus_inputs
from harnessrun import (
    FLAVORS,
    ROOT,
    harness_binary,
    llvm_tool,
    merge_profile,
    run_coverage,
)
from trial_stats import spread, trial_dirs

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
NXP_TREE = ROOT / "third_party" / "lwip-nxp"
MIN_TRIALS = 3
# One line of llvm-cov show's text view, "<line>|<count>|<source>". The count
# is empty for a line that is not executable and abbreviated above 999, as
# in 1.23k.
SHOW_LINE = re.compile(r"^\s*(\d+)\|\s*([0-9.]+[kMGTPEZY]?)?\s*\|")


def pinned(name: str) -> str:
    """A value from third_party/versions.env."""
    for line in (ROOT / "third_party" / "versions.env").read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == name:
            return value.strip()
    raise SystemExit(f"{name} is not set in third_party/versions.env")


def nxp_changes(base: str, head: str) -> dict:
    """NXP's own changes under src/, from git: the lines NXP added or changed
    per file (numbered as in the NXP tree), and the new and removed files.
    Paths are relative to the tree, like src/core/ipv6/nd6.c."""
    diff = subprocess.run(["git", "-C", str(NXP_TREE), "diff", "--unified=0", "--no-color",
                           "--no-renames", "--no-ext-diff", base, head, "--", "src"],
                          capture_output=True, text=True, check=True).stdout
    changed: dict[str, set[int]] = {}
    new_files: set[str] = set()
    removed: set[str] = set()
    path = old = None
    is_new = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            path = old = None
            is_new = False
        elif line.startswith("new file mode"):
            is_new = True
        elif line.startswith("--- "):
            old = line[4:].removeprefix("a/")
        elif line.startswith("+++ "):
            target = line[4:]
            if target == "/dev/null":
                path = None
                if old:
                    removed.add(old)
                continue
            path = target.removeprefix("b/")
            changed.setdefault(path, set())
            if is_new:
                new_files.add(path)
        elif path is not None and (m := HUNK.match(line)):
            start, count = int(m.group(1)), int(m.group(2) or 1)
            changed[path].update(range(start, start + count))
    return {"changed": changed, "new": new_files, "removed": removed}


def lcov(flavor: str, profdata: Path) -> dict[str, dict]:
    """Line and function coverage of one tree's lwIP files from llvm-cov's
    LCOV export: path relative to the tree -> {"lines": {line: count},
    "functions": {name: [first line, count]}}. The harness's own files,
    outside third_party, are left out."""
    out = subprocess.run([llvm_tool("llvm-cov"), "export", "-format=lcov",
                          f"-instr-profile={profdata}", str(harness_binary(flavor, "cov_lwip"))],
                         capture_output=True, text=True, check=True).stdout
    prefix = str(ROOT / "third_party") + "/"
    files: dict[str, dict] = {}
    cur = None
    for line in out.splitlines():
        tag, _, rest = line.partition(":")
        if tag == "SF":
            cur = None
            if rest.startswith(prefix) and "/" in rest[len(prefix):]:
                rel = rest[len(prefix):].split("/", 1)[1]  # drop lwip-<tree>/
                cur = files.setdefault(rel, {"lines": {}, "functions": {}})
        elif cur is None:
            continue
        elif tag == "DA":
            ln, cnt = rest.split(",")[:2]
            cur["lines"][int(ln)] = cur["lines"].get(int(ln), 0) + int(cnt)
        elif tag == "FN":
            first, _, name = rest.partition(",")
            cur["functions"].setdefault(name.rsplit(",", 1)[-1], [int(first), 0])
        elif tag == "FNDA":
            cnt, _, name = rest.partition(",")
            cur["functions"].setdefault(name, [0, 0])[1] += int(cnt)
    return files


def line_coverage(cov: dict | None) -> tuple[int, int] | None:
    """(covered lines, executable lines) of one file, or None if absent."""
    if cov is None:
        return None
    lines = cov["lines"]
    return sum(1 for c in lines.values() if c > 0), len(lines)


def touched_functions(cov: dict, lines: set[int]) -> list[tuple[str, int]]:
    """The functions of a file that contain one of the given executable
    lines, as (name, execution count). A function spans from its first line
    to the line before the next function starts."""
    funcs = sorted(((first, name, count) for name, (first, count) in cov["functions"].items()
                    if first > 0))
    hits = []
    for i, (first, name, count) in enumerate(funcs):
        end = funcs[i + 1][0] - 1 if i + 1 < len(funcs) else float("inf")
        if any(first <= ln <= end for ln in lines):
            hits.append((name.split(":", 1)[-1], count))  # static functions carry file:
    return hits


def area(path: str) -> str:
    """The part of lwIP a file belongs to, such as core/ipv6 or apps/httpsrv."""
    parts = path.split("/")[1:]  # drop src/
    if parts[0] in ("apps", "core") and len(parts) > 2:
        return "/".join(parts[:2])
    return parts[0] if len(parts) > 1 else "src"


def inputs_only_profile(flavor: str, inputs: list[Path], workdir: Path) -> Path:
    """One tree's coverage over the inputs as one indexed profile, merged from
    one profile per input so that the boot is left out."""
    shutil.rmtree(workdir, ignore_errors=True)
    rundir = run_coverage(flavor, inputs, workdir / "per_input", per_input=True)
    raws = [rundir / f"input-{i}.profraw" for i in range(1, len(inputs) + 1)]
    missing = [r for r in raws if not r.is_file()]
    if missing:
        raise SystemExit(f"{flavor}: no per-input profile for {len(missing)} input(s), "
                         f"first {missing[0]}")
    profdata = merge_profile(*raws, out=workdir / "inputs_only.profdata")
    shutil.rmtree(rundir)  # the per-input profiles are large and merged now
    return profdata


def show_lines(flavor: str, profdata: Path, paths: list[str]) -> dict[str, dict[int, bool]]:
    """The second way to read lines: for each given file of the tree, its
    executable lines and whether each one ran, from llvm-cov show."""
    if not paths:
        return {}
    tree = ROOT / "third_party" / f"lwip-{flavor}"
    out = subprocess.run([llvm_tool("llvm-cov"), "show", "-format=text", "-use-color=false",
                          f"-instr-profile={profdata}", str(harness_binary(flavor, "cov_lwip")),
                          *(str(tree / p) for p in paths)],
                         capture_output=True, text=True, check=True).stdout
    prefix = str(tree) + "/"
    files: dict[str, dict[int, bool]] = {}
    # Given one file, llvm-cov show prints no file name above its lines.
    cur = files.setdefault(paths[0], {}) if len(paths) == 1 else None
    for line in out.splitlines():
        if line.startswith(prefix) and line.endswith(":"):
            cur = files.setdefault(line[len(prefix):-1], {})
        elif cur is not None and (m := SHOW_LINE.match(line)) and m.group(2):
            cur[int(m.group(1))] = m.group(2) != "0"
    return files


def json_functions(flavor: str, profdata: Path) -> list[tuple[str, str, int, int, int]]:
    """The second way to read functions: (file, name, first line, last line,
    execution count) of every function whose body is in an lwIP file of the
    tree, from the JSON export. The lines span the function's regions in its
    own file (file id 0), so code expanded from a macro elsewhere does not
    stretch them."""
    prefix = str(ROOT / "third_party" / f"lwip-{flavor}") + "/"
    out = []
    for f in export_json(flavor, profdata)["functions"]:
        own = [r for r in f["regions"] if r[5] == 0]
        if own and f["filenames"] and f["filenames"][0].startswith(prefix):
            out.append((f["filenames"][0][len(prefix):], f["name"], min(r[0] for r in own),
                        max(r[2] for r in own), f["count"]))
    return out


def measure(flavor: str, inputs: list[Path], workdir: Path,
            changed: dict[str, set[int]]) -> dict[str, dict]:
    """One tree's inputs-only coverage over the inputs, from the LCOV export,
    checked against the second way: llvm-cov show for every line of every
    file NXP changed, and in the NXP tree the JSON export for the functions
    those changes touch. Stops when the two ways disagree."""
    profdata = inputs_only_profile(flavor, inputs, workdir)
    cov = lcov(flavor, profdata)
    paths = sorted(p for p in changed if p in cov)
    shown = show_lines(flavor, profdata, paths)
    for p in paths:
        if {ln: c > 0 for ln, c in cov[p]["lines"].items()} != shown.get(p):
            raise SystemExit(f"{flavor}: the LCOV export and llvm-cov show disagree on {p}")
    if flavor == "nxp":
        funcs = json_functions(flavor, profdata)
        for p in paths:
            executable = {ln for ln in changed[p] if ln in cov[p]["lines"]}
            one = {(name, count > 0) for name, count in touched_functions(cov[p], executable)}
            two = {(name.split(":", 1)[-1], count > 0) for f, name, first, last, count in funcs
                   if f == p and any(first <= ln <= last for ln in executable)}
            if one != two:
                raise SystemExit(f"nxp: the LCOV and JSON exports disagree on the functions NXP "
                                 f"changed in {p}: {sorted(one ^ two)}")
    return cov


def trial_inputs(trial: Path, flavor: str) -> list[Path]:
    """The seed corpus plus the corpus one trial grew for one tree."""
    corpus = trial / flavor / "corpus"
    grown = corpus_inputs(corpus) if corpus.is_dir() and any(corpus.iterdir()) else []
    return corpus_inputs(ROOT / "corpus" / "seed") + grown


def measure_trials(name: str, flavors: list[str], changes: dict, workers: int) -> dict:
    """Every trial of the set measured on its own for every tree, each number
    two ways, with the median and range over the trials of the NXP lines and
    functions reached and of every changed file's whole-file coverage."""
    jobs = [(flavor, t) for flavor in flavors for t in trial_dirs(name)
            if (t / flavor / "final_coverage.json").is_file()]

    def one(job: tuple[str, Path]) -> tuple[str, str, dict]:
        flavor, trial = job
        workdir = ROOT / "build" / flavor / "diff_coverage_trials" / trial.name
        cov = measure(flavor, trial_inputs(trial, flavor), workdir, changes["changed"])
        shutil.rmtree(workdir, ignore_errors=True)
        return flavor, trial.name, cov

    with ThreadPoolExecutor(max_workers=workers) as pool:
        measured = list(pool.map(one, jobs))
    per_tree: dict[str, list[tuple[str, dict]]] = {f: [] for f in flavors}
    for flavor, trial, cov in measured:
        per_tree[flavor].append((trial, cov))
    short = [f for f, v in per_tree.items() if len(v) < MIN_TRIALS]
    if short:
        raise SystemExit(f"{name}: fewer than {MIN_TRIALS} trials of {', '.join(short)}")
    nxp = [analyse(changes, {"nxp": cov})["totals"] for _, cov in per_tree["nxp"]]
    result = {"name": name, "trials": {f: [t for t, _ in v] for f, v in per_tree.items()},
              "nxp_executable": nxp[0]["executable"],
              "nxp_functions": nxp[0]["functions"],
              "nxp_reached": spread([t["reached"] for t in nxp]),
              "nxp_functions_reached": spread([t["functions_reached"] for t in nxp]),
              "whole_file": {}}
    if any(t["executable"] != nxp[0]["executable"] or t["functions"] != nxp[0]["functions"]
           for t in nxp):
        raise SystemExit("the NXP trials disagree on which lines and functions are executable")
    for path in sorted(changes["changed"]):
        for flavor, values in per_tree.items():
            per_trial = [line_coverage(cov.get(path)) for _, cov in values]
            if None in per_trial:
                continue
            lines = {v[1] for v in per_trial}
            if len(lines) != 1:
                raise SystemExit(f"{flavor}: the trials disagree on the executable lines of {path}")
            result["whole_file"].setdefault(path, {})[flavor] = {
                "lines": lines.pop(), "covered": spread([v[0] for v in per_trial])}
    return result


def analyse(changes: dict, coverage: dict[str, dict[str, dict]]) -> dict:
    nxp = coverage["nxp"]
    others = [f for f in coverage if f != "nxp"]
    files, functions, out_of_scope = [], [], []
    for path in sorted(changes["changed"]):
        lines = changes["changed"][path]
        cov = nxp.get(path)
        if cov is None:
            if lines:
                out_of_scope.append(path)
            continue
        executable = {ln for ln in lines if ln in cov["lines"]}
        reached = {ln for ln in executable if cov["lines"][ln] > 0}
        row = {"file": path, "area": area(path), "new_in_nxp": path in changes["new"],
               "lines_changed": len(lines), "executable": len(executable),
               "reached": len(reached),
               "whole_file": {f: line_coverage(coverage[f].get(path)) for f in ["nxp", *others]}}
        files.append(row)
        for name, count in touched_functions(cov, executable):
            functions.append({"function": name, "file": path, "area": row["area"],
                              "reached": count > 0})
    areas: dict[str, dict] = {}
    for row in files:
        a = areas.setdefault(row["area"], {"files": 0, "executable": 0, "reached": 0})
        a["files"] += 1
        a["executable"] += row["executable"]
        a["reached"] += row["reached"]
    return {"files": files, "functions": functions, "areas": areas,
            "out_of_scope": out_of_scope,
            "totals": {"executable": sum(r["executable"] for r in files),
                       "reached": sum(r["reached"] for r in files),
                       "functions": len(functions),
                       "functions_reached": sum(1 for f in functions if f["reached"])}}


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def to_markdown(report: dict) -> str:
    r, t = report, report["result"]["totals"]
    res = report["result"]
    tr = report.get("trials")
    base, head = r["merge_base"][:8], r["nxp_commit"][:8]
    others = [f for f in r["inputs"] if f != "nxp"]
    n_changed = len(r["changes"]["changed"])
    headers = [p for p in res["out_of_scope"] if p.endswith(".h")]
    sources = [p for p in res["out_of_scope"] if not p.endswith(".h")]
    apps = sorted({area(p) for p in sources if area(p).startswith("apps/")})
    lines = [
        "# Differential coverage of the NXP fork",
        "",
        (f"The NXP fork of lwIP (`mcux_main` at `{head}`) branches from upstream lwIP at "
         f"`{base}`. Its own changes are `git diff {base} {head} -- src`: {n_changed} files "
         f"changed or added ({len(r['changes']['new'])} of them new), "
         f"{len(r['changes']['removed'])} removed, and {r['changes']['lines']:,} lines added or "
         "changed."),
        "",
        ("This report measures which of those lines the harness reaches. The measure is the "
         "one in docs/coverage.md: inputs-only line coverage of each tree's coverage build, one "
         "profile per input with the boot excluded. Inputs: "
         + ", ".join(f"{f} {n:,} files" for f, n in r["inputs"].items()) + "."),
        "",
        ("Every number was read two ways, the lines from llvm-cov's LCOV export and again from "
         "llvm-cov show, the functions from the LCOV export and again from the JSON export, and "
         "the two agree. Both ways count the lines of a macro definition that ran through its "
         "expansions, so a file can have a few more lines here than in docs/coverage.md, whose "
         "per-file tables come from llvm-cov's function summaries."),
    ]
    if r.get("note"):
        lines += ["", r["note"]]
    lines += [
        "",
        "## Summary",
        "",
        (f"- The harness compiles {len(res['files'])} of the {n_changed} files NXP changed or "
         f"added. In them NXP added or changed {t['executable']:,} executable lines, and the "
         f"corpus reaches {t['reached']:,} of them ({pct(t['reached'], t['executable'])})."),
        (f"- NXP added or changed {t['functions']} functions in compiled code, and the corpus "
         f"reaches {t['functions_reached']} of them."),
        *([(f"- Each trial on its own, the seed corpus plus what that trial added, reaches a "
            f"median of {tr['nxp_reached']['median']:,g} of those lines (lowest "
            f"{tr['nxp_reached']['min']:,}, highest {tr['nxp_reached']['max']:,}) and "
            f"{tr['nxp_functions_reached']['median']:g} of the functions (lowest "
            f"{tr['nxp_functions_reached']['min']}, highest {tr['nxp_functions_reached']['max']}), "
            f"over {tr['nxp_reached']['trials']} trials of `{tr['name']}`.")] if tr else []),
        (f"- {len(sources)} changed source files are not compiled into the harness"
         + (f", mostly applications ({', '.join(apps)})" if apps else "")
         + ". A packet-input fuzzer does not exercise them, so they are out of scope and "
           "listed at the end."),
        (f"- {len(headers)} changed headers hold no executable lines in the build "
         "(declarations and macros), so line coverage does not apply to them."),
        "",
        "## By area",
        "",
        "| Area | Files | NXP lines, executable | Reached | Reached % |",
        "|------|:-----:|:---------------------:|:-------:|:---------:|",
    ]
    for name, a in sorted(res["areas"].items(), key=lambda kv: -kv[1]["executable"]):
        lines.append(f"| {name} | {a['files']} | {a['executable']:,} | {a['reached']:,} "
                     f"| {pct(a['reached'], a['executable'])} |")
    head_cols = " | ".join(f"Whole file, {f}" for f in ["nxp", *others])
    if tr:
        whole_intro = ("The first three columns count NXP's lines and what the merged corpus "
                       "reaches. The whole-file columns give each tree's line coverage of the "
                       f"same path in its {tr['nxp_reached']['trials']} trials of `{tr['name']}`, "
                       "measured one trial at a time: the median, then the lowest and the "
                       "highest trial in brackets. A dash means the file does not exist in that "
                       "tree.")
    else:
        whole_intro = ("Whole-file columns give every tree's line coverage of the same path, for "
                       "context. A dash means the file does not exist in that tree.")
    lines += ["", "## By file", "", whole_intro, "",
              f"| File | NXP lines, executable | Reached | Reached % | {head_cols} |",
              "|------|:---:|:---:|:---:|" + ":---:|" * (1 + len(others))]

    def whole(v: list | None) -> str:
        return "-" if v is None else f"{pct(v[0], v[1])} of {v[1]:,}"

    def whole_trials(path: str, flavor: str) -> str:
        w = tr["whole_file"].get(path, {}).get(flavor)
        if w is None:
            return "-"
        c, n = w["covered"], w["lines"]
        return f"{pct(c['median'], n)} ({pct(c['min'], n)} to {pct(c['max'], n)}) of {n:,}"

    for row in sorted(res["files"], key=lambda x: (x["area"], x["file"])):
        if not row["executable"]:
            continue
        new = " (new)" if row["new_in_nxp"] else ""
        if tr:
            cols = " | ".join(whole_trials(row["file"], f) for f in ["nxp", *others])
        else:
            cols = " | ".join(whole(row["whole_file"][f]) for f in ["nxp", *others])
        lines.append(f"| `{row['file']}`{new} | {row['executable']:,} | {row['reached']:,} "
                     f"| {pct(row['reached'], row['executable'])} | {cols} |")
    def by_file(reached: bool) -> list[str]:
        groups: dict[str, list[str]] = {}
        for f in res["functions"]:
            if f["reached"] == reached:
                groups.setdefault(f["file"], []).append(f["function"])
        return ([f"- `{path}`: " + ", ".join(f"`{n}`" for n in sorted(set(names)))
                 for path, names in sorted(groups.items())] or ["- none"])

    lines += ["", "## Functions NXP added or changed", "",
              f"Reached by the corpus ({t['functions_reached']} of {t['functions']}):", "",
              *by_file(True), "",
              (f"Not reached by any input ({t['functions'] - t['functions_reached']}). Some of "
               "them, such as netif_add, run only during the boot, which this measure leaves "
               "out, so they are not reachable from a packet:"), "",
              *by_file(False), "",
              "## Not compiled into the harness", ""]
    lines += [f"- `{p}`" for p in sources] or ["- none"]
    lines += ["", "## Changed headers without executable lines", ""]
    lines += [f"- `{p}`" for p in headers] or ["- none"]
    return "\n".join(lines) + "\n"


def check_report(path: Path) -> int:
    """Recompute every total and statistic of a committed JSON report from
    its own per-file and per-trial values. 0 when everything matches."""
    r = json.loads(path.read_text())
    if "crash" in json.dumps(r).lower():
        print("the report mentions crashes, which must stay private")
        return 1
    res, problems = r["result"], []
    files, functions = res["files"], res["functions"]
    totals = {"executable": sum(f["executable"] for f in files),
              "reached": sum(f["reached"] for f in files),
              "functions": len(functions),
              "functions_reached": sum(1 for f in functions if f["reached"])}
    if totals != res["totals"]:
        problems.append(f"totals {res['totals']} recompute as {totals}")
    areas: dict[str, dict] = {}
    for f in files:
        a = areas.setdefault(f["area"], {"files": 0, "executable": 0, "reached": 0})
        a["files"] += 1
        a["executable"] += f["executable"]
        a["reached"] += f["reached"]
        if not f["reached"] <= f["executable"] <= f["lines_changed"]:
            problems.append(f"{f['file']}: reached, executable and changed lines out of order")
    if areas != res["areas"]:
        problems.append("the areas do not add up from the files")
    if r["changes"]["lines"] != sum(r["changes"]["changed"].values()):
        problems.append("the changed line count does not add up from the files")
    if r.get("computed_twice") is not True:
        problems.append("the report does not say that its numbers were read two ways")
    tr = r.get("trials")
    if not tr:
        problems.append("the report has no per-trial measurement (make it with --trials)")
    else:
        stats = [("NXP lines reached", tr["nxp_reached"]),
                 ("NXP functions reached", tr["nxp_functions_reached"])]
        stats += [(f"{flavor} {path}", w["covered"]) for path, per in tr["whole_file"].items()
                  for flavor, w in per.items()]
        for label, st in stats:
            if spread(st["values"]) != st:
                problems.append(f"{label}: the statistics do not recompute from the values")
        few = [f for f, names in tr["trials"].items() if len(names) < MIN_TRIALS]
        if few:
            problems.append(f"fewer than {MIN_TRIALS} trials of {', '.join(few)}")
        if (tr["nxp_executable"] != totals["executable"]
                or tr["nxp_functions"] != totals["functions"]):
            problems.append("the trials and the merged corpus disagree on what is executable")
    t = totals
    print(f"NXP changes {r['merge_base'][:8]}..{r['nxp_commit'][:8]}: {len(files)} compiled files, "
          f"{t['executable']} executable NXP lines, the merged corpus reaches {t['reached']} "
          f"({pct(t['reached'], t['executable'])}) and {t['functions_reached']} of "
          f"{t['functions']} functions")
    ch = r["changes"]
    print(f"the diff touches {len(ch['changed'])} files under src/ ({len(ch['new'])} of them new), "
          f"and the harness compiles {len(files)} of them")
    for f in sorted(files, key=lambda f: -f["executable"])[:3]:
        print(f"  {f['file']}: {f['executable']} executable NXP lines, {f['reached']} reached "
              f"({pct(f['reached'], f['executable'])})")
    print(f"functions NXP added or changed that the merged corpus does not reach: "
          f"{t['functions'] - t['functions_reached']}")
    if tr:
        a, b = tr["nxp_reached"], tr["nxp_functions_reached"]
        print(f"per trial, {a['trials']} trials of {tr['name']}: lines reached median {a['median']:g} "
              f"(lowest {a['min']}, highest {a['max']}), functions median {b['median']:g} "
              f"(lowest {b['min']}, highest {b['max']})")
    for problem in problems:
        print(f"MISMATCH: {problem}")
    if problems:
        return 1
    print("report verified")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--corpus", action="append", default=[], metavar="TREE=DIR",
                        help="a tree and its corpus, nxp required, repeat for more trees")
    parser.add_argument("--trials", default=None, metavar="NAME",
                        help="also measure every trial of this set on its own")
    parser.add_argument("--workers", type=int, default=4,
                        help="trials measured at the same time (default 4)")
    parser.add_argument("--note", default="", help="one sentence on where the corpora come from")
    parser.add_argument("--markdown", type=Path, default=None, help="write the report here")
    parser.add_argument("--json", type=Path, default=None, help="write the full result here")
    parser.add_argument("--check", type=Path, default=None, metavar="FILE",
                        help="verify a committed JSON report instead of measuring")
    args = parser.parse_args()
    if args.check:
        return check_report(args.check)

    corpora: dict[str, Path] = {}
    for item in args.corpus:
        flavor, sep, d = item.partition("=")
        if not sep or flavor not in FLAVORS:
            parser.error(f"--corpus takes TREE=DIR with TREE one of {', '.join(FLAVORS)}")
        corpora[flavor] = Path(d)
    if "nxp" not in corpora:
        parser.error("the nxp tree's corpus is required")
    corpora = {"nxp": corpora.pop("nxp"), **corpora}

    base, head = pinned("LWIP_NXP_MERGE_BASE"), pinned("LWIP_NXP_COMMIT")
    changes = nxp_changes(base, head)
    coverage: dict[str, dict[str, dict]] = {}
    inputs: dict[str, int] = {}
    for flavor, corpus in corpora.items():
        files = corpus_inputs(corpus)
        inputs[flavor] = len(files)
        print(f"   {flavor}: measuring {len(files)} inputs (inputs only, boot excluded, two ways)")
        coverage[flavor] = measure(flavor, files, ROOT / "build" / flavor / "diff_coverage",
                                   changes["changed"])
    result = analyse(changes, coverage)
    trials = None
    if args.trials:
        print(f"   measuring every trial of {args.trials} on its own, {args.workers} at a time")
        trials = measure_trials(args.trials, list(corpora), changes, args.workers)
    report = {"nxp_commit": head, "merge_base": base, "inputs": inputs, "note": args.note,
              "changes": {"changed": {p: len(v) for p, v in changes["changed"].items()},
                          "new": sorted(changes["new"]), "removed": sorted(changes["removed"]),
                          "lines": sum(len(v) for v in changes["changed"].values())},
              "computed_twice": True, "trials": trials, "result": result}
    t = result["totals"]
    print(f"== NXP changes {base[:8]}..{head[:8]}: {len(changes['changed'])} files, "
          f"{report['changes']['lines']} lines added or changed")
    print(f"   compiled into the harness: {len(result['files'])} files, {t['executable']} executable "
          f"NXP lines, {t['reached']} reached ({pct(t['reached'], t['executable'])}), "
          f"{t['functions_reached']} of {t['functions']} NXP-touched functions reached")
    if trials:
        a, b = trials["nxp_reached"], trials["nxp_functions_reached"]
        print(f"   per trial ({a['trials']} trials): NXP lines reached median {a['median']:g} "
              f"(lowest {a['min']}, highest {a['max']}), functions median {b['median']:g} "
              f"(lowest {b['min']}, highest {b['max']})")
    print("   every number read two ways, and the two agree")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n")
        print(f"   wrote {args.json}")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(to_markdown(report))
        print(f"   wrote {args.markdown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
