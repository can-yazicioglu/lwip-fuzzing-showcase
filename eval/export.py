#!/usr/bin/env python3
"""Export the measured numbers of a campaign as small files that can be checked.

    eval/export.py out/eval/NAME [OUTDIR]

For the write-up of a campaign that measure.py and stats.py have finished.
It reads stats.json and stats.md and, for every trial (never the .invalid
directories), coverage.json, meta.json, AFL++'s fuzzer_stats (only
execs_done, run_time and execs_per_sec) and, for the libFuzzer trials, only
the fork status lines of run.log, of which it keeps the run count, the time
and the job number. A fork job ends early when an input stops it, so the
last job number shows how often jobs were restarted. It never reads crash
or hang files and writes no crash counts.

It writes one file per section to OUTDIR (default /tmp/NAME-export) and
prints each file's size and the sha256 of its text without the final
newline, so that a copy made by hand can be checked against it. The last
line of comparisons.jsonl holds the other top-level fields of stats.json
(the campaign's name, the number of common files and the main arms).
"""

import hashlib
import io
import json
import pathlib
import re
import sys

if len(sys.argv) not in (2, 3):
    sys.exit(__doc__.split("\n\n")[1])
root = pathlib.Path(sys.argv[1])
outdir = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else f"/tmp/{root.name}-export")
_section = {"name": None, "buf": None}
_files = []


def section(name):
    flush()
    _section["name"], _section["buf"] = name, io.StringIO()


def emit(line):
    _section["buf"].write(line + "\n")


def flush():
    if _section["name"]:
        text = _section["buf"].getvalue()
        (outdir / _section["name"]).write_text(text)
        _files.append((_section["name"], text))
        _section["name"] = None


STATUS = re.compile(rb"^#(\d+): cov: .*? time: (\d+)s job: (\d+)\b")
AFL_KEYS = ("execs_done", "run_time", "execs_per_sec")
SERIES = ("m2_lines_common", "m2_lines_joint", "m3_lines_common")


def trial_dirs():
    found = []
    for d in root.glob("*/t*"):
        if d.is_dir() and re.fullmatch(r"t\d+", d.name):
            found.append((d.parent.name, int(d.name[1:]), d))
    return sorted(found)


def libfuzzer_status(d):
    """Last (runs, time, job) of the fork status lines, and their number."""
    last, lines = None, 0
    try:
        with (d / "run.log").open("rb") as f:
            for raw in f:
                if raw.startswith(b"#"):
                    m = STATUS.match(raw)
                    if m:
                        lines += 1
                        last = tuple(int(x) for x in m.groups())
    except OSError:
        return None, 0
    return last, lines


def afl_stats(d):
    vals = {}
    try:
        for line in (d / "afl" / "default" / "fuzzer_stats").read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() in AFL_KEYS:
                vals[key.strip()] = value.strip()
    except OSError:
        pass
    return vals


def main():
    outdir.mkdir(parents=True, exist_ok=True)
    trials = trial_dirs()
    covs, metas = {}, {}
    for arm, t, d in trials:
        metas[(arm, t)] = json.loads((d / "meta.json").read_text())
        p = d / "coverage.json"
        covs[(arm, t)] = json.loads(p.read_text()) if p.is_file() else None

    section("trials.csv")
    emit("arm,trial,engine,status,attempt,engine_seconds,wall_seconds,inputs_kept,inputs_after_budget,execs,"
          "all_inputs_replayed,two_way_agree,m1_common,m2_common,m3_common,m2_joint,m2_branches_common,igmp_m2")
    for arm, t, d in trials:
        m, c = metas[(arm, t)], covs[(arm, t)] or {}
        last = (c.get("points") or [{}])[-1]
        igmp = (c.get("per_file_final") or {}).get("src/core/ipv4/igmp.c", {}).get("m2", "")
        emit(",".join(str(x) for x in (
            arm, t, c.get("engine", ""), m.get("status"), m.get("attempt"), m.get("engine_seconds"),
            m.get("wall_seconds"), c.get("inputs_kept", ""), c.get("inputs_after_budget", ""), c.get("execs", ""),
            c.get("all_inputs_replayed", ""), c.get("two_way_agree", ""), last.get("m1_lines_common", ""),
            last.get("m2_lines_common", ""), last.get("m3_lines_common", ""), last.get("m2_lines_joint", ""),
            last.get("m2_branches_common", ""), igmp)))

    first = next((c for c in covs.values() if c), None)
    points = [p["t"] for p in first["points"]] if first else []
    section("series.csv")
    emit("arm,trial,metric," + ",".join(f"t{p}" for p in points))
    for arm, t, d in trials:
        c = covs[(arm, t)]
        if not c:
            continue
        for metric in SERIES:
            if metric in c["points"][-1]:
                emit(f"{arm},{t},{metric}," + ",".join(str(p.get(metric, "")) for p in c["points"]))

    section("libfuzzer.csv")
    emit("arm,trial,last_runs,last_time_s,last_job,status_lines")
    for arm, t, d in trials:
        c = covs[(arm, t)] or {}
        if c.get("engine") != "libfuzzer":
            continue
        last, lines = libfuzzer_status(d)
        runs, secs, job = last or ("", "", "")
        emit(f"{arm},{t},{runs},{secs},{job},{lines}")

    section("aflpp.csv")
    emit("arm,trial," + ",".join(AFL_KEYS))
    for arm, t, d in trials:
        c = covs[(arm, t)] or {}
        if c.get("engine") != "aflpp":
            continue
        s = afl_stats(d)
        emit(f"{arm},{t}," + ",".join(s.get(k, "") for k in AFL_KEYS))

    stats = json.loads((root / "stats.json").read_text())
    section("comparisons.jsonl")
    for row in stats.get("comparisons", []):
        emit(json.dumps(row, separators=(",", ":"), sort_keys=True))
    emit(json.dumps({k: v for k, v in stats.items() if k not in ("arms", "comparisons")},
                     separators=(",", ":"), sort_keys=True))
    section("arms.jsonl")
    for arm, a in stats.get("arms", {}).items():
        keep = {k: v for k, v in a.items() if k not in ("final", "series", "inputs_kept")}
        emit(json.dumps({"arm": arm, **keep}, separators=(",", ":"), sort_keys=True))
    flush()
    stats_md = root / "stats.md"
    if stats_md.is_file():
        text = stats_md.read_text()
        (outdir / "stats.md").write_text(text)
        _files.append(("stats.md", text))
    for name, text in _files:
        digest = hashlib.sha256(text.rstrip("\n").encode()).hexdigest()
        print(f"{name} {len(text.encode())} bytes {text.count(chr(10))} lines sha256 {digest}")


if __name__ == "__main__":
    main()
