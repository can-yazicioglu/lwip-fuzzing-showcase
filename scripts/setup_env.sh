#!/usr/bin/env bash
# Install everything the project needs on Ubuntu 24.04.
# The apt step needs sudo. Run it once on a fresh machine.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# clang 18 plus compiler-rt (libFuzzer and the sanitizer runtimes live in
# libclang-rt-18-dev, which plain "clang" does not pull in on Ubuntu 24.04).
# clang, llvm and clang-tidy add the commands without a version suffix
# (clang, clang++, llvm-cov, llvm-profdata, llvm-symbolizer, clang-tidy) that
# the scripts call. On Ubuntu 24.04 they point at version 18.
APT_PACKAGES=(
  clang-18 llvm-18 libclang-rt-18-dev clang-tidy-18 clang llvm clang-tidy
  cmake make git python3 python3-pip python3-venv tmux
  shellcheck cppcheck curl
)

# apt reads standard input. When the commands that call this script come
# from standard input themselves, as with bash -s or a here-document, apt
# would swallow the rest of them, so its input is /dev/null. sudo still asks
# for a password on the terminal.
if command -v apt-get >/dev/null; then
  sudo apt-get update -q </dev/null
  sudo apt-get install -y -q "${APT_PACKAGES[@]}" </dev/null
fi

# Python tools go into a project-local virtual environment so the system
# Python is never modified.
python3 -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install -q -r "$ROOT/tools/requirements.txt"
echo "setup done. Activate Python tools with: source .venv/bin/activate"
