#!/usr/bin/env python3
"""Check that every number in the given documents is in the verification log.

The project's rule is that every number in the README, the write-up and the
talk can be traced to docs/VERIFICATION.md. This tool reads the prose of
each document and looks every number up in the newest PASS entry of each
gate, so a number must match what the gates verify now, not what an old run
said.

The prose is the text a reader sees. Fenced code blocks, code spans, link
targets, bare URLs and HTML tags are skipped, because they hold commands,
paths and identifiers. The alt text of an image is kept, and so is the text
of an HTML comment, which is where a Marp slide keeps its speaker notes.
Numbers written as words, from one to twenty, are checked as digits.

A number matches when the log has the same value as a separate token,
thousands separators and a percent sign aside, or when the log has a more
precise value that rounds to it, so that 0.008 matches 0.0079, and
19.4 million matches 19445654. A whole number must match exactly.

Some numbers are names rather than results, and are not looked up: version
numbers such as 2.2.1 or 24.04, calendar dates, and the phrases in
NOT_RESULTS below, each listed with its reason.

    tools/check_numbers.py [--log FILE] [--verbose] DOCUMENT.md...

Exit status 0 when every number is in the log, 1 otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Phrases whose numbers are names, not results. Each says why.
NOT_RESULTS = {
    r"CCS 2018": "the year a cited paper appeared",
    r"RFC \d+": "the number of a standard",
    r"Gate [0-7]\b": "the name of a phase gate",
    r"Phase [0-7]\b": "the name of a project phase",
    r"[Ss]lide \d+": "a slide number",
    r"\b\d+-bit\b": "a word size",
    r"\bx86-64\b": "the name of a processor architecture",
    r"\buid \d+": "a user id",
}
VERSION = r"\d+(?:\.\d+){2,}|(?:Ubuntu|clang|LLVM|Python|llvm) \d+(?:\.\d+)*"
DATE = r"\d{4}-\d{2}-\d{2}"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20}
SCALES = {"thousand": 3, "million": 6, "billion": 9}
# A number in prose: digits with optional thousands separators and decimals,
# not part of a word or of a longer number, optionally a percent sign or a
# scale word after it.
NUMBER = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w]|[.,]\d)(%| (?:thousand|million|billion)\b)?")
WORD_NUMBER = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.IGNORECASE)
# A number in the log, the same way, except that the parts of a date or a
# time of day, and digits with a leading zero, are not numbers.
LOG_NUMBER = re.compile(r"(?<![\w.,:-])(?!0\d)(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w:-]|[.,]\d)")
ENTRY = re.compile(r"^## Gate (\d+) (PASS|FAIL) \((.+)\)$", re.MULTILINE)


@dataclass(frozen=True)
class Found:
    value: Decimal      # the value the text means, scale applied
    step: Decimal       # the precision it was written with, scale applied
    text: str           # as written
    line: int


def prose(markdown: str) -> list[tuple[int, str]]:
    """The lines of a document as a reader sees them, numbered."""
    lines = markdown.splitlines()
    out: list[tuple[int, str]] = []
    start = 0
    # Front matter, as Marp uses it, holds settings only.
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        start = end + 1
    fence = None
    for n in range(start, len(lines)):
        line = lines[n]
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        line = re.sub(r"(`+)(?:(?!\1).)+?\1", " ", line)                  # code spans
        line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)            # links and images: their text
        line = re.sub(r"https?://\S+", " ", line)                         # bare URLs
        line = re.sub(r"<img\b[^>]*\balt=\"([^\"]*)\"[^>]*>", r" \1 ", line)  # alt text stays
        line = line.replace("<!--", " ").replace("-->", " ")              # speaker notes stay
        line = re.sub(r"<[^>]*>", " ", line)                              # other HTML
        line = re.sub(r"<[a-z][^>]*$", " ", line)                         # a tag that wraps
        out.append((n + 1, line))
    return out


def numbers_in(markdown: str) -> tuple[list[Found], list[tuple[int, str, str]]]:
    """Every number in a document's prose, and every one left out as a name."""
    found: list[Found] = []
    skipped: list[tuple[int, str, str]] = []
    for n, line in prose(markdown):
        for pattern, why in [*NOT_RESULTS.items(), (DATE, "a calendar date"), (VERSION, "a version number")]:
            for m in re.finditer(pattern, line):
                skipped.append((n, m.group(0), why))
            line = re.sub(pattern, " ", line)
        for m in NUMBER.finditer(line):
            whole, frac, suffix = m.group(1).replace(",", ""), m.group(2) or "", (m.group(3) or "").strip()
            value = Decimal(whole + frac)
            step = Decimal(1).scaleb(-(len(frac) - 1)) if frac else Decimal(1)
            if suffix in SCALES:
                value, step = value.scaleb(SCALES[suffix]), step.scaleb(SCALES[suffix])
            found.append(Found(value, step, m.group(0), n))
        for m in WORD_NUMBER.finditer(line):
            found.append(Found(Decimal(WORDS[m.group(1).lower()]), Decimal(1), m.group(0), n))
    return found, skipped


def newest_passes(log: str) -> dict[int, tuple[str, str]]:
    """The newest PASS entry of each gate: its date and its text."""
    marks = list(ENTRY.finditer(log))
    newest: dict[int, tuple[str, str]] = {}
    for i, m in enumerate(marks):
        if m.group(2) != "PASS":
            continue
        end = marks[i + 1].start() if i + 1 < len(marks) else len(log)
        newest[int(m.group(1))] = (m.group(3), log[m.start():end])
    return newest


def log_values(text: str) -> list[tuple[Decimal, int, str]]:
    """Every number in a log entry: its value, its decimal places, its line."""
    out = []
    for line in text.replace("..", " .. ").splitlines():
        for m in LOG_NUMBER.finditer(line):
            frac = m.group(2) or ""
            out.append((Decimal(m.group(1).replace(",", "") + frac), max(len(frac) - 1, 0), line.strip()))
    return out


def matches(f: Found, value: Decimal, places: int) -> bool:
    """Whether a log value with this many decimal places gives the number."""
    if value == f.value:
        return True
    # Otherwise the text rounds: the log value must be more precise than the
    # text, and rounding it to the text's precision must give the text's
    # value. A whole number written without a scale word never rounds.
    if f.step == 1 or Decimal(1).scaleb(-places) >= f.step:
        return False
    return (value / f.step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * f.step == f.value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("documents", nargs="+", type=Path)
    parser.add_argument("--log", type=Path, default=ROOT / "docs" / "VERIFICATION.md")
    parser.add_argument("--verbose", action="store_true", help="print where each number was found")
    args = parser.parse_args()

    entries = newest_passes(args.log.read_text(encoding="utf-8"))
    # The newest phases first, so that a number is shown with the entry it
    # most likely comes from.
    values = [(gate, v, places, line) for gate, (_, text) in sorted(entries.items(), reverse=True)
              for v, places, line in log_values(text)]
    print("log entries read: " + ", ".join(f"Gate {g} of {d}" for g, (d, _) in sorted(entries.items())))
    missing = 0
    for doc in args.documents:
        found, skipped = numbers_in(doc.read_text(encoding="utf-8"))
        name = doc.resolve().relative_to(ROOT) if doc.resolve().is_relative_to(ROOT) else doc
        absent = []
        for f in found:
            hit = next(((g, line) for g, v, places, line in values if matches(f, v, places)), None)
            if hit is None:
                absent.append(f)
            elif args.verbose:
                print(f"  {name}:{f.line} {f.text!r} in Gate {hit[0]}: {hit[1][:110]}")
        if args.verbose:
            for n, text, why in skipped:
                print(f"  {name}:{n} {text!r} not looked up, {why}")
        for f in absent:
            print(f"{name}:{f.line}: {f.text!r} is not in the newest PASS entry of any gate")
        missing += len(absent)
        print(f"{name}: {len(found)} numbers, {len(found) - len(absent)} found in the log, "
              f"{len(skipped)} names left out")
    if missing:
        print(f"{missing} number(s) not traceable to docs/VERIFICATION.md")
        return 1
    print("every number is traceable to docs/VERIFICATION.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
