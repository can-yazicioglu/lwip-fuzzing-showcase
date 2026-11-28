#!/usr/bin/env python3
"""Group a campaign's crash files by root cause, and check the reproduce-twice rule.

Every crash, timeout and out-of-memory file a campaign of scripts/fuzz.sh
saved is replayed on its own and given a signature: the kind of report and
the first three stack frames inside lwIP, as function and file:line, so that
addresses, input bytes and harness frames do not split one root cause into
many. A crash file is replayed on the standalone sanitizer build
(build/<tree>/repro_lwip), and a timeout or out-of-memory file on the fuzz
build with libFuzzer's own limit, since only libFuzzer detects those. The
kinds are an AddressSanitizer report (with the access, for example
"heap-buffer-overflow READ of size 4"), an UndefinedBehaviorSanitizer check
(numbers in its text are replaced by N), a failed LWIP_ASSERT with its
message, an error the harness reports itself, a LeakSanitizer report, a
libFuzzer timeout or out-of-memory report, or "no report" when the file no
longer fails.

The project's rule is that a crash only counts if
its minimised reproducer crashes again on a fresh build, twice in a row, with
the same sanitizer report. The reproduce step therefore takes the smallest
file of each signature, minimises it with libFuzzer's -minimize_crash=1
(keeping the original if the minimised input no longer has the same
signature), and runs it twice on a fresh build of repro_lwip, made from a
clean copy of the committed source in its own directory.

Everything this tool writes describes crashes, so it goes to the private
record file given with --record, inside the git-ignored
.agent/private-findings/, together with the reproducers. Nothing it writes
may be committed while an issue is unfixed.

    tools/triage.py classify --campaign NAME --flavor TREE --record FILE [--jobs N]
    tools/triage.py reproduce --flavor TREE --record FILE --fresh DIR --out DIR
    tools/triage.py verify --record FILE [--details FILE]

classify adds a tree's signatures to the record. reproduce minimises and
replays one file per signature. verify is the Gate 4 check: every signature
has a root cause assigned (the "finding" field, filled in by hand from the
private notes), was reproduced twice on a fresh build, and still gives the
same signature on the current build. When the campaign's artifacts are still
on disk, every one of them must belong to a signature. With --details, the
counts, signatures and problems go to that private file only, and the
output says whether the check passed and nothing else, because the gate's
output is committed to the verification log.

Must not run as root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from harnessrun import FLAVORS, ROOT, harness_binary, refuse_root

ARTIFACT_KINDS = ("crash", "timeout", "oom", "leak")
FRAME = re.compile(r"^\s+#\d+ 0x[0-9a-f]+ in (\S+) (\S+?):(\d+)(?::\d+)?\s*$")
LWIP_SOURCE = re.compile(r"/third_party/lwip-[a-z]+/(src/\S+)$")
ASSERT = re.compile(r'==lwip-fuzz== LWIP_ASSERT failed: "(.*)" at (\S+):(\d+)')
HARNESS_ERROR = re.compile(r"==lwip-fuzz== ERROR: (.*?) \(address")
ASAN = re.compile(r"ERROR: AddressSanitizer: (\S+)")
ACCESS = re.compile(r"^(READ|WRITE) of size (\d+)")
SEGV_ACCESS = re.compile(r"The signal is caused by a (READ|WRITE) memory access")
UBSAN = re.compile(r"^(\S+?):(\d+):\d+: runtime error: (.*)$")
LIBFUZZER = re.compile(r"ERROR: libFuzzer: (timeout|out-of-memory|deadly signal)")
REPLAY_SECONDS = 120
TIMEOUT_SECONDS = 10      # the campaign's -timeout
RSS_LIMIT_MB = 2048       # the campaign's -rss_limit_mb


def _src(path: str) -> str:
    """A path inside an lwIP tree as src/..., anything else by its base name."""
    m = LWIP_SOURCE.search(path)
    return m[1] if m else Path(path).name


def signature(output: str) -> dict:
    """The kind of report and the first three lwIP frames of one replay."""
    lines = output.splitlines()
    kind = None
    first = None
    for i, line in enumerate(lines):
        if m := ASSERT.search(line):
            return {"kind": f'LWIP_ASSERT failed: "{m[1]}"', "frames": [f"{_src(m[2])}:{m[3]}"]}
        if m := HARNESS_ERROR.search(line):
            kind, first = f"harness: {m[1]}", i
            break
        if m := ASAN.search(line):
            kind = f"AddressSanitizer: {m[1]}"
            for follow in lines[i + 1:i + 4]:
                if a := ACCESS.match(follow):
                    kind += f" {a[1]} of size {a[2]}"
                    break
                if a := SEGV_ACCESS.search(follow):
                    kind += f" {a[1]}"
                    break
            first = i
            break
        if m := UBSAN.match(line):
            text = re.sub(r"0x[0-9a-f]+", "ADDR", m[3])
            kind, first = "UBSan: " + re.sub(r"\b\d+\b", "N", text), i
            break
        if "ERROR: LeakSanitizer" in line:
            kind, first = "LeakSanitizer: memory leak", i
            break
        if m := LIBFUZZER.search(line):
            kind, first = f"libFuzzer: {m[1]}", i
            break
    if kind is None:
        return {"kind": "no report", "frames": []}
    frames, other = [], []
    for line in lines[first + 1:]:
        if m := FRAME.match(line):
            entry = f"{m[1]} {_src(m[2])}:{m[3]}"
            (frames if LWIP_SOURCE.search(m[2]) else other).append(entry)
            if len(frames) == 3:
                break
        elif frames and not line.strip():
            break
    return {"kind": kind, "frames": frames or other[:3]}


def sig_key(sig: dict) -> str:
    return " | ".join([sig["kind"], *sig["frames"]])


def replay(flavor: str, path: Path, kind: str, repro: Path | None = None) -> dict:
    """Run one artifact and return its signature."""
    env = dict(os.environ, UBSAN_OPTIONS="print_stacktrace=1")
    with tempfile.TemporaryDirectory(prefix="triage.", dir=ROOT / "build" / flavor) as tmp:
        env["TMPDIR"] = tmp
        if kind in ("timeout", "oom"):
            cmd = [str(harness_binary(flavor, "fuzz_lwip")), f"-timeout={TIMEOUT_SECONDS}",
                   f"-rss_limit_mb={RSS_LIMIT_MB}", str(path)]
        else:
            cmd = [str(repro or harness_binary(flavor, "repro_lwip")), str(path)]
        try:
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, errors="replace",
                                  timeout=REPLAY_SECONDS, check=False)
            output, status = proc.stderr + proc.stdout, proc.returncode
        except subprocess.TimeoutExpired:
            return {"kind": f"no exit within {REPLAY_SECONDS} s", "frames": []}
    sig = signature(output)
    if sig["kind"] == "no report" and status != 0:
        sig["kind"] = f"no report, exit status {status}"
    return sig


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.is_file() else {"trees": {}}


def save(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n")
    tmp.replace(path)


def artifact_kind(path: Path) -> str | None:
    head = path.name.split("-", 1)[0]
    return head if head in ARTIFACT_KINDS else None


def cmd_classify(args: argparse.Namespace) -> int:
    refuse_root()
    adir = ROOT / "out" / "fuzz" / args.campaign / args.flavor / "artifacts"
    files = sorted(f for f in adir.iterdir() if f.is_file() and artifact_kind(f))
    print(f"{args.flavor}: replaying {len(files)} artifact(s) from {adir.relative_to(ROOT)}")
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        sigs = list(pool.map(lambda f: replay(args.flavor, f, artifact_kind(f)), files))
    groups: dict[str, dict] = {}
    for f, sig in zip(files, sigs, strict=True):
        g = groups.setdefault(sig_key(sig), {**sig, "artifacts": []})
        g["artifacts"].append({"name": f.name, "size": f.stat().st_size})
    record = load(args.record)
    record["campaign"] = args.campaign
    old = {s["key"]: s for s in record["trees"].get(args.flavor, {}).get("signatures", [])}
    signatures = []
    for key, g in sorted(groups.items(), key=lambda kv: -len(kv[1]["artifacts"])):
        entry = {"key": key, "kind": g["kind"], "frames": g["frames"], "count": len(g["artifacts"]),
                 "artifacts": sorted(a["name"] for a in g["artifacts"]),
                 "smallest": min(g["artifacts"], key=lambda a: (a["size"], a["name"]))["name"],
                 "finding": old.get(key, {}).get("finding", "")}
        signatures.append(entry)
    record["trees"][args.flavor] = {
        "classified": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifacts": {k: sum(1 for f in files if artifact_kind(f) == k) for k in ARTIFACT_KINDS},
        "signatures": signatures,
    }
    save(args.record, record)
    for s in signatures:
        print(f"   {s['count']:6d}  {s['key']}")
    return 0


def minimise(flavor: str, src: Path, dst: Path, seconds: int) -> None:
    env = dict(os.environ, ASAN_OPTIONS="dedup_token_length=3", UBSAN_OPTIONS="print_stacktrace=1")
    with tempfile.TemporaryDirectory(prefix="triage.", dir=ROOT / "build" / flavor) as tmp:
        env["TMPDIR"] = tmp
        subprocess.run([str(harness_binary(flavor, "fuzz_lwip")), "-minimize_crash=1",
                        f"-max_total_time={seconds}", f"-exact_artifact_path={dst}", str(src)],
                       env=env, capture_output=True, timeout=seconds * 4 + 60, check=False)


def cmd_reproduce(args: argparse.Namespace) -> int:
    refuse_root()
    record = load(args.record)
    tree = record["trees"][args.flavor]
    adir = ROOT / "out" / "fuzz" / record["campaign"] / args.flavor / "artifacts"
    fresh = args.fresh / "repro_lwip"
    if not fresh.is_file():
        raise SystemExit(f"no fresh build at {fresh}")
    args.out.mkdir(parents=True, exist_ok=True)
    ok = True
    for n, s in enumerate(tree["signatures"], start=1):
        src = adir / s["smallest"]
        kind = artifact_kind(src)
        stem = f"{args.flavor}-sig{n:02d}"
        chosen = args.out / f"{stem}-original.bin"
        chosen.write_bytes(src.read_bytes())
        if kind == "crash" and s["kind"] != "no report":
            mini = args.out / f"{stem}-minimised.bin"
            minimise(args.flavor, src, mini, args.minimise_seconds)
            if mini.is_file() and sig_key(replay(args.flavor, mini, kind)) == s["key"]:
                chosen = mini
        runs = [replay(args.flavor, chosen, kind, repro=fresh if kind == "crash" else None)
                for _ in range(2)]
        s["reproducer"] = str(chosen.resolve().relative_to(ROOT))
        s["reproducer_sha256"] = hashlib.sha256(chosen.read_bytes()).hexdigest()
        s["minimised"] = chosen.name.endswith("-minimised.bin")
        s["fresh_build"] = (str(args.fresh.resolve().relative_to(ROOT))
                            if kind == "crash" else "fuzz_lwip (libFuzzer limits)")
        s["fresh_runs"] = [sig_key(r) for r in runs]
        s["reproduced_twice"] = all(k == s["key"] for k in s["fresh_runs"]) and s["kind"] != "no report"
        ok = ok and s["reproduced_twice"]
        print(f"   sig{n:02d} {'twice' if s['reproduced_twice'] else 'NOT REPRODUCED'} "
              f"({'minimised' if s['minimised'] else 'original'}, {chosen.stat().st_size} B): {s['key']}")
        save(args.record, record)
    return 0 if ok else 1


def cmd_verify(args: argparse.Namespace) -> int:
    refuse_root()
    record = load(args.record)
    ok = True
    n_sigs = n_artifacts = 0
    # Every line that describes crashes. Printed, or with --details written
    # only to that private file.
    detail: list[str] = []
    for flavor in FLAVORS:
        tree = record["trees"].get(flavor)
        if tree is None:
            detail.append(f"{flavor}: not classified")
            ok = False
            continue
        names = {a for s in tree["signatures"] for a in s["artifacts"]}
        adir = ROOT / "out" / "fuzz" / record["campaign"] / flavor / "artifacts"
        if adir.is_dir():
            on_disk = {f.name for f in adir.iterdir() if f.is_file() and artifact_kind(f)}
            missing = on_disk - names
            if missing:
                detail.append(f"{flavor}: {len(missing)} artifact(s) on disk belong to no signature")
                ok = False
        for s in tree["signatures"]:
            n_sigs += 1
            n_artifacts += s["count"]
            problems = []
            if not s.get("finding"):
                problems.append("no root cause assigned")
            if not s.get("reproduced_twice"):
                problems.append("not reproduced twice on a fresh build")
            rep = ROOT / s.get("reproducer", "missing")
            if not rep.is_file() or hashlib.sha256(rep.read_bytes()).hexdigest() != s.get("reproducer_sha256"):
                problems.append("reproducer missing or changed")
            else:
                kind = artifact_kind(adir / s["smallest"]) or "crash"
                now = [sig_key(replay(flavor, rep, kind)) for _ in range(2)]
                if any(k != s["key"] for k in now):
                    problems.append(f"the current build gives {now}")
            if problems:
                detail.append(f"{flavor}: {s['key']}: {', '.join(problems)}")
                ok = False
    verdict = ("every signature has a root cause, was reproduced twice on a fresh build, and "
               "reproduces twice on the current build" if ok else "see the problems above")
    detail.append(f"{n_artifacts} artifact(s) in {n_sigs} signature(s) across "
                  f"{len(record['trees'])} tree(s): {verdict}")
    if args.details is None:
        print("\n".join(detail))
    else:
        stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
        args.details.parent.mkdir(parents=True, exist_ok=True)
        args.details.write_text(f"tools/triage.py verify, {stamp}\n" + "\n".join(detail) + "\n")
        where = args.details.relative_to(ROOT) if args.details.is_relative_to(ROOT) else args.details
        print(("every signature in the private triage record has a root cause, was reproduced twice "
               "on a fresh build, and reproduces twice on the current build" if ok
               else "at least one signature in the private triage record has a problem")
              + f" (counts and details in {where}, which is git-ignored)")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("classify", help="replay a tree's artifacts and group them by signature")
    c.add_argument("--campaign", required=True)
    c.add_argument("--flavor", required=True, choices=FLAVORS)
    c.add_argument("--record", type=Path, required=True)
    c.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    r = sub.add_parser("reproduce", help="minimise one file per signature and replay it twice")
    r.add_argument("--flavor", required=True, choices=FLAVORS)
    r.add_argument("--record", type=Path, required=True)
    r.add_argument("--fresh", type=Path, required=True, help="a fresh build directory with repro_lwip")
    r.add_argument("--out", type=Path, required=True, help="where the reproducers go (private)")
    r.add_argument("--minimise-seconds", type=int, default=30)
    v = sub.add_parser("verify", help="the Gate 4 check of a triage record")
    v.add_argument("--record", type=Path, required=True)
    v.add_argument("--details", type=Path,
                   help="write counts and signatures only to this private file, not to the output")
    args = parser.parse_args()
    if args.command == "classify":
        return cmd_classify(args)
    if args.command == "reproduce":
        return cmd_reproduce(args)
    return cmd_verify(args)


if __name__ == "__main__":
    sys.exit(main())
