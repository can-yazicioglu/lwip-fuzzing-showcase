/*
 * A main() that runs inputs through LLVMFuzzerTestOneInput without libFuzzer.
 *
 * Used for the llvm-cov coverage build (which must not contain libFuzzer's
 * own instrumentation), for the determinism check and for replaying a
 * crash on a build without the fuzzer runtime.
 *
 * Usage: standalone_main FILE...
 * Each argument is one input file, run in order in the same process.
 *
 * LLVMFuzzerInitialize runs first, as under libFuzzer, so the lwIP boot
 * happens before the first input.
 *
 * Per-input profiles: in the coverage build, if LWIP_FUZZ_PROFILE_DIR is
 * set, the coverage counters are reset before each input and written to
 * LWIP_FUZZ_PROFILE_DIR/input-<index>.profraw after it. Comparing the
 * profiles of the same input run at different positions shows whether the
 * snapshot restore really isolates inputs from each other. The boot is not
 * part of any per-input profile. The profile runtime appends to the current
 * file once more at exit, so after the last input the file name is switched
 * to LWIP_FUZZ_PROFILE_DIR/exit.profraw, which only gets what ran after it.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int LLVMFuzzerInitialize(int *argc, char ***argv);
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

/* LLVM profile runtime, present only in the -fprofile-instr-generate build.
 * Weak declarations let the same file link into every other build. */
extern void __llvm_profile_reset_counters(void) __attribute__((weak));
extern void __llvm_profile_set_filename(const char *name) __attribute__((weak));
extern int __llvm_profile_write_file(void) __attribute__((weak));

/* Largest input we accept. The fuzz scripts use -max_len well below this. */
#define MAX_INPUT_BYTES (1u << 20)

static uint8_t buf[MAX_INPUT_BYTES];

int main(int argc, char **argv)
{
  const char *profile_dir = getenv("LWIP_FUZZ_PROFILE_DIR");
  int per_input = profile_dir != NULL && __llvm_profile_reset_counters != NULL &&
                  __llvm_profile_set_filename != NULL && __llvm_profile_write_file != NULL;
  static char profile_path[4096];

  LLVMFuzzerInitialize(&argc, &argv);

  for (int i = 1; i < argc; i++) {
    FILE *f = fopen(argv[i], "rb");
    if (f == NULL) {
      fprintf(stderr, "cannot open %s\n", argv[i]);
      return 1;
    }
    size_t n = fread(buf, 1, sizeof(buf), f);
    int too_big = !feof(f);
    fclose(f);
    if (too_big) {
      fprintf(stderr, "%s is larger than %u bytes\n", argv[i], MAX_INPUT_BYTES);
      return 1;
    }
    if (per_input) {
      __llvm_profile_reset_counters();
    }
    LLVMFuzzerTestOneInput(buf, n);
    if (per_input) {
      snprintf(profile_path, sizeof(profile_path), "%s/input-%d.profraw", profile_dir, i);
      __llvm_profile_set_filename(profile_path);
      if (__llvm_profile_write_file() != 0) {
        fprintf(stderr, "cannot write %s\n", profile_path);
        return 1;
      }
    }
  }
  if (per_input) {
    /* Keep the write at exit out of the last input's profile. */
    snprintf(profile_path, sizeof(profile_path), "%s/exit.profraw", profile_dir);
    __llvm_profile_set_filename(profile_path);
  }
  printf("ran %d input(s)\n", argc - 1);
  return 0;
}
