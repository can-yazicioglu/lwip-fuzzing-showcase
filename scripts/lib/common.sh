#!/usr/bin/env bash
# Shared helpers for the gate, status and verification scripts.
# This file is sourced, never executed directly.

# Absolute path of the repository root, derived from this file's location.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export ROOT

VERIFICATION_LOG="$ROOT/docs/VERIFICATION.md"

# The Python interpreter for tools/: the project virtual environment made by
# scripts/setup_env.sh when it exists, otherwise python3 from PATH.
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON="$ROOT/.venv/bin/python"
else
  PYTHON=python3
fi
export PYTHON

# The lwIP trees, in the order the scripts handle them. Used by the scripts
# that source this file, which shellcheck cannot see from here.
# shellcheck disable=SC2034
FLAVORS=(upstream master nxp)

# refuse_root
# Project rule: fuzzers and harness binaries never run as root. Every script
# that starts one calls this first and stops with a clear message.
refuse_root() {
  if [[ "$(id -u)" -eq 0 ]]; then
    echo "refusing to run as root: fuzzers and harness binaries must run as a normal user" >&2
    return 1
  fi
}

# Results collected while a gate runs. Each entry is one Markdown block.
GATE_ENTRIES=()
GATE_FAILED=0
GATE_ID=""

# gate_begin <id>
# Starts collecting results for one gate.
gate_begin() {
  GATE_ID="$1"
  GATE_ENTRIES=()
  GATE_FAILED=0
  echo "=== Gate $GATE_ID ==="
}

# withhold_crash_output
# Copies standard input to standard output, with every line that looks like
# part of a crash report replaced by a placeholder: a sanitizer's report and
# stack frames, an lwIP assertion, the harness's own memory error report and
# libFuzzer's crash lines. The tail of a check goes into the committed log,
# and a failing check can carry the report of the input it ran, which must
# stay private while an issue is unfixed.
withhold_crash_output() {
  sed -E '/==[0-9]+==(ERROR|WARNING|ABORTING)|(Address|Memory|Leak|Thread|UndefinedBehavior)Sanitizer:|runtime error:|LWIP_ASSERT failed|==lwip-fuzz==|^[[:space:]]*#[0-9]+ 0x[0-9a-f]+ |Test unit written to|deadly signal|oom\/timeout\/crash/c\
[withheld: a line of crash or sanitizer output]'
}

# check <name> <command...>
# Runs one check, prints PASS or FAIL, and stores the command plus the last
# lines of its output for the verification log. A check passes when the
# command exits with status 0. Only lines that look like crash output are
# withheld from the log (withhold_crash_output), everything else is kept.
check() {
  local name="$1"
  shift
  local out status
  out="$(mktemp)"
  if "$@" >"$out" 2>&1; then
    status=PASS
  else
    status=FAIL
    GATE_FAILED=1
  fi
  printf '[%s] %s\n' "$status" "$name"
  if [[ "$status" == FAIL ]]; then
    sed 's/^/    /' "$out" | tail -n 20
  fi
  # Keep the log readable: the last 15 lines are enough to show the evidence.
  # The backticks below are literal Markdown, not command substitution.
  # shellcheck disable=SC2016
  GATE_ENTRIES+=("$(printf -- '- **%s** %s\n  - command: `%s`\n  - output (tail):\n\n```text\n%s\n```\n' \
    "$status" "$name" "$*" "$(tail -n 15 "$out" | withhold_crash_output)")")
  rm -f "$out"
}

# gate_end
# Appends a dated entry for the gate to docs/VERIFICATION.md and returns
# non-zero if any check failed.
gate_end() {
  local result=PASS
  if [[ "$GATE_FAILED" -ne 0 ]]; then
    result=FAIL
  fi
  {
    printf '\n## Gate %s %s (%s)\n\n' "$GATE_ID" "$result" "$(date -u '+%Y-%m-%d %H:%M:%S UTC')"
    printf 'Host: %s. Commit: %s.\n\n' "$(uname -srm)" "$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo none)"
    local e
    for e in "${GATE_ENTRIES[@]}"; do
      printf '%s\n\n' "$e"
    done
  } >>"$VERIFICATION_LOG"
  echo "=== Gate $GATE_ID: $result ==="
  [[ "$result" == PASS ]]
}

# style_check <files...>
# The project style rule: no en dash, no em dash, no semicolon in prose.
# Prints every offending line and fails if there is at least one.
style_check() {
  # grep -P needs a UTF-8 locale to understand \x{2014}. Without one it exits
  # with status 2, which must count as a failure, not as "no match".
  local rc=0
  LC_ALL=C.UTF-8 grep -nP '[\x{2013}\x{2014};]' "$@" || rc=$?
  case "$rc" in
    0) return 1 ;; # at least one offending line was printed
    1) return 0 ;; # clean
    *) echo "style_check: grep failed with status $rc"; return 2 ;;
  esac
}

# dash_check <files...>
# No en dash or em dash anywhere. Unlike style_check this leaves semicolons
# alone, so it fits source files, whose comments must still avoid dashes.
dash_check() {
  local rc=0
  LC_ALL=C.UTF-8 grep -nP '[\x{2013}\x{2014}]' "$@" || rc=$?
  case "$rc" in
    0) return 1 ;; # at least one offending line was printed
    1) return 0 ;; # clean
    *) echo "dash_check: grep failed with status $rc"; return 2 ;;
  esac
}

# prose_files
# Lists every tracked or untracked (but not ignored) Markdown file.
prose_files() {
  git -C "$ROOT" ls-files --cached --others --exclude-standard -- '*.md' |
    sed "s|^|$ROOT/|"
}
