#!/usr/bin/env bash
# Compiler wrapper for building lwIP's own fuzz harness (test/fuzz) with the
# evaluation's flags. lwIP's makefiles add their own flags after ours, among
# them -Werror and sanitizer flags, so flags that must win are appended last
# here: the real compiler is EVAL_CC and the flags that go last are
# EVAL_CC_TAIL (split on spaces). eval/build.sh sets both.
#
# lwIP's makefiles also use the compiler to list each object's header
# dependencies (-MM) and then compile the first file of that list. clang
# lists a -fsanitize-ignorelist file first, so the dependency runs get
# EVAL_CC_DEP_TAIL instead, which leaves the ignorelist out.
set -euo pipefail
: "${EVAL_CC:?EVAL_CC must name the real compiler}"
tail_flags="${EVAL_CC_TAIL:-}"
for arg in "$@"; do
  if [[ "$arg" == -MM ]]; then
    tail_flags="${EVAL_CC_DEP_TAIL:-}"
    break
  fi
done
read -r -a tail <<<"$tail_flags"
exec "$EVAL_CC" "$@" "${tail[@]}"
