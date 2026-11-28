#!/usr/bin/env python3
"""Repository checks for the release gate (Gate 6).

Each subcommand prints what it checked and exits 0 when the check holds.

    layout      the folders Phase 6 asks for exist and git tracks files in them
    licences    the MIT licence of the project and the third-party notices are
                present, the README links both, and every fetched lwIP tree
                has its own licence file
    secrets     git log -p over every branch holds no private key, access
                token or password, and neither do the files in the working tree
    sizes       no file git has ever stored, in any branch, is over 5 MB
    crash-data  no tracked document or data file carries crash counts, crash
                files or a sanitizer report from lwIP, which stay private
                until the issues are fixed
    documents   the README has every part Phase 6 asks for, the write-up is
                one to two pages and cites Klees et al., and the talk is a
                Marp deck of about 8 slides with speaker notes on each

    tools/check_repo.py SUBCOMMAND
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 5 * 1024 * 1024

# Phase 6 item 1: the layout, each folder with a file that shows its role.
LAYOUT = {
    "src": ["src/harness/fuzz_lwip.c", "src/config/lwipopts.h"],
    "tools": ["tools/gen_seeds.py", "tools/plot_coverage.py", "tools/harnessrun.py"],
    "scripts": ["scripts/build.sh", "scripts/fuzz.sh", "scripts/coverage.sh", "scripts/selftest.sh",
                "scripts/gate.sh", "scripts/status.sh", "scripts/install-hooks.sh", "scripts/hooks/pre-commit"],
    "third_party": ["third_party/versions.env", "scripts/fetch_third_party.sh"],
    "corpus": ["corpus/seed-manifest.json", "corpus/lwip.dict"],
    "findings": ["findings/README.md"],
    "docs": ["docs/DEVLOG.md", "docs/VERIFICATION.md"],
    ".github/workflows": [".github/workflows/ci.yml"],
}

# Private keys, access tokens and passwords. Each pattern is written so that
# it does not match its own source text.
SECRETS = {
    "private key": r"-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY( BLOCK)?-----",
    "GitHub token": r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})",
    "AWS access key": r"\b(AKIA|ASIA)[0-9A-Z]{16}\b",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Google API key": r"\bAIza[0-9A-Za-z_-]{35}\b",
    "API secret key": r"\bsk-[A-Za-z0-9_-]{20,}",
    "JSON web token": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.",
    "password in a URL": r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@",
    "password or token assignment":
        r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']",
}

# Crash data that must not be committed while an issue is unfixed.
CRASH_DATA = {
    "libFuzzer crash counts": r"oom/timeout/crash(?: total so far)?: \d",
    "crash count of a gate run": r"crash artifacts written during the run: \d|note: the run found \d+ crash",
    "triage counts": r"\d+ artifact\(s\) in \d+ signature",
    "crash statistics fields": (r"\"(counted_by_libfuzzer|artifact_files|libfuzzer_exit_code"
                                r"|status_lines|exec_per_sec_one_process_median"
                                r"|stopped_early_reason)\""),
    "fork-mode job counts or speeds": r"fork mode, \d+ jobs|mean speed of one fuzzing process \d",
    "an lwIP assertion": r"LWIP_ASSERT failed",
    "the watchdog's artifact count": r"\d+ artifact files \(cap",
    "a sanitizer report in lwIP": r"(AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer|runtime error).*lwip",
    "a stack frame in lwIP": r"#\d+ 0x[0-9a-f]+ in \S+ \S*third_party/lwip",
}
DATA_SUFFIXES = {".md", ".json", ".txt", ".csv", ".env", ".dict", ".svg"}
CRASH_FILE = re.compile(r"^(crash|leak|timeout|oom|slow-unit)-")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          check=True, errors="replace").stdout


def tracked() -> list[str]:
    return git("ls-files").splitlines()


def check_layout() -> int:
    files = set(tracked())
    rc = 0
    for folder, needed in LAYOUT.items():
        absent = [f for f in needed if f not in files]
        count = sum(1 for f in files if f.startswith(folder + "/"))
        if absent or not count:
            print(f"{folder}/: missing {', '.join(absent) or 'every file'}")
            rc = 1
        else:
            # A needed file outside the folder, such as the script that fills
            # third_party/, is named with its path.
            names = (Path(f).name if f.startswith(folder + "/") else f for f in needed)
            plural = "" if count == 1 else "s"
            print(f"{folder}/: {count} tracked file{plural}, including {', '.join(names)}")
    if any(f.startswith(".agent/") or f == "CLAUDE.md" for f in files):
        print("private working files are tracked")
        rc = 1
    return rc


def check_licences() -> int:
    rc = 0
    lic = ROOT / "LICENSE"
    text = lic.read_text(encoding="utf-8") if lic.is_file() else ""
    holder = re.search(r"^Copyright \(c\) (\d{4}) (.+)$", text, re.MULTILINE)
    mit = text.startswith("MIT License") and "Permission is hereby granted, free of charge" in text
    if mit and holder:
        print(f"LICENSE: MIT, copyright {holder.group(1)} {holder.group(2)}")
    else:
        print("LICENSE: missing, not MIT, or without a copyright line")
        rc = 1
    notices = ROOT / "THIRD_PARTY_NOTICES.md"
    ntext = notices.read_text(encoding="utf-8") if notices.is_file() else ""
    if "BSD 3-Clause" in ntext and "lwip-tcpip/lwip" in ntext and "nxp-mcuxpresso/lwip" in ntext:
        print("THIRD_PARTY_NOTICES.md: names the licence of upstream lwIP and of the NXP fork")
    else:
        print("THIRD_PARTY_NOTICES.md: missing, or without the lwIP and NXP licences")
        rc = 1
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for target in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        if f"]({target})" not in readme:
            print(f"README.md does not link {target}")
            rc = 1
    for tree in ("lwip-upstream", "lwip-master", "lwip-nxp"):
        copying = ROOT / "third_party" / tree / "COPYING"
        if (ROOT / "third_party" / tree).is_dir():
            ok = copying.is_file() and "Redistribution and use in source and binary forms" in copying.read_text()
            print(f"third_party/{tree}/COPYING: {'BSD 3-Clause licence present' if ok else 'MISSING'}")
            rc |= 0 if ok else 1
        else:
            print(f"third_party/{tree}: not fetched here, its licence is checked where it is")
    return rc


def check_secrets() -> int:
    patterns = {name: re.compile(p) for name, p in SECRETS.items()}
    hits = 0
    commit = path = ""
    lines = 0
    proc = subprocess.Popen(["git", "-C", str(ROOT), "log", "-p", "--all", "--no-color", "--no-ext-diff"],
                            stdout=subprocess.PIPE, text=True, errors="replace")
    assert proc.stdout is not None
    for line in proc.stdout:
        lines += 1
        if line.startswith("commit "):
            commit = line.split()[1][:7]
        elif line.startswith("+++ "):
            path = line[4:].strip()
        for name, rx in patterns.items():
            if rx.search(line):
                # Never print the match itself: the log is committed.
                print(f"{name} in commit {commit}, {path}")
                hits += 1
    proc.wait()
    commits = len(git("rev-list", "--all").split())
    print(f"git log -p --all: {commits} commits, {lines} lines, {hits} possible secrets")
    files = git("ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    tree_hits = 0
    for f in files:
        p = ROOT / f
        if not p.is_file():
            continue
        text = p.read_bytes().decode("utf-8", errors="replace")
        for name, rx in patterns.items():
            if rx.search(text):
                print(f"{name} in the working tree, {f}")
                tree_hits += 1
    print(f"working tree: {len(files)} files, {tree_hits} possible secrets")
    return 1 if hits or tree_hits else 0


def check_sizes() -> int:
    objects = subprocess.run(["git", "-C", str(ROOT), "rev-list", "--objects", "--all"],
                             capture_output=True, text=True, check=True).stdout
    sizes = subprocess.run(["git", "-C", str(ROOT), "cat-file",
                            "--batch-check=%(objecttype) %(objectsize) %(objectname) %(rest)"],
                           input=objects, capture_output=True, text=True, check=True).stdout
    blobs = []
    for line in sizes.splitlines():
        kind, size, _, *rest = line.split(" ", 3)
        if kind == "blob":
            blobs.append((int(size), rest[0] if rest else "?"))
    blobs.sort(reverse=True)
    big = [b for b in blobs if b[0] > LIMIT]
    for size, name in big:
        print(f"over 5 MB: {name}, {size} bytes")
    largest = f"{blobs[0][1]}, {blobs[0][0]} bytes" if blobs else "none"
    print(f"{len(blobs)} file versions in every branch, largest {largest}, {len(big)} over 5 MB")
    return 1 if big else 0


def check_crash_data() -> int:
    patterns = {name: re.compile(p) for name, p in CRASH_DATA.items()}
    rc = 0
    scanned = 0
    for f in tracked():
        if CRASH_FILE.match(Path(f).name):
            print(f"a raw crash file is tracked: {f}")
            rc = 1
        if Path(f).suffix not in DATA_SUFFIXES:
            continue
        scanned += 1
        for n, line in enumerate((ROOT / f).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for name, rx in patterns.items():
                if rx.search(line):
                    print(f"{name}: {f}:{n}")
                    rc = 1
    print(f"{scanned} tracked documents and data files scanned, "
          + ("no crash data" if rc == 0 else "crash data found"))
    return rc


def headings(text: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"^#{1,6}\s+(.+)$", text, re.MULTILINE)]


def words(text: str) -> int:
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    return len(re.findall(r"[A-Za-z0-9][\w'.,%-]*", text))


def check_documents() -> int:
    rc = 0
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    first = readme.split("\n## ", 1)[0]
    parts = {
        "a what-and-why paragraph before the first section": len(re.sub(r"^#.*$", "", first, flags=re.MULTILINE).split()) >= 40,
        "an architecture diagram": bool(re.search(r"^## (Architecture|How it works)\n(?:(?!## ).*\n)*?```text\n",
                                                   readme, re.MULTILINE)),
        "exact run instructions": "## Quick start" in readme and "```sh" in readme,
        "the coverage-over-time figure": "docs/coverage-over-time.png" in readme,
        "a results table": bool(re.search(r"^## Results\n(?:(?!## ).*\n)*?\|.*\|\n\|[-:| ]+\|", readme, re.MULTILINE)),
        "a limitations section": "## Limitations" in readme,
        "the responsible-disclosure note": "## Responsible disclosure" in readme,
        "credit to lwIP and its harness": "## Credit" in readme and "test/fuzz" in readme,
        "the licence": "## Licence" in readme,
    }
    for name, ok in parts.items():
        print(f"README: {name}: {'yes' if ok else 'MISSING'}")
        rc |= 0 if ok else 1

    writeup = ROOT / "docs" / "writeup.md"
    if writeup.is_file():
        text = writeup.read_text(encoding="utf-8")
        n = words(text)
        # A page of a paper holds about 500 to 600 words.
        ok = 450 <= n <= 1300 and "1808.09700" in text and "Klees" in text
        print(f"docs/writeup.md: {n} words, cites Klees et al.: "
              f"{'yes' if '1808.09700' in text else 'NO'}, length {'fits' if 450 <= n <= 1300 else 'OUT OF RANGE'}")
        rc |= 0 if ok else 1
    else:
        print("docs/writeup.md: MISSING")
        rc = 1

    talk = ROOT / "docs" / "talk.md"
    if talk.is_file():
        text = talk.read_text(encoding="utf-8")
        front = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
        body = text[front.end():] if front else text
        body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
        slides = re.split(r"^---\s*$", body, flags=re.MULTILINE)
        notes = sum(1 for s in slides if re.search(r"<!--(?!\s*_?\w+:).*?-->", s, re.DOTALL))
        marp = bool(front and re.search(r"^marp:\s*true\s*$", front.group(1), re.MULTILINE))
        ok = marp and 6 <= len(slides) <= 10 and notes == len(slides)
        print(f"docs/talk.md: Marp front matter {'yes' if marp else 'NO'}, {len(slides)} slides, "
              f"speaker notes on {notes} of them")
        rc |= 0 if ok else 1
    else:
        print("docs/talk.md: MISSING")
        rc = 1
    return rc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("check", choices=["layout", "licences", "secrets", "sizes", "crash-data", "documents"])
    args = parser.parse_args()
    return {"layout": check_layout, "licences": check_licences, "secrets": check_secrets,
            "sizes": check_sizes, "crash-data": check_crash_data, "documents": check_documents}[args.check]()


if __name__ == "__main__":
    sys.exit(main())
